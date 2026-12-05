import unicodedata
from datetime import date, timedelta
from decimal import Decimal
from difflib import SequenceMatcher

# Import related models using apps registry to avoid circular imports
from django.apps import apps
from django.db import transaction
from django.db.models import Exists, Max, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from fleet_billing.serializers import TripExpenseLineSerializer, TripRevenueLineSerializer
from fleet_drivers.models import FleetDriverSchedule

from .models import (
    FleetDispatchPlan,
    FleetResourceReservation,
    FleetTrip,
    FleetTripManifestItem,
    FleetTripReschedule,
    FleetTripStop,
    ReturnLoadOffer,
    ShipmentAccessLink,
)

FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetDriver = apps.get_model('fleet_drivers', 'FleetDriver')
TransportOrder = apps.get_model('fleet_billing', 'TransportOrder')
TripRevenueLine = apps.get_model('fleet_billing', 'TripRevenueLine')
TripExpenseLine = apps.get_model('fleet_billing', 'TripExpenseLine')
DriverTripEarning = apps.get_model('fleet_drivers', 'DriverTripEarning')
TripDeliveryProof = apps.get_model('fleet_billing', 'TripDeliveryProof')
DriverPayPolicy = apps.get_model('fleet_drivers', 'DriverPayPolicy')
DriverSalaryRecord = apps.get_model('fleet_drivers', 'DriverSalaryRecord')
FleetMaintenanceRecord = apps.get_model('fleet_vehicles', 'FleetMaintenanceRecord')
FreightImportBatch = apps.get_model('fleet', 'FreightImportBatch')
FreightImportRow = apps.get_model('fleet', 'FreightImportRow')

from accounts.permissions import HasTenantMembership

from .serializers import (
    FleetDispatchPlanSerializer,
    FleetDriverScheduleSerializer,
    FleetTripLocationSampleSerializer,
    FleetTripLocationSerializer,
    FleetTripRescheduleSerializer,
    FleetTripSerializer,
    FleetTripStopSerializer,
    ReturnLoadOfferSerializer,
    ShipmentAccessLinkSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER}
REVIEW_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    """Audit logging - placeholder"""
    pass


def filter_trips_from_request(queryset, params):
    """Filter trips based on query params"""
    status_filter = params.get('status')
    if status_filter:
        queryset = queryset.filter(status=status_filter)

    vehicle_id = params.get('vehicle_id')
    if vehicle_id:
        queryset = queryset.filter(vehicle_id=vehicle_id)

    driver_id = params.get('driver_id')
    if driver_id:
        queryset = queryset.filter(driver_id=driver_id)

    date_from = params.get('date_from')
    if date_from:
        queryset = queryset.filter(starts_at__gte=date_from)

    date_to = params.get('date_to')
    if date_to:
        queryset = queryset.filter(starts_at__lte=date_to)

    return queryset


def trip_booking_window(order, starts_at, ends_at):
    """Calculate booking window for maintenance conflict check"""
    if order:
        return order.pickup_due_at or starts_at, order.delivery_due_at or ends_at
    return starts_at, ends_at


def maintenance_conflict(tenant, vehicle_id, start, end):
    """Check if vehicle has maintenance conflict"""
    if not start or not end:
        return None
    conflict = (
        FleetMaintenanceRecord.objects.filter(
            tenant=tenant,
            vehicle_id=vehicle_id,
            breakdown_at__isnull=False,
            returned_to_service_at__isnull=True,
        )
        .filter(Q(breakdown_at__lt=end) & Q(returned_to_service_at__gt=start))
        .first()
    )
    if conflict:
        return f'Vehicle has open breakdown from {conflict.breakdown_at}'
    return None


def normalize_location(value):
    normalized = unicodedata.normalize('NFKC', str(value or '')).casefold()
    return ' '.join(''.join(char if char.isalnum() else ' ' for char in normalized).split())


def location_match_score(left, right):
    a, b = normalize_location(left), normalize_location(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    token_a, token_b = set(a.split()), set(b.split())
    token_score = len(token_a & token_b) / max(1, len(token_a | token_b))
    sequence_score = SequenceMatcher(None, a, b).ratio()
    return max(token_score, sequence_score)


def return_load_window(order, source_trip):
    starts_at = order.pickup_due_at or source_trip.delivery_at
    ends_at = (
        order.delivery_due_at
        if order.delivery_due_at and order.delivery_due_at > starts_at
        else starts_at + timedelta(hours=8)
    )
    if ends_at - starts_at > timedelta(hours=48):
        ends_at = starts_at + timedelta(hours=48)
    return starts_at, ends_at


def return_load_resource_conflict(tenant, vehicle, driver, starts_at, ends_at):
    conflict = maintenance_conflict(tenant, vehicle.pk, starts_at, ends_at)
    if conflict:
        return conflict
    if (
        FleetResourceReservation.objects.filter(
            tenant=tenant, released_at__isnull=True, starts_at__lt=ends_at, ends_at__gt=starts_at
        )
        .filter(Q(vehicle=vehicle) | Q(driver=driver))
        .exists()
    ):
        return 'The truck or driver has another confirmed dispatch reservation in this return-load window.'
    schedules = list(
        FleetDriverSchedule.objects.filter(
            tenant=tenant, driver=driver, active=True, starts_at__lt=ends_at, ends_at__gt=starts_at
        ).order_by('starts_at')
    )
    if any(row.kind in {FleetDriverSchedule.Kind.LEAVE, FleetDriverSchedule.Kind.UNAVAILABLE} for row in schedules):
        return 'The driver has recorded leave or unavailable time in this return-load window.'
    shifts = [row for row in schedules if row.kind == FleetDriverSchedule.Kind.SHIFT]
    if shifts and not any(row.starts_at <= starts_at and row.ends_at >= ends_at for row in shifts):
        return 'No recorded driver shift covers the estimated return-load window.'
    return None


def accrue_driver_trip_earning(trip, request):
    if trip.delivery_at is None:
        return None, 'The trip is approved but has no delivery milestone, so no trip earning was accrued.'
    trip_date = (trip.delivery_at or trip.ends_at or trip.created_at).date()
    policy = (
        DriverPayPolicy.objects.filter(
            tenant=request.tenant,
            driver_id=trip.driver_id,
            effective_from__lte=trip_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=trip_date))
        .order_by('-effective_from')
        .first()
    )
    if policy is None:
        return None, 'No effective driver pay policy was found; no trip earning was accrued.'
    if policy.basis == DriverPayPolicy.Basis.MONTHLY:
        return (
            None,
            'The effective pay policy is monthly; this trip is covered by the monthly salary and no separate trip earning was accrued.',
        )
    if policy.basis == DriverPayPolicy.Basis.PER_TRIP:
        units = Decimal('1.00')
    else:
        if trip.odometer_start is None or trip.odometer_end is None:
            return (
                None,
                'The driver pay policy is per kilometre, but this trip has no complete odometer readings. No earning was accrued.',
            )
        units = trip.odometer_end - trip.odometer_start
        if units <= 0:
            return None, 'Trip distance must be positive for the per-kilometre pay policy. No earning was accrued.'
    amount = (policy.rate * units).quantize(Decimal('0.01'))
    earning, created = DriverTripEarning.objects.get_or_create(
        trip=trip,
        defaults={
            'tenant': request.tenant,
            'driver_id': trip.driver_id,
            'policy': policy,
            'basis': policy.basis,
            'trip_date': trip_date,
            'units': units,
            'rate_snapshot': policy.rate,
            'amount': amount,
        },
    )
    salary = (
        DriverSalaryRecord.objects.filter(
            tenant=request.tenant,
            driver_id=trip.driver_id,
            period_start__year=trip_date.year,
            period_start__month=trip_date.month,
        )
        .order_by('-settlement_number')
        .first()
    )
    warning = ''
    if not earning.salary_record_id and salary and salary.status == DriverSalaryRecord.Status.DRAFT:
        earning.salary_record = salary
        earning.save(update_fields=['salary_record'])
    elif not earning.salary_record_id and salary:
        latest_number = (
            DriverSalaryRecord.objects.filter(
                tenant=request.tenant,
                driver_id=trip.driver_id,
                period_start__year=trip_date.year,
                period_start__month=trip_date.month,
            ).aggregate(total=Max('settlement_number'))['total']
            or 1
        )
        supplemental = DriverSalaryRecord.objects.create(
            tenant=request.tenant,
            driver_id=trip.driver_id,
            period_start=date(trip_date.year, trip_date.month, 1),
            settlement_number=latest_number + 1,
            salary_amount=Decimal('0.00'),
            notes='Supplemental settlement for late-approved trip earnings',
            created_by=request.user,
        )
        earning.salary_record = supplemental
        earning.save(update_fields=['salary_record'])
        audit(
            request,
            'FLEET_DRIVER_SUPPLEMENTAL_SETTLEMENT_CREATED',
            supplemental,
            {'trip_id': str(trip.id), 'trip_earning': str(earning.amount)},
        )
    elif not created:
        warning = 'A driver earning was already recorded for this trip.'
    return earning, warning


class TripCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        rows = (
            FleetTrip.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'driver', 'transport_order__customer')
            .prefetch_related('revenue_lines', 'expense_lines')
            .order_by('-created_at')
        )

        if request.membership.role == Membership.Role.DRIVER:
            rows = rows.filter(driver__user=request.user)

        rows = filter_trips_from_request(rows, request.query_params).annotate(
            pod_available=Exists(TripDeliveryProof.objects.filter(trip_id=OuterRef('pk'))),
            delivery_exception=Exists(
                TripDeliveryProof.objects.filter(trip_id=OuterRef('pk')).exclude(shortage='', damage='')
            ),
        )
        return Response(FleetTripSerializer(rows, many=True, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetTripSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data

        if values.get('transport_order'):
            order = TransportOrder.objects.select_for_update().get(
                tenant=request.tenant, id=values['transport_order'].id
            )
            if (
                order.status != 'OPEN'
                or FleetTrip.objects.filter(tenant=request.tenant, transport_order=order).exists()
            ):
                return Response({'error': 'This transport order is already assigned or is no longer open.'}, status=409)

        vehicle = FleetVehicle.objects.select_for_update().get(tenant=request.tenant, id=values['vehicle'].id)
        driver = FleetDriver.objects.select_for_update().get(tenant=request.tenant, id=values['driver'].id)

        maintenance_start, maintenance_end = trip_booking_window(
            values.get('transport_order'), values.get('starts_at'), values.get('ends_at')
        )
        conflict = maintenance_conflict(request.tenant, vehicle.pk, maintenance_start, maintenance_end)
        if conflict:
            return Response({'error': conflict}, status=409)

        if (
            FleetTrip.objects.filter(tenant=request.tenant, status__in=['DRAFT', 'IN_PROGRESS', 'SUBMITTED'])
            .filter(Q(vehicle=vehicle) | Q(driver=driver))
            .exists()
        ):
            return Response(
                {
                    'error': 'The truck or driver already has an active trip. Complete or review that trip before assigning another.'
                },
                status=409,
            )

        if FleetMaintenanceRecord.objects.filter(
            tenant=request.tenant, vehicle=vehicle, breakdown_at__isnull=False, returned_to_service_at__isnull=True
        ).exists():
            return Response(
                {'error': 'This truck has an open breakdown. Record its return to service before dispatch.'}, status=409
            )

        try:
            trip = serializer.save(tenant=request.tenant, created_by=request.user)

            if trip.transport_order_id:
                order = (
                    TransportOrder.objects.select_for_update()
                    .select_related('customer')
                    .get(id=trip.transport_order_id, tenant=request.tenant)
                )
                FleetTripManifestItem.objects.get_or_create(
                    tenant=request.tenant,
                    trip=trip,
                    order=order,
                    defaults={'quantity': order.load_quantity, 'load_unit': order.load_unit},
                )
                for sequence, kind, address, lat, lon, due in [
                    (
                        1,
                        FleetTripStop.Kind.PICKUP,
                        order.origin,
                        order.origin_latitude,
                        order.origin_longitude,
                        order.pickup_due_at,
                    ),
                    (
                        2,
                        FleetTripStop.Kind.DELIVERY,
                        order.destination,
                        order.destination_latitude,
                        order.destination_longitude,
                        order.delivery_due_at,
                    ),
                ]:
                    FleetTripStop.objects.get_or_create(
                        tenant=request.tenant,
                        trip=trip,
                        sequence=sequence,
                        defaults={
                            'order': order,
                            'kind': kind,
                            'address': address,
                            'latitude': lat,
                            'longitude': lon,
                            'window_end': due,
                        },
                    )
                order.status = TransportOrder.Status.ASSIGNED
                order.save(update_fields=['status', 'updated_at'])

            if trip.starts_at and trip.ends_at:
                FleetResourceReservation.objects.get_or_create(
                    tenant=request.tenant,
                    trip=trip,
                    defaults={
                        'vehicle': vehicle,
                        'driver': driver,
                        'starts_at': trip.starts_at,
                        'ends_at': trip.ends_at,
                    },
                )
        except Exception as e:
            return Response({'error': str(e)}, status=409)

        audit(request, 'FLEET_TRIP_CREATED', trip)
        return Response(FleetTripSerializer(trip, context={'tenant': request.tenant}).data, status=201)


class TripDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        trip = get_object_or_404(
            FleetTrip.objects.select_related('vehicle', 'driver', 'transport_order__customer').prefetch_related(
                'revenue_lines', 'expense_lines'
            ),
            tenant=request.tenant,
            id=trip_id,
        )

        if request.membership.role == Membership.Role.DRIVER and trip.driver.user_id != request.user.id:
            return Response({'error': 'You can only view your assigned trips.'}, status=403)

        return Response(FleetTripSerializer(trip, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def patch(self, request, trip_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip.objects.select_for_update(), tenant=request.tenant, id=trip_id)

        if trip.status not in (
            FleetTrip.Status.DRAFT,
            FleetTrip.Status.IN_PROGRESS,
            FleetTrip.Status.COMPLETED,
            FleetTrip.Status.REJECTED,
        ):
            return Response(
                {'error': 'Only draft, in-progress, completed, or rejected trips can be edited.'}, status=409
            )

        vehicle_id = request.data.get('vehicle_id', trip.vehicle_id)
        driver_id = request.data.get('driver_id', trip.driver_id)

        list(
            FleetVehicle.objects.select_for_update()
            .filter(tenant=request.tenant, id__in=[trip.vehicle_id, vehicle_id])
            .order_by('pk')
        )
        FleetDriver.objects.select_for_update().filter(tenant=request.tenant, id=driver_id).exists()

        serializer = FleetTripSerializer(trip, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data

        starts_at = values.get('starts_at', trip.starts_at)
        ends_at = values.get('ends_at', trip.ends_at)

        if trip.status in (FleetTrip.Status.DRAFT, FleetTrip.Status.IN_PROGRESS):
            maintenance_start, maintenance_end = trip_booking_window(trip.transport_order, starts_at, ends_at)
            conflict = maintenance_conflict(request.tenant, values['vehicle'].pk, maintenance_start, maintenance_end)
            if conflict:
                return Response({'error': conflict}, status=409)

        if (
            FleetTrip.objects.filter(
                tenant=request.tenant,
                status__in=[FleetTrip.Status.DRAFT, FleetTrip.Status.IN_PROGRESS, FleetTrip.Status.SUBMITTED],
            )
            .filter(Q(vehicle=values['vehicle']) | Q(driver=values['driver']))
            .exclude(pk=trip.pk)
            .exists()
        ):
            return Response(
                {
                    'error': 'The truck or driver already has an active trip. Complete or review that trip before reassignment.'
                },
                status=409,
            )

        trip = serializer.save()

        if trip.status in (FleetTrip.Status.DRAFT, FleetTrip.Status.IN_PROGRESS):
            reservations = FleetResourceReservation.objects.filter(
                tenant=request.tenant, trip=trip, released_at__isnull=True
            )
            if starts_at and ends_at:
                reservations.update(vehicle=trip.vehicle, driver=trip.driver, starts_at=starts_at, ends_at=ends_at)
            else:
                reservations.update(released_at=timezone.now())

        audit(request, 'FLEET_TRIP_UPDATED', trip)
        return Response(FleetTripSerializer(trip, context={'tenant': request.tenant}).data)


class TripAction(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, trip_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip.objects.select_for_update(), tenant=request.tenant, id=trip_id)

        if action == 'start':
            if trip.status != FleetTrip.Status.DRAFT:
                return Response({'error': 'Only draft trips can be started.'}, status=409)
            trip.status = FleetTrip.Status.IN_PROGRESS
            trip.started_at = timezone.now()
            trip.save(update_fields=['status', 'started_at', 'updated_at'])
            audit(request, 'FLEET_TRIP_STARTED', trip)

        elif action == 'load':
            if trip.status != FleetTrip.Status.IN_PROGRESS:
                return Response({'error': 'Trip must be in progress to mark loaded.'}, status=409)
            trip.load_state = FleetTrip.LoadState.LOADED
            trip.loaded_at = timezone.now()
            trip.save(update_fields=['load_state', 'loaded_at', 'updated_at'])
            audit(request, 'FLEET_TRIP_LOADED', trip)

        elif action == 'complete':
            if trip.status != FleetTrip.Status.IN_PROGRESS:
                return Response({'error': 'Only in-progress trips can be completed.'}, status=409)
            trip.status = FleetTrip.Status.COMPLETED
            trip.completed_at = timezone.now()
            trip.delivery_at = timezone.now()
            trip.load_state = FleetTrip.LoadState.EMPTY
            trip.save(update_fields=['status', 'completed_at', 'delivery_at', 'load_state', 'updated_at'])

            if trip.transport_order_id:
                order = TransportOrder.objects.filter(id=trip.transport_order_id, tenant=request.tenant).first()
                if order:
                    order.status = TransportOrder.Status.DELIVERED
                    order.save(update_fields=['status', 'updated_at'])

            FleetResourceReservation.objects.filter(tenant=request.tenant, trip=trip, released_at__isnull=True).update(
                released_at=timezone.now()
            )
            audit(request, 'FLEET_TRIP_COMPLETED', trip)

        elif action == 'submit':
            if trip.status not in (FleetTrip.Status.DRAFT, FleetTrip.Status.COMPLETED, FleetTrip.Status.REJECTED):
                return Response({'error': 'Trip cannot be submitted in current state.'}, status=409)
            trip.status = FleetTrip.Status.SUBMITTED
            trip.submitted_by = request.user
            trip.submitted_at = timezone.now()
            trip.save(update_fields=['status', 'submitted_by', 'submitted_at', 'updated_at'])
            audit(request, 'FLEET_TRIP_SUBMITTED', trip)

        elif action == 'approve':
            if trip.status != FleetTrip.Status.SUBMITTED:
                return Response({'error': 'Only submitted trips can be approved.'}, status=409)
            trip.status = FleetTrip.Status.APPROVED
            trip.reviewed_by = request.user
            trip.reviewed_at = timezone.now()
            trip.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'updated_at'])

            earning, warning = accrue_driver_trip_earning(trip, request)
            audit(request, 'FLEET_TRIP_APPROVED', trip)
            if warning:
                return Response(
                    {'warning': warning, **FleetTripSerializer(trip, context={'tenant': request.tenant}).data}
                )

        elif action == 'reject':
            if trip.status != FleetTrip.Status.SUBMITTED:
                return Response({'error': 'Only submitted trips can be rejected.'}, status=409)
            trip.status = FleetTrip.Status.REJECTED
            trip.reviewed_by = request.user
            trip.reviewed_at = timezone.now()
            trip.review_note = request.data.get('reason', '')
            trip.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'review_note', 'updated_at'])
            audit(request, 'FLEET_TRIP_REJECTED', trip)

        elif action == 'cancel':
            if trip.status in (FleetTrip.Status.APPROVED, FleetTrip.Status.COMPLETED):
                return Response({'error': 'Approved or completed trips cannot be cancelled.'}, status=409)
            trip.status = FleetTrip.Status.CANCELLED
            trip.save(update_fields=['status', 'updated_at'])
            FleetResourceReservation.objects.filter(tenant=request.tenant, trip=trip, released_at__isnull=True).update(
                released_at=timezone.now()
            )
            if trip.transport_order_id:
                order = TransportOrder.objects.filter(id=trip.transport_order_id, tenant=request.tenant).first()
                if order:
                    order.status = TransportOrder.Status.OPEN
                    order.save(update_fields=['status', 'updated_at'])
            audit(request, 'FLEET_TRIP_CANCELLED', trip)

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FleetTripSerializer(trip, context={'tenant': request.tenant}).data)


class TripLines(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, trip_id, kind):
        driver_access = request.membership.role == Membership.Role.DRIVER and kind == 'expenses'
        if request.membership.role not in EDIT_ROLES and not driver_access:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip.objects.select_for_update(), tenant=request.tenant, id=trip_id)

        if driver_access and trip.driver.user_id != request.user.id:
            return Response({'error': 'You can only add expenses to your assigned trip.'}, status=403)

        if kind == 'expenses':
            line_model, serializer_class, action = (
                TripExpenseLine,
                TripExpenseLineSerializer,
                'FLEET_TRIP_EXPENSE_CREATED',
            )
            key = request.data.get('idempotency_key')
            if key:
                existing = line_model.objects.filter(tenant=request.tenant, idempotency_key=key).first()
                if existing:
                    if existing.trip_id != trip.id:
                        return Response(
                            {'error': 'This idempotency key was already used for another trip expense.'}, status=409
                        )
                    return Response(serializer_class(existing, context={'tenant': request.tenant}).data, status=200)
        elif kind == 'revenue':
            line_model, serializer_class, action = (
                TripRevenueLine,
                TripRevenueLineSerializer,
                'FLEET_TRIP_REVENUE_CREATED',
            )
        else:
            return Response({'error': 'Unknown trip line type'}, status=404)

        if trip.status not in (
            FleetTrip.Status.DRAFT,
            FleetTrip.Status.IN_PROGRESS,
            FleetTrip.Status.COMPLETED,
            FleetTrip.Status.REJECTED,
        ):
            return Response({'error': 'Trip lines cannot be changed after submission.'}, status=409)

        serializer = serializer_class(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)

        if line_model is TripExpenseLine and serializer.validated_data.get('category') == TripExpenseLine.Category.FUEL:
            receipt = serializer.validated_data.get('receipt')
            reference = str(serializer.validated_data.get('payment_reference', '')).strip()
            duplicates = TripExpenseLine.objects.filter(tenant=request.tenant, category=TripExpenseLine.Category.FUEL)
            if (receipt and duplicates.filter(receipt=receipt).exists()) or (
                reference and duplicates.filter(payment_reference__iexact=reference).exists()
            ):
                return Response(
                    {
                        'error': 'This receipt or transaction reference is already attached to a fuel expense. Check for a duplicate or use the correction workflow.'
                    },
                    status=409,
                )

        line = (
            serializer.save(tenant=request.tenant, trip=trip, created_by=request.user)
            if line_model is TripExpenseLine
            else serializer.save(tenant=request.tenant, trip=trip)
        )
        audit(request, action, line, {'trip_id': str(trip.id), 'amount': str(line.amount)})
        return Response(serializer_class(line, context={'tenant': request.tenant}).data, status=201)

    def delete(self, request, trip_id, kind, line_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)

        if trip.status not in (
            FleetTrip.Status.DRAFT,
            FleetTrip.Status.IN_PROGRESS,
            FleetTrip.Status.COMPLETED,
            FleetTrip.Status.REJECTED,
        ):
            return Response({'error': 'Trip lines cannot be removed after submission.'}, status=409)

        model = TripExpenseLine if kind == 'expenses' else TripRevenueLine if kind == 'revenue' else None
        if model is None:
            return Response({'error': 'Unknown trip line type'}, status=404)

        line = get_object_or_404(model, tenant=request.tenant, trip=trip, id=line_id)

        if model is TripExpenseLine and line.category == TripExpenseLine.Category.FUEL:
            return Response(
                {
                    'error': 'Fuel records cannot be deleted because they may be part of a consumption interval. Correct the entry with a reason instead.'
                },
                status=409,
            )

        audit(
            request,
            'FLEET_TRIP_LINE_REMOVED',
            line,
            {'trip_id': str(trip.id), 'kind': kind, 'amount': str(line.amount)},
        )
        line.delete()
        return Response(status=204)

    @transaction.atomic
    def patch(self, request, trip_id, kind, line_id):
        if request.membership.role not in EDIT_ROLES or kind != 'expenses':
            return Response({'error': 'Fuel expense correction permission required.'}, status=403)

        allowed = {
            'description',
            'amount',
            'budgeted_amount',
            'quantity_litres',
            'fuel_fill_type',
            'odometer_km',
            'incurred_at',
            'payee',
            'payment_reference',
            'receipt_id',
            'reason',
        }

        if not isinstance(request.data, dict) or set(request.data) - allowed or 'reason' not in request.data:
            return Response({'error': 'Provide fuel correction fields and a reason.'}, status=400)

        reason = str(request.data.get('reason', '')).strip()
        if len(reason) < 8:
            return Response({'error': 'Enter a correction reason of at least 8 characters.'}, status=400)

        trip = FleetTrip.objects.select_for_update().filter(tenant=request.tenant, id=trip_id).first()
        if not trip:
            return Response({'error': 'Trip not found.'}, status=404)

        if trip.status not in (
            FleetTrip.Status.DRAFT,
            FleetTrip.Status.IN_PROGRESS,
            FleetTrip.Status.COMPLETED,
            FleetTrip.Status.REJECTED,
        ):
            return Response(
                {
                    'error': 'A trip already approved for finance cannot be edited here. Record a reviewed adjustment instead.'
                },
                status=409,
            )

        line = (
            TripExpenseLine.objects.select_for_update()
            .filter(tenant=request.tenant, trip=trip, id=line_id, category=TripExpenseLine.Category.FUEL)
            .first()
        )
        if not line:
            return Response({'error': 'Fuel expense not found.'}, status=404)

        payload = {key: value for key, value in request.data.items() if key != 'reason'}
        if not payload:
            return Response({'error': 'Provide at least one fuel field to correct.'}, status=400)

        serializer = TripExpenseLineSerializer(line, data=payload, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)

        receipt = serializer.validated_data.get('receipt', line.receipt)
        reference = str(serializer.validated_data.get('payment_reference', line.payment_reference)).strip()
        duplicates = TripExpenseLine.objects.filter(
            tenant=request.tenant, category=TripExpenseLine.Category.FUEL
        ).exclude(id=line.id)
        if (receipt and duplicates.filter(receipt=receipt).exists()) or (
            reference and duplicates.filter(payment_reference__iexact=reference).exists()
        ):
            return Response(
                {'error': 'This receipt or transaction reference is already attached to another fuel expense.'},
                status=409,
            )

        tracked = (
            'description',
            'amount',
            'budgeted_amount',
            'quantity_litres',
            'fuel_fill_type',
            'odometer_km',
            'incurred_at',
            'payee',
            'payment_reference',
            'receipt_id',
        )

        before = {
            field: (
                getattr(line, field).isoformat()
                if hasattr(getattr(line, field), 'isoformat')
                else str(getattr(line, field))
                if getattr(line, field) is not None
                else None
            )
            for field in tracked
        }
        previous_status = line.status
        corrected = serializer.save(status=TripExpenseLine.ReviewStatus.DRAFT)
        after = {
            field: (
                getattr(corrected, field).isoformat()
                if hasattr(getattr(corrected, field), 'isoformat')
                else str(getattr(corrected, field))
                if getattr(corrected, field) is not None
                else None
            )
            for field in tracked
        }

        audit(
            request,
            'FLEET_FUEL_EXPENSE_CORRECTED',
            corrected,
            {
                'trip_id': str(trip.id),
                'reason': reason,
                'previous_status': previous_status,
                'before': before,
                'after': after,
                'reapproval_required': True,
            },
        )

        return Response(
            {
                **TripExpenseLineSerializer(corrected, context={'tenant': request.tenant}).data,
                'correction_requires_review': True,
            }
        )


class TripReport(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role not in EDIT_ROLES | REVIEW_ROLES:
            return Response({'error': 'Fleet report permission required'}, status=403)

        trips = (
            FleetTrip.objects.filter(tenant=request.tenant).select_related('vehicle', 'driver').order_by('-starts_at')
        )

        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        if date_from:
            trips = trips.filter(starts_at__gte=date_from)
        if date_to:
            trips = trips.filter(starts_at__lte=date_to)

        data = []
        for trip in trips[:100]:
            data.append(
                {
                    'trip_number': trip.trip_number,
                    'vehicle': trip.vehicle.registration_number,
                    'driver': trip.driver.name,
                    'status': trip.status,
                    'starts_at': trip.starts_at,
                    'ends_at': trip.ends_at,
                    'distance_km': float(trip.route_distance_m / 1000) if trip.route_distance_m else None,
                    'origin': trip.origin,
                    'destination': trip.destination,
                }
            )

        return Response({'trips': data, 'count': len(data)})


class TripStopsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)
        stops = trip.stops.select_related('order').order_by('sequence')
        return Response(FleetTripStopSerializer(stops, many=True).data)

    @transaction.atomic
    def post(self, request, trip_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip.objects.select_for_update(), tenant=request.tenant, id=trip_id)

        if trip.status not in (FleetTrip.Status.DRAFT, FleetTrip.Status.IN_PROGRESS):
            return Response({'error': 'Cannot modify stops after trip is submitted.'}, status=409)

        serializer = FleetTripStopSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, trip=trip)
        return Response(serializer.data, status=201)


class DriverScheduleView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        schedules = (
            FleetDriverSchedule.objects.filter(tenant=request.tenant, active=True)
            .select_related('driver')
            .order_by('starts_at')
        )
        driver_id = request.query_params.get('driver_id')
        if driver_id:
            schedules = schedules.filter(driver_id=driver_id)
        return Response(FleetDriverScheduleSerializer(schedules, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDriverScheduleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class DispatchPlanView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        plans = FleetDispatchPlan.objects.filter(tenant=request.tenant).order_by('-created_at')
        return Response(FleetDispatchPlanSerializer(plans, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetDispatchPlanSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class ReturnLoadOfferView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        offers = (
            ReturnLoadOffer.objects.filter(tenant=request.tenant)
            .select_related('source_trip', 'order')
            .order_by('-created_at')
        )
        return Response(ReturnLoadOfferSerializer(offers, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ReturnLoadOfferSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, offered_by=request.user)
        return Response(serializer.data, status=201)


class ShipmentLinkView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        links = ShipmentAccessLink.objects.filter(tenant=request.tenant).select_related('trip').order_by('-created_at')
        return Response(ShipmentAccessLinkSerializer(links, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ShipmentAccessLinkSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class TripLocationView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        serializer = FleetTripLocationSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TripLocationSampleView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        serializer = FleetTripLocationSampleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TripRescheduleView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        reschedules = (
            FleetTripReschedule.objects.filter(tenant=request.tenant).select_related('trip').order_by('-requested_at')
        )
        return Response(FleetTripRescheduleSerializer(reschedules, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetTripRescheduleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, requested_by=request.user)
        return Response(serializer.data, status=201)


class TripRescheduleActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, reschedule_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        reschedule = get_object_or_404(
            FleetTripReschedule.objects.select_for_update(), tenant=request.tenant, id=reschedule_id
        )

        if action == 'approve':
            if reschedule.status != FleetTripReschedule.Status.REQUESTED:
                return Response({'error': 'Only requested reschedules can be approved.'}, status=409)

            reschedule.status = FleetTripReschedule.Status.APPROVED
            reschedule.approved_by = request.user
            reschedule.approved_at = timezone.now()
            reschedule.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

            # Update the trip schedule
            trip = reschedule.trip
            trip.starts_at = reschedule.new_start
            trip.ends_at = reschedule.new_end
            trip.save(update_fields=['starts_at', 'ends_at', 'updated_at'])

            audit(request, 'FLEET_TRIP_RESCHEDULE_APPROVED', reschedule)

        elif action == 'reject':
            if reschedule.status != FleetTripReschedule.Status.REQUESTED:
                return Response({'error': 'Only requested reschedules can be rejected.'}, status=409)

            reschedule.status = FleetTripReschedule.Status.REJECTED
            reschedule.rejection_reason = request.data.get('reason', '')
            reschedule.save(update_fields=['status', 'rejection_reason', 'updated_at'])
            audit(request, 'FLEET_TRIP_RESCHEDULE_REJECTED', reschedule)

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FleetTripRescheduleSerializer(reschedule).data)
