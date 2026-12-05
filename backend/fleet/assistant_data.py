from django.db.models import Case, CharField, Count, Exists, OuterRef, Q, Value, When
from django.utils import timezone
from rest_framework import serializers

from admin_console.services import entitlements_for
from config.branch_scope import scope_to_selected_branch

from .maintenance_availability import booked_maintenance
from .models import FleetMaintenanceRecord, FleetResourceReservation, FleetTrip, FleetVehicle, TransportOrder

DATASETS = {
    'orders': ('fleet_orders', 'Transport orders', '/fleet/orders'),
    'trips': ('fleet_trips', 'Trips', '/fleet/trips'),
    'availability': ('fleet_assets', 'Fleet availability', '/fleet/trucks'),
}
AVAILABILITY = {
    'AVAILABLE': 'Available',
    'BOOKED': 'Booked or assigned',
    'MAINTENANCE': 'In maintenance',
    'INACTIVE': 'Inactive',
}
STATUSES = {
    'orders': dict(TransportOrder.Status.choices),
    'trips': dict(FleetTrip.Status.choices),
    'availability': AVAILABILITY,
}
RESULT_LIMIT = 8


class DataLookup(serializers.Serializer):
    dataset = serializers.ChoiceField(choices=tuple(DATASETS))
    search = serializers.CharField(required=False, default='', allow_blank=True, max_length=160)
    statuses = serializers.ListField(
        child=serializers.CharField(max_length=32), required=False, default=list, max_length=8
    )

    def validate(self, attrs):
        if set(attrs['statuses']) - STATUSES[attrs['dataset']].keys():
            raise serializers.ValidationError({'statuses': 'Choose a supported status for this dataset.'})
        return attrs


def route(row):
    return ' → '.join(filter(None, (row.origin, row.destination)))


def time_fields(row, fields):
    return [{'label': label, 'at': value.isoformat()} for field, label in fields if (value := getattr(row, field))]


def orders(request, search):
    rows = scope_to_selected_branch(TransportOrder.objects.filter(tenant=request.tenant), request)
    return rows.filter(
        Q(order_number__icontains=search) | Q(origin__icontains=search) | Q(destination__icontains=search)
    ).order_by('-updated_at', 'id')


def trips(request, search, *, search_orders):
    rows = scope_to_selected_branch(FleetTrip.objects.filter(tenant=request.tenant), request)
    query = Q(trip_number__icontains=search) | Q(origin__icontains=search) | Q(destination__icontains=search)
    if search and search_orders:
        matching_orders = orders(request, search).order_by().values('pk')
        query |= Q(transport_order_id__in=matching_orders) | Q(manifest_items__order_id__in=matching_orders)
    return rows.filter(query).distinct().order_by('-updated_at', 'id')


def vehicles(request, search, now):
    tenant = request.tenant
    rows = scope_to_selected_branch(FleetVehicle.objects.filter(tenant=tenant), request)
    reservations = FleetResourceReservation.objects.filter(
        tenant=tenant, vehicle_id=OuterRef('pk'), released_at__isnull=True, starts_at__lte=now, ends_at__gt=now
    )
    active_trips = FleetTrip.objects.filter(tenant=tenant, vehicle_id=OuterRef('pk')).filter(
        Q(status__in=(FleetTrip.Status.IN_PROGRESS, FleetTrip.Status.SUBMITTED))
        | (
            Q(status=FleetTrip.Status.DRAFT)
            & (Q(starts_at__isnull=True) | Q(ends_at__isnull=True) | Q(starts_at__lte=now, ends_at__gt=now))
        )
    )
    breakdowns = FleetMaintenanceRecord.objects.filter(
        tenant=tenant, vehicle_id=OuterRef('pk'), breakdown_at__isnull=False, returned_to_service_at__isnull=True
    )
    maintenance = booked_maintenance(tenant, now).filter(vehicle_id=OuterRef('pk'))
    return (
        rows.filter(
            Q(registration_number__icontains=search)
            | Q(vehicle_type__icontains=search)
            | Q(make_model__icontains=search)
        )
        .annotate(
            availability=Case(
                When(status=FleetVehicle.Status.INACTIVE, then=Value('INACTIVE')),
                When(Exists(breakdowns) | Exists(maintenance), then=Value('MAINTENANCE')),
                When(Exists(reservations) | Exists(active_trips), then=Value('BOOKED')),
                default=Value('AVAILABLE'),
                output_field=CharField(),
            )
        )
        .order_by('registration_number', 'id')
    )


def result_row(dataset, row):
    if dataset == 'orders':
        return {
            'reference': row.order_number,
            'status': row.get_status_display(),
            'description': route(row),
            'href': f'/fleet/orders?order={row.pk}',
            'times': time_fields(row, (('pickup_due_at', 'Pickup due'), ('delivery_due_at', 'Delivery due'))),
        }
    if dataset == 'trips':
        return {
            'reference': row.trip_number,
            'status': row.get_status_display(),
            'description': route(row),
            'times': time_fields(
                row, (('starts_at', 'Trip start'), ('pickup_at', 'Picked up'), ('delivery_at', 'Delivered'))
            ),
        }
    return {
        'reference': row.registration_number,
        'status': AVAILABILITY[row.availability],
        'description': row.vehicle_type,
        'times': [],
    }


def lookup_workspace(request, lookups):
    features = entitlements_for(request.tenant)['features'] if request.subscription else None
    checked_at = timezone.now()
    sources = []
    for lookup in lookups:
        dataset, search, statuses = lookup['dataset'], lookup['search'], lookup['statuses']
        feature, title, href = DATASETS[dataset]
        if features is not None and not features.get(feature, {}).get('enabled'):
            sources.append({'title': title, 'restricted': True})
            continue

        if dataset == 'availability':
            rows = vehicles(request, search, checked_at)
            status_field = 'availability'
        else:
            if dataset == 'orders':
                rows = orders(request, search)
            else:
                rows = trips(
                    request,
                    search,
                    search_orders=features is None or features.get('fleet_orders', {}).get('enabled', False),
                )
            status_field = 'status'
        if statuses:
            rows = rows.filter(**{f'{status_field}__in': statuses})
        total = rows.count()
        source = {
            'title': title,
            'href': href,
            'checked_at': checked_at.isoformat(),
            'total': total,
            'search': search,
            'statuses': [STATUSES[dataset][value] for value in statuses],
            'rows': [result_row(dataset, row) for row in rows[:RESULT_LIMIT]],
        }
        if dataset == 'availability' and not statuses:
            counts = dict(rows.order_by().values_list('availability').annotate(total=Count('pk')))
            source['counts'] = [
                {'status': label, 'total': counts.get(value, 0)} for value, label in AVAILABILITY.items()
            ]
        sources.append(source)
    return sources
