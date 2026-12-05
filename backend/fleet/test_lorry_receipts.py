from datetime import date
from decimal import Decimal
from http import HTTPStatus

import pytest
from rest_framework.test import APIClient

from accounts.models import Membership, User
from audit.models import AuditLog
from tenants.models import Tenant

from .models import FleetCustomer, FleetDriver, FleetTrip, FleetVehicle, LorryReceipt, TransportOrder


@pytest.mark.django_db
def test_lorry_receipt_issue_assigns_tenant_scoped_numbers_and_links_trip():
    tenant = Tenant.objects.create(name='LR Workspace', workspace_key='lr-workspace')
    user = User.objects.create_user(username='fleet@lr.test', email='fleet@lr.test', password='example-pass')
    Membership.objects.create(tenant=tenant, user=user, role=Membership.Role.FLEET)
    customer = FleetCustomer.objects.create(tenant=tenant, name='Northwind Foods')
    order = TransportOrder.objects.create(
        tenant=tenant,
        customer=customer,
        order_number='ORDER-100',
        origin='Pune',
        destination='Mumbai',
        cargo_description='Packaged foods',
        agreed_amount='18500.00',
    )
    driver = FleetDriver.objects.create(tenant=tenant, name='Asha Driver')
    vehicle = FleetVehicle.objects.create(
        tenant=tenant, registration_number='MH12AB1234', normalized_registration='MH12AB1234'
    )
    trip = FleetTrip.objects.create(
        tenant=tenant, trip_number='TRIP-100', transport_order=order, driver=driver, vehicle=vehicle
    )

    client = APIClient()
    client.force_authenticate(user=user)
    client.credentials(HTTP_X_WORKSPACE=tenant.workspace_key)
    payload = {
        'order_id': str(order.id),
        'lr_date': date.today().isoformat(),
        'consignor_name': 'Northwind Pune',
        'consignee_name': 'Northwind Mumbai',
        'goods_description': 'Packaged foods',
        'package_count': 20,
        'weight_kg': '740.500',
        'freight_amount': '18500.00',
        'payment_type': 'TO_BE_BILLED',
    }
    first = client.post('/api/v1/fleet/lorry-receipts', payload, format='json')
    second = client.post('/api/v1/fleet/lorry-receipts', payload, format='json')

    assert first.status_code == HTTPStatus.CREATED, first.data
    assert second.status_code == HTTPStatus.CREATED, second.data
    assert first.data['lr_number'].startswith(f'LR-{date.today().year}-')
    assert second.data['lr_number'] != first.data['lr_number']
    assert first.data['trip_number'] == trip.trip_number
    assert first.data['vehicle'] == vehicle.registration_number
    assert LorryReceipt.objects.filter(tenant=tenant).count() == 2
    assert AuditLog.objects.filter(tenant=tenant, action='LORRY_RECEIPT_ISSUED').count() == 2


@pytest.mark.django_db
def test_lorry_receipt_rejects_cross_tenant_order_and_driver_cannot_issue():
    tenant = Tenant.objects.create(name='LR Workspace A', workspace_key='lr-workspace-a')
    other = Tenant.objects.create(name='LR Workspace B', workspace_key='lr-workspace-b')
    owner = User.objects.create_user(username='owner@lr.test', email='owner@lr.test', password='example-pass')
    driver = User.objects.create_user(username='driver@lr.test', email='driver@lr.test', password='example-pass')
    Membership.objects.create(tenant=tenant, user=owner, role=Membership.Role.OWNER)
    Membership.objects.create(tenant=tenant, user=driver, role=Membership.Role.DRIVER)
    customer = FleetCustomer.objects.create(tenant=other, name='Other tenant')
    order = TransportOrder.objects.create(
        tenant=other, customer=customer, order_number='OTHER-1', origin='A', destination='B'
    )
    payload = {
        'order_id': str(order.id),
        'consignor_name': 'A',
        'consignee_name': 'B',
        'goods_description': 'Goods',
        'freight_amount': '100.00',
    }

    owner_client = APIClient()
    owner_client.force_authenticate(user=owner)
    cross_tenant = owner_client.post(
        '/api/v1/fleet/lorry-receipts', payload, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
    )
    assert cross_tenant.status_code == HTTPStatus.BAD_REQUEST
    assert not LorryReceipt.objects.exists()

    driver_client = APIClient()
    driver_client.force_authenticate(user=driver)
    denied = driver_client.post(
        '/api/v1/fleet/lorry-receipts', payload, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
    )
    assert denied.status_code == HTTPStatus.FORBIDDEN


@pytest.mark.django_db
def test_lorry_receipt_cancellation_requires_reason_and_is_audited():
    tenant = Tenant.objects.create(name='LR Workspace', workspace_key='lr-cancel')
    user = User.objects.create_user(
        username='owner@lr-cancel.test', email='owner@lr-cancel.test', password='example-pass'
    )
    Membership.objects.create(tenant=tenant, user=user, role=Membership.Role.OWNER)
    customer = FleetCustomer.objects.create(tenant=tenant, name='Customer')
    order = TransportOrder.objects.create(
        tenant=tenant, customer=customer, order_number='ORDER-C', origin='A', destination='B'
    )
    client = APIClient()
    client.force_authenticate(user=user)
    issued = client.post(
        '/api/v1/fleet/lorry-receipts',
        {
            'order_id': str(order.id),
            'consignor_name': 'A',
            'consignee_name': 'B',
            'goods_description': 'Parts',
            'freight_amount': '0',
            'payment_type': 'PAID',
        },
        format='json',
        HTTP_X_WORKSPACE=tenant.workspace_key,
    )
    assert issued.status_code == HTTPStatus.CREATED, issued.data

    url = f'/api/v1/fleet/lorry-receipts/{issued.data["id"]}/cancel'
    invalid = client.post(url, {'reason': 'no'}, format='json', HTTP_X_WORKSPACE=tenant.workspace_key)
    assert invalid.status_code == HTTPStatus.BAD_REQUEST
    cancelled = client.post(
        url, {'reason': 'Order was entered twice'}, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
    )
    assert cancelled.status_code == HTTPStatus.OK, cancelled.data
    assert cancelled.data['status'] == LorryReceipt.Status.CANCELLED
    assert AuditLog.objects.filter(tenant=tenant, action='LORRY_RECEIPT_CANCELLED').count() == 1


@pytest.mark.django_db
def test_lorry_receipt_pdf_download():
    tenant = Tenant.objects.create(name='FastTrack Logistics', workspace_key='fasttrack')
    user = User.objects.create_user(
        username='owner@fasttrack.test', email='owner@fasttrack.test', password='example-pass'
    )
    Membership.objects.create(tenant=tenant, user=user, role=Membership.Role.OWNER)
    customer = FleetCustomer.objects.create(tenant=tenant, name='Alpha Manufacturing')
    order = TransportOrder.objects.create(
        tenant=tenant, customer=customer, order_number='ORD-PDF-1', origin='Mumbai', destination='Delhi'
    )
    driver = FleetDriver.objects.create(tenant=tenant, name='Ramesh Driver')
    vehicle = FleetVehicle.objects.create(
        tenant=tenant, registration_number='MH04XY9999', normalized_registration='MH04XY9999'
    )
    trip = FleetTrip.objects.create(
        tenant=tenant, trip_number='TRIP-PDF-1', transport_order=order, driver=driver, vehicle=vehicle
    )

    client = APIClient()
    client.force_authenticate(user=user)
    payload = {
        'order_id': str(order.id),
        'consignor_name': 'Alpha Factory Mumbai',
        'consignor_address': 'Plot 12, MIDC, Andheri East, Mumbai - 400093',
        'consignee_name': 'Beta Warehouse Delhi',
        'consignee_address': 'Shed 4, Okhla Phase 2, New Delhi - 110020',
        'goods_description': 'Precision Industrial Bearings (50 Cartons)',
        'package_count': 50,
        'weight_kg': '1250.000',
        'freight_amount': '45000.00',
        'payment_type': 'TO_BE_BILLED',
        'eway_bill_number': 'EWB-998877665544',
        'invoice_reference': 'INV-2026-0891',
        'delivery_instructions': 'Verify seal number SL-8812 before unloading.',
    }
    create_res = client.post(
        '/api/v1/fleet/lorry-receipts', payload, format='json', HTTP_X_WORKSPACE=tenant.workspace_key
    )
    assert create_res.status_code == HTTPStatus.CREATED, create_res.data
    lr_id = create_res.data['id']

    # Download PDF
    pdf_res = client.get(f'/api/v1/fleet/lorry-receipts/{lr_id}/pdf', HTTP_X_WORKSPACE=tenant.workspace_key)
    assert pdf_res.status_code == HTTPStatus.OK
    assert pdf_res['Content-Type'] == 'application/pdf'
    assert 'attachment; filename=' in pdf_res['Content-Disposition']
    assert pdf_res.content.startswith(b'%PDF-')


@pytest.mark.django_db
def test_pod_verification_workflow():
    from .models import TripDeliveryProof

    tenant = Tenant.objects.create(name='POD Test Logistics', workspace_key='pod-test')
    owner = User.objects.create_user(username='owner@pod.test', email='owner@pod.test', password='example-pass')
    Membership.objects.create(tenant=tenant, user=owner, role=Membership.Role.OWNER)

    customer = FleetCustomer.objects.create(tenant=tenant, name='Test Customer')
    order = TransportOrder.objects.create(
        tenant=tenant, customer=customer, order_number='ORD-POD-1', origin='A', destination='B'
    )
    driver = FleetDriver.objects.create(tenant=tenant, name='Driver John')
    vehicle = FleetVehicle.objects.create(
        tenant=tenant, registration_number='DL01AA1111', normalized_registration='DL01AA1111'
    )
    trip = FleetTrip.objects.create(
        tenant=tenant, trip_number='TRIP-POD-1', transport_order=order, driver=driver, vehicle=vehicle
    )

    proof = TripDeliveryProof.objects.create(
        trip=trip,
        receiver_name='Store Keeper',
        shortage='2 boxes missing',
        damage='1 box broken',
        photo_count=1,
        pdf=b'%PDF-sample-proof',
        captured_by=owner,
    )
    assert proof.verification_status == TripDeliveryProof.VerificationStatus.PENDING

    client = APIClient()
    client.force_authenticate(user=owner)

    # 1. Reject first with notes and damage claim
    verify_url = f'/api/v1/fleet/trips/{trip.id}/pod/verify'
    reject_res = client.post(
        verify_url,
        {
            'status': 'REJECTED',
            'notes': 'Receiver signature unclear and shortage claim needs debit note.',
            'shortage_claim_amount': '1500.00',
            'damage_claim_amount': '500.00',
        },
        format='json',
        HTTP_X_WORKSPACE=tenant.workspace_key,
    )
    assert reject_res.status_code == HTTPStatus.OK, reject_res.data
    assert reject_res.data['verification_status'] == 'REJECTED'
    assert reject_res.data['shortage_claim_amount'] == '1500.00'
    assert reject_res.data['damage_claim_amount'] == '500.00'
    assert AuditLog.objects.filter(tenant=tenant, action='POD_REJECTED').count() == 1

    # 2. Get status
    status_res = client.get(verify_url, HTTP_X_WORKSPACE=tenant.workspace_key)
    assert status_res.status_code == HTTPStatus.OK
    assert status_res.data['verification_status'] == 'REJECTED'
    assert status_res.data['shortage_claim_amount'] == '1500.00'

    # 3. Approve after investigation
    approve_res = client.post(
        verify_url,
        {
            'status': 'APPROVED',
            'notes': 'Claim settled with consignee. Approved for billing.',
            'shortage_claim_amount': '1500.00',
            'damage_claim_amount': '500.00',
        },
        format='json',
        HTTP_X_WORKSPACE=tenant.workspace_key,
    )
    assert approve_res.status_code == HTTPStatus.OK
    assert approve_res.data['verification_status'] == 'APPROVED'
    assert AuditLog.objects.filter(tenant=tenant, action='POD_APPROVED').count() == 1


@pytest.mark.django_db
def test_eway_bill_generation_not_configured():
    from unittest.mock import patch

    tenant = Tenant.objects.create(name='EWB Workspace 1', workspace_key='ewb-ws-1')
    user = User.objects.create_user(username='owner1@ewb.test', email='owner1@ewb.test', password='example-pass')
    Membership.objects.create(tenant=tenant, user=user, role=Membership.Role.OWNER)
    customer = FleetCustomer.objects.create(tenant=tenant, name='Test Customer')
    order = TransportOrder.objects.create(
        tenant=tenant, customer=customer, order_number='ORD-EWB-1', origin='A', destination='B'
    )
    receipt = LorryReceipt.objects.create(
        tenant=tenant,
        order=order,
        lr_number='LR-EWB-TEST-1',
        lr_date=date.today(),
        customer_name='Test Customer',
        origin='A',
        destination='B',
        consignor_name='Consignor A',
        consignee_name='Consignee B',
        goods_description='General Goods',
        freight_amount=Decimal('50000.00'),
        weight_kg=Decimal('1200.00'),
    )

    client = APIClient()
    client.force_authenticate(user=user)
    client.credentials(HTTP_X_WORKSPACE=tenant.workspace_key)
    url = f'/api/v1/fleet/lorry-receipts/{receipt.id}/generate-eway-bill'

    # With no env credentials set, it should return not_configured gracefully without erroring
    nic_keys = {
        'EWAY_NIC_USERNAME': '',
        'EWAY_NIC_PASSWORD': '',
        'EWAY_NIC_GSTIN': '',
        'EWAY_NIC_CLIENT_ID': '',
        'EWAY_NIC_CLIENT_SECRET': '',
    }
    with patch.dict('os.environ', nic_keys):
        res = client.post(url)
        assert res.status_code == HTTPStatus.OK
        assert res.data['status'] == 'not_configured'
        assert 'not configured' in res.data['message'].lower()


@pytest.mark.django_db
def test_eway_bill_generation_mock_success():
    from unittest.mock import patch

    tenant = Tenant.objects.create(name='EWB Workspace 2', workspace_key='ewb-ws-2')
    user = User.objects.create_user(username='owner2@ewb.test', email='owner2@ewb.test', password='example-pass')
    Membership.objects.create(tenant=tenant, user=user, role=Membership.Role.OWNER)
    customer = FleetCustomer.objects.create(tenant=tenant, name='Test Customer 2')
    order = TransportOrder.objects.create(
        tenant=tenant, customer=customer, order_number='ORD-EWB-2', origin='Delhi', destination='Jaipur'
    )
    driver = FleetDriver.objects.create(tenant=tenant, name='Driver 2')
    vehicle = FleetVehicle.objects.create(
        tenant=tenant, registration_number='DL01AA2222', normalized_registration='DL01AA2222'
    )
    trip = FleetTrip.objects.create(
        tenant=tenant, trip_number='TRIP-EWB-2', transport_order=order, driver=driver, vehicle=vehicle
    )
    receipt = LorryReceipt.objects.create(
        tenant=tenant,
        order=order,
        trip=trip,
        lr_number='LR-EWB-TEST-2',
        lr_date=date.today(),
        customer_name='Test Customer 2',
        origin='Delhi',
        destination='Jaipur',
        consignor_name='Consignor Delhi',
        consignee_name='Consignee Jaipur',
        goods_description='General Goods',
        freight_amount=Decimal('75000.00'),
        weight_kg=Decimal('2500.00'),
    )

    client = APIClient()
    client.force_authenticate(user=user)
    client.credentials(HTTP_X_WORKSPACE=tenant.workspace_key)
    url = f'/api/v1/fleet/lorry-receipts/{receipt.id}/generate-eway-bill'

    env_vars = {
        'EWAY_NIC_USERNAME': 'test_user',
        'EWAY_NIC_PASSWORD': 'test_password',
        'EWAY_NIC_GSTIN': '07AAAAA0000A1Z5',
        'EWAY_NIC_CLIENT_ID': 'test_client',
        'EWAY_NIC_CLIENT_SECRET': 'test_secret',
    }

    def mock_post_json(post_url, payload, headers):
        if 'authenticate' in post_url:
            return {'status': '1', 'authToken': 'mock_token_12345'}
        return {'status': '1', 'ewayBillNo': '121098765432'}

    with patch.dict('os.environ', env_vars), patch('fleet.eway_bill._post_json', side_effect=mock_post_json):
        res = client.post(url)
        assert res.status_code == HTTPStatus.OK, res.data
        assert res.data['status'] == 'ok'
        assert res.data['eway_bill_number'] == '121098765432'

        receipt.refresh_from_db()
        assert receipt.eway_bill_number == '121098765432'
        assert AuditLog.objects.filter(tenant=tenant, action='LORRY_RECEIPT_EWAY_BILL_GENERATED').count() == 1
