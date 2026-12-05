from decimal import Decimal

from django.db.models import Avg, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .models import (
    FreightLoad,
    LoadBid,
    LoadContract,
    LoadPayment,
    LoadReview,
    MarketplaceDispute,
    Shipper,
    Transporter,
)

# =============================================================================
# SHIPPER APIs
# =============================================================================


class ShipperListCreate(APIView):
    """GET/POST /api/v1/fleet/marketplace/shippers — List and create shippers."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        shippers = Shipper.objects.filter(tenant=request.tenant)

        status = request.query_params.get('status')
        is_verified = request.query_params.get('is_verified')
        city = request.query_params.get('city')
        search = request.query_params.get('search')

        if status:
            shippers = shippers.filter(status=status)
        if is_verified is not None:
            shippers = shippers.filter(is_verified=is_verified.lower() == 'true')
        if city:
            shippers = shippers.filter(city__icontains=city)
        if search:
            shippers = shippers.filter(
                Q(name__icontains=search)
                | Q(contact_person__icontains=search)
                | Q(phone__icontains=search)
                | Q(email__icontains=search)
                | Q(gstin__icontains=search)
            )

        shippers = shippers.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = shippers.count()
        items = shippers[start:end]

        results = []
        for shipper in items:
            results.append(
                {
                    'id': str(shipper.id),
                    'name': shipper.name,
                    'contact_person': shipper.contact_person,
                    'phone': shipper.phone,
                    'email': shipper.email,
                    'gstin': shipper.gstin,
                    'city': shipper.city,
                    'state': shipper.state,
                    'status': shipper.status,
                    'is_verified': shipper.is_verified,
                    'total_loads_posted': shipper.total_loads_posted,
                    'total_loads_matched': shipper.total_loads_matched,
                    'total_freight_value': str(shipper.total_freight_value),
                    'average_rating': str(shipper.average_rating),
                    'on_time_payment_rate': str(shipper.on_time_payment_rate),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create shippers.')

        shipper = Shipper.objects.create(
            tenant=request.tenant,
            name=request.data.get('name', '').strip(),
            contact_person=request.data.get('contact_person', '').strip(),
            phone=request.data.get('phone', '').strip(),
            email=request.data.get('email', '').strip(),
            gstin=request.data.get('gstin', '').strip(),
            pan_number=request.data.get('pan_number', '').strip(),
            address=request.data.get('address', '').strip(),
            city=request.data.get('city', '').strip(),
            state=request.data.get('state', '').strip(),
            pincode=request.data.get('pincode', '').strip(),
            bank_account_number=request.data.get('bank_account_number', '').strip(),
            bank_ifsc=request.data.get('bank_ifsc', '').strip(),
            bank_name=request.data.get('bank_name', '').strip(),
            account_holder_name=request.data.get('account_holder_name', '').strip(),
            status=request.data.get('status', 'ACTIVE'),
            preferred_payment_terms=int(request.data.get('preferred_payment_terms', 30)),
            auto_accept_bids=request.data.get('auto_accept_bids', False),
            min_bid_margin=Decimal(str(request.data.get('min_bid_margin', '0'))),
            created_by=request.user,
        )

        return Response({'id': str(shipper.id), 'message': 'Shipper created successfully'}, status=201)


class ShipperDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/marketplace/shippers/<shipper_id> — Manage shipper."""

    permission_classes = [HasTenantMembership]

    def get(self, request, shipper_id):
        shipper = get_object_or_404(Shipper.objects.filter(tenant=request.tenant), id=shipper_id)
        return Response(
            {
                'id': str(shipper.id),
                'name': shipper.name,
                'contact_person': shipper.contact_person,
                'phone': shipper.phone,
                'email': shipper.email,
                'gstin': shipper.gstin,
                'pan_number': shipper.pan_number,
                'address': shipper.address,
                'city': shipper.city,
                'state': shipper.state,
                'pincode': shipper.pincode,
                'bank_account_number': shipper.bank_account_number,
                'bank_ifsc': shipper.bank_ifsc,
                'bank_name': shipper.bank_name,
                'account_holder_name': shipper.account_holder_name,
                'status': shipper.status,
                'is_verified': shipper.is_verified,
                'verified_at': shipper.verified_at.isoformat() if shipper.verified_at else None,
                'total_loads_posted': shipper.total_loads_posted,
                'total_loads_matched': shipper.total_loads_matched,
                'total_freight_value': str(shipper.total_freight_value),
                'average_rating': str(shipper.average_rating),
                'on_time_payment_rate': str(shipper.on_time_payment_rate),
                'preferred_payment_terms': shipper.preferred_payment_terms,
                'auto_accept_bids': shipper.auto_accept_bids,
                'min_bid_margin': str(shipper.min_bid_margin),
            }
        )

    def put(self, request, shipper_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update shippers.')

        shipper = get_object_or_404(Shipper.objects.filter(tenant=request.tenant), id=shipper_id)

        shipper.name = request.data.get('name', shipper.name).strip()
        shipper.contact_person = request.data.get('contact_person', shipper.contact_person).strip()
        shipper.phone = request.data.get('phone', shipper.phone).strip()
        shipper.email = request.data.get('email', shipper.email).strip()
        shipper.gstin = request.data.get('gstin', shipper.gstin).strip()
        shipper.pan_number = request.data.get('pan_number', shipper.pan_number).strip()
        shipper.address = request.data.get('address', shipper.address).strip()
        shipper.city = request.data.get('city', shipper.city).strip()
        shipper.state = request.data.get('state', shipper.state).strip()
        shipper.pincode = request.data.get('pincode', shipper.pincode).strip()
        shipper.bank_account_number = request.data.get('bank_account_number', shipper.bank_account_number).strip()
        shipper.bank_ifsc = request.data.get('bank_ifsc', shipper.bank_ifsc).strip()
        shipper.bank_name = request.data.get('bank_name', shipper.bank_name).strip()
        shipper.account_holder_name = request.data.get('account_holder_name', shipper.account_holder_name).strip()
        shipper.status = request.data.get('status', shipper.status)
        shipper.preferred_payment_terms = int(
            request.data.get('preferred_payment_terms', shipper.preferred_payment_terms)
        )
        shipper.auto_accept_bids = request.data.get('auto_accept_bids', shipper.auto_accept_bids)
        shipper.min_bid_margin = Decimal(str(request.data.get('min_bid_margin', shipper.min_bid_margin)))
        shipper.notes = request.data.get('notes', shipper.notes)
        shipper.save()

        return Response({'message': 'Shipper updated successfully'})

    def delete(self, request, shipper_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete shippers.')

        shipper = get_object_or_404(Shipper.objects.filter(tenant=request.tenant), id=shipper_id)
        if shipper.posted_loads.exists():
            raise ValidationError({'error': 'Cannot delete shipper with posted loads. Deactivate instead.'})
        shipper.delete()
        return Response({'message': 'Shipper deleted successfully'})


# =============================================================================
# TRANSPORTER APIs
# =============================================================================


class TransporterListCreate(APIView):
    """GET/POST /api/v1/fleet/marketplace/transporters — List and create transporters."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        transporters = Transporter.objects.filter(tenant=request.tenant)

        status = request.query_params.get('status')
        is_verified = request.query_params.get('is_verified')
        city = request.query_params.get('city')
        search = request.query_params.get('search')

        if status:
            transporters = transporters.filter(status=status)
        if is_verified is not None:
            transporters = transporters.filter(is_verified=is_verified.lower() == 'true')
        if city:
            transporters = transporters.filter(city__icontains=city)
        if search:
            transporters = transporters.filter(
                Q(name__icontains=search)
                | Q(contact_person__icontains=search)
                | Q(phone__icontains=search)
                | Q(email__icontains=search)
            )

        transporters = transporters.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = transporters.count()
        items = transporters[start:end]

        results = []
        for t in items:
            results.append(
                {
                    'id': str(t.id),
                    'name': t.name,
                    'contact_person': t.contact_person,
                    'phone': t.phone,
                    'email': t.email,
                    'city': t.city,
                    'state': t.state,
                    'owned_vehicles': t.owned_vehicles,
                    'hired_vehicles': t.hired_vehicles,
                    'vehicle_types': t.vehicle_types,
                    'status': t.status,
                    'is_verified': t.is_verified,
                    'total_bids_placed': t.total_bids_placed,
                    'total_loads_won': t.total_loads_won,
                    'total_loads_completed': t.total_loads_completed,
                    'average_rating': str(t.average_rating),
                    'on_time_delivery_rate': str(t.on_time_delivery_rate),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create transporters.')

        transporter = Transporter.objects.create(
            tenant=request.tenant,
            name=request.data.get('name', '').strip(),
            contact_person=request.data.get('contact_person', '').strip(),
            phone=request.data.get('phone', '').strip(),
            email=request.data.get('email', '').strip(),
            gstin=request.data.get('gstin', '').strip(),
            pan_number=request.data.get('pan_number', '').strip(),
            address=request.data.get('address', '').strip(),
            city=request.data.get('city', '').strip(),
            state=request.data.get('state', '').strip(),
            pincode=request.data.get('pincode', '').strip(),
            owned_vehicles=int(request.data.get('owned_vehicles', 0)),
            hired_vehicles=int(request.data.get('hired_vehicles', 0)),
            vehicle_types=request.data.get('vehicle_types', []),
            status=request.data.get('status', 'ACTIVE'),
            preferred_routes=request.data.get('preferred_routes', []),
            preferred_vehicle_types=request.data.get('preferred_vehicle_types', []),
            min_load_value=Decimal(str(request.data.get('min_load_value', '0'))),
            created_by=request.user,
        )

        return Response({'id': str(transporter.id), 'message': 'Transporter created successfully'}, status=201)


class TransporterDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/marketplace/transporters/<transporter_id> — Manage transporter."""

    permission_classes = [HasTenantMembership]

    def get(self, request, transporter_id):
        transporter = get_object_or_404(Transporter.objects.filter(tenant=request.tenant), id=transporter_id)
        return Response(
            {
                'id': str(transporter.id),
                'name': transporter.name,
                'contact_person': transporter.contact_person,
                'phone': transporter.phone,
                'email': transporter.email,
                'gstin': transporter.gstin,
                'pan_number': transporter.pan_number,
                'address': transporter.address,
                'city': transporter.city,
                'state': transporter.state,
                'pincode': transporter.pincode,
                'owned_vehicles': transporter.owned_vehicles,
                'hired_vehicles': transporter.hired_vehicles,
                'vehicle_types': transporter.vehicle_types,
                'status': transporter.status,
                'is_verified': transporter.is_verified,
                'verified_at': transporter.verified_at.isoformat() if transporter.verified_at else None,
                'total_bids_placed': transporter.total_bids_placed,
                'total_loads_won': transporter.total_loads_won,
                'total_loads_completed': transporter.total_loads_completed,
                'average_rating': str(transporter.average_rating),
                'on_time_delivery_rate': str(transporter.on_time_delivery_rate),
                'preferred_routes': transporter.preferred_routes,
                'preferred_vehicle_types': transporter.preferred_vehicle_types,
                'min_load_value': str(transporter.min_load_value),
            }
        )

    def put(self, request, transporter_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update transporters.')

        transporter = get_object_or_404(Transporter.objects.filter(tenant=request.tenant), id=transporter_id)

        transporter.name = request.data.get('name', transporter.name).strip()
        transporter.contact_person = request.data.get('contact_person', transporter.contact_person).strip()
        transporter.phone = request.data.get('phone', transporter.phone).strip()
        transporter.email = request.data.get('email', transporter.email).strip()
        transporter.gstin = request.data.get('gstin', transporter.gstin).strip()
        transporter.pan_number = request.data.get('pan_number', transporter.pan_number).strip()
        transporter.address = request.data.get('address', transporter.address).strip()
        transporter.city = request.data.get('city', transporter.city).strip()
        transporter.state = request.data.get('state', transporter.state).strip()
        transporter.pincode = request.data.get('pincode', transporter.pincode).strip()
        transporter.owned_vehicles = int(request.data.get('owned_vehicles', transporter.owned_vehicles))
        transporter.hired_vehicles = int(request.data.get('hired_vehicles', transporter.hired_vehicles))
        transporter.vehicle_types = request.data.get('vehicle_types', transporter.vehicle_types)
        transporter.status = request.data.get('status', transporter.status)
        transporter.preferred_routes = request.data.get('preferred_routes', transporter.preferred_routes)
        transporter.preferred_vehicle_types = request.data.get(
            'preferred_vehicle_types', transporter.preferred_vehicle_types
        )
        transporter.min_load_value = Decimal(str(request.data.get('min_load_value', transporter.min_load_value)))
        transporter.save()

        return Response({'message': 'Transporter updated successfully'})


# =============================================================================
# FREIGHT LOAD APIs
# =============================================================================


class FreightLoadListCreate(APIView):
    """GET/POST /api/v1/fleet/marketplace/loads — List and create freight loads."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        loads = FreightLoad.objects.filter(tenant=request.tenant).select_related('shipper', 'awarded_transporter')

        shipper_id = request.query_params.get('shipper_id')
        status = request.query_params.get('status')
        load_type = request.query_params.get('load_type')
        origin = request.query_params.get('origin')
        destination = request.query_params.get('destination')
        vehicle_type = request.query_params.get('vehicle_type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if shipper_id:
            loads = loads.filter(shipper_id=shipper_id)
        if status:
            loads = loads.filter(status=status)
        if load_type:
            loads = loads.filter(load_type=load_type)
        if origin:
            loads = loads.filter(origin__icontains=origin)
        if destination:
            loads = loads.filter(destination__icontains=destination)
        if vehicle_type:
            loads = loads.filter(required_vehicle_type__icontains=vehicle_type)
        if date_from:
            loads = loads.filter(pickup_from__date__gte=date_from)
        if date_to:
            loads = loads.filter(pickup_from__date__lte=date_to)

        loads = loads.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = loads.count()
        items = loads[start:end]

        results = []
        for load in items:
            results.append(
                {
                    'id': str(load.id),
                    'load_number': load.load_number,
                    'shipper_id': str(load.shipper_id),
                    'shipper_name': load.shipper.name,
                    'load_type': load.load_type,
                    'commodity': load.commodity,
                    'weight_kg': str(load.weight_kg),
                    'origin': load.origin,
                    'destination': load.destination,
                    'distance_km': str(load.distance_km) if load.distance_km else None,
                    'pickup_from': load.pickup_from.isoformat(),
                    'pickup_to': load.pickup_to.isoformat(),
                    'delivery_by': load.delivery_by.isoformat(),
                    'required_vehicle_type': load.required_vehicle_type,
                    'budget_freight': str(load.budget_freight),
                    'bidding_ends_at': load.bidding_ends_at.isoformat() if load.bidding_ends_at else None,
                    'status': load.status,
                    'bid_count': load.bid_count,
                    'awarded_transporter_id': str(load.awarded_transporter_id) if load.awarded_transporter_id else None,
                    'awarded_transporter_name': load.awarded_transporter.name if load.awarded_transporter_id else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create loads.')

        shipper_id = request.data.get('shipper_id')
        if not shipper_id:
            raise ValidationError({'shipper_id': 'Shipper is required.'})

        shipper = get_object_or_404(Shipper.objects.filter(tenant=request.tenant), id=shipper_id)

        load = FreightLoad.objects.create(
            tenant=request.tenant,
            load_number=f'LOAD-{timezone.now().strftime("%Y%m%d")}-{FreightLoad.objects.filter(tenant=request.tenant).count() + 1:04d}',
            shipper=shipper,
            load_type=request.data.get('load_type', 'FTL'),
            commodity=request.data.get('commodity', '').strip(),
            commodity_description=request.data.get('commodity_description', '').strip(),
            weight_kg=Decimal(str(request.data.get('weight_kg', '0'))),
            volume_cbm=Decimal(str(request.data['volume_cbm'])) if request.data.get('volume_cbm') else None,
            package_count=int(request.data.get('package_count', 1)),
            package_type=request.data.get('package_type', '').strip(),
            length_cm=Decimal(str(request.data['length_cm'])) if request.data.get('length_cm') else None,
            width_cm=Decimal(str(request.data['width_cm'])) if request.data.get('width_cm') else None,
            height_cm=Decimal(str(request.data['height_cm'])) if request.data.get('height_cm') else None,
            origin=request.data.get('origin', '').strip(),
            origin_latitude=Decimal(str(request.data['origin_latitude']))
            if request.data.get('origin_latitude')
            else None,
            origin_longitude=Decimal(str(request.data['origin_longitude']))
            if request.data.get('origin_longitude')
            else None,
            destination=request.data.get('destination', '').strip(),
            destination_latitude=Decimal(str(request.data['destination_latitude']))
            if request.data.get('destination_latitude')
            else None,
            destination_longitude=Decimal(str(request.data['destination_longitude']))
            if request.data.get('destination_longitude')
            else None,
            distance_km=Decimal(str(request.data['distance_km'])) if request.data.get('distance_km') else None,
            route_waypoints=request.data.get('route_waypoints', []),
            pickup_from=request.data.get('pickup_from'),
            pickup_to=request.data.get('pickup_to'),
            delivery_by=request.data.get('delivery_by'),
            estimated_transit_hours=Decimal(str(request.data['estimated_transit_hours']))
            if request.data.get('estimated_transit_hours')
            else None,
            required_vehicle_type=request.data.get('required_vehicle_type', '').strip(),
            required_capacity_kg=Decimal(str(request.data['required_capacity_kg']))
            if request.data.get('required_capacity_kg')
            else None,
            requires_reefer=request.data.get('requires_reefer', False),
            reefer_temp_min=Decimal(str(request.data['reefer_temp_min']))
            if request.data.get('reefer_temp_min')
            else None,
            reefer_temp_max=Decimal(str(request.data['reefer_temp_max']))
            if request.data.get('reefer_temp_max')
            else None,
            requires_hazardous_permit=request.data.get('requires_hazardous_permit', False),
            hazardous_class=request.data.get('hazardous_class', '').strip(),
            budget_freight=Decimal(str(request.data.get('budget_freight', '0'))),
            min_expected_rate=Decimal(str(request.data['min_expected_rate']))
            if request.data.get('min_expected_rate')
            else None,
            payment_terms_days=int(request.data.get('payment_terms_days', 30)),
            payment_mode=request.data.get('payment_mode', 'ESCROW'),
            bidding_ends_at=request.data.get('bidding_ends_at'),
            min_bid_amount=Decimal(str(request.data['min_bid_amount'])) if request.data.get('min_bid_amount') else None,
            auto_award=request.data.get('auto_award', False),
            auto_award_criteria=request.data.get('auto_award_criteria', 'LOWEST'),
            status=FreightLoad.Status.DRAFT,
            created_by=request.user,
        )

        # Update shipper stats
        shipper.total_loads_posted += 1
        shipper.save(update_fields=['total_loads_posted', 'updated_at'])

        return Response(
            {'id': str(load.id), 'load_number': load.load_number, 'message': 'Load created successfully'}, status=201
        )


class FreightLoadDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/marketplace/loads/<load_id> — Manage freight load."""

    permission_classes = [HasTenantMembership]

    def get(self, request, load_id):
        load = get_object_or_404(
            FreightLoad.objects.select_related('shipper', 'awarded_transporter', 'awarded_bid', 'linked_trip').filter(
                tenant=request.tenant
            ),
            id=load_id,
        )
        return Response(
            {
                'id': str(load.id),
                'load_number': load.load_number,
                'shipper_id': str(load.shipper_id),
                'shipper_name': load.shipper.name,
                'load_type': load.load_type,
                'commodity': load.commodity,
                'commodity_description': load.commodity_description,
                'weight_kg': str(load.weight_kg),
                'volume_cbm': str(load.volume_cbm) if load.volume_cbm else None,
                'package_count': load.package_count,
                'package_type': load.package_type,
                'length_cm': str(load.length_cm) if load.length_cm else None,
                'width_cm': str(load.width_cm) if load.width_cm else None,
                'height_cm': str(load.height_cm) if load.height_cm else None,
                'origin': load.origin,
                'origin_latitude': str(load.origin_latitude) if load.origin_latitude else None,
                'origin_longitude': str(load.origin_longitude) if load.origin_longitude else None,
                'destination': load.destination,
                'destination_latitude': str(load.destination_latitude) if load.destination_latitude else None,
                'destination_longitude': str(load.destination_longitude) if load.destination_longitude else None,
                'distance_km': str(load.distance_km) if load.distance_km else None,
                'route_waypoints': load.route_waypoints,
                'pickup_from': load.pickup_from.isoformat(),
                'pickup_to': load.pickup_to.isoformat(),
                'delivery_by': load.delivery_by.isoformat(),
                'estimated_transit_hours': str(load.estimated_transit_hours) if load.estimated_transit_hours else None,
                'required_vehicle_type': load.required_vehicle_type,
                'required_capacity_kg': str(load.required_capacity_kg) if load.required_capacity_kg else None,
                'requires_reefer': load.requires_reefer,
                'reefer_temp_min': str(load.reefer_temp_min) if load.reefer_temp_min else None,
                'reefer_temp_max': str(load.reefer_temp_max) if load.reefer_temp_max else None,
                'requires_hazardous_permit': load.requires_hazardous_permit,
                'hazardous_class': load.hazardous_class,
                'budget_freight': str(load.budget_freight),
                'min_expected_rate': str(load.min_expected_rate) if load.min_expected_rate else None,
                'payment_terms_days': load.payment_terms_days,
                'payment_mode': load.payment_mode,
                'bidding_ends_at': load.bidding_ends_at.isoformat() if load.bidding_ends_at else None,
                'min_bid_amount': str(load.min_bid_amount) if load.min_bid_amount else None,
                'auto_award': load.auto_award,
                'auto_award_criteria': load.auto_award_criteria,
                'status': load.status,
                'awarded_transporter_id': str(load.awarded_transporter_id) if load.awarded_transporter_id else None,
                'awarded_transporter_name': load.awarded_transporter.name if load.awarded_transporter_id else None,
                'awarded_at': load.awarded_at.isoformat() if load.awarded_at else None,
                'bid_count': load.bid_count,
                'view_count': load.view_count,
                'linked_trip_id': str(load.linked_trip_id) if load.linked_trip_id else None,
                'documents': load.documents,
                'notes': load.notes,
            }
        )

    def put(self, request, load_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update loads.')

        load = get_object_or_404(FreightLoad.objects.filter(tenant=request.tenant), id=load_id)

        action = request.data.get('action')
        if action == 'publish':
            if load.status != FreightLoad.Status.DRAFT:
                raise ValidationError({'error': 'Only draft loads can be published.'})
            if not load.bidding_ends_at:
                raise ValidationError({'error': 'Bidding end time is required to publish.'})
            if load.bidding_ends_at <= timezone.now():
                raise ValidationError({'error': 'Bidding end time must be in the future.'})
            load.status = FreightLoad.Status.PUBLISHED
            load.save(update_fields=['status', 'updated_at'])

            AuditLog.objects.create(
                tenant=request.tenant,
                actor=request.user,
                action='LOAD_PUBLISHED',
                object_type='FreightLoad',
                object_id=str(load.id),
            )

        elif action == 'cancel':
            if load.status in [
                FreightLoad.Status.DELIVERED,
                FreightLoad.Status.COMPLETED,
                FreightLoad.Status.CANCELLED,
            ]:
                raise ValidationError({'error': 'Cannot cancel completed or already cancelled load.'})
            load.status = FreightLoad.Status.CANCELLED
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'award':
            bid_id = request.data.get('bid_id')
            if not bid_id:
                raise ValidationError({'bid_id': 'Bid ID is required.'})
            bid = get_object_or_404(LoadBid.objects.filter(tenant=request.tenant), id=bid_id)
            if bid.load_id != load.id:
                raise ValidationError({'error': 'Bid does not belong to this load.'})
            if bid.status != LoadBid.Status.SUBMITTED:
                raise ValidationError({'error': 'Can only award submitted bids.'})

            load.status = FreightLoad.Status.AWARDED
            load.awarded_transporter = bid.transporter
            load.awarded_bid = bid
            load.awarded_at = timezone.now()
            load.save(update_fields=['status', 'awarded_transporter', 'awarded_bid', 'awarded_at', 'updated_at'])

            bid.status = LoadBid.Status.ACCEPTED
            bid.responded_at = timezone.now()
            bid.responded_by = request.user
            bid.save(update_fields=['status', 'responded_at', 'responded_by', 'updated_at'])

            # Create contract
            contract = self._create_contract(load, bid, request.user)

        elif action == 'confirm':
            if load.status != FreightLoad.Status.AWARDED:
                raise ValidationError({'error': 'Only awarded loads can be confirmed.'})
            load.status = FreightLoad.Status.CONFIRMED
            load.save(update_fields=['status', 'updated_at'])

        else:
            # Regular update
            load.commodity = request.data.get('commodity', load.commodity).strip()
            load.commodity_description = request.data.get('commodity_description', load.commodity_description).strip()
            load.weight_kg = Decimal(str(request.data.get('weight_kg', load.weight_kg)))
            load.origin = request.data.get('origin', load.origin).strip()
            load.destination = request.data.get('destination', load.destination).strip()
            load.pickup_from = request.data.get('pickup_from', load.pickup_from)
            load.pickup_to = request.data.get('pickup_to', load.pickup_to)
            load.delivery_by = request.data.get('delivery_by', load.delivery_by)
            load.required_vehicle_type = request.data.get('required_vehicle_type', load.required_vehicle_type)
            load.budget_freight = Decimal(str(request.data.get('budget_freight', load.budget_freight)))
            load.bidding_ends_at = request.data.get('bidding_ends_at', load.bidding_ends_at)
            load.min_bid_amount = (
                Decimal(str(request.data['min_bid_amount']))
                if request.data.get('min_bid_amount')
                else load.min_bid_amount
            )
            load.auto_award = request.data.get('auto_award', load.auto_award)
            load.auto_award_criteria = request.data.get('auto_award_criteria', load.auto_award_criteria)
            load.notes = request.data.get('notes', load.notes)
            load.save()

        return Response({'message': 'Load updated successfully'})

    def _create_contract(self, load, bid, user):
        from .models import LoadContract

        contract = LoadContract.objects.create(
            tenant=load.tenant,
            contract_number=f'CON-{timezone.now().strftime("%Y%m%d")}-{LoadContract.objects.filter(tenant=load.tenant).count() + 1:04d}',
            load=load,
            shipper=load.shipper,
            transporter=bid.transporter,
            bid=bid,
            agreed_freight=bid.bid_amount,
            payment_terms_days=bid.payment_terms_days or load.payment_terms_days,
            advance_percentage=bid.advance_percentage,
            advance_amount=bid.advance_amount,
            status=LoadContract.Status.ACTIVE,
            activated_at=timezone.now(),
            created_by=user,
        )

        # Create advance payment
        if bid.advance_amount > 0:
            from .models import LoadPayment

            LoadPayment.objects.create(
                tenant=load.tenant,
                contract=contract,
                load=load,
                payment_type=LoadPayment.PaymentType.ADVANCE,
                amount=bid.advance_amount,
                status=LoadPayment.Status.HELD,
                held_in_escrow=True,
                payment_mode=load.payment_mode,
                triggered_by=user,
            )

        return contract


# =============================================================================
# LOAD BID APIs
# =============================================================================


class LoadBidListCreate(APIView):
    """GET/POST /api/v1/fleet/marketplace/loads/<load_id>/bids — List and create bids."""

    permission_classes = [HasTenantMembership]

    def get(self, request, load_id):
        load = get_object_or_404(FreightLoad.objects.filter(tenant=request.tenant), id=load_id)

        bids = LoadBid.objects.filter(tenant=request.tenant, load=load).select_related('transporter')

        status = request.query_params.get('status')
        if status:
            bids = bids.filter(status=status)

        bids = bids.order_by('bid_amount')

        results = []
        for bid in bids:
            results.append(
                {
                    'id': str(bid.id),
                    'transporter_id': str(bid.transporter_id),
                    'transporter_name': bid.transporter.name,
                    'bid_amount': str(bid.bid_amount),
                    'rate_per_km': str(bid.rate_per_km) if bid.rate_per_km else None,
                    'includes_toll': bid.includes_toll,
                    'includes_loading_unloading': bid.includes_loading_unloading,
                    'includes_gst': bid.includes_gst,
                    'proposed_vehicle_type': bid.proposed_vehicle_type,
                    'proposed_vehicle_number': bid.proposed_vehicle_number,
                    'proposed_driver_name': bid.proposed_driver_name,
                    'estimated_transit_hours': str(bid.estimated_transit_hours)
                    if bid.estimated_transit_hours
                    else None,
                    'payment_terms_days': bid.payment_terms_days,
                    'advance_percentage': str(bid.advance_percentage),
                    'advance_amount': str(bid.advance_amount),
                    'status': bid.status,
                    'submitted_at': bid.submitted_at.isoformat(),
                    'responded_at': bid.responded_at.isoformat() if bid.responded_at else None,
                    'counter_amount': str(bid.counter_amount) if bid.counter_amount else None,
                }
            )

        return Response({'results': results, 'total': len(results)})

    def post(self, request, load_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can place bids.')

        load = get_object_or_404(FreightLoad.objects.filter(tenant=request.tenant), id=load_id)

        if load.status != FreightLoad.Status.PUBLISHED:
            raise ValidationError({'error': 'Can only bid on published loads.'})
        if load.bidding_ends_at and load.bidding_ends_at <= timezone.now():
            raise ValidationError({'error': 'Bidding period has ended.'})

        transporter_id = request.data.get('transporter_id')
        if not transporter_id:
            raise ValidationError({'transporter_id': 'Transporter is required.'})

        transporter = get_object_or_404(Transporter.objects.filter(tenant=request.tenant), id=transporter_id)

        # Check if already bid
        if LoadBid.objects.filter(tenant=request.tenant, load=load, transporter=transporter).exists():
            raise ValidationError({'error': 'Transporter has already bid on this load.'})

        bid = LoadBid.objects.create(
            tenant=request.tenant,
            load=load,
            transporter=transporter,
            bid_amount=Decimal(str(request.data.get('bid_amount', '0'))),
            rate_per_km=Decimal(str(request.data['rate_per_km'])) if request.data.get('rate_per_km') else None,
            includes_toll=request.data.get('includes_toll', True),
            includes_loading_unloading=request.data.get('includes_loading_unloading', True),
            includes_gst=request.data.get('includes_gst', True),
            proposed_vehicle_type=request.data.get('proposed_vehicle_type', '').strip(),
            proposed_vehicle_number=request.data.get('proposed_vehicle_number', '').strip(),
            proposed_driver_name=request.data.get('proposed_driver_name', '').strip(),
            estimated_transit_hours=Decimal(str(request.data['estimated_transit_hours']))
            if request.data.get('estimated_transit_hours')
            else None,
            payment_terms_days=int(request.data['payment_terms_days'])
            if request.data.get('payment_terms_days')
            else None,
            advance_percentage=Decimal(str(request.data.get('advance_percentage', '0'))),
            advance_amount=Decimal(str(request.data.get('advance_amount', '0'))),
            vehicle_documents=request.data.get('vehicle_documents', []),
            driver_documents=request.data.get('driver_documents', []),
            notes=request.data.get('notes', '').strip(),
        )

        load.bid_count += 1
        load.save(update_fields=['bid_count', 'updated_at'])

        transporter.total_bids_placed += 1
        transporter.save(update_fields=['total_bids_placed', 'updated_at'])

        return Response({'id': str(bid.id), 'message': 'Bid submitted successfully'}, status=201)


class LoadBidDetail(APIView):
    """GET/PUT /api/v1/fleet/marketplace/bids/<bid_id> — Manage bid."""

    permission_classes = [HasTenantMembership]

    def get(self, request, bid_id):
        bid = get_object_or_404(
            LoadBid.objects.select_related('load', 'transporter').filter(tenant=request.tenant),
            id=bid_id,
        )
        return Response(
            {
                'id': str(bid.id),
                'load_id': str(bid.load_id),
                'load_number': bid.load.load_number,
                'transporter_id': str(bid.transporter_id),
                'transporter_name': bid.transporter.name,
                'bid_amount': str(bid.bid_amount),
                'rate_per_km': str(bid.rate_per_km) if bid.rate_per_km else None,
                'includes_toll': bid.includes_toll,
                'includes_loading_unloading': bid.includes_loading_unloading,
                'includes_gst': bid.includes_gst,
                'proposed_vehicle_type': bid.proposed_vehicle_type,
                'proposed_vehicle_number': bid.proposed_vehicle_number,
                'proposed_driver_name': bid.proposed_driver_name,
                'estimated_transit_hours': str(bid.estimated_transit_hours) if bid.estimated_transit_hours else None,
                'payment_terms_days': bid.payment_terms_days,
                'advance_percentage': str(bid.advance_percentage),
                'advance_amount': str(bid.advance_amount),
                'status': bid.status,
                'submitted_at': bid.submitted_at.isoformat(),
                'responded_at': bid.responded_at.isoformat() if bid.responded_at else None,
                'counter_amount': str(bid.counter_amount) if bid.counter_amount else None,
                'counter_notes': bid.counter_notes,
            }
        )

    def put(self, request, bid_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update bids.')

        bid = get_object_or_404(LoadBid.objects.filter(tenant=request.tenant), id=bid_id)

        action = request.data.get('action')
        if action == 'withdraw':
            if bid.status != LoadBid.Status.SUBMITTED:
                raise ValidationError({'error': 'Only submitted bids can be withdrawn.'})
            bid.status = LoadBid.Status.WITHDRAWN
            bid.save(update_fields=['status', 'updated_at'])
            bid.load.bid_count = max(0, bid.load.bid_count - 1)
            bid.load.save(update_fields=['bid_count', 'updated_at'])

        elif action == 'counter':
            if bid.status != LoadBid.Status.SUBMITTED:
                raise ValidationError({'error': 'Can only counter submitted bids.'})
            counter_amount = Decimal(str(request.data.get('counter_amount', '0')))
            if counter_amount <= 0:
                raise ValidationError({'counter_amount': 'Counter amount must be positive.'})
            bid.counter_amount = counter_amount
            bid.counter_notes = request.data.get('counter_notes', '').strip()
            bid.counter_at = timezone.now()
            bid.counter_by = request.user
            bid.status = LoadBid.Status.COUNTERED
            bid.save(
                update_fields=['counter_amount', 'counter_notes', 'counter_at', 'counter_by', 'status', 'updated_at']
            )

        elif action == 'accept_counter':
            if bid.status != LoadBid.Status.COUNTERED:
                raise ValidationError({'error': 'Bid must be in countered status.'})
            bid.bid_amount = bid.counter_amount
            bid.counter_amount = None
            bid.counter_notes = ''
            bid.status = LoadBid.Status.SUBMITTED
            bid.save(update_fields=['bid_amount', 'counter_amount', 'counter_notes', 'status', 'updated_at'])

        elif action == 'reject':
            if bid.status not in [LoadBid.Status.SUBMITTED, LoadBid.Status.COUNTERED]:
                raise ValidationError({'error': 'Can only reject submitted or countered bids.'})
            bid.status = LoadBid.Status.REJECTED
            bid.responded_at = timezone.now()
            bid.responded_by = request.user
            bid.response_notes = request.data.get('response_notes', '').strip()
            bid.save(update_fields=['status', 'responded_at', 'responded_by', 'response_notes', 'updated_at'])

        return Response({'message': f'Bid {action} successful', 'status': bid.status})


# =============================================================================
# LOAD CONTRACT APIs
# =============================================================================


class LoadContractListCreate(APIView):
    """GET/POST /api/v1/fleet/marketplace/contracts — List and create contracts."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        contracts = LoadContract.objects.filter(tenant=request.tenant).select_related(
            'load', 'shipper', 'transporter', 'bid'
        )

        shipper_id = request.query_params.get('shipper_id')
        transporter_id = request.query_params.get('transporter_id')
        status = request.query_params.get('status')

        if shipper_id:
            contracts = contracts.filter(shipper_id=shipper_id)
        if transporter_id:
            contracts = contracts.filter(transporter_id=transporter_id)
        if status:
            contracts = contracts.filter(status=status)

        contracts = contracts.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = contracts.count()
        items = contracts[start:end]

        results = []
        for c in items:
            results.append(
                {
                    'id': str(c.id),
                    'contract_number': c.contract_number,
                    'load_id': str(c.load_id),
                    'load_number': c.load.load_number,
                    'shipper_id': str(c.shipper_id),
                    'shipper_name': c.shipper.name,
                    'transporter_id': str(c.transporter_id),
                    'transporter_name': c.transporter.name,
                    'agreed_freight': str(c.agreed_freight),
                    'payment_terms_days': c.payment_terms_days,
                    'advance_percentage': str(c.advance_percentage),
                    'status': c.status,
                    'activated_at': c.activated_at.isoformat() if c.activated_at else None,
                    'completed_at': c.completed_at.isoformat() if c.completed_at else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )


# =============================================================================
# LOAD PAYMENT APIs
# =============================================================================


class LoadPaymentListCreate(APIView):
    """GET/POST /api/v1/fleet/marketplace/payments — List and create payments."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        payments = LoadPayment.objects.filter(tenant=request.tenant).select_related('contract', 'load', 'released_by')

        contract_id = request.query_params.get('contract_id')
        load_id = request.query_params.get('load_id')
        status = request.query_params.get('status')
        payment_type = request.query_params.get('payment_type')

        if contract_id:
            payments = payments.filter(contract_id=contract_id)
        if load_id:
            payments = payments.filter(load_id=load_id)
        if status:
            payments = payments.filter(status=status)
        if payment_type:
            payments = payments.filter(payment_type=payment_type)

        payments = payments.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = payments.count()
        items = payments[start:end]

        results = []
        for pmt in items:
            results.append(
                {
                    'id': str(pmt.id),
                    'contract_id': str(pmt.contract_id),
                    'contract_number': pmt.contract.contract_number,
                    'load_id': str(pmt.load_id),
                    'load_number': pmt.load.load_number,
                    'payment_type': pmt.payment_type,
                    'amount': str(pmt.amount),
                    'tds_deducted': str(pmt.tds_deducted),
                    'status': pmt.status,
                    'held_in_escrow': pmt.held_in_escrow,
                    'payment_mode': pmt.payment_mode,
                    'payment_reference': pmt.payment_reference,
                    'utr_number': pmt.utr_number,
                    'released_at': pmt.released_at.isoformat() if pmt.released_at else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create payments.')

        contract_id = request.data.get('contract_id')
        if not contract_id:
            raise ValidationError({'contract_id': 'Contract is required.'})

        contract = get_object_or_404(LoadContract.objects.filter(tenant=request.tenant), id=contract_id)

        payment = LoadPayment.objects.create(
            tenant=request.tenant,
            contract=contract,
            load=contract.load,
            payment_type=request.data.get('payment_type', 'ADVANCE'),
            amount=Decimal(str(request.data.get('amount', '0'))),
            status=LoadPayment.Status.HELD
            if request.data.get('payment_type') == 'ADVANCE'
            else LoadPayment.Status.PENDING,
            held_in_escrow=request.data.get('payment_type') == 'ADVANCE',
            payment_mode=request.data.get('payment_mode', 'ESCROW'),
            payment_reference=request.data.get('payment_reference', ''),
            triggered_by=request.user,
        )

        return Response({'id': str(payment.id), 'message': 'Payment created successfully'}, status=201)


class LoadPaymentRelease(APIView):
    """POST /api/v1/fleet/marketplace/payments/<payment_id>/release — Release payment from escrow."""

    permission_classes = [HasTenantMembership]

    def post(self, request, payment_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can release payments.')

        payment = get_object_or_404(LoadPayment.objects.filter(tenant=request.tenant), id=payment_id)

        if not payment.held_in_escrow:
            raise ValidationError({'error': 'Payment is not held in escrow.'})
        if payment.status != LoadPayment.Status.HELD:
            raise ValidationError({'error': 'Payment is not in held status.'})

        payment.status = LoadPayment.Status.RELEASED
        payment.held_in_escrow = False
        payment.escrow_released_at = timezone.now()
        payment.escrow_released_by = request.user
        payment.released_by = request.user
        payment.released_at = timezone.now()
        payment.utr_number = request.data.get('utr_number', '')
        payment.payment_reference = request.data.get('payment_reference', '')
        payment.save(
            update_fields=[
                'status',
                'held_in_escrow',
                'escrow_released_at',
                'escrow_released_by',
                'released_by',
                'released_at',
                'utr_number',
                'payment_reference',
                'updated_at',
            ]
        )

        # Update contract status if all payments released
        contract = payment.contract
        pending_payments = LoadPayment.objects.filter(
            contract=contract, status__in=[LoadPayment.Status.PENDING, LoadPayment.Status.HELD]
        ).count()
        if pending_payments == 0 and contract.status == LoadContract.Status.ACTIVE:
            contract.status = LoadContract.Status.COMPLETED
            contract.completed_at = timezone.now()
            contract.save(update_fields=['status', 'completed_at', 'updated_at'])

        return Response({'message': 'Payment released successfully'})


# =============================================================================
# LOAD REVIEW APIs
# =============================================================================


class LoadReviewCreate(APIView):
    """POST /api/v1/fleet/marketplace/loads/<load_id>/review — Submit review."""

    permission_classes = [HasTenantMembership]

    def post(self, request, load_id):
        load = get_object_or_404(FreightLoad.objects.filter(tenant=request.tenant), id=load_id)

        if load.status not in [FreightLoad.Status.DELIVERED, FreightLoad.Status.COMPLETED]:
            raise ValidationError({'error': 'Can only review completed loads.'})

        has_contract = hasattr(load, 'contract')
        if not has_contract:
            raise ValidationError({'error': 'Load must have a contract to review.'})

        contract = load.contract

        # Determine if user is shipper or transporter
        is_shipper = contract.shipper.user_id == request.user.id if hasattr(contract.shipper, 'user_id') else False
        is_transporter = (
            contract.transporter.user_id == request.user.id if hasattr(contract.transporter, 'user_id') else False
        )

        review, created = LoadReview.objects.get_or_create(
            tenant=request.tenant,
            load=load,
            contract=contract,
        )

        if is_shipper:
            review.transporter_rating = (
                Decimal(str(request.data.get('transporter_rating', '0')))
                if request.data.get('transporter_rating')
                else None
            )
            review.transporter_punctuality = (
                Decimal(str(request.data.get('transporter_punctuality', '0')))
                if request.data.get('transporter_punctuality')
                else None
            )
            review.transporter_communication = (
                Decimal(str(request.data.get('transporter_communication', '0')))
                if request.data.get('transporter_communication')
                else None
            )
            review.transporter_vehicle_condition = (
                Decimal(str(request.data.get('transporter_vehicle_condition', '0')))
                if request.data.get('transporter_vehicle_condition')
                else None
            )
            review.transporter_driver_behavior = (
                Decimal(str(request.data.get('transporter_driver_behavior', '0')))
                if request.data.get('transporter_driver_behavior')
                else None
            )
            review.transporter_feedback = request.data.get('transporter_feedback', '').strip()
            review.submitted_by_shipper = True

        if is_transporter:
            review.shipper_rating = (
                Decimal(str(request.data.get('shipper_rating', '0'))) if request.data.get('shipper_rating') else None
            )
            review.shipper_payment_timeliness = (
                Decimal(str(request.data.get('shipper_payment_timeliness', '0')))
                if request.data.get('shipper_payment_timeliness')
                else None
            )
            review.shipper_loading_facility = (
                Decimal(str(request.data.get('shipper_loading_facility', '0')))
                if request.data.get('shipper_loading_facility')
                else None
            )
            review.shipper_documentation = (
                Decimal(str(request.data.get('shipper_documentation', '0')))
                if request.data.get('shipper_documentation')
                else None
            )
            review.shipper_feedback = request.data.get('shipper_feedback', '').strip()
            review.submitted_by_transporter = True

        review.save()

        # Update ratings
        if review.submitted_by_shipper:
            contract.transporter.total_loads_completed += 1
            # Recalculate average rating
            transporter_reviews = LoadReview.objects.filter(
                contract__transporter=contract.transporter, transporter_rating__isnull=False
            ).aggregate(avg=Avg('transporter_rating'))
            if transporter_reviews['avg']:
                contract.transporter.average_rating = transporter_reviews['avg'].quantize(Decimal('0.01'))
                contract.transporter.save(update_fields=['average_rating', 'updated_at'])

        return Response({'message': 'Review submitted successfully'})


# =============================================================================
# MARKETPLACE DISPUTE APIs
# =============================================================================


class MarketplaceDisputeListCreate(APIView):
    """GET/POST /api/v1/fleet/marketplace/disputes — List and create disputes."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        disputes = MarketplaceDispute.objects.filter(tenant=request.tenant).select_related(
            'load', 'contract', 'raised_by', 'assigned_mediator'
        )

        load_id = request.query_params.get('load_id')
        status = request.query_params.get('status')
        dispute_type = request.query_params.get('dispute_type')

        if load_id:
            disputes = disputes.filter(load_id=load_id)
        if status:
            disputes = disputes.filter(status=status)
        if dispute_type:
            disputes = disputes.filter(dispute_type=dispute_type)

        disputes = disputes.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = disputes.count()
        items = disputes[start:end]

        results = []
        for d in items:
            results.append(
                {
                    'id': str(d.id),
                    'dispute_number': d.dispute_number,
                    'load_id': str(d.load_id),
                    'load_number': d.load.load_number,
                    'raised_by': d.raised_by.email if d.raised_by else None,
                    'against_party': d.against_party,
                    'dispute_type': d.dispute_type,
                    'claimed_amount': str(d.claimed_amount) if d.claimed_amount else None,
                    'status': d.status,
                    'assigned_mediator': d.assigned_mediator.email if d.assigned_mediator else None,
                    'resolution': d.resolution,
                    'resolution_amount': str(d.resolution_amount) if d.resolution_amount else None,
                    'created_at': d.created_at.isoformat(),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        load_id = request.data.get('load_id')
        if not load_id:
            raise ValidationError({'load_id': 'Load is required.'})

        load = get_object_or_404(FreightLoad.objects.filter(tenant=request.tenant), id=load_id)

        if not hasattr(load, 'contract'):
            raise ValidationError({'error': 'Load must have a contract to raise dispute.'})

        dispute = MarketplaceDispute.objects.create(
            tenant=request.tenant,
            dispute_number=f'DSP-{timezone.now().strftime("%Y%m%d")}-{MarketplaceDispute.objects.filter(tenant=request.tenant).count() + 1:04d}',
            load=load,
            contract=load.contract,
            raised_by=request.user,
            against_party=request.data.get('against_party', 'TRANSPORTER'),
            dispute_type=request.data.get('dispute_type', 'OTHER'),
            description=request.data.get('description', '').strip(),
            claimed_amount=Decimal(str(request.data['claimed_amount'])) if request.data.get('claimed_amount') else None,
            evidence_documents=request.data.get('evidence_documents', []),
        )

        return Response(
            {'id': str(dispute.id), 'dispute_number': dispute.dispute_number, 'message': 'Dispute raised successfully'},
            status=201,
        )


class MarketplaceDisputeDetail(APIView):
    """GET/PUT /api/v1/fleet/marketplace/disputes/<dispute_id> — Manage dispute."""

    permission_classes = [HasTenantMembership]

    def get(self, request, dispute_id):
        dispute = get_object_or_404(
            MarketplaceDispute.objects.select_related(
                'load', 'contract', 'raised_by', 'assigned_mediator', 'resolved_by'
            ).filter(tenant=request.tenant),
            id=dispute_id,
        )
        return Response(
            {
                'id': str(dispute.id),
                'dispute_number': dispute.dispute_number,
                'load_id': str(dispute.load_id),
                'load_number': dispute.load.load_number,
                'raised_by': dispute.raised_by.email if dispute.raised_by else None,
                'against_party': dispute.against_party,
                'dispute_type': dispute.dispute_type,
                'description': dispute.description,
                'claimed_amount': str(dispute.claimed_amount) if dispute.claimed_amount else None,
                'evidence_documents': dispute.evidence_documents,
                'status': dispute.status,
                'assigned_mediator': dispute.assigned_mediator.email if dispute.assigned_mediator else None,
                'resolution': dispute.resolution,
                'resolution_amount': str(dispute.resolution_amount) if dispute.resolution_amount else None,
                'resolution_notes': dispute.resolution_notes,
                'resolved_at': dispute.resolved_at.isoformat() if dispute.resolved_at else None,
            }
        )

    def put(self, request, dispute_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can manage disputes.')

        dispute = get_object_or_404(MarketplaceDispute.objects.filter(tenant=request.tenant), id=dispute_id)

        action = request.data.get('action')
        if action == 'assign_mediator':
            mediator_id = request.data.get('mediator_id')
            if mediator_id:
                from accounts.models import User

                mediator = get_object_or_404(User, id=mediator_id)
                dispute.assigned_mediator = mediator
                dispute.status = MarketplaceDispute.Status.MEDIATION
                dispute.save(update_fields=['assigned_mediator', 'status', 'updated_at'])

        elif action == 'resolve':
            dispute.status = MarketplaceDispute.Status.RESOLVED
            dispute.resolution = request.data.get('resolution', 'SETTLED')
            dispute.resolution_amount = (
                Decimal(str(request.data['resolution_amount'])) if request.data.get('resolution_amount') else None
            )
            dispute.resolution_notes = request.data.get('resolution_notes', '').strip()
            dispute.resolved_at = timezone.now()
            dispute.resolved_by = request.user
            dispute.save(
                update_fields=[
                    'status',
                    'resolution',
                    'resolution_amount',
                    'resolution_notes',
                    'resolved_at',
                    'resolved_by',
                    'updated_at',
                ]
            )

        elif action == 'escalate':
            dispute.status = MarketplaceDispute.Status.ESCALATED
            dispute.save(update_fields=['status', 'updated_at'])

        elif action == 'close':
            dispute.status = MarketplaceDispute.Status.CLOSED
            dispute.save(update_fields=['status', 'updated_at'])

        return Response({'message': f'Dispute {action} successful', 'status': dispute.status})


# =============================================================================
# MARKETPLACE DASHBOARD
# =============================================================================


class MarketplaceDashboard(APIView):
    """GET /api/v1/fleet/marketplace/dashboard — Marketplace analytics."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Load stats
        loads = FreightLoad.objects.filter(tenant=request.tenant)
        total_loads = loads.count()
        published_loads = loads.filter(status=FreightLoad.Status.PUBLISHED).count()
        bidding_loads = loads.filter(status=FreightLoad.Status.BIDDING).count()
        awarded_loads = loads.filter(status=FreightLoad.Status.AWARDED).count()
        completed_loads = loads.filter(status=FreightLoad.Status.COMPLETED).count()

        # Shipper/Transporter stats
        shippers = Shipper.objects.filter(tenant=request.tenant)
        transporters = Transporter.objects.filter(tenant=request.tenant)

        # Bid stats
        bids = LoadBid.objects.filter(tenant=request.tenant)
        total_bids = bids.count()

        # Contract stats
        contracts = LoadContract.objects.filter(tenant=request.tenant)
        active_contracts = contracts.filter(status=LoadContract.Status.ACTIVE).count()
        completed_contracts = contracts.filter(status=LoadContract.Status.COMPLETED).count()

        # Payment stats
        payments = LoadPayment.objects.filter(tenant=request.tenant)
        held_payments = payments.filter(status=LoadPayment.Status.HELD).count()
        released_payments = payments.filter(status=LoadPayment.Status.RELEASED).count()
        total_held_amount = payments.filter(status=LoadPayment.Status.HELD).aggregate(Sum('amount'))[
            'amount__sum'
        ] or Decimal('0.00')
        total_released_amount = payments.filter(status=LoadPayment.Status.RELEASED).aggregate(Sum('amount'))[
            'amount__sum'
        ] or Decimal('0.00')

        # Dispute stats
        disputes = MarketplaceDispute.objects.filter(tenant=request.tenant)
        open_disputes = disputes.filter(
            status__in=[
                MarketplaceDispute.Status.OPEN,
                MarketplaceDispute.Status.UNDER_REVIEW,
                MarketplaceDispute.Status.MEDIATION,
            ]
        ).count()

        return Response(
            {
                'loads': {
                    'total': total_loads,
                    'published': published_loads,
                    'bidding': bidding_loads,
                    'awarded': awarded_loads,
                    'completed': completed_loads,
                },
                'shippers': {
                    'total': shippers.count(),
                    'active': shippers.filter(status=Shipper.Status.ACTIVE).count(),
                    'verified': shippers.filter(is_verified=True).count(),
                },
                'transporters': {
                    'total': transporters.count(),
                    'active': transporters.filter(status=Transporter.Status.ACTIVE).count(),
                    'verified': transporters.filter(is_verified=True).count(),
                },
                'bids': {
                    'total': total_bids,
                    'average_per_load': round(total_bids / max(1, total_loads), 1),
                },
                'contracts': {
                    'active': active_contracts,
                    'completed': completed_contracts,
                },
                'payments': {
                    'held': held_payments,
                    'released': released_payments,
                    'total_held_amount': str(total_held_amount),
                    'total_released_amount': str(total_released_amount),
                },
                'disputes': {
                    'open': open_disputes,
                },
            }
        )
