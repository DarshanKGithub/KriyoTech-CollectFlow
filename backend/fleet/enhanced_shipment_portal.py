import hashlib
import re
import secrets
from datetime import timedelta
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.html import escape
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from accounts.permissions import HasTenantMembership
from partners.services import frontend_link

from .models import (
    FleetExceptionCase,
    FleetTrip,
    FleetTripLocationSample,
    FleetTripStop,
    ShipmentAccessLink,
    TransportInvoice,
    TripDeliveryProof,
)
from .pod import pod_pdf_response
from .views import EDIT_ROLES, REVIEW_ROLES, audit


def delivery_notice_token(link):
    signature = salted_hmac(
        'fleet.shipment-pod-email',
        f'{link.id}:{link.notify_email}',
        algorithm='sha256',
    ).hexdigest()
    return f'pod.{link.id}.{signature}'


class PublicShipmentThrottle(SimpleRateThrottle):
    scope = 'shipment_portal'
    rate = '60/minute'

    def get_cache_key(self, request, view):
        token = view.kwargs.get('token', '')
        ident = self.get_ident(request)
        return f'{self.cache_format % {"scope": self.scope, "ident": ident}}{hashlib.sha224(token.encode()).hexdigest()[:8]}'


class PublicShipmentV2(APIView):
    """Enhanced public shipment portal with live tracking, e-POD, invoice status, and dispute management."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicShipmentThrottle]

    def _get_link(self, token, method='GET'):
        from accounts.workspace_access import workspace_access_denial

        from .access import fleet_enabled

        links = ShipmentAccessLink.objects.filter(
            expires_at__gt=timezone.now(),
            revoked_at__isnull=True,
            tenant__is_deleted=False,
        ).select_related('tenant', 'trip__transport_order__customer', 'trip__delivery_proof')
        if token.startswith('pod.'):
            try:
                link_id = UUID(token.split('.')[1])
            except ValueError:
                return None
            link = links.filter(pk=link_id, notify_email__gt='', consent_note__gt='').first()
            if not link or not constant_time_compare(token, delivery_notice_token(link)):
                return None
        else:
            link = links.filter(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
        return (
            link
            if link
            and not workspace_access_denial(link.tenant, method=method)
            and fleet_enabled(link.tenant, 'fleet_portal')
            else None
        )

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        response['Referrer-Policy'] = 'no-referrer'
        response['X-Robots-Tag'] = 'noindex, nofollow'
        return response

    def get(self, request, token, download=None):
        link = self._get_link(token, request.method)
        if not link:
            return Response({'error': 'This shipment link has expired or was revoked.'}, status=404)
        trip = link.trip
        order = trip.transport_order
        if not order:
            return Response({'error': 'Shipment unavailable.'}, status=404)

        epod = TripDeliveryProof.objects.filter(trip_id=link.trip_id, trip__tenant_id=link.tenant_id)
        delivered = trip.delivery_at is not None
        invoice = (
            TransportInvoice.objects.filter(tenant=link.tenant, trip=trip)
            .exclude(status__in=['DRAFT', 'CANCELLED'])
            .first()
        )

        # Handle downloads
        if download == 'pod-pdf':
            proof = epod.first() if delivered else None
            if not proof:
                return Response({'error': 'POD PDF is not available.'}, status=404)
            return pod_pdf_response(proof, trip.trip_number)
        if download == 'pod':
            proof = trip.delivery_proof
            if not proof or proof.tenant_id != link.tenant_id:
                return Response({'error': 'Delivery proof is not available.'}, status=404)
            try:
                return FileResponse(
                    proof.file.open('rb'),
                    as_attachment=True,
                    filename=proof.filename,
                    content_type='application/octet-stream',
                )
            except OSError:
                return Response({'error': 'Delivery proof file is currently unavailable.'}, status=404)
        if download == 'invoice':
            if not invoice:
                return Response({'error': 'Issued invoice is not available.'}, status=404)
            html = f'<!doctype html><html><head><meta charset="utf-8"><title>Shipment invoice</title></head><body><h1>Invoice {escape(invoice.invoice_number)}</h1><p>Customer: {escape(order.customer.name)}</p><p>Order: {escape(order.order_number)}</p><p>Date: {invoice.invoice_date}</p><p>Amount: INR {invoice.amount}</p><p>Status: {escape(invoice.status)}</p></body></html>'
            response = HttpResponse(html, content_type='text/html')
            response['Content-Disposition'] = 'attachment; filename="shipment-invoice.html"'
            return response
        if download == 'route-kml':
            kml = self._generate_kml(trip)
            response = HttpResponse(kml, content_type='application/vnd.google-earth.kml+xml')
            response['Content-Disposition'] = f'attachment; filename="route-{trip.trip_number}.kml"'
            return response
        if download:
            return Response({'error': 'Unknown shipment download.'}, status=404)

        # Get route events/timeline
        route_events = self._get_route_events(trip)
        # Get GPS history for live tracking
        gps_history = self._get_gps_history(trip)
        # Calculate live ETA
        live_eta = self._calculate_live_eta(trip)
        # Get stops timeline
        stops_timeline = self._get_stops_timeline(trip)
        # Get e-POD data
        epod_data = self._get_epod_data(epod)
        # Get invoice status
        invoice_data = self._get_invoice_data(invoice)
        # Get issues
        issues = FleetExceptionCase.objects.filter(tenant=link.tenant, evidence__portal_id=str(link.id)).order_by(
            '-created_at'
        )[:50]

        return Response(
            {
                'shipment': {
                    'order_number': order.order_number,
                    'customer': order.customer.name,
                    'origin': order.origin,
                    'destination': order.destination,
                    'status': order.status,
                    'pickup_at': trip.pickup_at.isoformat() if trip.pickup_at else None,
                    'loaded_at': trip.loaded_at.isoformat() if trip.loaded_at else None,
                    'delivery_at': trip.delivery_at.isoformat() if trip.delivery_at else None,
                    'eta': trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None,
                    'eta_source': trip.eta_source,
                    'eta_updated_at': trip.route_refreshed_at.isoformat() if trip.route_refreshed_at else None,
                    'live_eta': live_eta,
                    'distance_km': trip.route_distance_m / 1000 if trip.route_distance_m else None,
                },
                'route_events': route_events,
                'gps_history': gps_history,
                'stops_timeline': stops_timeline,
                'live_eta': live_eta,
                'epod': epod_data,
                'invoice': invoice_data,
                'pod_pdf_available': delivered and epod.exists(),
                'delivery_proof_available': bool(trip.delivery_proof_id),
                'invoice_available': bool(invoice),
                'issues': [
                    {
                        'reference': str(i.id),
                        'status': i.status,
                        'description': i.evidence.get('message'),
                        'resolution': i.public_resolution,
                        'created_at': i.created_at.isoformat(),
                    }
                    for i in issues
                ],
            }
        )

    def post(self, request, token, download=None):
        if download:
            return Response({'error': 'Downloads do not accept issue submissions.'}, status=405)
        link = self._get_link(token, request.method)
        if not link:
            return Response({'error': 'This shipment link has expired or was revoked.'}, status=404)
        if request.data.get('action') == 'unsubscribe':
            same_shipment = ShipmentAccessLink.objects.filter(tenant=link.tenant, trip=link.trip)
            if link.notify_email:
                same_shipment.filter(notify_email__iexact=link.notify_email).update(notify_email='')
            if link.notify_phone:
                same_shipment.filter(notify_phone=link.notify_phone).update(notify_phone='')
            link.notify_email = ''
            link.notify_phone = ''
            link.save(update_fields=['notify_email', 'notify_phone'])
            return Response({'unsubscribed': True})
        description = str(request.data.get('description', '')).strip()
        if not 5 <= len(description) <= 1000:
            return Response({'error': 'Describe the delivery issue or dispute in 5–1000 characters.'}, status=400)
        case = FleetExceptionCase.objects.create(
            tenant=link.tenant,
            source_key=f'customer:{secrets.token_hex(16)}',
            category='CUSTOMER_DELIVERY_DISPUTE',
            evidence={'portal_id': str(link.id), 'trip_id': str(link.trip_id), 'message': description},
            due_at=timezone.now() + timedelta(hours=24),
        )
        return Response({'reference': str(case.id), 'status': case.status}, status=201)

    def _get_route_events(self, trip):
        """Get chronological route events from stops and location samples."""
        events = []

        # Add trip lifecycle events
        if trip.starts_at:
            events.append(
                {
                    'type': 'trip_started',
                    'timestamp': trip.starts_at.isoformat(),
                    'description': 'Trip started',
                    'location': trip.origin,
                }
            )
        if trip.loaded_at:
            events.append(
                {
                    'type': 'loaded',
                    'timestamp': trip.loaded_at.isoformat(),
                    'description': 'Goods loaded',
                    'location': trip.origin,
                }
            )
        if trip.pickup_at:
            events.append(
                {
                    'type': 'pickup',
                    'timestamp': trip.pickup_at.isoformat(),
                    'description': 'Pickup completed',
                    'location': trip.origin,
                }
            )
        if trip.delivery_at:
            events.append(
                {
                    'type': 'delivered',
                    'timestamp': trip.delivery_at.isoformat(),
                    'description': 'Delivered',
                    'location': trip.destination,
                }
            )

        # Add stop events
        stops = FleetTripStop.objects.filter(tenant=trip.tenant, trip=trip).order_by('sequence')
        for stop in stops:
            if stop.actual_at:
                events.append(
                    {
                        'type': f'{stop.kind.lower()}_{stop.status.lower()}',
                        'timestamp': stop.actual_at.isoformat(),
                        'description': f'{stop.get_kind_display()} {stop.status.lower()} at {stop.address}',
                        'location': stop.address,
                        'coordinates': {
                            'lat': float(stop.latitude) if stop.latitude else None,
                            'lng': float(stop.longitude) if stop.longitude else None,
                        },
                        'stop_sequence': stop.sequence,
                    }
                )

        # Add geofence events (if available)
        from .models import FleetGeofenceEvent

        geofence_events = FleetGeofenceEvent.objects.filter(tenant__is_deleted=False, trip=trip).order_by('entered_at')
        for ge in geofence_events:
            events.append(
                {
                    'type': 'geofence_enter' if ge.status == 'ENTERED' else 'geofence_exit',
                    'timestamp': ge.entered_at.isoformat(),
                    'description': f'Entered geofence: {ge.geofence.name}',
                    'location': ge.geofence.name,
                    'coordinates': {
                        'lat': float(ge.geofence.latitude) if ge.geofence.latitude else None,
                        'lng': float(ge.geofence.longitude) if ge.geofence.longitude else None,
                    },
                }
            )
            if ge.exited_at:
                events.append(
                    {
                        'type': 'geofence_exit',
                        'timestamp': ge.exited_at.isoformat(),
                        'description': f'Exited geofence: {ge.geofence.name}',
                        'duration_minutes': int((ge.exited_at - ge.entered_at).total_seconds() / 60),
                    }
                )

        # Sort all events by timestamp
        events.sort(key=lambda x: x['timestamp'])
        return events

    def _get_gps_history(self, trip, limit=100):
        """Get recent GPS history for live tracking."""
        samples = FleetTripLocationSample.objects.filter(tenant=trip.tenant, trip=trip).order_by('-captured_at')[:limit]

        return [
            {
                'lat': float(s.latitude),
                'lng': float(s.longitude),
                'accuracy_m': float(s.accuracy_m) if s.accuracy_m else None,
                'speed_kmh': float(s.speed_kmh) if s.speed_kmh else None,
                'heading_degrees': float(s.heading_degrees) if s.heading_degrees else None,
                'timestamp': s.captured_at.isoformat(),
                'ignition_on': s.ignition_on,
            }
            for s in reversed(list(samples))
        ]

    def _calculate_live_eta(self, trip):
        """Calculate live ETA based on current GPS position and traffic."""
        if trip.status not in ['IN_PROGRESS', 'LOADED']:
            return None

        # Get latest GPS sample
        latest = FleetTripLocationSample.objects.filter(tenant=trip.tenant, trip=trip).order_by('-captured_at').first()

        if not latest or not latest.latitude or not latest.longitude:
            return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None

        # Calculate distance to destination
        if trip.destination_latitude and trip.destination_longitude:
            from math import atan2, cos, radians, sin, sqrt

            R = 6371  # Earth radius in km
            lat1, lon1 = radians(float(latest.latitude)), radians(float(latest.longitude))
            lat2, lon2 = radians(float(trip.destination_latitude)), radians(float(trip.destination_longitude))
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
            c = 2 * atan2(sqrt(a), sqrt(1 - a))
            distance_km = R * c

            # Estimate speed from recent samples
            recent_samples = FleetTripLocationSample.objects.filter(
                tenant=trip.tenant, trip=trip, captured_at__gte=timezone.now() - timedelta(minutes=15)
            ).order_by('captured_at')

            avg_speed = 50  # default 50 km/h
            if recent_samples.count() >= 2:
                speeds = [float(s.speed_kmh) for s in recent_samples if s.speed_kmh]
                if speeds:
                    avg_speed = sum(speeds) / len(speeds)

            if avg_speed > 5:
                eta_hours = distance_km / avg_speed
                eta = timezone.now() + timedelta(hours=eta_hours)
                return eta.isoformat()

        return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None

    def _get_stops_timeline(self, trip):
        """Get stops timeline with status and timing."""
        stops = FleetTripStop.objects.filter(tenant=trip.tenant, trip=trip).order_by('sequence')
        return [
            {
                'sequence': stop.sequence,
                'kind': stop.kind,
                'address': stop.address,
                'coordinates': {
                    'lat': float(stop.latitude) if stop.latitude else None,
                    'lng': float(stop.longitude) if stop.longitude else None,
                },
                'window_start': stop.window_start.isoformat() if stop.window_start else None,
                'window_end': stop.window_end.isoformat() if stop.window_end else None,
                'service_minutes': stop.service_minutes,
                'planned_at': stop.planned_at.isoformat() if stop.planned_at else None,
                'actual_at': stop.actual_at.isoformat() if stop.actual_at else None,
                'status': stop.status,
                'delay_minutes': int((stop.actual_at - stop.window_start).total_seconds() / 60)
                if stop.actual_at and stop.window_start and stop.actual_at > stop.window_start
                else 0,
            }
            for stop in stops
        ]

    def _get_epod_data(self, epod_qs):
        """Get e-POD data with signatures and photos."""
        epod = epod_qs.first()
        if not epod:
            return None

        return {
            'id': str(epod.id),
            'receiver_name': epod.receiver_name,
            'shortage': epod.shortage,
            'damage': epod.damage,
            'photo_count': epod.photo_count,
            'captured_at': epod.captured_at.isoformat() if epod.captured_at else None,
            'verification_status': epod.verification_status,
            'verified_by': epod.verified_by.email if epod.verified_by else None,
            'verified_at': epod.verified_at.isoformat() if epod.verified_at else None,
            'verification_notes': epod.verification_notes,
            'shortage_claim_amount': str(epod.shortage_claim_amount),
            'damage_claim_amount': str(epod.damage_claim_amount),
            'has_signature': bool(epod.signature_image),
            'has_pdf': bool(epod.pdf),
        }

    def _get_invoice_data(self, invoice):
        """Get invoice status and payment tracking."""
        if not invoice:
            return None

        from .models import TransportCollection

        collections = TransportCollection.objects.filter(tenant=invoice.tenant, invoice=invoice)
        paid = sum(c.amount for c in collections)
        outstanding = invoice.amount - paid

        return {
            'id': str(invoice.id),
            'invoice_number': invoice.invoice_number,
            'invoice_date': invoice.invoice_date.isoformat() if invoice.invoice_date else None,
            'due_date': invoice.due_date.isoformat() if invoice.due_date else None,
            'amount': str(invoice.amount),
            'paid': str(paid),
            'outstanding': str(outstanding),
            'status': invoice.status,
            'taxable_amount': str(invoice.taxable_amount) if invoice.taxable_amount else None,
            'cgst_amount': str(invoice.cgst_amount) if invoice.cgst_amount else None,
            'sgst_amount': str(invoice.sgst_amount) if invoice.sgst_amount else None,
            'igst_amount': str(invoice.igst_amount) if invoice.igst_amount else None,
            'collections': [
                {
                    'id': str(c.id),
                    'amount': str(c.amount),
                    'received_date': c.received_date.isoformat() if c.received_date else None,
                    'method': c.method,
                    'reference': c.reference,
                }
                for c in TransportCollection.objects.filter(tenant=invoice.tenant, invoice=invoice).order_by(
                    '-received_date'
                )
            ],
        }

    def _generate_kml(self, trip):
        """Generate KML file for route visualization."""
        kml = f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
<name>{trip.trip_number} Route</name>
<description>Route from {trip.origin} to {trip.destination}</description>
<Style id="routeStyle">
<LineStyle><color>ff0000ff</color><width>4</width></LineStyle>
</Style>
<Placemark><name>Origin: {trip.origin}</name><Point><coordinates>{trip.origin_longitude},{trip.origin_latitude},0</coordinates></Placemark>
<Placemark><name>Destination: {trip.destination}</name><Point><coordinates>{trip.destination_longitude},{trip.destination_latitude},0</coordinates></Placemark>
</Document>
</kml>"""
        return kml


class PublicShipmentKML(APIView):
    """GET /api/v1/fleet/public/shipment/<token>/route.kml - Download KML route file."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, token):
        from accounts.workspace_access import workspace_access_denial

        from .access import fleet_enabled

        links = ShipmentAccessLink.objects.filter(
            expires_at__gt=timezone.now(),
            revoked_at__isnull=True,
            tenant__is_deleted=False,
        ).select_related('tenant', 'trip__transport_order')

        link = links.filter(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
        if (
            not link
            or workspace_access_denial(link.tenant, method='GET')
            or not fleet_enabled(link.tenant, 'fleet_portal')
        ):
            return Response({'error': 'Invalid or expired link'}, status=404)

        trip = link.trip
        kml = f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
<name>{trip.trip_number} Route</name>
<description>Route from {trip.origin} to {trip.destination}</description>
<Style id="routeStyle"><LineStyle><color>ff0000ff</color><width>4</width></LineStyle></Style>
<Placemark><name>Origin: {trip.origin}</name><Point><coordinates>{trip.origin_longitude},{trip.origin_latitude},0</coordinates></Placemark>
<Placemark><name>Destination: {trip.destination}</name><Point><coordinates>{trip.destination_longitude},{trip.destination_latitude},0</coordinates></Placemark>
</Document>
</kml>"""

        response = HttpResponse(kml, content_type='application/vnd.google-earth.kml+xml')
        response['Content-Disposition'] = f'attachment; filename="route-{trip.trip_number}.kml"'
        return response


from rest_framework.permissions import AllowAny
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView


def delivery_notice_token(link):
    signature = salted_hmac(
        'fleet.shipment-pod-email',
        f'{link.id}:{link.notify_email}',
        algorithm='sha256',
    ).hexdigest()
    return f'pod.{link.id}.{signature}'


class ShipmentLinks(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role not in EDIT_ROLES | REVIEW_ROLES:
            return Response({'error': 'Shipment sharing access required.'}, status=403)
        rows = (
            ShipmentAccessLink.objects.filter(tenant=request.tenant)
            .select_related('trip')
            .order_by('-created_at')[:500]
        )
        trips = FleetTrip.objects.filter(tenant=request.tenant, transport_order__isnull=False).order_by('-created_at')[
            :500
        ]
        return Response(
            {
                'links': [
                    {
                        'id': str(r.id),
                        'trip': r.trip.trip_number,
                        'expires_at': r.expires_at.isoformat(),
                        'revoked': bool(r.revoked_at),
                    }
                    for r in rows
                ],
                'trips': [{'id': str(t.id), 'trip_number': t.trip_number} for t in trips],
            }
        )

    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit access required.'}, status=403)
        try:
            trip_id = UUID(str(request.data.get('trip_id')))
        except (ValueError, TypeError):
            return Response({'error': 'Choose a valid shipment.'}, status=400)
        email = str(request.data.get('notify_email', '')).strip()
        phone = str(request.data.get('notify_phone', '')).strip()
        consent = str(request.data.get('consent_note', '')).strip()[:500]
        if len(email) > 254:
            return Response({'error': 'Notification email is too long.'}, status=400)
        try:
            if email:
                validate_email(email)
        except ValidationError:
            return Response({'error': 'Enter a valid notification email.'}, status=400)
        if phone and not re.fullmatch(r'\+[1-9]\d{7,14}', phone):
            return Response({'error': 'Use an international phone number starting with +.'}, status=400)
        if (email or phone) and (request.data.get('customer_consented') is not True or not consent):
            return Response(
                {'error': 'Record customer consent and its source before enabling notifications.'}, status=400
            )
        trip = FleetTrip.objects.filter(tenant=request.tenant, id=trip_id, transport_order__isnull=False).first()
        if not trip:
            return Response({'error': 'Choose a customer shipment in this workspace.'}, status=404)
        raw = secrets.token_urlsafe(32)
        link = ShipmentAccessLink.objects.create(
            tenant=request.tenant,
            trip=trip,
            token_hash=hashlib.sha256(raw.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(days=7),
            created_by=request.user,
            notify_email=email,
            notify_phone=phone,
            consent_note=consent,
        )
        audit(
            request, 'SHIPMENT_LINK_CREATED', link, {'trip_id': str(trip.id), 'expires_at': link.expires_at.isoformat()}
        )
        response = Response(
            {
                'id': str(link.id),
                'url': frontend_link(f'/portal/shipment/{raw}'),
                'expires_at': link.expires_at.isoformat(),
            },
            status=201,
        )
        response['Cache-Control'] = 'no-store'
        return response

    def delete(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit access required.'}, status=403)
        try:
            link_id = UUID(str(request.data.get('id')))
        except (ValueError, TypeError):
            return Response({'error': 'Choose a valid link.'}, status=400)
        link = ShipmentAccessLink.objects.filter(tenant=request.tenant, id=link_id).first()
        if not link:
            return Response({'error': 'Link not found.'}, status=404)
        link.revoked_at = timezone.now()
        link.save(update_fields=['revoked_at'])
        audit(request, 'SHIPMENT_LINK_REVOKED', link)
        return Response({'revoked': True})


class ShipmentThrottle(SimpleRateThrottle):
    scope = 'shipment_portal'
    rate = '30/hour'

    def get_cache_key(self, request, view):
        return self.cache_format % {
            'scope': self.scope,
            'ident': self.get_ident(request) + hashlib.sha256(str(view.kwargs.get('token', '')).encode()).hexdigest(),
        }


class PublicShipment(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ShipmentThrottle]

    def link(self, token, method='GET'):
        from accounts.workspace_access import workspace_access_denial

        from .access import fleet_enabled

        links = ShipmentAccessLink.objects.filter(
            expires_at__gt=timezone.now(),
            revoked_at__isnull=True,
            tenant__is_deleted=False,
        ).select_related('tenant', 'trip__transport_order__customer', 'trip__delivery_proof')
        if token.startswith('pod.'):
            try:
                link_id = UUID(token.split('.')[1])
            except ValueError:
                return None
            link = links.filter(pk=link_id, notify_email__gt='', consent_note__gt='').first()
            if not link or not constant_time_compare(token, delivery_notice_token(link)):
                return None
        else:
            link = links.filter(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
        return (
            link
            if link
            and not workspace_access_denial(link.tenant, method=method)
            and fleet_enabled(link.tenant, 'fleet_portal')
            else None
        )

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        response['Referrer-Policy'] = 'no-referrer'
        response['X-Robots-Tag'] = 'noindex, nofollow'
        return response

    def get(self, request, token, download=None):
        link = self.link(token, request.method)
        if not link:
            return Response({'error': 'This shipment link has expired or was revoked.'}, status=404)
        trip = link.trip
        order = trip.transport_order
        if not order:
            return Response({'error': 'Shipment unavailable.'}, status=404)
        epod = TripDeliveryProof.objects.filter(trip_id=link.trip_id, trip__tenant_id=link.tenant_id)
        delivered = trip.delivery_at is not None
        invoice = (
            TransportInvoice.objects.filter(tenant=link.tenant, trip=trip)
            .exclude(status__in=['DRAFT', 'CANCELLED'])
            .first()
        )
        if download == 'pod-pdf':
            proof = epod.first() if delivered else None
            if not proof:
                return Response({'error': 'POD PDF is not available.'}, status=404)
            return pod_pdf_response(proof, trip.trip_number)
        if download == 'pod':
            proof = trip.delivery_proof
            if not proof or proof.tenant_id != link.tenant_id:
                return Response({'error': 'Delivery proof is not available.'}, status=404)
            try:
                return FileResponse(
                    proof.file.open('rb'),
                    as_attachment=True,
                    filename=proof.filename,
                    content_type='application/octet-stream',
                )
            except OSError:
                return Response({'error': 'Delivery proof file is currently unavailable.'}, status=404)
        if download == 'invoice':
            if not invoice:
                return Response({'error': 'Issued invoice is not available.'}, status=404)
            html = f'<!doctype html><html><head><meta charset="utf-8"><title>Shipment invoice</title></head><body><h1>Invoice {escape(invoice.invoice_number)}</h1><p>Customer: {escape(order.customer.name)}</p><p>Order: {escape(order.order_number)}</p><p>Date: {invoice.invoice_date}</p><p>Amount: INR {invoice.amount}</p><p>Status: {escape(invoice.status)}</p></body></html>'
            response = HttpResponse(html, content_type='text/html')
            response['Content-Disposition'] = 'attachment; filename="shipment-invoice.html"'
            return response
        if download == 'route-kml':
            kml = f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document><name>{trip.trip_number} Route</name>
<description>Route from {trip.origin} to {trip.destination}</description>
<Style id="routeStyle"><LineStyle><color>ff0000ff</color><width>4</width></LineStyle></Style>
<Placemark><name>Origin: {trip.origin}</name><Point><coordinates>{trip.origin_longitude},{trip.origin_latitude},0</coordinates></Point></Placemark>
<Placemark><name>Destination: {trip.destination}</name><Point><coordinates>{trip.destination_longitude},{trip.destination_latitude},0</coordinates></Point></Placemark>
</Document></kml>"""
            response = HttpResponse(kml, content_type='application/vnd.google-earth.kml+xml')
            response['Content-Disposition'] = f'attachment; filename="route-{trip.trip_number}.kml"'
            return response
        if download:
            return Response({'error': 'Unknown shipment download.'}, status=404)
        issues = FleetExceptionCase.objects.filter(tenant=link.tenant, evidence__portal_id=str(link.id)).order_by(
            '-created_at'
        )[:50]
        return Response(
            {
                'order_number': order.order_number,
                'customer': order.customer.name,
                'origin': order.origin,
                'destination': order.destination,
                'status': order.status,
                'pickup_at': trip.pickup_at,
                'loaded_at': trip.loaded_at,
                'delivery_at': trip.delivery_at,
                'eta': trip.predicted_arrival_at,
                'eta_source': trip.eta_source,
                'eta_updated_at': trip.route_refreshed_at,
                'pod_pdf_available': delivered and epod.exists(),
                'delivery_proof_available': bool(trip.delivery_proof_id),
                'invoice_available': bool(invoice),
                'issues': [
                    {
                        'reference': str(i.id),
                        'status': i.status,
                        'description': i.evidence.get('message'),
                        'resolution': i.public_resolution,
                        'created_at': i.created_at.isoformat(),
                    }
                    for i in issues
                ],
            }
        )

    def post(self, request, token, download=None):
        if download:
            return Response({'error': 'Downloads do not accept issue submissions.'}, status=405)
        link = self.link(token, request.method)
        if not link:
            return Response({'error': 'This shipment link has expired or was revoked.'}, status=404)
        if request.data.get('action') == 'unsubscribe':
            same_shipment = ShipmentAccessLink.objects.filter(tenant=link.tenant, trip=link.trip)
            if link.notify_email:
                same_shipment.filter(notify_email__iexact=link.notify_email).update(notify_email='')
            if link.notify_phone:
                same_shipment.filter(notify_phone=link.notify_phone).update(notify_phone='')
            link.notify_email = ''
            link.notify_phone = ''
            link.save(update_fields=['notify_email', 'notify_phone'])
            return Response({'unsubscribed': True})
        description = str(request.data.get('description', '')).strip()
        if not 5 <= len(description) <= 1000:
            return Response({'error': 'Describe the delivery issue or dispute in 5–1000 characters.'}, status=400)
        case = FleetExceptionCase.objects.create(
            tenant=link.tenant,
            source_key=f'customer:{secrets.token_hex(16)}',
            category='CUSTOMER_DELIVERY_DISPUTE',
            evidence={'portal_id': str(link.id), 'trip_id': str(link.trip_id), 'message': description},
            due_at=timezone.now() + timedelta(hours=24),
        )
        return Response({'reference': str(case.id), 'status': case.status}, status=201)
