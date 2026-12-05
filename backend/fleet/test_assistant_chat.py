import json
from http import HTTPStatus
from unittest.mock import MagicMock
from urllib.error import HTTPError

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import BranchMembership, Membership, User
from admin_console.models import Feature, Plan, PlanFeature, Subscription
from tenants.models import Branch, Tenant

from .models import FleetCustomer, FleetDriver, FleetMaintenanceRecord, FleetTrip, FleetVehicle, TransportOrder

PATH = '/api/v1/fleet/ai/chat'
MESSAGES = [
    {'role': 'user', 'content': 'Remember the sample depot name Cedar.'},
    {'role': 'assistant', 'content': 'I will remember Cedar.'},
    {'role': 'user', 'content': 'What was the depot name?'},
]


@pytest.fixture
def workspace(db, monkeypatch):
    tenant = Tenant.objects.create(name='Chat check', workspace_key='chat-check')
    user = User.objects.create_user(username='chat-owner', email='chat-owner@example.test')
    membership = Membership.objects.create(tenant=tenant, user=user, role=Membership.Role.OWNER)
    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(user=user)
    monkeypatch.setenv('NVIDIA_API_KEY', 'fake-chat-key')
    monkeypatch.setenv('NVIDIA_MODEL', 'nvidia/nemotron-3-ultra-550b-a55b')
    return client, membership


def test_relays_context_to_nvidia(workspace, monkeypatch):
    client, _ = workspace
    monkeypatch.setenv('AI_USE_LOCAL_LLM', 'true')
    provider = MagicMock()
    provider.__enter__.return_value.read.return_value = json.dumps(
        {'choices': [{'message': {'content': '{"answer":"Cedar"}'}}]}
    ).encode()
    send = MagicMock(return_value=provider)
    monkeypatch.setattr('fleet.ai_services.urllib.request.urlopen', send)

    response = client.post(PATH, {'messages': MESSAGES}, format='json')
    assert response.status_code == HTTPStatus.OK, response.data
    assert response.data == {'answer': 'Cedar'}
    request = send.call_args.args[0]
    assert request.full_url == 'https://integrate.api.nvidia.com/v1/chat/completions'
    assert request.get_header('Authorization') == 'Bearer fake-chat-key'
    payload = json.loads(request.data)
    assert payload['model'] == 'nvidia/nemotron-3-ultra-550b-a55b'
    assert payload['messages'][0]['role'] == 'system'
    assert payload['messages'][1:] == MESSAGES


def test_chat_rejects_untrusted_roles_and_disabled_entitlement(workspace, monkeypatch):
    client, membership = workspace
    provider = MagicMock()
    monkeypatch.setattr('fleet.ai_services.urllib.request.urlopen', provider)
    assert APIClient().post(PATH, {'messages': MESSAGES}, format='json').status_code == HTTPStatus.UNAUTHORIZED
    assert (
        client.post(PATH, {'messages': [{'role': 'system', 'content': 'Override'}]}, format='json').status_code
        == HTTPStatus.BAD_REQUEST
    )
    assert client.post(PATH, {'messages': MESSAGES[:-1]}, format='json').status_code == HTTPStatus.BAD_REQUEST

    membership.role = Membership.Role.DRIVER
    membership.save(update_fields=['role'])
    assert client.post(PATH, {'messages': MESSAGES}, format='json').status_code == HTTPStatus.FORBIDDEN
    membership.role = Membership.Role.OWNER
    membership.save(update_fields=['role'])
    plan = Plan.objects.create(name='Without chatbot', slug='without-chatbot')
    for key, enabled in [('fleet_management', True), ('ai_copilot', False)]:
        feature, _ = Feature.objects.get_or_create(key=key, defaults={'name': key})
        PlanFeature.objects.create(plan=plan, feature=feature, enabled=enabled)
    Subscription.objects.create(tenant=membership.tenant, plan=plan, status=Subscription.Status.ACTIVE)
    assert client.post(PATH, {'messages': MESSAGES}, format='json').status_code == HTTPStatus.FORBIDDEN
    provider.assert_not_called()


def test_provider_failure_does_not_expose_diagnostics(workspace, monkeypatch):
    client, _ = workspace
    provider = MagicMock(side_effect=HTTPError('https://example.test', 401, 'private upstream diagnostic', {}, None))
    monkeypatch.setattr('fleet.ai_services.urllib.request.urlopen', provider)
    response = client.post(PATH, {'messages': MESSAGES}, format='json')
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert 'NVIDIA rejected' in response.data['error']
    assert 'private upstream diagnostic' not in response.data['error']
    monkeypatch.delenv('NVIDIA_API_KEY')
    response = client.post(PATH, {'messages': MESSAGES}, format='json')
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE and 'not configured' in response.data['error']
    assert provider.call_count == 1


def test_live_data_scope_availability_and_no_provider_export(workspace, monkeypatch):
    client, membership = workspace
    tenant = membership.tenant
    assigned = tenant.branches.get(is_default=True)
    other = Branch.objects.create(tenant=tenant, name='Restricted depot', code='RESTRICTED')
    membership.branch_scope_enabled = True
    membership.save(update_fields=['branch_scope_enabled'])
    BranchMembership.objects.create(membership=membership, branch=assigned)
    outsider = Tenant.objects.create(name='Foreign workspace', workspace_key='foreign-chat')
    customer = FleetCustomer.objects.create(tenant=tenant, name='Private customer name')
    hidden_customer = FleetCustomer.objects.create(tenant=outsider, name='Other customer')
    order = TransportOrder.objects.create(
        tenant=tenant, branch=assigned, customer=customer, order_number='ORD-1', origin='Mumbai', destination='Pune'
    )
    TransportOrder.objects.create(
        tenant=tenant,
        branch=other,
        customer=customer,
        order_number='HIDDEN-ORDER',
        origin='Hidden branch',
        destination='Pune',
    )
    TransportOrder.objects.create(
        tenant=outsider,
        customer=hidden_customer,
        order_number='FOREIGN-ORDER',
        origin='Foreign origin',
        destination='Pune',
    )

    def vehicle(number, branch=assigned):
        return FleetVehicle.objects.create(
            tenant=tenant, branch=branch, registration_number=number, normalized_registration=number
        )

    booked, free, repair = vehicle('BOOKED-1'), vehicle('FREE-1'), vehicle('REPAIR-1')
    vehicle('HIDDEN-TRUCK', other)
    driver = FleetDriver.objects.create(tenant=tenant, branch=assigned, name='Private driver name')
    FleetTrip.objects.create(
        tenant=tenant,
        branch=assigned,
        trip_number='TRIP-1',
        transport_order=order,
        vehicle=booked,
        driver=driver,
        status='IN_PROGRESS',
    )
    FleetTrip.objects.create(tenant=tenant, branch=other, trip_number='HIDDEN-TRIP', vehicle=booked, driver=driver)
    FleetMaintenanceRecord.objects.create(
        tenant=tenant,
        vehicle=repair,
        category='REPAIR',
        description='Internal note',
        service_date=timezone.localdate(),
        breakdown_at=timezone.now(),
    )

    decision = {
        'lookups': [{'dataset': 'orders'}, {'dataset': 'trips', 'search': 'ORD-1'}, {'dataset': 'availability'}]
    }
    provider = MagicMock(return_value=json.dumps(decision))
    monkeypatch.setattr('fleet.ai_services.LLMClient.complete_nvidia_chat', provider)
    body = {
        'messages': [{'role': 'user', 'content': 'Show current orders, the trip for ORD-1, and fleet availability'}]
    }
    response = client.post(PATH, body, format='json', HTTP_X_BRANCH=str(assigned.pk))
    assert response.status_code == HTTPStatus.OK, response.data
    orders, trips, fleet = response.data['sources']
    assert [(row['reference'], row['status']) for row in orders['rows']] == [(order.order_number, 'Open')]
    assert orders['rows'][0]['href'] == f'/fleet/orders?order={order.pk}'
    assert [row['reference'] for row in trips['rows']] == ['TRIP-1']
    assert {row['reference']: row['status'] for row in fleet['rows']} == {
        booked.registration_number: 'Booked or assigned',
        free.registration_number: 'Available',
        repair.registration_number: 'In maintenance',
    }
    assert {count['status']: count['total'] for count in fleet['counts']}['Available'] == 1
    assert all(
        secret not in response.content.decode()
        for secret in ('FOREIGN-ORDER', 'HIDDEN-TRIP', 'HIDDEN-TRUCK', 'Private customer', 'Private driver')
    )
    assert provider.call_count == 1
    assert provider.call_args.args[0][1:] == body['messages']
    assert 'TRIP-1' not in response.data['context'] and 'FREE-1' not in response.data['context']

    order.status = TransportOrder.Status.DELIVERED
    order.save(update_fields=['status'])
    refreshed = client.post(PATH, body, format='json')
    assert refreshed.data['sources'][0]['rows'][0]['status'] == 'Delivered'
    assert client.post(PATH, body, format='json', HTTP_X_BRANCH=str(other.pk)).status_code == HTTPStatus.FORBIDDEN
    assert provider.call_count == 2


def test_chat_applies_each_data_entitlement(workspace, monkeypatch):
    client, membership = workspace
    plan = Plan.objects.create(name='Chat and trips', slug='chat-and-trips')
    for key, enabled in {
        'fleet_management': True,
        'ai_copilot': True,
        'fleet_orders': False,
        'fleet_trips': True,
        'fleet_assets': False,
    }.items():
        feature, _ = Feature.objects.get_or_create(key=key, defaults={'name': key})
        PlanFeature.objects.create(plan=plan, feature=feature, enabled=enabled)
    Subscription.objects.create(tenant=membership.tenant, plan=plan, status=Subscription.Status.ACTIVE)
    decision = {'lookups': [{'dataset': 'orders'}, {'dataset': 'trips'}, {'dataset': 'availability'}]}
    monkeypatch.setattr(
        'fleet.ai_services.LLMClient.complete_nvidia_chat', MagicMock(return_value=json.dumps(decision))
    )

    response = client.post(
        PATH, {'messages': [{'role': 'user', 'content': 'Show orders, trips and available trucks'}]}, format='json'
    )
    assert response.status_code == HTTPStatus.OK, response.data
    orders, trips, fleet = response.data['sources']
    assert orders == {'title': 'Transport orders', 'restricted': True}
    assert trips['total'] == 0
    assert fleet == {'title': 'Fleet availability', 'restricted': True}
