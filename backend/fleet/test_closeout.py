from decimal import Decimal
from http import HTTPStatus

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Membership, User
from audit.models import AuditLog
from tenants.models import Tenant

from .models import (
    FleetCustomer,
    FleetDriver,
    FleetFollowUp,
    FleetTrip,
    FleetTripManifestItem,
    FleetVehicle,
    TransportInvoice,
    TransportOrder,
    TripDeliveryProof,
    TripExpenseLine,
)
from .tasks import prepare_pending_transport_drafts


@pytest.fixture
def delivery(db):
    tenant = Tenant.objects.create(name='Closeout', workspace_key='closeout')
    owner = User.objects.create_user(username='closeout-owner', email='closeout-owner@example.test')
    Membership.objects.create(tenant=tenant, user=owner, role=Membership.Role.OWNER)
    driver_user = User.objects.create_user(username='closeout-driver', email='closeout-driver@example.test')
    Membership.objects.create(tenant=tenant, user=driver_user, role=Membership.Role.DRIVER)
    driver = FleetDriver.objects.create(tenant=tenant, name='Driver', user=driver_user)
    vehicle = FleetVehicle.objects.create(
        tenant=tenant, registration_number='KA01CC1001', normalized_registration='KA01CC1001'
    )
    customer = FleetCustomer.objects.create(tenant=tenant, name='Freight customer')
    order = TransportOrder.objects.create(
        tenant=tenant,
        customer=customer,
        order_number='ORDER-100',
        origin='A',
        destination='B',
        status=TransportOrder.Status.DELIVERED,
    )
    trip = FleetTrip.objects.create(
        tenant=tenant,
        driver=driver,
        vehicle=vehicle,
        transport_order=order,
        trip_number='TRIP-100',
        status=FleetTrip.Status.APPROVED,
        delivery_at=timezone.now(),
    )
    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(owner)
    return tenant, trip, order, client, driver_user


def test_correction_and_scheduled_retry_after_receipt_review(delivery):
    tenant, trip, order, client, _ = delivery
    path = f'/api/v1/fleet/ready-to-bill/{trip.pk}/correction'
    hold = FleetFollowUp.objects.create(
        tenant=tenant, trip=trip, category='MISSING_RECEIPT', description='Fuel receipt missing'
    )
    TripExpenseLine.objects.create(
        tenant=tenant, trip=trip, amount=Decimal('350.00'), status='APPROVED', description='Diesel', category='FUEL'
    )
    assert (
        client.post(
            path, {'receiver_name': 'Receiver', 'reason': 'From the signed delivery sheet'}, format='json'
        ).status_code
        == HTTPStatus.OK
    )
    result = client.post(
        path, {'order_id': str(order.pk), 'agreed_amount': '1200.00', 'reason': 'Confirmed on booking'}, format='json'
    )
    assert result.status_code == HTTPStatus.OK, result.data
    assert 'receipt' in result.data['orders'][0]['reason']
    assert not TransportInvoice.objects.filter(order=order).exists()
    assert prepare_pending_transport_drafts.run()['drafts_created'] == 0
    hold.status = FleetFollowUp.Status.RESOLVED
    hold.save(update_fields=['status'])
    assert prepare_pending_transport_drafts.run()['drafts_created'] == 1
    assert prepare_pending_transport_drafts.run()['drafts_created'] == 0
    invoice = TransportInvoice.objects.get(order=order)
    assert invoice.status == 'DRAFT'
    assert invoice.amount == Decimal('1200.00')
    row = client.get('/api/v1/fleet/ready-to-bill?q=Freight').data['results']['trips'][0]
    assert row['estimated_margin'] == '850.00'
    assert AuditLog.objects.filter(tenant=tenant, action='FLEET_CLOSEOUT_CORRECTED').count() == 2
    blocked = client.post(
        path, {'order_id': str(order.pk), 'agreed_amount': '1300.00', 'reason': 'Changed'}, format='json'
    )
    assert blocked.status_code == HTTPStatus.CONFLICT


def test_split_shipment_and_workspace_permissions(delivery):
    tenant, trip, order, client, driver_user = delivery
    trip.delivery_signature_name = 'Receiver'
    trip.save(update_fields=['delivery_signature_name'])
    order.agreed_amount = Decimal('1200.00')
    order.save(update_fields=['agreed_amount'])
    other_trip = FleetTrip.objects.create(
        tenant=tenant,
        vehicle=trip.vehicle,
        driver=trip.driver,
        trip_number='SPLIT',
        status=FleetTrip.Status.APPROVED,
        delivery_at=trip.delivery_at,
        delivery_signature_name='Receiver',
    )
    FleetTripManifestItem.objects.create(tenant=tenant, trip=other_trip, order=order, status='DELIVERED')
    path = f'/api/v1/fleet/ready-to-bill/{trip.pk}/prepare'
    result = client.post(path, {}, format='json')
    assert 'split' in result.data['orders'][0]['reason'].lower()
    assert not TransportInvoice.objects.filter(order=order).exists()
    client.force_authenticate(driver_user)
    assert client.get('/api/v1/fleet/ready-to-bill').status_code == HTTPStatus.FORBIDDEN
    assert client.post(path, {}, format='json').status_code == HTTPStatus.FORBIDDEN

    another = Tenant.objects.create(name='Another workspace', workspace_key='another-closeout')
    owner = User.objects.create_user(username='another-closeout-owner', email='another-closeout@example.test')
    Membership.objects.create(tenant=another, user=owner, role=Membership.Role.OWNER)
    outsider = APIClient(HTTP_X_WORKSPACE=another.workspace_key)
    outsider.force_authenticate(owner)
    assert outsider.get('/api/v1/fleet/ready-to-bill').data['count'] == 0
    assert outsider.post(path, {}, format='json').status_code == HTTPStatus.NOT_FOUND


def test_approval_requires_delivery_exception_note_and_issue_rechecks_holds(delivery):
    tenant, trip, order, client, _ = delivery
    trip.status = FleetTrip.Status.SUBMITTED
    trip.delivery_signature_name = 'Receiver'
    trip.save(update_fields=['status', 'delivery_signature_name'])
    order.agreed_amount = Decimal('1200.00')
    order.save(update_fields=['agreed_amount'])
    TripDeliveryProof.objects.create(
        trip=trip, receiver_name='Receiver', damage='Crushed carton', photo_count=0, pdf=b'proof'
    )
    approval = f'/api/v1/fleet/trips/{trip.pk}/approve'
    assert client.post(approval, {}, format='json').status_code == HTTPStatus.BAD_REQUEST
    assert not TransportInvoice.objects.filter(order=order).exists()
    approved = client.post(approval, {'note': 'Customer accepted delivery at the agreed rate.'}, format='json')
    assert approved.status_code == HTTPStatus.OK, approved.data
    invoice = TransportInvoice.objects.get(order=order)
    hold = FleetFollowUp.objects.create(
        tenant=tenant, trip=trip, category='BUDGET_VARIANCE', description='Check corrected diesel receipt'
    )
    issue = f'/api/v1/fleet/customer-invoices/{invoice.pk}/issue'
    assert client.post(issue, {}, format='json').status_code == HTTPStatus.CONFLICT
    correction = f'/api/v1/fleet/ready-to-bill/{trip.pk}/correction'
    resolved = client.post(
        correction,
        {'followup_id': str(hold.pk), 'followup_action': 'resolve', 'reason': 'Checked against the original receipt.'},
        format='json',
    )
    assert resolved.status_code == HTTPStatus.OK, resolved.data
    hold.refresh_from_db()
    assert hold.status == FleetFollowUp.Status.RESOLVED
    assert TransportInvoice.objects.filter(order=order).count() == 1
    assert client.post(issue, {}, format='json').status_code == HTTPStatus.OK
