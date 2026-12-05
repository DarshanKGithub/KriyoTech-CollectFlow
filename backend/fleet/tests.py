from datetime import date
from http import HTTPStatus

import pytest
from rest_framework.test import APIClient

from accounts.models import Membership, User
from tenants.models import Tenant

from .models import DriverSalaryPayment, DriverSalaryRecord, FleetCustomer, FleetDriver, FleetTrip, FleetVehicle


@pytest.mark.django_db
@pytest.mark.parametrize('use_contract', [False, True])
def test_transport_booking_to_customer_payment_record(use_contract):
    tenant = Tenant.objects.create(name='Shipment test', workspace_key='shipment-test')
    owner = User.objects.create_user(username='shipment-owner', email='shipment-owner@example.test')
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER')
    reviewer = User.objects.create_user(username='shipment-reviewer', email='shipment-reviewer@example.test')
    Membership.objects.create(tenant=tenant, user=reviewer, role='APPROVER')
    customer = FleetCustomer.objects.create(tenant=tenant, name='Test customer')
    driver = FleetDriver.objects.create(tenant=tenant, name='Test driver')
    truck = FleetVehicle.objects.create(
        tenant=tenant, registration_number='KA01AA9823', normalized_registration='KA01AA9823'
    )
    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(user=owner)

    def post(path, payload, expected):
        response = client.post('/api/v1/fleet/' + path, payload, format='json')
        assert response.status_code == expected, response.data
        return response.data

    order = post(
        'orders',
        {
            'customer_id': str(customer.id),
            'order_number': 'E2E-BOOKING',
            'origin': 'Hub A',
            'destination': 'Hub B',
            'agreed_amount': '1200.00',
        },
        201,
    )
    if use_contract:
        from django.utils import timezone

        contract = post(
            'ar/contracts',
            {
                'customer': str(customer.id),
                'reference': 'QA-RATE-1',
                'starts_on': timezone.localdate().isoformat(),
                'freight_rate': '1200.00',
                'payment_days': 15,
            },
            201,
        )
        service_rate = post(
            f'ar/contracts/{contract["id"]}/rates',
            {
                'code': 'handling',
                'name': 'Handling',
                'unit': 'pallet',
                'unit_rate': '50.00',
            },
            201,
        )
    trip = post(
        'trips',
        {
            'trip_number': 'E2E-TRIP',
            'transport_order_id': order['id'],
            'vehicle_id': str(truck.id),
            'driver_id': str(driver.id),
        },
        201,
    )
    path = f'trips/{trip["id"]}'
    if use_contract:
        service = client.put(
            f'/api/v1/fleet/ar/{path}/services',
            {
                'order_id': order['id'],
                'rate_id': service_rate['id'],
                'quantity': '2',
            },
            format='json',
        )
        assert service.status_code == HTTPStatus.CREATED, service.data
    post(path + '/start', {'odometer_start': '1000'}, 200)
    pickup, delivery = trip['stops']
    for stop in (pickup, delivery):
        stop_path = f'{path}/stops/{stop["id"]}'
        post(stop_path + '/arrive', {}, 200)
        post(stop_path + '/complete', {}, 200)
    post(path + '/complete', {'odometer_end': '1100', 'delivery_signature_name': 'Test receiver'}, 200)
    from .models import TransportInvoice

    assert not TransportInvoice.objects.filter(tenant=tenant).exists()
    queue = client.get('/api/v1/fleet/ready-to-bill').data['results']['trips']
    assert queue[0]['state'] == 'MISSING'
    post(path + '/submit', {}, 200)
    client.force_authenticate(user=reviewer)
    post(path + '/approve', {}, 200)
    client.force_authenticate(user=owner)
    invoices = client.get('/api/v1/fleet/customer-invoices').data
    assert len(invoices) == 1
    invoice = invoices[0]
    assert invoice['status'] == 'DRAFT'
    if use_contract:
        assert invoice['billing_snapshot']['contract_reference'] == 'QA-RATE-1'
        assert [line['amount'] for line in invoice['billing_snapshot']['lines']] == ['1200.00', '100.00']
    else:
        assert invoice['billing_snapshot']['rate_source'] == 'AGREED_ORDER'
        assert invoice['amount'] == '1200.00'
    assert client.get('/api/v1/fleet/ready-to-bill').data['results']['trips'][0]['state'] == 'REVIEW'
    post(f'ready-to-bill/{trip["id"]}/prepare', {}, 200)
    post(f'ar/orders/{order["id"]}/draft', {}, 409)
    assert TransportInvoice.objects.filter(tenant=tenant).count() == 1
    invoice_path = f'customer-invoices/{invoice["id"]}'
    post(invoice_path + '/issue', {}, 200)
    assert client.get('/api/v1/fleet/ready-to-bill').data['results']['trips'][0]['state'] == 'INVOICED'
    payment = {'amount': '1300.00' if use_contract else '1200.00', 'reference': 'TEST-COLLECTION'}
    if use_contract:
        from settlements.models import SourceAccount

        account = SourceAccount.objects.create(
            tenant=tenant,
            scope='TENANT',
            kind='BANK',
            provider='BANK',
            name='Demo receiving account',
            external_reference='DEMO-AR',
            currency='INR',
        )
        options = client.get('/api/v1/fleet/customer-invoices/collection-accounts')
        assert options.status_code == HTTPStatus.OK
        assert [str(row['id']) for row in options.data] == [str(account.pk)]
        payment.update(source_account_id=str(account.pk), currency='INR', method='BANK')
    paid = post(invoice_path + '/collections', payment, 201)
    if use_contract:
        assert paid['collections'][0]['source_account'] == str(account.pk)
        assert paid['collections'][0]['currency'] == 'INR'
    assert paid['status'] == 'PAID'
    assert paid['outstanding_amount'] == '0.00'
    assert paid['order']['id'] == order['id']


@pytest.mark.django_db
def test_driver_trip_completion_to_salary_settlement_uses_separate_roles():
    tenant = Tenant.objects.create(name='Fleet workflow', workspace_key='fleet-workflow')
    driver_user = User.objects.create_user(
        username='driver@fleet.test', email='driver@fleet.test', password='example-pass'
    )
    fleet_user = User.objects.create_user(username='ops@fleet.test', email='ops@fleet.test', password='example-pass')
    approver = User.objects.create_user(
        username='approver@fleet.test', email='approver@fleet.test', password='example-pass'
    )
    finance = User.objects.create_user(
        username='finance@fleet.test', email='finance@fleet.test', password='example-pass'
    )
    Membership.objects.create(tenant=tenant, user=driver_user, role='DRIVER')
    Membership.objects.create(tenant=tenant, user=fleet_user, role='FLEET')
    Membership.objects.create(tenant=tenant, user=approver, role='APPROVER')
    Membership.objects.create(tenant=tenant, user=finance, role='FINANCE')
    driver = FleetDriver.objects.create(tenant=tenant, name='Trip Driver', user=driver_user)
    vehicle = FleetVehicle.objects.create(
        tenant=tenant, registration_number='KA01AA1234', normalized_registration='KA01AA1234'
    )
    trip = FleetTrip.objects.create(
        tenant=tenant, trip_number='TRIP-E2E-1', driver=driver, vehicle=vehicle, created_by=fleet_user
    )

    driver_client = APIClient()
    driver_client.force_authenticate(user=driver_user)
    for action, payload in (
        ('start', {'odometer_start': '1000'}),
        ('load', {}),
        ('complete', {'odometer_end': '1125', 'delivery_signature_name': 'Customer Receiver'}),
        ('submit', {}),
    ):
        response = driver_client.post(
            f'/api/v1/fleet/trips/{trip.id}/{action}', payload, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
        )
        assert response.status_code == HTTPStatus.OK, response.data
    trip.refresh_from_db()
    assert trip.status == FleetTrip.Status.SUBMITTED and trip.odometer_end == 1125

    approver_client = APIClient()
    approver_client.force_authenticate(user=approver)
    approved = approver_client.post(
        f'/api/v1/fleet/trips/{trip.id}/approve', {}, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
    )
    assert approved.status_code == HTTPStatus.OK, approved.data
    assert approved.data['status'] == FleetTrip.Status.APPROVED

    fleet_client = APIClient()
    fleet_client.force_authenticate(user=fleet_user)
    created = fleet_client.post(
        '/api/v1/fleet/driver-salaries',
        {
            'driver_id': str(driver.id),
            'period_start': date.today().replace(day=1).isoformat(),
            'salary_amount': '1250.00',
        },
        format='json',
        HTTP_X_WORKSPACE=tenant.workspace_key,
    )
    assert created.status_code == HTTPStatus.CREATED, created.data
    salary_id = created.data['id']
    submitted = fleet_client.post(
        f'/api/v1/fleet/driver-salaries/{salary_id}/submit', {}, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
    )
    assert submitted.status_code == HTTPStatus.OK, submitted.data
    salary_approved = approver_client.post(
        f'/api/v1/fleet/driver-salaries/{salary_id}/approve', {}, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
    )
    assert salary_approved.status_code == HTTPStatus.OK, salary_approved.data

    finance_client = APIClient()
    finance_client.force_authenticate(user=finance)
    paid = finance_client.post(
        f'/api/v1/fleet/driver-salaries/{salary_id}/payments',
        {'amount': '1250.00', 'payment_reference': 'BANK-E2E-1'},
        format='json',
        HTTP_X_WORKSPACE=tenant.workspace_key,
    )
    assert paid.status_code == HTTPStatus.CREATED, paid.data
    assert paid.data['status'] == DriverSalaryRecord.Status.PAID
    assert DriverSalaryPayment.objects.filter(tenant=tenant, salary_record_id=salary_id).count() == 1
