from decimal import Decimal
from django.db.models import Q, Count, Sum, Avg
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from .models import (
    FleetTrip, FleetTripStop, FleetTripLocationSample,
    TransportOrder, LorryReceipt, ShipmentAccessLink
)
from audit.models import AuditLog
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Sum, Avg
from datetime import timedelta
from decimal import Decimal


class EmbeddedTrackingView(APIView):
    """Public embedded tracking page - accessible via tracking link without authentication."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def _get_link(self, token):
        from .access import fleet_enabled
        from accounts.workspace_access import workspace_access_denial
        links = ShipmentAccessLink.objects.filter(
            expires_at__gt=timezone.now(), revoked_at__isnull=True, tenant__is_deleted=False,
        ).select_related("tenant", "trip__transport_order__customer", "trip__delivery_proof")
        if token.startswith("pod."):
            try:
                link_id = UUID(token.split(".")[1])
            except ValueError:
                return None
            link = links.filter(pk=link_id, notify_email__gt="", consent_note__gt="").first()
            if not link or not constant_time_compare(token, delivery_notice_token(link)):
                return None
        else:
            link = links.filter(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
        return link if link and not workspace_access_denial(link.tenant, method="GET") and fleet_enabled(link.tenant, "fleet_portal") else None

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        response["Referrer-Policy"] = "no-referrer"
        response["X-Robots-Tag"] = "noindex, nofollow"
        response["X-Frame-Options"] = "SAMEORIGIN"
        return response

    def get(self, request, token):
        """GET /api/v1/fleet/public/track/<token> - Get embedded tracking data for iframe embedding."""
        link = self._get_link(token)
        if not link:
            return Response({"error": "Invalid or expired tracking link."}, status=404)
        trip = link.trip
        order = trip.transport_order
        if not order:
            return Response({"error": "Shipment unavailable."}, status=404)

        # Get current GPS position
        latest_gps = FleetTripLocationSample.objects.filter(
            tenant=trip.tenant, trip=trip
        ).order_by("-captured_at").first()

        # Get route events
        route_events = self._get_route_events(trip)

        # Get stops timeline
        stops_timeline = self._get_stops_timeline(trip)

        # Calculate live ETA
        live_eta = self._calculate_live_eta(trip)

        # Get e-POD if delivered
        epod = TripDeliveryProof.objects.filter(trip_id=link.trip_id, trip__tenant_id=link.tenant_id).first()
        delivered = trip.delivery_at is not None

        # Get stops with actual/estimated times
        stops = FleetTripStop.objects.filter(
            tenant=trip.tenant, trip=trip
        ).order_by("sequence")

        # Build response for embedded iframe
        return Response({
            "shipment": {
                "order_number": order.order_number,
                "customer": order.customer.name if order.customer else None,
                "origin": order.origin,
                "destination": order.destination,
                "status": order.status,
                "pickup_at": trip.pickup_at.isoformat() if trip.pickup_at else None,
                "loaded_at": trip.loaded_at.isoformat() if trip.loaded_at else None,
                "delivery_at": trip.delivery_at.isoformat() if trip.delivery_at else None,
                "eta": trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None,
                "live_eta": self._calculate_live_eta(trip),
                "distance_km": trip.route_distance_m / 1000 if trip.route_distance_m else None,
            },
            "vehicle": {
                "registration": trip.vehicle.registration_number if trip.vehicle else None,
                "type": trip.vehicle.vehicle_type if trip.vehicle else None,
                "driver_name": trip.driver.name if trip.driver else None,
                "driver_phone": trip.driver.contact_phone if trip.driver else None,
            },
            "current_location": {
                "lat": float(latest_gps.latitude) if latest_gps and latest_gps.latitude else None,
                "lng": float(latest_gps.longitude) if latest_gps and latest_gps.longitude else None,
                "accuracy_m": float(latest_gps.accuracy_m) if latest_gps and latest_gps.accuracy_m else None,
                "speed_kmh": float(latest_gps.speed_kmh) if latest_gps and latest_gps.speed_kmh else None,
                "heading_degrees": float(latest_gps.heading_degrees) if latest_gps and latest_gps.heading_degrees else None,
                "timestamp": latest_gps.captured_at.isoformat() if latest_gps else None,
            } if latest_gps else None,
            "route_events": self._get_route_events(trip),
            "stops_timeline": self._get_stops_timeline(trip),
            "epod": {
                "delivered": delivered,
                "receiver_name": epod.receiver_name if epod else None,
                "captured_at": epod.captured_at.isoformat() if epod and epod.captured_at else None,
                "photo_count": epod.photo_count if epod else 0,
            } if epod else {"delivered": delivered},
            "route_kml_url": f"/api/v1/fleet/public/shipment/{link.token}/route.kml",
            "full_portal_url": f"/api/v1/fleet/public/shipment/v2/{link.token}",
        })

    def _get_route_events(self, trip):
        """Get chronological route events from stops and location samples."""
        events = []
        
        if trip.starts_at:
            events.append({
                "type": "trip_started",
                "timestamp": trip.starts_at.isoformat(),
                "description": "Trip started",
                "location": trip.origin,
            })
        if trip.loaded_at:
            events.append({
                "type": "loaded",
                "timestamp": trip.loaded_at.isoformat(),
                "description": "Goods loaded",
                "location": trip.origin,
            })
        if trip.pickup_at:
            events.append({
                "type": "pickup",
                "timestamp": trip.pickup_at.isoformat(),
                "description": "Pickup completed",
                "location": trip.origin,
            })
        if trip.delivery_at:
            events.append({
                "type": "delivered",
                "timestamp": trip.delivery_at.isoformat(),
                "description": "Delivered",
                "location": trip.destination,
            })

        # Add stop events
        stops = FleetTripStop.objects.filter(tenant=trip.tenant, trip=trip).order_by("sequence")
        for stop in stops:
            if stop.actual_at:
                events.append({
                    "type": f"{stop.kind.lower()}_{stop.status.lower()}",
                    "timestamp": stop.actual_at.isoformat(),
                    "description": f"{stop.get_kind_display()} {stop.status.lower()} at {stop.address}",
                    "location": stop.address,
                    "coordinates": {
                        "lat": float(stop.latitude) if stop.latitude else None,
                        "lng": float(stop.longitude) if stop.longitude else None,
                    },
                    "stop_sequence": stop.sequence,
                })

        # Add geofence events
        from .models import FleetGeofenceEvent
        geofence_events = FleetGeofenceEvent.objects.filter(
            tenant=trip.tenant, trip=trip
        ).order_by("occurred_at")
        for ge in geofence_events:
            events.append({
                "type": "geofence_enter" if ge.event_type == "ARRIVAL" else "geofence_exit",
                "timestamp": ge.occurred_at.isoformat(),
                "description": f"{ge.event_type}: {ge.geofence.name}",
                "location": ge.geofence.name,
                "coordinates": {
                    "lat": float(ge.latitude),
                    "lng": float(ge.longitude),
                },
            })
            if ge.exited_at:
                events.append({
                    "type": "geofence_exit",
                    "timestamp": ge.exited_at.isoformat(),
                    "description": f"Exited geofence: {ge.geofence.name}",
                    "duration_minutes": int((ge.exited_at - ge.entered_at).total_seconds() / 60),
                })

        events.sort(key=lambda x: x["timestamp"])
        return events

    def _get_stops_timeline(self, trip):
        """Get stops timeline with status and timing."""
        stops = FleetTripStop.objects.filter(tenant=trip.tenant, trip=trip).order_by("sequence")
        return [
            {
                "sequence": stop.sequence,
                "kind": stop.kind,
                "address": stop.address,
                "coordinates": {
                    "lat": float(stop.latitude) if stop.latitude else None,
                    "lng": float(stop.longitude) if stop.longitude else None,
                },
                "window_start": stop.window_start.isoformat() if stop.window_start else None,
                "window_end": stop.window_end.isoformat() if stop.window_end else None,
                "service_minutes": stop.service_minutes,
                "planned_at": stop.planned_at.isoformat() if stop.planned_at else None,
                "actual_at": stop.actual_at.isoformat() if stop.actual_at else None,
                "status": stop.status,
                "delay_minutes": int((stop.actual_at - stop.window_start).total_seconds() / 60) 
                    if stop.actual_at and stop.window_start and stop.actual_at > stop.window_start else 0,
            }
            for stop in stops
        ]

    def _calculate_live_eta(self, trip):
        """Calculate live ETA based on current GPS position."""
        if trip.status not in ["IN_PROGRESS", "LOADED"]:
            return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None
        
        latest = FleetTripLocationSample.objects.filter(
            tenant=trip.tenant, trip=trip
        ).order_by("-captured_at").first()
        
        if not latest or not latest.latitude or not latest.longitude:
            return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None
        
        if trip.destination_latitude and trip.destination_longitude:
            from math import radians, cos, sin, sqrt, atan2
            R = 6371
            lat1, lon1 = radians(float(latest.latitude)), radians(float(latest.longitude))
            lat2, lon2 = radians(float(trip.destination_latitude)), radians(float(trip.destination_longitude))
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            distance_km = R * c
            
            # Estimate speed from recent samples
            recent = FleetTripLocationSample.objects.filter(
                tenant=trip.tenant, trip=trip,
                captured_at__gte=timezone.now() - timedelta(minutes=15)
            ).order_by("captured_at")
            
            avg_speed = 50
            if recent.count() >= 2:
                speeds = [float(s.speed_kmh) for s in recent if s.speed_kmh]
                if speeds:
                    avg_speed = sum(speeds) / len(speeds)
            
            if avg_speed > 5:
                eta_hours = distance_km / avg_speed
                eta = timezone.now() + timedelta(hours=eta_hours)
                return eta.isoformat()
        
        return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None


class EmbeddedTrackingView(APIView):
    """Public embedded tracking iframe - minimal data for iframe embedding."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, token):
        """GET /api/v1/fleet/public/track/<token>/embed - Minimal data for iframe embedding."""
        # Reuse the logic from EmbeddedTrackingView
        from .enhanced_shipment_portal import PublicShipmentV2
        view = PublicShipmentV2()
        view.request = request
        link = view._get_link(token)
        if not link:
            return Response({"error": "Invalid or expired tracking link."}, status=404)
        
        trip = link.trip
        order = trip.transport_order
        
        latest_gps = FleetTripLocationSample.objects.filter(
            tenant=trip.tenant, trip=trip
        ).order_by("-captured_at").first()

        return Response({
            "shipment": {
                "order_number": order.order_number,
                "origin": order.origin,
                "destination": order.destination,
                "status": order.status,
            },
            "current_location": {
                "lat": float(latest_gps.latitude) if latest_gps and latest_gps.latitude else None,
                "lng": float(latest_gps.longitude) if latest_gps and latest_gps.longitude else None,
                "timestamp": latest_gps.captured_at.isoformat() if latest_gps else None,
            } if latest_gps else None,
            "eta": self._calculate_live_eta(trip),
            "status": order.status,
        })

    def _calculate_live_eta(self, trip):
        if trip.status not in ["IN_PROGRESS", "LOADED"]:
            return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None
        
        latest = FleetTripLocationSample.objects.filter(
            tenant=trip.tenant, trip=trip
        ).order_by("-captured_at").first()
        
        if not latest or not latest.latitude or not latest.longitude:
            return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None
        
        if trip.destination_latitude and trip.destination_longitude:
            from math import radians, cos, sin, sqrt, atan2
            R = 6371
            lat1, lon1 = radians(float(latest.latitude)), radians(float(latest.longitude))
            lat2, lon2 = radians(float(trip.destination_latitude)), radians(float(trip.destination_longitude))
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            distance_km = R * c
            
            recent = FleetTripLocationSample.objects.filter(
                tenant=trip.tenant, trip=trip,
                captured_at__gte=timezone.now() - timedelta(minutes=15)
            ).order_by("captured_at")
            
            avg_speed = 50
            if recent.count() >= 2:
                speeds = [float(s.speed_kmh) for s in recent if s.speed_kmh]
                if speeds:
                    avg_speed = sum(speeds) / len(speeds)
            
            if avg_speed > 5:
                eta_hours = distance_km / avg_speed
                eta = timezone.now() + timedelta(hours=eta_hours)
                return eta.isoformat()
        
        return trip.predicted_arrival_at.isoformat() if trip.predicted_arrival_at else None


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from .models import (
    FleetTrip, FleetTripStop, FleetTripLocationSample,
    TransportOrder, ShipmentAccessLink
)
from audit.models import AuditLog
from django.shortcuts import get_object_or_404
import hashlib
import secrets
import re
from uuid import UUID
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from datetime import timedelta
from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from django.utils.html import escape
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView
from accounts.permissions import HasTenantMembership
from .pod import pod_pdf_response
from django.db.models import Q, Count, Sum, Avg
from math import radians, cos, sin, sqrt, atan2
from partners.services import frontend_link