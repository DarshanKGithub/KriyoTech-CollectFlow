"""Shared maintenance booking checks for dispatch and service approval."""

from django.db.models import Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import FleetMaintenanceWorkOrder, FleetResourceReservation, FleetTrip


def booked_maintenance(tenant, starts_at, ends_at=None):
    starts_at = starts_at or timezone.now()
    rows = FleetMaintenanceWorkOrder.objects.filter(
        tenant=tenant,
        status=FleetMaintenanceWorkOrder.Status.APPROVED,
        ends_at__gt=starts_at,
    )
    if ends_at and ends_at > starts_at:
        return rows.filter(starts_at__lt=ends_at)
    return rows.filter(starts_at__lte=starts_at)


def maintenance_conflict_message(booking):
    start = timezone.localtime(booking.starts_at).strftime('%d %b %H:%M')
    end = timezone.localtime(booking.ends_at).strftime('%d %b %H:%M %Z')
    return f'Truck is booked for maintenance from {start} to {end}. Choose a different truck or time.'


def maintenance_conflict(tenant, vehicle_id, starts_at=None, ends_at=None):
    booking = booked_maintenance(tenant, starts_at, ends_at).filter(vehicle_id=vehicle_id).order_by('starts_at').first()
    return maintenance_conflict_message(booking) if booking else None


def maintenance_exclusions(tenant, starts_at, ends_at, vehicle_ids):
    rows = (
        booked_maintenance(tenant, starts_at, ends_at)
        .filter(
            vehicle_id__in=vehicle_ids,
        )
        .select_related('vehicle')
        .order_by('starts_at', 'pk')
    )
    result = {}
    for booking in rows:
        result.setdefault(
            booking.vehicle_id,
            {
                'vehicle_id': str(booking.vehicle_id),
                'truck': booking.vehicle.registration_number,
                'work_order_id': str(booking.pk),
                'reason': maintenance_conflict_message(booking),
            },
        )
    return result


def dispatch_booking_conflict(tenant, vehicle_id, starts_at, ends_at):
    reservation = (
        FleetResourceReservation.objects.filter(
            tenant=tenant,
            vehicle_id=vehicle_id,
            released_at__isnull=True,
            starts_at__lt=ends_at,
            ends_at__gt=starts_at,
        )
        .select_related('trip')
        .first()
    )
    if reservation:
        return f'This window overlaps the dispatch reservation for trip {reservation.trip.trip_number}.'
    trips = (
        FleetTrip.objects.filter(tenant=tenant, vehicle_id=vehicle_id)
        .annotate(
            window_start=Coalesce('starts_at', 'transport_order__pickup_due_at'),
            window_end=Coalesce('ends_at', 'transport_order__delivery_due_at'),
        )
        .filter(
            Q(status=FleetTrip.Status.DRAFT, window_start__lt=ends_at, window_end__gt=starts_at)
            | Q(
                status=FleetTrip.Status.DRAFT,
                window_start__gte=starts_at,
                window_start__lt=ends_at,
                window_end__isnull=True,
            )
            | (
                Q(status=FleetTrip.Status.IN_PROGRESS)
                & (Q(ends_at__isnull=True) | Q(ends_at__lte=timezone.now()) | Q(ends_at__gt=starts_at))
            )
        )
    )
    trip = trips.order_by('pk').first()
    if trip:
        return f'This window conflicts with trip {trip.trip_number}. Choose another time or resolve the dispatch first.'
    return None


def trip_booking_window(order, starts_at=None, ends_at=None):
    if order:
        starts_at = starts_at or order.pickup_due_at
        ends_at = ends_at or order.delivery_due_at
    return starts_at, ends_at
