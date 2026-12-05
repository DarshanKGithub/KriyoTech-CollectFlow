from datetime import date, datetime
from decimal import Decimal
from http import HTTPStatus

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Membership, User
from tenants.models import Tenant

from .models import FleetDriver, FleetTrip, FleetVehicle, TripExpenseLine

URL = '/api/v1/fleet/fuel/explanations'
DATES = {'from': '2026-01-06', 'to': '2026-01-10'}


@pytest.fixture
def fuel_history(db):
    tenant = Tenant.objects.create(name='Fuel explanations', workspace_key='fuel-explanations')
    owner = User.objects.create_user(username='fuel-explanations-owner', email='fuel-owner@example.test')
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER')
    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(owner)
    truck = FleetVehicle.objects.create(
        tenant=tenant, registration_number='KA 01 AB 8123', normalized_registration='KA01AB8123'
    )
    driver = FleetDriver.objects.create(tenant=tenant, name='Driver')

    def trip(name, start, end, odometer_start, odometer_end, state, origin):
        return FleetTrip.objects.create(
            tenant=tenant,
            driver=driver,
            vehicle=truck,
            trip_number=name,
            status='APPROVED',
            starts_at=timezone.make_aware(datetime(2026, 1, start, 9)),
            ends_at=timezone.make_aware(datetime(2026, 1, end, 9)),
            odometer_start=odometer_start,
            odometer_end=odometer_end,
            load_state=state,
            origin=origin,
            destination='Chennai',
        )

    def expense(trip, day, cost, litres=None, odometer=None, **kwargs):
        return TripExpenseLine.objects.create(
            tenant=tenant,
            trip=trip,
            category='FUEL',
            description='Test diesel fill',
            incurred_at=date(2026, 1, day) if day else None,
            amount=Decimal(cost),
            quantity_litres=litres,
            odometer_km=odometer,
            status=kwargs.pop('status', 'APPROVED'),
            fuel_fill_type=kwargs.pop('fuel_fill_type', 'FULL'),
            **kwargs,
        )

    old_loaded = trip('OLD-LOADED', 1, 2, 1000, 1100, 'LOADED', 'Bengaluru')
    old_empty = trip('OLD-EMPTY', 2, 3, 1100, 1150, 'EMPTY', 'Bengaluru')
    new_loaded = trip('NEW-LOADED', 6, 7, 1150, 1270, 'LOADED', ' bengaluru ')
    new_empty = trip('NEW-EMPTY', 7, 8, 1270, 1350, 'EMPTY', 'BENGALURU')
    expense(old_loaded, 1, '1800', 20, 1000)
    expense(old_loaded, 2, '1800', 20, 1100)
    expense(old_empty, 3, '900', 10, 1150)
    expense(new_loaded, 6, '2000', 20, 1150)
    expense(new_loaded, 7, '3000', 30, 1270)
    expense(new_empty, 8, '1600', 16, 1350)
    expense(new_empty, 9, '-200', is_refund=True)
    expense(new_empty, 10, '50', fuel_fill_type='UNKNOWN')
    return tenant, client, new_loaded, new_empty, expense


@pytest.mark.parametrize('group', ['truck', 'route', 'truck_route'])
def test_spend_bridge_reconciles_by_truck_and_route(fuel_history, group):
    _, client, _, _, _ = fuel_history
    result = client.get(URL, {**DATES, 'group': group})
    assert result.status_code == HTTPStatus.OK, result.data
    assert result.data['periods']['previous'] == {'from': '2026-01-01', 'to': '2026-01-05'}
    assert result.data['totals'] == {'previous': '4500.00', 'current': '6450.00', 'change': '1950.00'}
    (row,) = result.data['results']
    assert row['previous']['empty_km'] == '50.00' and row['current']['empty_km'] == '80.00'
    assert row['previous']['average_price'] == '90.00' and row['current']['average_price'] == '100.00'
    assert row['previous']['by_load']['loaded']['km_per_litre'] == '5.00'
    assert row['current']['by_load']['loaded']['km_per_litre'] == '4.00'
    assert row['effects'] == {
        'loaded_distance': '360.00',
        'empty_distance': '540.00',
        'price': '660.00',
        'efficiency': '540.00',
        'refunds': '-200.00',
        'without_unit_price': '50.00',
        'unattributed': '0.00',
    }
    assert row['current']['measured_intervals'] == 2
    assert row['current']['evidence'][1]['trips'] == ['NEW-EMPTY']


def test_pending_fill_removes_efficiency_evidence_but_keeps_recorded_kilometres(fuel_history):
    _, client, _, new_empty, expense = fuel_history
    # Sort before the closing fill using the preceding purchase date.
    expense(new_empty, 7, '250', 2, 1290, status='SUBMITTED', fuel_fill_type='PARTIAL')
    expense(new_empty, None, '500')
    row = client.get(URL, DATES).data
    assert row['undated_approved_entries'] == 1
    (truck,) = row['results']
    assert truck['current']['pending_entries'] == 1
    assert truck['current']['empty_km'] == '80.00'
    assert truck['current']['by_load']['empty']['km_per_litre'] is None
    assert truck['effects']['empty_distance'] is None
    assert truck['effects']['unattributed'] == '540.00'
    assert row['totals']['current'] == '6450.00'


def test_route_analysis_does_not_allocate_consumption_from_a_mixed_route_interval(fuel_history):
    tenant, client, _, new_empty, _ = fuel_history
    # Split the same measured 80 km across two routes. Truck efficiency stays measurable.
    new_empty.odometer_end = Decimal('1310')
    new_empty.save(update_fields=['odometer_end'])
    FleetTrip.objects.create(
        tenant=tenant,
        vehicle=new_empty.vehicle,
        driver=new_empty.driver,
        trip_number='SECOND-ROUTE',
        status='APPROVED',
        load_state='EMPTY',
        origin='Chennai',
        destination='Vellore',
        starts_at=new_empty.starts_at,
        ends_at=new_empty.ends_at,
        odometer_start=1310,
        odometer_end=1350,
    )
    (truck,) = client.get(URL, DATES).data['results']
    assert truck['effects']['empty_distance'] == '540.00'
    route = client.get(URL, {**DATES, 'group': 'route', 'q': 'Bengaluru'}).data
    (row,) = route['results']
    assert row['effects']['empty_distance'] is None
    assert row['current']['empty_km'] == '40.00'
    assert row['current']['measured_intervals'] == 1
    assert route['totals']['current'] == '6450.00'


def test_group_validation_and_workspace_scope(fuel_history):
    _, client, _, _, _ = fuel_history
    assert client.get(URL, {**DATES, 'group': 'invalid'}).status_code == HTTPStatus.BAD_REQUEST
    assert client.get(URL, {'from': '2026-01-10', 'to': '2026-01-01'}).status_code == HTTPStatus.BAD_REQUEST
    other = Tenant.objects.create(name='Other fuel workspace', workspace_key='other-fuel-explanations')
    owner = User.objects.create_user(username='other-fuel-owner', email='other-fuel-owner@example.test')
    Membership.objects.create(tenant=other, user=owner, role='OWNER')
    outsider = APIClient(HTTP_X_WORKSPACE=other.workspace_key)
    outsider.force_authenticate(owner)
    result = outsider.get(URL, DATES)
    assert result.status_code == HTTPStatus.OK
    assert result.data['results'] == []
    assert result.data['totals']['change'] == '0.00'


def test_fuel_trend_uses_price_before_credits_and_excludes_spend_without_litres(fuel_history):
    tenant, client, _, _, _ = fuel_history
    today = timezone.localdate()
    TripExpenseLine.objects.filter(tenant=tenant, incurred_at__gte=date(2026, 1, 6)).update(incurred_at=today)
    response = client.get('/api/v1/fleet/fuel', {'from': today.isoformat(), 'to': today.isoformat()})
    assert response.status_code == HTTPStatus.OK, response.data
    assert response.data['totals']['spend'] == '6450.00'
    assert response.data['monthly_trends'][-1]['average_price_per_litre'] == '100.00'


def test_lower_empty_distance_price_and_better_efficiency_reduce_spend():
    from .fuel_explanations import Period, Usage, explain

    previous = Period(net=Decimal('2000'), priced_amount=Decimal('2000'), purchased_litres=Decimal('20'))
    current = Period(net=Decimal('720'), priced_amount=Decimal('720'), purchased_litres=Decimal('8'))
    previous.usage['EMPTY'] = Usage(km=Decimal('100'), litres=Decimal('20'), intervals=1)
    current.usage['EMPTY'] = Usage(km=Decimal('50'), litres=Decimal('8'), intervals=1)
    result = explain(previous, current)
    assert result['spend_change'] == '-1280.00'
    assert result['effects']['empty_distance'] == '-1000.00'
    assert result['effects']['efficiency'] == '-200.00'
    assert result['effects']['price'] == '-80.00'
    assert result['effects']['unattributed'] == '0.00'
