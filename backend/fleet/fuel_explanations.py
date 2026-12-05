"""Reconcile fuel spend changes to measured usage and recorded prices."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import HasTenantMembership

from .models import FleetTrip, TripExpenseLine
from .views import EDIT_ROLES, REVIEW_ROLES, normalize_location

ZERO = Decimal('0')
CENT = Decimal('0.01')
LOADS = (FleetTrip.LoadState.LOADED, FleetTrip.LoadState.EMPTY)
DONE = (FleetTrip.Status.COMPLETED, FleetTrip.Status.SUBMITTED, FleetTrip.Status.APPROVED)


def fixed(value):
    if value is None:
        return None
    rounded = value.quantize(CENT)
    return str(rounded if rounded else ZERO.quantize(CENT))


def route_key(trip):
    origin, destination = normalize_location(trip.origin), normalize_location(trip.destination)
    return (origin, destination) if origin and destination else ('', '')


def route_label(trip):
    return f'{trip.origin.strip()} → {trip.destination.strip()}' if any(route_key(trip)) else 'Route not recorded'


@dataclass
class Usage:
    km: Decimal = ZERO
    litres: Decimal = ZERO
    intervals: int = 0

    def record(self, km, litres):
        self.km += km
        self.litres += litres
        self.intervals += 1


@dataclass
class Period:
    net: Decimal = ZERO
    priced_amount: Decimal = ZERO
    purchased_litres: Decimal = ZERO
    unpriced: Decimal = ZERO
    credits: Decimal = ZERO
    purchases: int = 0
    pending: int = 0
    trips_without_odometer: int = 0
    km: dict = field(default_factory=lambda: defaultdict(lambda: ZERO))
    usage: dict = field(default_factory=lambda: defaultdict(Usage))
    evidence: list = field(default_factory=list)

    @property
    def price(self):
        return self.priced_amount / self.purchased_litres if self.purchased_litres else None

    def record_expense(self, line):
        if line.status != TripExpenseLine.ReviewStatus.APPROVED:
            self.pending += 1
        elif line.is_refund:
            self.credits += abs(line.amount)
            self.net -= abs(line.amount)
        else:
            self.purchases += 1
            self.net += line.amount
            if line.quantity_litres and line.quantity_litres > ZERO and line.amount > ZERO:
                self.priced_amount += line.amount
                self.purchased_litres += line.quantity_litres
            else:
                self.unpriced += line.amount

    def serialize(self):
        measured_km = sum((row.km for row in self.usage.values()), ZERO)
        measured_litres = sum((row.litres for row in self.usage.values()), ZERO)
        return {
            'net_spend': fixed(self.net),
            'average_price': fixed(self.price),
            'purchased_litres_with_price': fixed(self.purchased_litres),
            'refund_credits': fixed(self.credits),
            'spend_without_unit_price': fixed(self.unpriced),
            'recorded_km': fixed(sum(self.km.values(), ZERO)),
            'loaded_km': fixed(self.km[FleetTrip.LoadState.LOADED]),
            'empty_km': fixed(self.km[FleetTrip.LoadState.EMPTY]),
            'unknown_load_km': fixed(self.km[FleetTrip.LoadState.UNKNOWN]),
            'measured_km': fixed(measured_km),
            'measured_litres': fixed(measured_litres),
            'measured_km_per_litre': fixed(measured_km / measured_litres if measured_litres else None),
            'measured_intervals': sum(row.intervals for row in self.usage.values()),
            'by_load': {
                state.lower(): {
                    'km': fixed(self.usage[state].km),
                    'litres': fixed(self.usage[state].litres),
                    'km_per_litre': fixed(
                        self.usage[state].km / self.usage[state].litres if self.usage[state].litres else None
                    ),
                }
                for state in LOADS
            },
            'approved_purchases': self.purchases,
            'pending_entries': self.pending,
            'trips_without_odometer': self.trips_without_odometer,
            'evidence': self.evidence[-6:],
        }


def explain(previous, current):
    """An additive bridge from recorded net spend in one period to the next."""
    distance = dict.fromkeys(LOADS)
    efficiency = None
    price = None
    if previous.price is not None and current.price is not None:
        price = current.purchased_litres * (current.price - previous.price)
    for state in LOADS:
        before, after = previous.usage[state], current.usage[state]
        if not before.km or not after.km or previous.price is None:
            continue
        reference_litres_per_km = before.litres / before.km
        distance[state] = (after.km - before.km) * reference_litres_per_km * previous.price
        efficiency = (efficiency if efficiency is not None else ZERO) + (
            after.litres - after.km * reference_litres_per_km
        ) * previous.price
    effects = {
        'loaded_distance': distance[FleetTrip.LoadState.LOADED],
        'empty_distance': distance[FleetTrip.LoadState.EMPTY],
        'price': price,
        'efficiency': efficiency,
        'refunds': previous.credits - current.credits,
        'without_unit_price': current.unpriced - previous.unpriced,
    }
    # Calculate the remainder from the displayed amounts so the rows reconcile to the paise.
    displayed = {key: fixed(value) for key, value in effects.items()}
    change = current.net - previous.net
    displayed['unattributed'] = fixed(
        change - sum((Decimal(value) for value in displayed.values() if value is not None), ZERO)
    )
    return {
        'spend_change': fixed(change),
        'effects': displayed,
        'change_percent': fixed(change * 100 / previous.net) if previous.net > ZERO else None,
        'comparable_load_states': [state.lower() for state, amount in distance.items() if amount is not None],
    }


def covered_trips(first, last, trips):
    lo, hi = first.odometer_km, last.odometer_km
    parts = []
    for trip in trips:
        if trip.odometer_start is None or trip.odometer_end is None:
            continue
        start, end = trip.pickup_at or trip.starts_at, trip.delivery_at or trip.ends_at
        if (
            start is None
            or end is None
            or timezone.localdate(start) > last.incurred_at
            or timezone.localdate(end) < first.incurred_at
        ):
            continue
        left, right = max(lo, trip.odometer_start), min(hi, trip.odometer_end)
        if left < right:
            parts.append((left, right, trip))
    parts.sort(key=lambda part: (part[0], part[1], part[2].pk))
    cursor, covered = lo, []
    for left, right, trip in parts:
        if left != cursor:
            return []
        cursor = right
        covered.append(trip)
    return covered if cursor == hi else []


def interval_litres(first, last, partial_fills):
    """A pending, unknown, or contradictory fill invalidates the interval."""
    if last.odometer_km is None or last.odometer_km <= first.odometer_km:
        return None
    cursor, litres = first.odometer_km, ZERO
    for row in [*partial_fills, last]:
        if (
            row.status != TripExpenseLine.ReviewStatus.APPROVED
            or row.fuel_fill_type not in (TripExpenseLine.FuelFillType.FULL, TripExpenseLine.FuelFillType.PARTIAL)
            or row.quantity_litres is None
            or row.quantity_litres <= ZERO
        ):
            return None
        if row.odometer_km is not None:
            if not cursor <= row.odometer_km <= last.odometer_km:
                return None
            cursor = row.odometer_km
        litres += row.quantity_litres
    return litres


def measured_intervals(fills, trips):
    """Yield complete odometer intervals with a single known load state."""
    anchor, segment = None, []
    for line in fills:
        if (
            line.status != TripExpenseLine.ReviewStatus.APPROVED
            or line.fuel_fill_type != TripExpenseLine.FuelFillType.FULL
        ):
            if anchor:
                segment.append(line)
            continue
        if anchor:
            litres = interval_litres(anchor, line, segment)
            if litres is not None:
                covered = covered_trips(anchor, line, trips)
                states = {trip.load_state for trip in covered}
                if len(states) == 1 and states.issubset(LOADS):
                    yield anchor, line, covered, states.pop(), line.odometer_km - anchor.odometer_km, litres
        anchor = line if line.odometer_km is not None and line.odometer_km >= ZERO else None
        segment = []


def group_key(trip, group):
    if group == 'truck':
        return (str(trip.vehicle_id),)
    route = route_key(trip)
    return route if group == 'route' else (str(trip.vehicle_id), *route)


def group_name(trip, group):
    if group == 'truck':
        return trip.vehicle.registration_number
    label = route_label(trip)
    return label if group == 'route' else f'{trip.vehicle.registration_number} · {label}'


def calculate_groups(tenant, previous_start, start, end, group):
    groups = {}
    trips_by_period_truck = defaultdict(list)
    fills_by_period_truck = defaultdict(list)

    def get_period(trip, index):
        key = group_key(trip, group)
        if key not in groups:
            groups[key] = group_name(trip, group), [Period(), Period()]
        return groups[key][1][index]

    expenses = (
        TripExpenseLine.objects.filter(
            tenant=tenant,
            trip__tenant=tenant,
            trip__vehicle__tenant=tenant,
            category=TripExpenseLine.Category.FUEL,
            is_estimated=False,
            incurred_at__range=(previous_start, end),
            status__in=[
                TripExpenseLine.ReviewStatus.APPROVED,
                TripExpenseLine.ReviewStatus.DRAFT,
                TripExpenseLine.ReviewStatus.SUBMITTED,
            ],
        )
        .select_related('trip__vehicle')
        .order_by('incurred_at', 'created_at', 'pk')
    )
    for line in expenses.iterator(chunk_size=500):
        index = int(line.incurred_at >= start)
        get_period(line.trip, index).record_expense(line)
        if not line.is_refund:
            fills_by_period_truck[index, line.trip.vehicle_id].append(line)

    trips = (
        FleetTrip.objects.filter(tenant=tenant, vehicle__tenant=tenant, status__in=DONE)
        .annotate(
            completion=Coalesce('delivery_at', 'ends_at'),
        )
        .filter(completion__date__range=(previous_start, end))
        .select_related('vehicle')
        .order_by('completion', 'pk')
    )
    for trip in trips.iterator(chunk_size=500):
        index = int(timezone.localdate(trip.completion) >= start)
        period = get_period(trip, index)
        trips_by_period_truck[index, trip.vehicle_id].append(trip)
        if trip.odometer_start is None or trip.odometer_end is None or trip.odometer_end <= trip.odometer_start:
            period.trips_without_odometer += 1
        else:
            load = trip.load_state if trip.load_state in LOADS else FleetTrip.LoadState.UNKNOWN
            period.km[load] += trip.odometer_end - trip.odometer_start

    for (index, vehicle_id), fills in fills_by_period_truck.items():
        for first, last, covered, load, km, litres in measured_intervals(
            fills, trips_by_period_truck[index, vehicle_id]
        ):
            if group != 'truck':
                routes = {route_key(trip) for trip in covered}
                if len(routes) != 1 or ('', '') in routes:
                    continue
            period = get_period(covered[0], index)
            period.usage[load].record(km, litres)
            period.evidence.append(
                {
                    'from': first.incurred_at.isoformat(),
                    'to': last.incurred_at.isoformat(),
                    'truck': covered[0].vehicle.registration_number,
                    'from_odometer': fixed(first.odometer_km),
                    'to_odometer': fixed(last.odometer_km),
                    'load_state': load.lower(),
                    'km': fixed(km),
                    'litres': fixed(litres),
                    'trips': [trip.trip_number for trip in covered[:12]],
                    'trip_count': len(covered),
                }
            )

    return groups


class FuelCostExplanations(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role not in EDIT_ROLES | REVIEW_ROLES:
            return Response({'error': 'Fuel management access required.'}, status=403)
        today = timezone.localdate()
        try:
            start = date.fromisoformat(request.query_params.get('from', today.replace(day=1).isoformat()))
            end = date.fromisoformat(request.query_params.get('to', today.isoformat()))
            days = (end - start).days + 1
            if not 1 <= days <= 366 or end > today:
                raise ValueError
            previous_start = start - timedelta(days=days)
        except (ValueError, OverflowError):
            return Response(
                {'error': 'Choose a valid date range of up to 366 days ending today or earlier.'}, status=400
            )
        group = request.query_params.get('group', 'truck')
        if group not in {'truck', 'route', 'truck_route'}:
            return Response({'error': 'Choose truck, route or truck_route.'}, status=400)
        search = request.query_params.get('q', '').strip().casefold()[:100]
        groups = calculate_groups(request.tenant, previous_start, start, end, group)
        visible = [(key, label, periods) for key, (label, periods) in groups.items() if search in label.casefold()]
        visible.sort(key=lambda row: (-abs(row[2][1].net - row[2][0].net), row[1].casefold(), row[0]))
        paginator = PageNumberPagination()
        paginator.page_size = 15
        rows = paginator.paginate_queryset(visible, request, view=self)
        response = paginator.get_paginated_response(
            [
                {
                    'key': key,
                    'label': label,
                    'previous': periods[0].serialize(),
                    'current': periods[1].serialize(),
                    **explain(*periods),
                }
                for key, label, periods in rows
            ]
        )
        response.data['periods'] = {
            'days': days,
            'current': {'from': start.isoformat(), 'to': end.isoformat()},
            'previous': {'from': previous_start.isoformat(), 'to': (start - timedelta(days=1)).isoformat()},
        }
        response.data['totals'] = {
            'previous': fixed(sum((periods[0].net for _, _, periods in visible), ZERO)),
            'current': fixed(sum((periods[1].net for _, _, periods in visible), ZERO)),
            'change': fixed(sum((periods[1].net - periods[0].net for _, _, periods in visible), ZERO)),
        }
        response.data['undated_approved_entries'] = TripExpenseLine.objects.filter(
            tenant=request.tenant,
            category=TripExpenseLine.Category.FUEL,
            status=TripExpenseLine.ReviewStatus.APPROVED,
            incurred_at__isnull=True,
            is_estimated=False,
        ).count()
        return response
