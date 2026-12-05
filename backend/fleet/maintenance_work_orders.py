"""Kilometre reminders, booking approval, and service completion."""

from django.db import transaction
from django.db.models import Exists, F, OuterRef, Q
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from accounts.workspace_access import workspace_access_denial
from audit.models import AuditLog

from .access import fleet_enabled
from .maintenance_availability import booked_maintenance, dispatch_booking_conflict
from .models import FleetMaintenanceRecord, FleetMaintenanceWorkOrder, FleetTrip, FleetVehicle

EDITORS = {Membership.Role.OWNER, Membership.Role.FINANCE, Membership.Role.PURCHASE, Membership.Role.FLEET}
REVIEWERS = {Membership.Role.OWNER, Membership.Role.FINANCE, Membership.Role.APPROVER}
Status = FleetMaintenanceWorkOrder.Status


def record_event(order, action, actor=None, metadata=None):
    AuditLog.objects.create(
        tenant_id=order.tenant_id,
        actor=actor,
        action=action,
        object_type='FleetMaintenanceWorkOrder',
        object_id=str(order.pk),
        metadata=metadata or {},
    )


def current_service_records(tenant, vehicle=None):
    """A newer service in the same category replaces the older reminder."""
    rows = FleetMaintenanceRecord.objects.filter(tenant=tenant, service_date__lte=timezone.localdate())
    if vehicle:
        rows = rows.filter(vehicle=vehicle)
    newer = rows.filter(vehicle_id=OuterRef('vehicle_id'), category=OuterRef('category')).filter(
        Q(service_date__gt=OuterRef('service_date'))
        | Q(service_date=OuterRef('service_date'), created_at__gt=OuterRef('created_at'))
        | Q(service_date=OuterRef('service_date'), created_at=OuterRef('created_at'), pk__gt=OuterRef('pk'))
    )
    return rows.filter(~Exists(newer))


def latest_service_odometer(tenant, vehicle):
    trip = (
        FleetTrip.objects.filter(
            tenant=tenant,
            vehicle=vehicle,
            odometer_end__gte=0,
            status__in=(FleetTrip.Status.COMPLETED, FleetTrip.Status.SUBMITTED, FleetTrip.Status.APPROVED),
        )
        .filter(Q(odometer_start__isnull=True) | Q(odometer_end__gte=F('odometer_start')))
        .annotate(read_at=Coalesce('delivery_at', 'ends_at'))
        .filter(
            read_at__lte=timezone.now(),
        )
        .order_by('-read_at', '-created_at', '-pk')
        .values_list('read_at', 'odometer_end')
        .first()
    )
    service = (
        FleetMaintenanceRecord.objects.filter(
            tenant=tenant,
            vehicle=vehicle,
            odometer_km__gte=0,
            service_date__lte=timezone.localdate(),
        )
        .order_by('-service_date', '-created_at', '-pk')
        .values_list('service_date', 'odometer_km', 'created_at')
        .first()
    )
    if trip and (
        not service
        or timezone.localdate(trip[0]) > service[0]
        or (timezone.localdate(trip[0]) == service[0] and trip[0] >= service[2])
    ):
        return trip[1], timezone.localdate(trip[0])
    if service:
        return service[1], service[0]
    return None, None


@transaction.atomic
def prepare_truck_work_orders(tenant, vehicle_id, actor=None):
    vehicle = (
        FleetVehicle.objects.select_for_update()
        .filter(
            tenant=tenant,
            pk=vehicle_id,
            status=FleetVehicle.Status.ACTIVE,
        )
        .first()
    )
    if vehicle is None:
        return 0
    reading, reading_date = latest_service_odometer(tenant, vehicle)
    if reading is None:
        return 0
    due = current_service_records(tenant, vehicle).filter(
        next_due_odometer_km__lte=reading,
        service_date__lte=reading_date,
        reminder_work_order__isnull=True,
    )
    created = 0
    for service in due:
        order, added = FleetMaintenanceWorkOrder.objects.get_or_create(
            source_service=service,
            defaults={
                'tenant': tenant,
                'vehicle': vehicle,
                'description': service.description,
                'workshop': service.vendor,
                'due_odometer_km': service.next_due_odometer_km,
                'trigger_odometer_km': reading,
            },
        )
        if added:
            record_event(
                order,
                'FLEET_MAINTENANCE_DRAFT_CREATED',
                actor,
                {
                    'source_service': str(service.pk),
                    'due_km': str(service.next_due_odometer_km),
                    'recorded_km': str(reading),
                },
            )
            created += 1
    return created


def prepare_due_work_orders(tenant, actor=None):
    if workspace_access_denial(tenant, method='POST') or not fleet_enabled(tenant, 'fleet_maintenance'):
        return 0
    vehicles = (
        current_service_records(tenant)
        .filter(
            next_due_odometer_km__isnull=False,
            vehicle__tenant=tenant,
            vehicle__status=FleetVehicle.Status.ACTIVE,
            reminder_work_order__isnull=True,
        )
        .order_by('vehicle_id')
        .values_list('vehicle_id', flat=True)
        .distinct()
    )
    return sum(prepare_truck_work_orders(tenant, vehicle_id, actor) for vehicle_id in vehicles.iterator(chunk_size=100))


def work_order_data(order):
    return {
        'id': order.pk,
        'vehicle_id': order.vehicle_id,
        'truck': order.vehicle.registration_number,
        'description': order.description,
        'category': order.source_service.get_category_display(),
        'source_service_date': order.source_service.service_date,
        'status': order.status,
        'due_odometer_km': str(order.due_odometer_km),
        'trigger_odometer_km': str(order.trigger_odometer_km),
        'starts_at': order.starts_at,
        'ends_at': order.ends_at,
        'workshop': order.workshop,
        'notes': order.notes,
        'created_at': order.created_at,
        'approved_at': order.approved_at,
        'closed_at': order.closed_at,
        'cancellation_reason': order.cancellation_reason,
        'completed_service_id': order.completed_service_id,
    }


class BookingInput(serializers.Serializer):
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    workshop = serializers.CharField(max_length=180)
    notes = serializers.CharField(max_length=5000, allow_blank=True, default='')

    def validate(self, values):
        if values['ends_at'] <= values['starts_at'] or values['ends_at'] <= timezone.now():
            raise serializers.ValidationError(
                {'error': 'Choose a booking that ends after its start and is still upcoming or in progress.'}
            )
        return values


class CompletionInput(serializers.Serializer):
    service_date = serializers.DateField()
    odometer_km = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    cost = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)
    next_due_odometer_km = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=0, required=False, allow_null=True
    )
    notes = serializers.CharField(max_length=5000, allow_blank=True, default='')

    def validate(self, values):
        if values['service_date'] > timezone.localdate():
            raise serializers.ValidationError({'error': 'The service date cannot be in the future.'})
        next_km = values.get('next_due_odometer_km')
        if next_km is not None and next_km <= values['odometer_km']:
            raise serializers.ValidationError(
                {'error': 'The next service reading must exceed the completion odometer.'}
            )
        return values


class ReasonInput(serializers.Serializer):
    reason = serializers.CharField(max_length=500)


class MaintenanceWorkOrders(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role not in EDITORS | REVIEWERS:
            raise PermissionDenied()
        rows = FleetMaintenanceWorkOrder.objects.filter(tenant=request.tenant).select_related(
            'vehicle', 'source_service'
        )
        status = request.query_params.get('status', '')
        if status:
            rows = rows.filter(status=status)
        search = request.query_params.get('q', '').strip()[:100]
        if search:
            rows = rows.filter(Q(vehicle__registration_number__icontains=search) | Q(description__icontains=search))
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(rows.order_by('-created_at', 'pk'), request, view=self)
        response = paginator.get_paginated_response([work_order_data(order) for order in page])
        can_write = not workspace_access_denial(request.tenant, method='POST', membership=request.membership)
        response.data['permissions'] = {
            'edit': can_write and request.membership.role in EDITORS,
            'approve': can_write and request.membership.role in REVIEWERS,
            'complete': can_write and request.membership.role in EDITORS | REVIEWERS,
        }
        return response


class ScanMaintenanceReminders(APIView):
    permission_classes = [HasTenantMembership]

    def post(self, request):
        if request.membership.role not in EDITORS | REVIEWERS:
            raise PermissionDenied()
        return Response({'drafts_created': prepare_due_work_orders(request.tenant, request.user)})


class MaintenanceWorkOrderAction(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, order_id, action):
        roles = {
            'schedule': EDITORS,
            'approve': REVIEWERS,
            'reschedule': REVIEWERS,
            'complete': EDITORS | REVIEWERS,
            'cancel': EDITORS | REVIEWERS,
            'reopen': EDITORS | REVIEWERS,
        }
        if action not in roles:
            return Response({'error': 'Unknown work order action.'}, status=404)
        if request.membership.role not in roles[action]:
            raise PermissionDenied()
        target = get_object_or_404(FleetMaintenanceWorkOrder, tenant=request.tenant, pk=order_id)
        # Dispatch and maintenance both hold this truck lock while checking and writing windows.
        vehicle = get_object_or_404(
            FleetVehicle.objects.select_for_update(), tenant=request.tenant, pk=target.vehicle_id
        )
        order = get_object_or_404(
            FleetMaintenanceWorkOrder.objects.select_for_update(of=('self',)).select_related(
                'vehicle', 'source_service'
            ),
            tenant=request.tenant,
            pk=order_id,
        )
        if action in {'schedule', 'approve', 'reschedule'}:
            return self.book(request, order, vehicle, action)
        if action == 'complete':
            return self.complete(request, order)
        return self.close_or_reopen(request, order, reopen=action == 'reopen')

    def book(self, request, order, vehicle, action):
        if order.status == Status.APPROVED and action == 'approve' and not request.data:
            return Response(work_order_data(order))
        expected = Status.APPROVED if action == 'reschedule' else Status.DRAFT
        if order.status != expected:
            return Response({'error': 'This work order changed. Refresh before updating its booking.'}, status=409)
        if vehicle.status != FleetVehicle.Status.ACTIVE:
            return Response({'error': 'Choose an active truck for a maintenance booking.'}, status=409)
        if (
            expected == Status.DRAFT
            and not current_service_records(request.tenant, vehicle).filter(pk=order.source_service_id).exists()
        ):
            return Response(
                {
                    'error': 'A newer service record replaced this reminder. Cancel this draft and check the latest service.'
                },
                status=409,
            )
        booking = request.data or {
            'starts_at': order.starts_at,
            'ends_at': order.ends_at,
            'workshop': order.workshop,
            'notes': order.notes,
        }
        serializer = BookingInput(data=booking)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if action in {'approve', 'reschedule'}:
            start, end = values['starts_at'], values['ends_at']
            if booked_maintenance(request.tenant, start, end).filter(vehicle=vehicle).exclude(pk=order.pk).exists():
                return Response(
                    {'error': 'This truck already has an approved maintenance booking in that window.'}, status=409
                )
            conflict = dispatch_booking_conflict(request.tenant, vehicle.pk, start, end)
            if conflict:
                return Response({'error': conflict}, status=409)
            if action == 'approve':
                order.status, order.approved_by, order.approved_at = Status.APPROVED, request.user, timezone.now()
        before = (
            {'starts_at': order.starts_at.isoformat(), 'ends_at': order.ends_at.isoformat()}
            if order.starts_at and order.ends_at
            else None
        )
        for key, value in values.items():
            setattr(order, key, value)
        order.save()
        event = {
            'approve': 'FLEET_MAINTENANCE_BOOKED',
            'reschedule': 'FLEET_MAINTENANCE_RESCHEDULED',
            'schedule': 'FLEET_MAINTENANCE_DRAFT_SCHEDULED',
        }[action]
        record_event(
            order,
            event,
            request.user,
            {
                'previous_window': before,
                'starts_at': order.starts_at.isoformat(),
                'ends_at': order.ends_at.isoformat(),
            },
        )
        return Response(work_order_data(order))

    def complete(self, request, order):
        if order.status == Status.COMPLETED:
            return Response(work_order_data(order))
        if order.status != Status.APPROVED:
            return Response({'error': 'Approve the maintenance booking before recording completion.'}, status=409)
        serializer = CompletionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data['service_date'] < order.source_service.service_date:
            return Response(
                {'error': 'The completion date cannot precede the service that created this reminder.'}, status=400
            )
        service = FleetMaintenanceRecord.objects.create(
            tenant=request.tenant,
            vehicle=order.vehicle,
            category=order.source_service.category,
            description=order.description,
            vendor=order.workshop,
            created_by=request.user,
            **serializer.validated_data,
        )
        order.status, order.completed_service, order.closed_at = Status.COMPLETED, service, timezone.now()
        order.save(update_fields=['status', 'completed_service', 'closed_at', 'updated_at'])
        record_event(order, 'FLEET_MAINTENANCE_WORK_ORDER_COMPLETED', request.user, {'service_id': str(service.pk)})
        return Response(work_order_data(order))

    def close_or_reopen(self, request, order, *, reopen):
        serializer = ReasonInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data['reason']
        if reopen:
            if (
                order.status != Status.CANCELLED
                or not current_service_records(request.tenant, order.vehicle)
                .filter(pk=order.source_service_id)
                .exists()
            ):
                return Response(
                    {'error': 'Only a cancelled work order for the current service reminder can be reopened.'},
                    status=409,
                )
            order.status, order.closed_at, order.cancellation_reason = Status.DRAFT, None, ''
            order.starts_at = order.ends_at = order.approved_at = order.approved_by = None
        else:
            if order.status not in {Status.DRAFT, Status.APPROVED}:
                return Response({'error': 'Only draft or booked work orders can be cancelled.'}, status=409)
            if order.status == Status.APPROVED and request.membership.role not in REVIEWERS:
                raise PermissionDenied('Maintenance booking approval is required to cancel a booking.')
            order.status, order.closed_at, order.cancellation_reason = Status.CANCELLED, timezone.now(), reason
        order.save()
        record_event(
            order,
            'FLEET_MAINTENANCE_REOPENED' if reopen else 'FLEET_MAINTENANCE_CANCELLED',
            request.user,
            {'reason': reason},
        )
        return Response(work_order_data(order))
