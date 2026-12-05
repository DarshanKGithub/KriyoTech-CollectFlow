from datetime import timedelta
from http import HTTPStatus
from uuid import uuid4

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import BranchMembership, Membership, User
from audit.models import AuditLog
from fleet.models import FleetCustomer, FleetDriver, FleetTripStop, FleetVehicle, TransportOrder
from tenants.models import Branch, Tenant

from .models import Lead, Quotation

BASE = '/api/v1/commercial'


def workspace_client(tenant, role, branch=None):
    identifier = str(uuid4())
    user = User.objects.create_user(username=identifier, email=f'{identifier}@example.test')
    membership = Membership.objects.create(user=user, tenant=tenant, role=role, branch_scope_enabled=branch is not None)
    if branch:
        BranchMembership.objects.create(membership=membership, branch=branch)
    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(user=user)
    return client


def quote_terms(**overrides):
    return {
        'title': 'Weekly dispatch',
        'valid_until': (timezone.localdate() + timedelta(days=3)).isoformat(),
        'lines': [
            {'description': 'Dispatch', 'quantity': '1.005', 'unit_price': '10.00'},
            {'description': 'Handling', 'quantity': '0.125', 'unit_price': '2.00'},
        ],
        **overrides,
    }


@pytest.mark.django_db
def test_pipeline_and_quotation_lifecycle():
    tenant = Tenant.objects.create(name='Commercial test', workspace_key='commercial-test')
    client = workspace_client(tenant, Membership.Role.FLEET)
    lead = client.post(f'{BASE}/leads', {'title': 'Coastal service', 'company_name': 'Harbour & Co'}, format='json')
    assert lead.status_code == HTTPStatus.CREATED, lead.data
    lead_url = f'{BASE}/leads/{lead.data["id"]}'
    assert client.patch(lead_url, {'stage': 'QUALIFIED'}, format='json').status_code == HTTPStatus.OK
    pipeline = client.get(f'{BASE}/leads', {'search': 'Harbour', 'stage': 'QUALIFIED'})
    assert pipeline.data['stage_counts'] == {'QUALIFIED': 1}
    assert pipeline.data['count'] == 1

    terms = quote_terms(lead=lead.data['id'], request_id=str(uuid4()))
    quote = client.post(f'{BASE}/quotations', terms, format='json')
    assert quote.status_code == HTTPStatus.CREATED, quote.data
    assert quote.data['total'] == '10.30'
    assert quote.data['status'] == 'DRAFT'
    assert client.get(lead_url).data['stage'] == 'PROPOSAL'
    replay = client.post(f'{BASE}/quotations', terms, format='json')
    assert replay.status_code == HTTPStatus.OK and replay.data['id'] == quote.data['id']

    quote_url = f'{BASE}/quotations/{quote.data["id"]}'
    assert (
        client.patch(quote_url, quote_terms(terms='Payment due in 30 days'), format='json').status_code == HTTPStatus.OK
    )
    pdf = client.get(f'{quote_url}/pdf')
    assert pdf.status_code == HTTPStatus.OK and b''.join(pdf.streaming_content).startswith(b'%PDF')
    transitions = f'{quote_url}/status'
    assert client.post(transitions, {'status': 'ACCEPTED'}, format='json').status_code == HTTPStatus.BAD_REQUEST
    assert client.post(transitions, {'status': 'SENT'}, format='json').data['sent_at']
    assert client.patch(quote_url, quote_terms(), format='json').status_code == HTTPStatus.BAD_REQUEST
    accepted = client.post(transitions, {'status': 'ACCEPTED'}, format='json')
    assert accepted.status_code == HTTPStatus.OK and accepted.data['decided_at']
    assert client.get(lead_url).data['stage'] == 'WON'
    assert client.patch(lead_url, {'stage': 'LOST'}, format='json').status_code == HTTPStatus.BAD_REQUEST
    assert (
        AuditLog.objects.filter(tenant=tenant, object_id=quote.data['id'], action='COMMERCIAL_QUOTATION_STATUS').count()
        == 2
    )


@pytest.mark.django_db
def test_access_scope_and_expiry():
    tenant = Tenant.objects.create(name='Commercial branches', workspace_key='commercial-branches')
    foreign = Tenant.objects.create(name='Other company', workspace_key='other-company')
    main = tenant.branches.get(is_default=True)
    other = Branch.objects.create(tenant=tenant, name='Other depot', code='other')
    visible = Lead.objects.create(tenant=tenant, branch=main, title='Visible lead', company_name='Visible company')
    hidden = Lead.objects.create(tenant=tenant, branch=other, title='Hidden lead', company_name='Hidden company')
    expired = Quotation.objects.create(
        lead=visible,
        title='Expired quote',
        company_name=visible.company_name,
        reference='QT-EXPIRED',
        status=Quotation.Status.SENT,
        valid_until=timezone.localdate() - timedelta(days=1),
    )
    client = workspace_client(tenant, Membership.Role.FINANCE, main)
    assert client.get(f'{BASE}/leads').data['count'] == 1
    assert client.get(f'{BASE}/leads', HTTP_X_BRANCH=str(other.pk)).status_code == HTTPStatus.FORBIDDEN
    assert (
        client.post(f'{BASE}/quotations', quote_terms(lead=hidden.pk), format='json').status_code
        == HTTPStatus.NOT_FOUND
    )
    assert client.get(f'{BASE}/quotations', {'status': 'EXPIRED'}).data['results'][0]['status'] == 'EXPIRED'
    quote_url = f'{BASE}/quotations/{expired.pk}'
    assert (
        client.post(f'{quote_url}/status', {'status': 'ACCEPTED'}, format='json').status_code == HTTPStatus.BAD_REQUEST
    )
    foreign_client = workspace_client(foreign, Membership.Role.OWNER)
    assert foreign_client.get(f'{quote_url}/pdf').status_code == HTTPStatus.NOT_FOUND
    auditor = workspace_client(tenant, Membership.Role.AUDITOR)
    assert auditor.get(quote_url).status_code == HTTPStatus.OK
    assert (
        auditor.post(f'{quote_url}/status', {'status': 'CANCELLED'}, format='json').status_code == HTTPStatus.FORBIDDEN
    )


@pytest.mark.django_db
def test_accepted_quote_creates_one_order_and_tracks_dispatch_milestones():
    tenant = Tenant.objects.create(name='Quote dispatch', workspace_key='quote-dispatch')
    branch = Branch.objects.create(tenant=tenant, name='Coastal depot', code='coastal')
    client = workspace_client(tenant, Membership.Role.OWNER, branch)
    client.credentials(HTTP_X_WORKSPACE=tenant.workspace_key, HTTP_X_BRANCH=str(branch.pk))
    lead = Lead.objects.create(tenant=tenant, branch=branch, title='Coastal freight', company_name='Harbour Logistics')
    quote = client.post(f'{BASE}/quotations', quote_terms(lead=lead.pk), format='json')
    assert quote.status_code == HTTPStatus.CREATED, quote.data
    quote_path = f'{BASE}/quotations/{quote.data["id"]}'
    order_path = quote_path + '/order'
    details = {'create_customer': True, 'origin': 'Mumbai', 'destination': 'Pune', 'agreed_amount': '999.00'}
    assert client.post(order_path, details, format='json').status_code == HTTPStatus.BAD_REQUEST
    for status in ('SENT', 'ACCEPTED'):
        response = client.post(quote_path + '/status', {'status': status}, format='json')
        assert response.status_code == HTTPStatus.OK, response.data

    response = client.post(order_path, details, format='json')
    assert response.status_code == HTTPStatus.CREATED, response.data
    order = TransportOrder.objects.get(pk=response.data['id'])
    assert response.data['status'] == 'OPEN'
    assert response.data['agreed_amount'] == quote.data['total']
    assert response.data['quotation_reference'] == quote.data['reference']
    assert order.branch_id == branch.pk == order.customer.branch_id
    assert order.customer.name == lead.company_name
    duplicate = client.post(order_path, {}, format='json')
    assert duplicate.status_code == HTTPStatus.OK and duplicate.data['id'] == response.data['id']
    assert FleetCustomer.objects.filter(tenant=tenant).count() == 1

    main = tenant.branches.get(is_default=True)
    other_branch = workspace_client(tenant, Membership.Role.FLEET, main)
    assert other_branch.post(order_path, details, format='json').status_code == HTTPStatus.NOT_FOUND
    assert other_branch.get('/api/v1/fleet/orders').data == []
    assert other_branch.get('/api/v1/fleet/customers').data == []

    vehicle = FleetVehicle.objects.create(
        tenant=tenant, branch=branch, registration_number='QUOTE01', normalized_registration='QUOTE01'
    )
    driver = FleetDriver.objects.create(tenant=tenant, branch=branch, name='Dispatch driver')
    trip = client.post(
        '/api/v1/fleet/trips',
        {
            'trip_number': 'TRIP-QUOTE',
            'transport_order_id': str(order.pk),
            'vehicle_id': str(vehicle.pk),
            'driver_id': str(driver.pk),
        },
        format='json',
    )
    assert trip.status_code == HTTPStatus.CREATED, trip.data
    trip_id = trip.data['id']
    trip_path = f'/api/v1/fleet/trips/{trip_id}'

    def assert_status(expected):
        listing = client.get('/api/v1/fleet/orders', {'status': expected})
        assert listing.status_code == HTTPStatus.OK, listing.data
        assert [(row['id'], row['status']) for row in listing.data] == [(str(order.pk), expected)]

    assert_status('ASSIGNED')
    started = client.post(trip_path + '/start', {}, format='json')
    assert started.status_code == HTTPStatus.OK, started.data
    pickup, delivery = FleetTripStop.objects.filter(trip_id=trip_id).order_by('sequence')
    for stop, action, expected in [
        (pickup, 'arrive', 'LOADING'),
        (pickup, 'complete', 'IN_TRANSIT'),
        (delivery, 'arrive', 'IN_TRANSIT'),
        (delivery, 'complete', 'DELIVERED'),
    ]:
        update = client.post(f'{trip_path}/stops/{stop.pk}/{action}', {}, format='json')
        assert update.status_code == HTTPStatus.OK, update.data
        assert_status(expected)
    linked = client.get(quote_path).data['transport_order']
    assert linked['id'] == order.pk and linked['status'] == 'DELIVERED'
