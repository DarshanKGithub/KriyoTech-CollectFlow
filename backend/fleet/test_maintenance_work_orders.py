from datetime import datetime, timedelta
from decimal import Decimal
from http import HTTPStatus

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Membership, User
from audit.models import AuditLog
from tenants.models import Tenant

from .models import FleetDriver, FleetMaintenanceRecord, FleetMaintenanceWorkOrder, FleetTrip, FleetVehicle
from .tasks import prepare_maintenance_work_orders

URL = '/api/v1/fleet/maintenance/work-orders'


@pytest.fixture
def maintenance_workspace(db):
    tenant = Tenant.objects.create(name='Service workspace', workspace_key='service-workspace')
    owner = User.objects.create_user(username='service-owner', email='service-owner@example.test')
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER')
    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(owner)
    truck = FleetVehicle.objects.create(
        tenant=tenant, registration_number='KA-01-0042', normalized_registration='KA010042'
    )
    driver = FleetDriver.objects.create(tenant=tenant, name='Driver')
    service = FleetMaintenanceRecord.objects.create(
        tenant=tenant,
        vehicle=truck,
        service_date=timezone.localdate() - timedelta(days=5),
        description='Scheduled oil service',
        odometer_km=1000,
        next_due_odometer_km=1500,
        vendor='Test workshop',
    )
    return tenant, client, truck, driver, service


def recorded_trip(tenant, truck, driver, number, days_ago, odometer):
    return FleetTrip.objects.create(
        tenant=tenant,
        vehicle=truck,
        driver=driver,
        trip_number=number,
        status=FleetTrip.Status.APPROVED,
        delivery_at=timezone.now() - timedelta(days=days_ago),
        odometer_end=odometer,
    )


def booking_window():
    now = timezone.now()
    return {
        'starts_at': (now + timedelta(hours=1)).isoformat(),
        'ends_at': (now + timedelta(hours=3)).isoformat(),
        'workshop': 'Test workshop',
    }


def test_km_reminder_to_booking_dispatch_and_service_completion(maintenance_workspace):
    tenant, client, truck, driver, service = maintenance_workspace
    recorded_trip(tenant, truck, driver, 'BEFORE-SERVICE', 7, 2000)
    recorded_trip(tenant, truck, driver, 'NOT-DUE', 2, 1400)
    assert client.post(URL + '/scan', {}, format='json').data['drafts_created'] == 0
    recorded_trip(tenant, truck, driver, 'DUE', 1, 1500)
    assert prepare_maintenance_work_orders.run()['drafts_created'] == 1
    assert prepare_maintenance_work_orders.run()['drafts_created'] == 0
    (draft,) = client.get(URL).data['results']
    assert draft['status'] == 'DRAFT' and draft['trigger_odometer_km'] == '1500.00'
    work_order = f'{URL}/{draft["id"]}'
    window = booking_window()
    trip_input = {
        'trip_number': 'NEXT',
        'vehicle_id': str(truck.pk),
        'driver_id': str(driver.pk),
        'starts_at': window['starts_at'],
        'ends_at': window['ends_at'],
    }

    # A saved workshop proposal does not hold the truck.
    assert client.post(work_order + '/schedule', window, format='json').status_code == HTTPStatus.OK
    trip = client.post('/api/v1/fleet/trips', trip_input, format='json')
    assert trip.status_code == HTTPStatus.CREATED, trip.data
    blocked = client.post(work_order + '/approve', {}, format='json')
    assert blocked.status_code == HTTPStatus.CONFLICT and 'NEXT' in blocked.data['error']
    FleetTrip.objects.filter(pk=trip.data['id']).update(status=FleetTrip.Status.CANCELLED)
    from .models import FleetResourceReservation

    FleetResourceReservation.objects.filter(trip_id=trip.data['id']).update(released_at=timezone.now())

    booked = client.post(work_order + '/approve', {}, format='json')
    assert booked.status_code == HTTPStatus.OK and booked.data['status'] == 'APPROVED', booked.data
    conflict = client.post('/api/v1/fleet/trips', {**trip_input, 'trip_number': 'OVERLAP'}, format='json')
    assert conflict.status_code == HTTPStatus.CONFLICT and 'maintenance' in conflict.data['error']
    future = timezone.now() + timedelta(hours=4)
    outside = client.post(
        '/api/v1/fleet/trips',
        {
            **trip_input,
            'trip_number': 'AFTER-SERVICE',
            'starts_at': future.isoformat(),
            'ends_at': (future + timedelta(hours=1)).isoformat(),
        },
        format='json',
    )
    assert outside.status_code == HTTPStatus.CREATED, outside.data

    completion = {
        'service_date': timezone.localdate().isoformat(),
        'odometer_km': '1510',
        'cost': '3800.00',
        'next_due_odometer_km': '6500',
        'notes': 'Oil and filter replaced',
    }
    completed = client.post(work_order + '/complete', completion, format='json')
    assert completed.status_code == HTTPStatus.OK, completed.data
    assert completed.data['status'] == 'COMPLETED'
    record = FleetMaintenanceRecord.objects.get(pk=completed.data['completed_service_id'])
    assert record.next_due_odometer_km == Decimal('6500') and record.cost == Decimal('3800')
    assert client.post(work_order + '/complete', completion, format='json').data['completed_service_id'] == record.pk
    assert FleetMaintenanceRecord.objects.filter(tenant=tenant).count() == 2
    assert FleetMaintenanceWorkOrder.objects.get(source_service=service).completed_service_id == record.pk
    assert prepare_maintenance_work_orders.run()['drafts_created'] == 0
    assert AuditLog.objects.filter(tenant=tenant, action='FLEET_MAINTENANCE_WORK_ORDER_COMPLETED').count() == 1

    from .maintenance_availability import maintenance_conflict

    assert (
        maintenance_conflict(
            tenant, truck.pk, datetime.fromisoformat(window['starts_at']), datetime.fromisoformat(window['ends_at'])
        )
        is None
    )


def test_cancelled_booking_releases_availability_and_reopens_same_draft(maintenance_workspace):
    tenant, client, truck, driver, service = maintenance_workspace
    recorded_trip(tenant, truck, driver, 'DUE', 1, 1550)
    assert client.post(URL + '/scan', {}, format='json').data['drafts_created'] == 1
    order = FleetMaintenanceWorkOrder.objects.get(source_service=service)
    path = f'{URL}/{order.pk}'
    window = booking_window()
    assert client.post(path + '/approve', window, format='json').status_code == HTTPStatus.OK
    response = client.post(path + '/cancel', {'reason': 'Workshop appointment cancelled'}, format='json')
    assert response.data['status'] == 'CANCELLED'
    assert client.post(URL + '/scan', {}, format='json').data['drafts_created'] == 0
    reopened = client.post(path + '/reopen', {'reason': 'Rebook the same reminder'}, format='json')
    assert reopened.data['status'] == 'DRAFT' and reopened.data['starts_at'] is None
    other = Tenant.objects.create(name='Other workspace', workspace_key='other-service')
    other_owner = User.objects.create_user(username='other-service-owner', email='other-service@example.test')
    Membership.objects.create(tenant=other, user=other_owner, role='OWNER')
    outsider = APIClient(HTTP_X_WORKSPACE=other.workspace_key)
    outsider.force_authenticate(other_owner)
    assert outsider.get(URL).data['count'] == 0
    assert outsider.post(path + '/approve', window, format='json').status_code == HTTPStatus.NOT_FOUND
