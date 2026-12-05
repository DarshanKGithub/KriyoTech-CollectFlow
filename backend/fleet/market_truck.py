from decimal import Decimal

from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .models import (
    FleetTrip,
    MarketTruck,
    MarketTruckAdvance,
    MarketTruckDeductionRule,
    MarketTruckOwner,
    MarketTruckPayment,
    MarketTruckTripSettlement,
)

# =============================================================================
# MARKET TRUCK OWNER APIs
# =============================================================================


class MarketTruckOwnerListCreate(APIView):
    """GET/POST /api/v1/fleet/market/owners — List and create market truck owners."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        owners = MarketTruckOwner.objects.filter(tenant=request.tenant)

        status = request.query_params.get('status')
        owner_type = request.query_params.get('owner_type')
        is_verified = request.query_params.get('is_verified')
        search = request.query_params.get('search')

        if status:
            owners = owners.filter(status=status)
        if owner_type:
            owners = owners.filter(owner_type=owner_type)
        if is_verified is not None:
            owners = owners.filter(is_verified=is_verified.lower() == 'true')
        if search:
            owners = owners.filter(
                Q(name__icontains=search)
                | Q(phone__icontains=search)
                | Q(contact_person__icontains=search)
                | Q(gstin__icontains=search)
            )

        owners = owners.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = owners.count()
        items = owners[start:end]

        results = []
        for owner in items:
            results.append(
                {
                    'id': str(owner.id),
                    'owner_type': owner.owner_type,
                    'name': owner.name,
                    'contact_person': owner.contact_person,
                    'phone': owner.phone,
                    'email': owner.email,
                    'gstin': owner.gstin,
                    'city': owner.city,
                    'state': owner.state,
                    'status': owner.status,
                    'is_verified': owner.is_verified,
                    'total_vehicles': owner.total_vehicles,
                    'active_vehicles': owner.active_vehicles,
                    'total_trips': owner.total_trips,
                    'on_time_rate': str(owner.on_time_rate),
                    'average_rating': str(owner.average_rating),
                    'created_at': owner.created_at.isoformat(),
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
            raise PermissionDenied('Only fleet managers or finance can create market truck owners.')

        owner = MarketTruckOwner.objects.create(
            tenant=request.tenant,
            owner_type=request.data.get('owner_type', 'INDIVIDUAL'),
            name=request.data.get('name', '').strip(),
            contact_person=request.data.get('contact_person', '').strip(),
            phone=request.data.get('phone', '').strip(),
            alt_phone=request.data.get('alt_phone', '').strip(),
            email=request.data.get('email', '').strip(),
            gstin=request.data.get('gstin', '').strip(),
            pan_number=request.data.get('pan_number', '').strip(),
            aadhaar_number=request.data.get('aadhaar_number', '').strip(),
            address=request.data.get('address', '').strip(),
            city=request.data.get('city', '').strip(),
            state=request.data.get('state', '').strip(),
            pincode=request.data.get('pincode', '').strip(),
            bank_account_number=request.data.get('bank_account_number', '').strip(),
            bank_ifsc=request.data.get('bank_ifsc', '').strip(),
            bank_name=request.data.get('bank_name', '').strip(),
            account_holder_name=request.data.get('account_holder_name', '').strip(),
            status=request.data.get('status', 'ACTIVE'),
            created_by=request.user,
        )

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='MARKET_OWNER_CREATED',
            object_type='MarketTruckOwner',
            object_id=str(owner.id),
            metadata={'name': owner.name, 'owner_type': owner.owner_type},
        )

        return Response(
            {
                'id': str(owner.id),
                'message': 'Market truck owner created successfully',
            },
            status=201,
        )


class MarketTruckOwnerDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/market/owners/<owner_id> — Manage market truck owner."""

    permission_classes = [HasTenantMembership]

    def get(self, request, owner_id):
        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)
        return Response(
            {
                'id': str(owner.id),
                'owner_type': owner.owner_type,
                'name': owner.name,
                'contact_person': owner.contact_person,
                'phone': owner.phone,
                'alt_phone': owner.alt_phone,
                'email': owner.email,
                'gstin': owner.gstin,
                'pan_number': owner.pan_number,
                'aadhaar_number': owner.aadhaar_number,
                'address': owner.address,
                'city': owner.city,
                'state': owner.state,
                'pincode': owner.pincode,
                'bank_account_number': owner.bank_account_number,
                'bank_ifsc': owner.bank_ifsc,
                'bank_name': owner.bank_name,
                'account_holder_name': owner.account_holder_name,
                'status': owner.status,
                'is_verified': owner.is_verified,
                'verified_at': owner.verified_at.isoformat() if owner.verified_at else None,
                'total_vehicles': owner.total_vehicles,
                'active_vehicles': owner.active_vehicles,
                'total_trips': owner.total_trips,
                'on_time_rate': str(owner.on_time_rate),
                'average_rating': str(owner.average_rating),
                'notes': owner.notes,
            }
        )

    def put(self, request, owner_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update market truck owners.')

        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)

        owner.owner_type = request.data.get('owner_type', owner.owner_type)
        owner.name = request.data.get('name', owner.name).strip()
        owner.contact_person = request.data.get('contact_person', owner.contact_person).strip()
        owner.phone = request.data.get('phone', owner.phone).strip()
        owner.alt_phone = request.data.get('alt_phone', owner.alt_phone).strip()
        owner.email = request.data.get('email', owner.email).strip()
        owner.gstin = request.data.get('gstin', owner.gstin).strip()
        owner.pan_number = request.data.get('pan_number', owner.pan_number).strip()
        owner.aadhaar_number = request.data.get('aadhaar_number', owner.aadhaar_number).strip()
        owner.address = request.data.get('address', owner.address).strip()
        owner.city = request.data.get('city', owner.city).strip()
        owner.state = request.data.get('state', owner.state).strip()
        owner.pincode = request.data.get('pincode', owner.pincode).strip()
        owner.bank_account_number = request.data.get('bank_account_number', owner.bank_account_number).strip()
        owner.bank_ifsc = request.data.get('bank_ifsc', owner.bank_ifsc).strip()
        owner.bank_name = request.data.get('bank_name', owner.bank_name).strip()
        owner.account_holder_name = request.data.get('account_holder_name', owner.account_holder_name).strip()
        owner.status = request.data.get('status', owner.status)
        owner.notes = request.data.get('notes', owner.notes)
        owner.save()

        return Response({'message': 'Market truck owner updated successfully'})

    def delete(self, request, owner_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete market truck owners.')

        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)
        if owner.trucks.exists():
            raise ValidationError({'error': 'Cannot delete owner with associated trucks. Deactivate instead.'})
        owner.delete()
        return Response({'message': 'Market truck owner deleted successfully'})


class MarketTruckOwnerVerify(APIView):
    """POST /api/v1/fleet/market/owners/<owner_id>/verify — Verify market truck owner."""

    permission_classes = [HasTenantMembership]

    def post(self, request, owner_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can verify owners.')

        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)

        if owner.is_verified:
            return Response({'error': 'Owner already verified'}, status=400)

        owner.is_verified = True
        owner.verified_at = timezone.now()
        owner.verified_by = request.user
        owner.status = MarketTruckOwner.Status.ACTIVE
        owner.save(update_fields=['is_verified', 'verified_at', 'verified_by', 'status', 'updated_at'])

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='MARKET_OWNER_VERIFIED',
            object_type='MarketTruckOwner',
            object_id=str(owner.id),
        )

        return Response({'message': 'Owner verified successfully', 'verified_at': owner.verified_at.isoformat()})


# =============================================================================
# MARKET TRUCK APIs
# =============================================================================


class MarketTruckListCreate(APIView):
    """GET/POST /api/v1/fleet/market/trucks — List and create market trucks."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        trucks = MarketTruck.objects.filter(tenant=request.tenant).select_related('owner', 'assigned_driver')

        owner_id = request.query_params.get('owner_id')
        status = request.query_params.get('status')
        vehicle_type = request.query_params.get('vehicle_type')
        search = request.query_params.get('search')

        if owner_id:
            trucks = trucks.filter(owner_id=owner_id)
        if status:
            trucks = trucks.filter(status=status)
        if vehicle_type:
            trucks = trucks.filter(vehicle_type=vehicle_type)
        if search:
            trucks = trucks.filter(
                Q(vehicle_number__icontains=search) | Q(make_model__icontains=search) | Q(owner__name__icontains=search)
            )

        trucks = trucks.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = trucks.count()
        items = trucks[start:end]

        results = []
        for truck in items:
            results.append(
                {
                    'id': str(truck.id),
                    'owner_id': str(truck.owner_id),
                    'owner_name': truck.owner.name,
                    'vehicle_number': truck.vehicle_number,
                    'make_model': truck.make_model,
                    'vehicle_type': truck.vehicle_type,
                    'capacity': str(truck.capacity) if truck.capacity else None,
                    'capacity_unit': truck.capacity_unit,
                    'ownership_type': truck.ownership_type,
                    'status': truck.status,
                    'rc_expiry': str(truck.rc_expiry) if truck.rc_expiry else None,
                    'fitness_expiry': str(truck.fitness_expiry) if truck.fitness_expiry else None,
                    'insurance_expiry': str(truck.insurance_expiry) if truck.insurance_expiry else None,
                    'permit_expiry': str(truck.permit_expiry) if truck.permit_expiry else None,
                    'puc_expiry': str(truck.puc_expiry) if truck.puc_expiry else None,
                    'daily_hire_charge': str(truck.daily_hire_charge),
                    'km_rate': str(truck.km_rate),
                    'assigned_driver_id': str(truck.assigned_driver_id) if truck.assigned_driver_id else None,
                    'assigned_driver_name': truck.assigned_driver.name if truck.assigned_driver_id else None,
                    'current_odometer_km': str(truck.current_odometer_km),
                    'total_trips': truck.total_trips,
                    'total_km': str(truck.total_km),
                    'total_earnings': str(truck.total_earnings),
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
            raise PermissionDenied('Only fleet managers or finance can register market trucks.')

        owner_id = request.data.get('owner_id')
        if not owner_id:
            raise ValidationError({'owner_id': 'Owner is required.'})

        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)

        vehicle_number = request.data.get('vehicle_number', '').strip().upper().replace(' ', '').replace('-', '')
        if not vehicle_number:
            raise ValidationError({'vehicle_number': 'Vehicle number is required.'})

        truck = MarketTruck.objects.create(
            tenant=request.tenant,
            owner=owner,
            vehicle_number=vehicle_number,
            normalized_registration=vehicle_number,
            make_model=request.data.get('make_model', '').strip(),
            vehicle_type=request.data.get('vehicle_type', '').strip(),
            capacity=Decimal(str(request.data['capacity'])) if request.data.get('capacity') else None,
            capacity_unit=request.data.get('capacity_unit', '').strip(),
            ownership_type=request.data.get('ownership_type', 'FULL_OWNER'),
            status=request.data.get('status', 'ACTIVE'),
            rc_expiry=request.data.get('rc_expiry') or None,
            fitness_expiry=request.data.get('fitness_expiry') or None,
            insurance_expiry=request.data.get('insurance_expiry') or None,
            permit_expiry=request.data.get('permit_expiry') or None,
            puc_expiry=request.data.get('puc_expiry') or None,
            daily_hire_charge=Decimal(str(request.data.get('daily_hire_charge', '0'))),
            km_rate=Decimal(str(request.data.get('km_rate', '0'))),
            monthly_minimum_km=int(request.data.get('monthly_minimum_km', '0')),
            fuel_surcharge_per_km=Decimal(str(request.data.get('fuel_surcharge_per_km', '0'))),
            assigned_driver_id=request.data.get('assigned_driver_id') or None,
            created_by=request.user,
        )

        # Update owner counts
        owner.total_vehicles += 1
        if truck.status == MarketTruck.Status.ACTIVE:
            owner.active_vehicles += 1
        owner.save(update_fields=['total_vehicles', 'active_vehicles', 'updated_at'])

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='MARKET_TRUCK_CREATED',
            object_type='MarketTruck',
            object_id=str(truck.id),
            metadata={'vehicle_number': truck.vehicle_number, 'owner_name': owner.name},
        )

        return Response(
            {
                'id': str(truck.id),
                'message': 'Market truck registered successfully',
            },
            status=201,
        )


class MarketTruckDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/market/trucks/<truck_id> — Manage market truck."""

    permission_classes = [HasTenantMembership]

    def get(self, request, truck_id):
        truck = get_object_or_404(
            MarketTruck.objects.select_related('owner', 'assigned_driver').filter(tenant=request.tenant),
            id=truck_id,
        )
        return Response(
            {
                'id': str(truck.id),
                'owner_id': str(truck.owner_id),
                'owner_name': truck.owner.name,
                'vehicle_number': truck.vehicle_number,
                'make_model': truck.make_model,
                'vehicle_type': truck.vehicle_type,
                'capacity': str(truck.capacity) if truck.capacity else None,
                'capacity_unit': truck.capacity_unit,
                'ownership_type': truck.ownership_type,
                'status': truck.status,
                'rc_expiry': str(truck.rc_expiry) if truck.rc_expiry else None,
                'fitness_expiry': str(truck.fitness_expiry) if truck.fitness_expiry else None,
                'insurance_expiry': str(truck.insurance_expiry) if truck.insurance_expiry else None,
                'permit_expiry': str(truck.permit_expiry) if truck.permit_expiry else None,
                'puc_expiry': str(truck.puc_expiry) if truck.puc_expiry else None,
                'daily_hire_charge': str(truck.daily_hire_charge),
                'km_rate': str(truck.km_rate),
                'monthly_minimum_km': truck.monthly_minimum_km,
                'fuel_surcharge_per_km': str(truck.fuel_surcharge_per_km),
                'assigned_driver_id': str(truck.assigned_driver_id) if truck.assigned_driver_id else None,
                'assigned_driver_name': truck.assigned_driver.name if truck.assigned_driver_id else None,
                'current_odometer_km': str(truck.current_odometer_km),
                'total_trips': truck.total_trips,
                'total_km': str(truck.total_km),
                'total_earnings': str(truck.total_earnings),
                'notes': truck.notes,
            }
        )

    def put(self, request, truck_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update market trucks.')

        truck = get_object_or_404(MarketTruck.objects.filter(tenant=request.tenant), id=truck_id)

        old_status = truck.status
        old_driver_id = truck.assigned_driver_id

        truck.make_model = request.data.get('make_model', truck.make_model).strip()
        truck.vehicle_type = request.data.get('vehicle_type', truck.vehicle_type).strip()
        truck.capacity = Decimal(str(request.data['capacity'])) if request.data.get('capacity') else truck.capacity
        truck.capacity_unit = request.data.get('capacity_unit', truck.capacity_unit).strip()
        truck.ownership_type = request.data.get('ownership_type', truck.ownership_type)
        truck.status = request.data.get('status', truck.status)
        truck.rc_expiry = request.data.get('rc_expiry') or truck.rc_expiry
        truck.fitness_expiry = request.data.get('fitness_expiry') or truck.fitness_expiry
        truck.insurance_expiry = request.data.get('insurance_expiry') or truck.insurance_expiry
        truck.permit_expiry = request.data.get('permit_expiry') or truck.permit_expiry
        truck.puc_expiry = request.data.get('puc_expiry') or truck.puc_expiry
        truck.daily_hire_charge = Decimal(str(request.data.get('daily_hire_charge', truck.daily_hire_charge)))
        truck.km_rate = Decimal(str(request.data.get('km_rate', truck.km_rate)))
        truck.monthly_minimum_km = int(request.data.get('monthly_minimum_km', truck.monthly_minimum_km))
        truck.fuel_surcharge_per_km = Decimal(
            str(request.data.get('fuel_surcharge_per_km', truck.fuel_surcharge_per_km))
        )

        new_driver_id = request.data.get('assigned_driver_id')
        if new_driver_id != str(old_driver_id):
            truck.assigned_driver_id = new_driver_id or None

        truck.current_odometer_km = Decimal(str(request.data.get('current_odometer_km', truck.current_odometer_km)))
        truck.notes = request.data.get('notes', truck.notes)
        truck.save()

        # Update owner counts if status changed
        if old_status != truck.status:
            owner = truck.owner
            if old_status == MarketTruck.Status.ACTIVE and truck.status != MarketTruck.Status.ACTIVE:
                owner.active_vehicles = max(0, owner.active_vehicles - 1)
            elif old_status != MarketTruck.Status.ACTIVE and truck.status == MarketTruck.Status.ACTIVE:
                owner.active_vehicles += 1
            owner.save(update_fields=['active_vehicles', 'updated_at'])

        return Response({'message': 'Market truck updated successfully'})

    def delete(self, request, truck_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete market trucks.')

        truck = get_object_or_404(MarketTruck.objects.filter(tenant=request.tenant), id=truck_id)
        if truck.trip_settlements.exists():
            raise ValidationError({'error': 'Cannot delete truck with trip settlements. Deactivate instead.'})

        owner = truck.owner
        if truck.status == MarketTruck.Status.ACTIVE:
            owner.active_vehicles = max(0, owner.active_vehicles - 1)
        owner.total_vehicles = max(0, owner.total_vehicles - 1)
        owner.save(update_fields=['total_vehicles', 'active_vehicles', 'updated_at'])

        truck.delete()
        return Response({'message': 'Market truck deleted successfully'})


# =============================================================================
# MARKET TRUCK ADVANCE APIs
# =============================================================================


class MarketTruckAdvanceListCreate(APIView):
    """GET/POST /api/v1/fleet/market/advances — List and create advances."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        advances = MarketTruckAdvance.objects.filter(tenant=request.tenant).select_related(
            'owner', 'truck', 'driver', 'trip'
        )

        owner_id = request.query_params.get('owner_id')
        truck_id = request.query_params.get('truck_id')
        driver_id = request.query_params.get('driver_id')
        status = request.query_params.get('status')
        advance_type = request.query_params.get('advance_type')

        if owner_id:
            advances = advances.filter(owner_id=owner_id)
        if truck_id:
            advances = advances.filter(truck_id=truck_id)
        if driver_id:
            advances = advances.filter(driver_id=driver_id)
        if status:
            advances = advances.filter(status=status)
        if advance_type:
            advances = advances.filter(advance_type=advance_type)

        advances = advances.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = advances.count()
        items = advances[start:end]

        results = []
        for adv in items:
            results.append(
                {
                    'id': str(adv.id),
                    'advance_number': adv.advance_number,
                    'owner_id': str(adv.owner_id),
                    'owner_name': adv.owner.name,
                    'truck_id': str(adv.truck_id) if adv.truck_id else None,
                    'truck_number': adv.truck.vehicle_number if adv.truck_id else None,
                    'driver_id': str(adv.driver_id) if adv.driver_id else None,
                    'driver_name': adv.driver.name if adv.driver_id else None,
                    'trip_id': str(adv.trip_id) if adv.trip_id else None,
                    'trip_number': adv.trip.trip_number if adv.trip_id else None,
                    'advance_type': adv.advance_type,
                    'amount': str(adv.amount),
                    'purpose': adv.purpose,
                    'recovery_mode': adv.recovery_mode,
                    'recovery_rate': str(adv.recovery_rate),
                    'total_recovered': str(adv.total_recovered),
                    'recovery_count': adv.recovery_count,
                    'status': adv.status,
                    'created_at': adv.created_at.isoformat(),
                    'approved_at': adv.approved_at.isoformat() if adv.approved_at else None,
                    'disbursed_at': adv.disbursed_at.isoformat() if adv.disbursed_at else None,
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
            raise PermissionDenied('Only fleet managers or finance can create advances.')

        owner_id = request.data.get('owner_id')
        if not owner_id:
            raise ValidationError({'owner_id': 'Owner is required.'})

        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)

        advance = MarketTruckAdvance.objects.create(
            tenant=request.tenant,
            advance_number=f'ADV-{timezone.now().strftime("%Y%m%d")}-{MarketTruckAdvance.objects.filter(tenant=request.tenant).count() + 1:04d}',
            owner=owner,
            truck_id=request.data.get('truck_id') or None,
            driver_id=request.data.get('driver_id') or None,
            trip_id=request.data.get('trip_id') or None,
            advance_type=request.data.get('advance_type', 'OWNER_ADVANCE'),
            amount=Decimal(str(request.data.get('amount', '0'))),
            purpose=request.data.get('purpose', '').strip(),
            recovery_mode=request.data.get('recovery_mode', 'PER_TRIP'),
            recovery_rate=Decimal(str(request.data.get('recovery_rate', '0'))),
            status=MarketTruckAdvance.Status.PENDING,
            created_by=request.user,
        )

        return Response(
            {
                'id': str(advance.id),
                'advance_number': advance.advance_number,
                'status': advance.status,
                'message': 'Advance request created successfully',
            },
            status=201,
        )


class MarketTruckAdvanceDetail(APIView):
    """GET/PUT /api/v1/fleet/market/advances/<advance_id> — Manage advance."""

    permission_classes = [HasTenantMembership]

    def get(self, request, advance_id):
        advance = get_object_or_404(
            MarketTruckAdvance.objects.select_related('owner', 'truck', 'driver', 'trip').filter(tenant=request.tenant),
            id=advance_id,
        )
        return Response(
            {
                'id': str(advance.id),
                'advance_number': advance.advance_number,
                'owner_id': str(advance.owner_id),
                'owner_name': advance.owner.name,
                'truck_id': str(advance.truck_id) if advance.truck_id else None,
                'truck_number': advance.truck.vehicle_number if advance.truck_id else None,
                'driver_id': str(advance.driver_id) if advance.driver_id else None,
                'driver_name': advance.driver.name if advance.driver_id else None,
                'trip_id': str(advance.trip_id) if advance.trip_id else None,
                'trip_number': advance.trip.trip_number if advance.trip_id else None,
                'advance_type': advance.advance_type,
                'amount': str(advance.amount),
                'purpose': advance.purpose,
                'recovery_mode': advance.recovery_mode,
                'recovery_rate': str(advance.recovery_rate),
                'total_recovered': str(advance.total_recovered),
                'recovery_count': advance.recovery_count,
                'status': advance.status,
                'approved_at': advance.approved_at.isoformat() if advance.approved_at else None,
                'disbursed_at': advance.disbursed_at.isoformat() if advance.disbursed_at else None,
                'cancelled_reason': advance.cancelled_reason,
            }
        )

    def put(self, request, advance_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update advances.')

        advance = get_object_or_404(MarketTruckAdvance.objects.filter(tenant=request.tenant), id=advance_id)

        action = request.data.get('action')
        if action == 'approve':
            if advance.status != MarketTruckAdvance.Status.PENDING:
                raise ValidationError({'error': 'Only pending advances can be approved.'})
            advance.status = MarketTruckAdvance.Status.APPROVED
            advance.approved_by = request.user
            advance.approved_at = timezone.now()
            advance.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

            AuditLog.objects.create(
                tenant=request.tenant,
                actor=request.user,
                action='MARKET_ADVANCE_APPROVED',
                object_type='MarketTruckAdvance',
                object_id=str(advance.id),
            )

        elif action == 'disburse':
            if advance.status != MarketTruckAdvance.Status.APPROVED:
                raise ValidationError({'error': 'Only approved advances can be disbursed.'})
            advance.status = MarketTruckAdvance.Status.DISBURSED
            advance.disbursed_by = request.user
            advance.disbursed_at = timezone.now()
            advance.save(update_fields=['status', 'disbursed_by', 'disbursed_at', 'updated_at'])

            # Create payment record
            MarketTruckPayment.objects.create(
                tenant=request.tenant,
                owner=advance.owner,
                advance=advance,
                payment_type=MarketTruckPayment.PaymentType.ADVANCE_RECOVERY,
                amount=advance.amount,
                net_amount=advance.amount,
                status=MarketTruckPayment.Status.COMPLETED,
                payment_mode=request.data.get('payment_mode', 'BANK'),
                payment_reference=request.data.get('payment_reference', ''),
                paid_at=timezone.now(),
                paid_by=request.user,
            )

        elif action == 'cancel':
            if advance.status in [MarketTruckAdvance.Status.RECOVERED, MarketTruckAdvance.Status.CANCELLED]:
                raise ValidationError({'error': 'Cannot cancel recovered or already cancelled advance.'})
            advance.status = MarketTruckAdvance.Status.CANCELLED
            advance.cancelled_reason = request.data.get('cancelled_reason', '')
            advance.save(update_fields=['status', 'cancelled_reason', 'updated_at'])

        return Response({'message': f'Advance {action} successful', 'status': advance.status})


# =============================================================================
# MARKET TRUCK TRIP SETTLEMENT APIs
# =============================================================================


class MarketTruckSettlementListCreate(APIView):
    """GET/POST /api/v1/fleet/market/settlements — List and create trip settlements."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        settlements = MarketTruckTripSettlement.objects.filter(tenant=request.tenant).select_related(
            'owner', 'truck', 'driver', 'trip'
        )

        owner_id = request.query_params.get('owner_id')
        truck_id = request.query_params.get('truck_id')
        status = request.query_params.get('status')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if owner_id:
            settlements = settlements.filter(owner_id=owner_id)
        if truck_id:
            settlements = settlements.filter(truck_id=truck_id)
        if status:
            settlements = settlements.filter(status=status)
        if date_from:
            settlements = settlements.filter(period_start__gte=date_from)
        if date_to:
            settlements = settlements.filter(period_end__lte=date_to)

        settlements = settlements.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = settlements.count()
        items = settlements[start:end]

        results = []
        for stl in items:
            results.append(
                {
                    'id': str(stl.id),
                    'settlement_number': stl.settlement_number,
                    'owner_id': str(stl.owner_id),
                    'owner_name': stl.owner.name,
                    'truck_id': str(stl.truck_id),
                    'truck_number': stl.truck.vehicle_number,
                    'driver_id': str(stl.driver_id) if stl.driver_id else None,
                    'driver_name': stl.driver.name if stl.driver_id else None,
                    'trip_id': str(stl.trip_id),
                    'trip_number': stl.trip.trip_number,
                    'period_start': str(stl.period_start),
                    'period_end': str(stl.period_end),
                    'gross_revenue': str(stl.gross_revenue),
                    'total_deductions': str(stl.total_deductions),
                    'advance_recovery': str(stl.advance_recovery),
                    'net_payable': str(stl.net_payable),
                    'status': stl.status,
                    'generated_at': stl.generated_at.isoformat() if stl.generated_at else None,
                    'paid_at': stl.paid_at.isoformat() if stl.paid_at else None,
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
            raise PermissionDenied('Only fleet managers or finance can create settlements.')

        # Generate settlements for selected trips
        trip_ids = request.data.get('trip_ids', [])
        if not trip_ids:
            raise ValidationError({'trip_ids': 'At least one trip is required.'})

        owner_id = request.data.get('owner_id')
        period_start = request.data.get('period_start')
        period_end = request.data.get('period_end')

        if not owner_id or not period_start or not period_end:
            raise ValidationError({'error': 'owner_id, period_start, and period_end are required.'})

        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)

        trips = FleetTrip.objects.filter(
            id__in=trip_ids,
            tenant=request.tenant,
        ).select_related('vehicle', 'driver', 'transport_order')

        if not trips.exists():
            raise ValidationError({'error': 'No valid trips found.'})

        # Group by truck
        from collections import defaultdict

        trips_by_truck = defaultdict(list)
        for trip in trips:
            if hasattr(trip, 'vehicle') and trip.vehicle_id:
                market_truck = MarketTruck.objects.filter(
                    tenant=request.tenant, normalized_registration=trip.vehicle.normalized_registration
                ).first()
                if market_truck:
                    trips_by_truck[market_truck].append(trip)

        created_settlements = []

        for truck, truck_trips in trips_by_truck.items():
            settlement = self._create_settlement_for_truck(
                owner, truck, truck_trips, period_start, period_end, request.user
            )
            created_settlements.append(
                {
                    'id': str(settlement.id),
                    'settlement_number': settlement.settlement_number,
                    'truck_number': truck.vehicle_number,
                    'net_payable': str(settlement.net_payable),
                }
            )

        return Response(
            {
                'message': f'Created {len(created_settlements)} settlements',
                'settlements': created_settlements,
            },
            status=201,
        )

    def _create_settlement_for_truck(self, owner, truck, trips, period_start, period_end, user):
        # Calculate totals
        gross_revenue = Decimal('0.00')
        detention_revenue = Decimal('0.00')
        other_revenue = Decimal('0.00')
        total_km = Decimal('0.00')
        total_trips = len(trips)

        for trip in trips:
            if trip.transport_order and trip.transport_order.agreed_amount:
                gross_revenue += trip.transport_order.agreed_amount
            if trip.route_distance_m:
                total_km += Decimal(str(trip.route_distance_m)) / Decimal('1000')

        # Calculate deductions
        hire_days = (
            timezone.datetime.strptime(str(period_end), '%Y-%m-%d').date()
            - timezone.datetime.strptime(str(period_start), '%Y-%m-%d').date()
        ).days + 1
        hire_charge = truck.daily_hire_charge * hire_days
        km_charge = truck.km_rate * total_km
        fuel_surcharge = truck.fuel_surcharge_per_km * total_km

        # Get advance recoveries
        advance_recovery = Decimal('0.00')
        advances_recovered = []

        pending_advances = MarketTruckAdvance.objects.filter(
            tenant=truck.tenant,
            owner=owner,
            truck=truck,
            status__in=[MarketTruckAdvance.Status.DISBURSED, MarketTruckAdvance.Status.PARTIALLY_RECOVERED],
        ).order_by('created_at')

        for advance in pending_advances:
            remaining = advance.amount - advance.total_recovered
            if remaining <= 0:
                continue

            recovery_amount = min(remaining, gross_revenue * Decimal('0.5'))  # Max 50% of revenue
            if advance.recovery_mode == MarketTruckAdvance.RecoveryMode.PER_TRIP:
                recovery_amount = advance.recovery_rate * total_trips
            elif advance.recovery_mode == MarketTruckAdvance.RecoveryMode.PER_KM:
                recovery_amount = advance.recovery_rate * total_km

            recovery_amount = min(recovery_amount, remaining)
            if recovery_amount > 0:
                advance.total_recovered += recovery_amount
                advance.recovery_count += 1
                if advance.total_recovered >= advance.amount:
                    advance.status = MarketTruckAdvance.Status.RECOVERED
                else:
                    advance.status = MarketTruckAdvance.Status.PARTIALLY_RECOVERED
                advance.save(update_fields=['total_recovered', 'recovery_count', 'status', 'updated_at'])

                advance_recovery += recovery_amount
                advances_recovered.append(
                    {
                        'advance_id': str(advance.id),
                        'advance_number': advance.advance_number,
                        'amount': str(recovery_amount),
                    }
                )

        # Calculate TDS (1% under 194C)
        tds_deduction = (gross_revenue * Decimal('0.01')).quantize(Decimal('0.01'))

        total_deductions = (
            hire_charge
            + km_charge
            + fuel_surcharge
            + Decimal('0.00')  # toll_deduction - would come from FASTag
            + Decimal('0.00')  # repair_deduction
            + Decimal('0.00')  # damage_deduction
            + Decimal('0.00')  # penalty_deduction
            + tds_deduction
            + Decimal('0.00')  # other_deductions
        ) + advance_recovery

        net_payable = gross_revenue - total_deductions

        settlement = MarketTruckTripSettlement.objects.create(
            tenant=truck.tenant,
            settlement_number=f'STL-{timezone.now().strftime("%Y%m%d")}-{MarketTruckTripSettlement.objects.filter(tenant=truck.tenant).count() + 1:04d}',
            owner=owner,
            truck=truck,
            driver=truck.assigned_driver,
            trip=trips[0] if len(trips) == 1 else None,
            settlement_type=MarketTruckTripSettlement.SettlementType.FULL,
            status=MarketTruckTripSettlement.Status.DRAFT,
            period_start=period_start,
            period_end=period_end,
            trip_freight=gross_revenue,
            detention_revenue=detention_revenue,
            other_revenue=other_revenue,
            gross_revenue=gross_revenue,
            hire_charge=hire_charge,
            km_charge=km_charge,
            fuel_surcharge=fuel_surcharge,
            toll_deduction=Decimal('0.00'),
            repair_deduction=Decimal('0.00'),
            damage_deduction=Decimal('0.00'),
            penalty_deduction=Decimal('0.00'),
            tds_deduction=tds_deduction,
            other_deductions=Decimal('0.00'),
            total_deductions=total_deductions,
            advance_recovery=advance_recovery,
            advances_recovered=advances_recovered,
            net_payable=net_payable,
            tds_applicable=True,
            tds_section='194C',
            tds_rate=Decimal('1.00'),
            created_by=user,
        )

        return settlement


class MarketTruckSettlementDetail(APIView):
    """GET/PUT /api/v1/fleet/market/settlements/<settlement_id> — Manage settlement."""

    permission_classes = [HasTenantMembership]

    def get(self, request, settlement_id):
        settlement = get_object_or_404(
            MarketTruckTripSettlement.objects.select_related('owner', 'truck', 'driver', 'trip').filter(
                tenant=request.tenant
            ),
            id=settlement_id,
        )
        return Response(
            {
                'id': str(settlement.id),
                'settlement_number': settlement.settlement_number,
                'owner_id': str(settlement.owner_id),
                'owner_name': settlement.owner.name,
                'truck_id': str(settlement.truck_id),
                'truck_number': settlement.truck.vehicle_number,
                'driver_id': str(settlement.driver_id) if settlement.driver_id else None,
                'driver_name': settlement.driver.name if settlement.driver_id else None,
                'trip_id': str(settlement.trip_id) if settlement.trip_id else None,
                'trip_number': settlement.trip.trip_number if settlement.trip_id else None,
                'settlement_type': settlement.settlement_type,
                'status': settlement.status,
                'period_start': str(settlement.period_start),
                'period_end': str(settlement.period_end),
                'gross_revenue': str(settlement.gross_revenue),
                'total_deductions': str(settlement.total_deductions),
                'advance_recovery': str(settlement.advance_recovery),
                'net_payable': str(settlement.net_payable),
                'hire_charge': str(settlement.hire_charge),
                'km_charge': str(settlement.km_charge),
                'fuel_surcharge': str(settlement.fuel_surcharge),
                'toll_deduction': str(settlement.toll_deduction),
                'repair_deduction': str(settlement.repair_deduction),
                'damage_deduction': str(settlement.damage_deduction),
                'penalty_deduction': str(settlement.penalty_deduction),
                'tds_deduction': str(settlement.tds_deduction),
                'advances_recovered': settlement.advances_recovered,
                'tds_applicable': settlement.tds_applicable,
                'tds_section': settlement.tds_section,
                'tds_rate': str(settlement.tds_rate),
                'generated_at': settlement.generated_at.isoformat() if settlement.generated_at else None,
                'paid_at': settlement.paid_at.isoformat() if settlement.paid_at else None,
            }
        )

    def put(self, request, settlement_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update settlements.')

        settlement = get_object_or_404(
            MarketTruckTripSettlement.objects.filter(tenant=request.tenant), id=settlement_id
        )

        action = request.data.get('action')
        if action == 'generate':
            if settlement.status != MarketTruckTripSettlement.Status.DRAFT:
                raise ValidationError({'error': 'Only draft settlements can be generated.'})
            settlement.status = MarketTruckTripSettlement.Status.GENERATED
            settlement.generated_at = timezone.now()
            settlement.generated_by = request.user
            settlement.save(update_fields=['status', 'generated_at', 'generated_by', 'updated_at'])

        elif action == 'send':
            if settlement.status != MarketTruckTripSettlement.Status.GENERATED:
                raise ValidationError({'error': 'Only generated settlements can be sent.'})
            settlement.status = MarketTruckTripSettlement.Status.SENT
            settlement.save(update_fields=['status', 'updated_at'])

        elif action == 'acknowledge':
            if settlement.status != MarketTruckTripSettlement.Status.SENT:
                raise ValidationError({'error': 'Only sent settlements can be acknowledged.'})
            settlement.status = MarketTruckTripSettlement.Status.ACKNOWLEDGED
            settlement.acknowledged_at = timezone.now()
            settlement.save(update_fields=['status', 'acknowledged_at', 'updated_at'])

        elif action == 'pay':
            if settlement.status not in [
                MarketTruckTripSettlement.Status.ACKNOWLEDGED,
                MarketTruckTripSettlement.Status.DISPUTED,
            ]:
                raise ValidationError({'error': 'Settlement must be acknowledged to pay.'})

            payment = MarketTruckPayment.objects.create(
                tenant=request.tenant,
                owner=settlement.owner,
                settlement=settlement,
                payment_type=MarketTruckPayment.PaymentType.TRIP_SETTLEMENT,
                amount=settlement.net_payable,
                tds_amount=settlement.tds_deduction,
                net_amount=settlement.net_payable - settlement.tds_deduction,
                status=MarketTruckPayment.Status.COMPLETED,
                payment_mode=request.data.get('payment_mode', 'BANK'),
                payment_reference=request.data.get('payment_reference', ''),
                utr_number=request.data.get('utr_number', ''),
                paid_at=timezone.now(),
                paid_by=request.user,
            )

            settlement.status = MarketTruckTripSettlement.Status.PAID
            settlement.paid_at = timezone.now()
            settlement.paid_by = request.user
            settlement.payment_reference = payment.payment_reference
            settlement.save(update_fields=['status', 'paid_at', 'paid_by', 'payment_reference', 'updated_at'])

        elif action == 'dispute':
            settlement.status = MarketTruckTripSettlement.Status.DISPUTED
            settlement.dispute_notes = request.data.get('dispute_notes', '')
            settlement.save(update_fields=['status', 'dispute_notes', 'updated_at'])

        return Response({'message': f'Settlement {action} successful', 'status': settlement.status})


# =============================================================================
# MARKET TRUCK PAYMENT APIs
# =============================================================================


class MarketTruckPaymentList(APIView):
    """GET /api/v1/fleet/market/payments — List payments."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        payments = (
            MarketTruckPayment.objects.filter(tenant=request.tenant)
            .select_related('owner', 'settlement', 'advance', 'paid_by')
            .order_by('-paid_at')
        )

        owner_id = request.query_params.get('owner_id')
        status = request.query_params.get('status')
        payment_type = request.query_params.get('payment_type')

        if owner_id:
            payments = payments.filter(owner_id=owner_id)
        if status:
            payments = payments.filter(status=status)
        if payment_type:
            payments = payments.filter(payment_type=payment_type)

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
                    'owner_id': str(pmt.owner_id),
                    'owner_name': pmt.owner.name,
                    'payment_type': pmt.payment_type,
                    'amount': str(pmt.amount),
                    'tds_amount': str(pmt.tds_amount),
                    'net_amount': str(pmt.net_amount),
                    'status': pmt.status,
                    'payment_mode': pmt.payment_mode,
                    'payment_reference': pmt.payment_reference,
                    'utr_number': pmt.utr_number,
                    'paid_at': pmt.paid_at.isoformat() if pmt.paid_at else None,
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
# MARKET TRUCK DEDUCTION RULE APIs
# =============================================================================


class MarketTruckDeductionRuleListCreate(APIView):
    """GET/POST /api/v1/fleet/market/deduction-rules — List and create deduction rules."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        rules = MarketTruckDeductionRule.objects.filter(tenant=request.tenant).select_related('owner', 'truck')

        owner_id = request.query_params.get('owner_id')
        deduction_type = request.query_params.get('deduction_type')
        is_active = request.query_params.get('is_active')

        if owner_id:
            rules = rules.filter(owner_id=owner_id)
        if deduction_type:
            rules = rules.filter(deduction_type=deduction_type)
        if is_active is not None:
            rules = rules.filter(is_active=is_active.lower() == 'true')

        rules = rules.order_by('-priority', 'deduction_type')

        results = []
        for rule in rules:
            results.append(
                {
                    'id': str(rule.id),
                    'owner_id': str(rule.owner_id) if rule.owner_id else None,
                    'owner_name': rule.owner.name if rule.owner_id else 'Global',
                    'truck_id': str(rule.truck_id) if rule.truck_id else None,
                    'deduction_type': rule.deduction_type,
                    'name': rule.name,
                    'is_percentage': rule.is_percentage,
                    'rate': str(rule.rate),
                    'unit': rule.unit,
                    'min_trips': rule.min_trips,
                    'max_amount_per_trip': str(rule.max_amount_per_trip) if rule.max_amount_per_trip else None,
                    'applies_to': rule.applies_to,
                    'is_active': rule.is_active,
                    'priority': rule.priority,
                }
            )

        return Response({'results': results})

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create deduction rules.')

        rule = MarketTruckDeductionRule.objects.create(
            tenant=request.tenant,
            owner_id=request.data.get('owner_id') or None,
            truck_id=request.data.get('truck_id') or None,
            deduction_type=request.data.get('deduction_type', 'OTHER'),
            name=request.data.get('name', '').strip(),
            description=request.data.get('description', '').strip(),
            is_percentage=request.data.get('is_percentage', False),
            rate=Decimal(str(request.data.get('rate', '0'))),
            unit=request.data.get('unit', '').strip(),
            min_trips=int(request.data.get('min_trips', '0')),
            max_amount_per_trip=Decimal(str(request.data['max_amount_per_trip']))
            if request.data.get('max_amount_per_trip')
            else None,
            applies_to=request.data.get('applies_to', 'ALL'),
            is_active=request.data.get('is_active', True),
            priority=int(request.data.get('priority', '0')),
            effective_from=request.data.get('effective_from', timezone.localdate()),
            effective_to=request.data.get('effective_to') or None,
            created_by=request.user,
        )

        return Response(
            {
                'id': str(rule.id),
                'message': 'Deduction rule created successfully',
            },
            status=201,
        )


class MarketTruckDeductionRuleDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/market/deduction-rules/<rule_id> — Manage deduction rule."""

    permission_classes = [HasTenantMembership]

    def get(self, request, rule_id):
        rule = get_object_or_404(MarketTruckDeductionRule.objects.filter(tenant=request.tenant), id=rule_id)
        return Response(
            {
                'id': str(rule.id),
                'owner_id': str(rule.owner_id) if rule.owner_id else None,
                'truck_id': str(rule.truck_id) if rule.truck_id else None,
                'deduction_type': rule.deduction_type,
                'name': rule.name,
                'description': rule.description,
                'is_percentage': rule.is_percentage,
                'rate': str(rule.rate),
                'unit': rule.unit,
                'min_trips': rule.min_trips,
                'max_amount_per_trip': str(rule.max_amount_per_trip) if rule.max_amount_per_trip else None,
                'applies_to': rule.applies_to,
                'is_active': rule.is_active,
                'priority': rule.priority,
            }
        )

    def put(self, request, rule_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update deduction rules.')

        rule = get_object_or_404(MarketTruckDeductionRule.objects.filter(tenant=request.tenant), id=rule_id)

        rule.deduction_type = request.data.get('deduction_type', rule.deduction_type)
        rule.name = request.data.get('name', rule.name).strip()
        rule.description = request.data.get('description', rule.description).strip()
        rule.is_percentage = request.data.get('is_percentage', rule.is_percentage)
        rule.rate = Decimal(str(request.data.get('rate', rule.rate)))
        rule.unit = request.data.get('unit', rule.unit).strip()
        rule.min_trips = int(request.data.get('min_trips', rule.min_trips))
        rule.max_amount_per_trip = (
            Decimal(str(request.data['max_amount_per_trip']))
            if request.data.get('max_amount_per_trip')
            else rule.max_amount_per_trip
        )
        rule.applies_to = request.data.get('applies_to', rule.applies_to)
        rule.is_active = request.data.get('is_active', rule.is_active)
        rule.priority = int(request.data.get('priority', rule.priority))
        rule.effective_from = request.data.get('effective_from', rule.effective_from)
        rule.effective_to = request.data.get('effective_to') or rule.effective_to
        rule.save()

        return Response({'message': 'Deduction rule updated successfully'})

    def delete(self, request, rule_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete deduction rules.')

        rule = get_object_or_404(MarketTruckDeductionRule.objects.filter(tenant=request.tenant), id=rule_id)
        rule.delete()
        return Response({'message': 'Deduction rule deleted successfully'})


# =============================================================================
# MARKET TRUCK DASHBOARD / ANALYTICS
# =============================================================================


class MarketTruckDashboard(APIView):
    """GET /api/v1/fleet/market/dashboard — Market truck analytics dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Owner summary
        owners = MarketTruckOwner.objects.filter(tenant=request.tenant)
        active_owners = owners.filter(status=MarketTruckOwner.Status.ACTIVE, is_verified=True)

        # Truck summary
        trucks = MarketTruck.objects.filter(tenant=request.tenant)
        active_trucks = trucks.filter(status=MarketTruck.Status.ACTIVE)

        # Advance summary
        advances = MarketTruckAdvance.objects.filter(tenant=request.tenant)
        pending_advances = advances.filter(
            status__in=[
                MarketTruckAdvance.Status.PENDING,
                MarketTruckAdvance.Status.APPROVED,
                MarketTruckAdvance.Status.DISBURSED,
            ]
        )
        disbursed_advances = advances.filter(status=MarketTruckAdvance.Status.DISBURSED)
        recovered_advances = advances.filter(status=MarketTruckAdvance.Status.RECOVERED)

        # Settlement summary
        settlements = MarketTruckTripSettlement.objects.filter(tenant=request.tenant)
        paid_settlements = settlements.filter(status=MarketTruckTripSettlement.Status.PAID)
        pending_settlements = settlements.filter(
            status__in=[
                MarketTruckTripSettlement.Status.DRAFT,
                MarketTruckTripSettlement.Status.GENERATED,
                MarketTruckTripSettlement.Status.SENT,
                MarketTruckTripSettlement.Status.ACKNOWLEDGED,
            ]
        )

        # Payment summary
        payments = MarketTruckPayment.objects.filter(tenant=request.tenant)
        completed_payments = payments.filter(status=MarketTruckPayment.Status.COMPLETED)

        return Response(
            {
                'owners': {
                    'total': owners.count(),
                    'active': active_owners.count(),
                    'verified': owners.filter(is_verified=True).count(),
                },
                'trucks': {
                    'total': trucks.count(),
                    'active': active_trucks.count(),
                    'inactive': trucks.filter(status=MarketTruck.Status.INACTIVE).count(),
                    'maintenance': trucks.filter(status=MarketTruck.Status.MAINTENANCE).count(),
                },
                'advances': {
                    'pending_approval': advances.filter(status=MarketTruckAdvance.Status.PENDING).count(),
                    'approved_not_disbursed': advances.filter(status=MarketTruckAdvance.Status.APPROVED).count(),
                    'disbursed_active': disbursed_advances.filter(
                        status__in=[MarketTruckAdvance.Status.DISBURSED, MarketTruckAdvance.Status.PARTIALLY_RECOVERED]
                    ).count(),
                    'total_disbursed_amount': str(
                        disbursed_advances.aggregate(Sum('amount'))['amount__sum'] or Decimal('0.00')
                    ),
                    'total_recovered_amount': str(
                        recovered_advances.aggregate(Sum('total_recovered'))['total_recovered__sum'] or Decimal('0.00')
                    ),
                },
                'settlements': {
                    'draft': settlements.filter(status=MarketTruckTripSettlement.Status.DRAFT).count(),
                    'pending_payment': pending_settlements.count(),
                    'paid': paid_settlements.count(),
                    'total_paid_amount': str(
                        paid_settlements.aggregate(Sum('net_payable'))['net_payable__sum'] or Decimal('0.00')
                    ),
                },
                'payments': {
                    'completed_this_month': completed_payments.filter(
                        paid_at__month=timezone.now().month, paid_at__year=timezone.now().year
                    ).count(),
                    'total_paid_this_month': str(
                        completed_payments.filter(
                            paid_at__month=timezone.now().month, paid_at__year=timezone.now().year
                        ).aggregate(Sum('net_amount'))['net_amount__sum']
                        or Decimal('0.00')
                    ),
                },
            }
        )


class MarketTruckOwnerPerformance(APIView):
    """GET /api/v1/fleet/market/owners/<owner_id>/performance — Owner performance metrics."""

    permission_classes = [HasTenantMembership]

    def get(self, request, owner_id):
        owner = get_object_or_404(MarketTruckOwner.objects.filter(tenant=request.tenant), id=owner_id)

        trucks = MarketTruck.objects.filter(tenant=request.tenant, owner=owner)
        trips = FleetTrip.objects.filter(
            tenant=request.tenant,
            vehicle__normalized_registration__in=trucks.values_list('normalized_registration', flat=True),
        )

        # Settlement totals
        settlements = MarketTruckTripSettlement.objects.filter(tenant=request.tenant, owner=owner)
        paid_settlements = settlements.filter(status=MarketTruckTripSettlement.Status.PAID)

        # Advance totals
        advances = MarketTruckAdvance.objects.filter(tenant=request.tenant, owner=owner)

        return Response(
            {
                'owner_id': str(owner.id),
                'owner_name': owner.name,
                'total_trucks': trucks.count(),
                'active_trucks': trucks.filter(status=MarketTruck.Status.ACTIVE).count(),
                'total_trips': trips.count(),
                'total_revenue': str(
                    trips.filter(transport_order__agreed_amount__isnull=False).aggregate(
                        Sum('transport_order__agreed_amount')
                    )['transport_order__agreed_amount__sum']
                    or Decimal('0.00')
                ),
                'total_settlements': settlements.count(),
                'paid_settlements': paid_settlements.count(),
                'total_paid_to_owner': str(
                    paid_settlements.aggregate(Sum('net_payable'))['net_payable__sum'] or Decimal('0.00')
                ),
                'total_advances_given': str(
                    advances.filter(
                        status__in=[
                            MarketTruckAdvance.Status.DISBURSED,
                            MarketTruckAdvance.Status.RECOVERED,
                            MarketTruckAdvance.Status.PARTIALLY_RECOVERED,
                        ]
                    ).aggregate(Sum('amount'))['amount__sum']
                    or Decimal('0.00')
                ),
                'total_advances_recovered': str(
                    advances.aggregate(Sum('total_recovered'))['total_recovered__sum'] or Decimal('0.00')
                ),
                'on_time_rate': str(owner.on_time_rate),
                'average_rating': str(owner.average_rating),
            }
        )
