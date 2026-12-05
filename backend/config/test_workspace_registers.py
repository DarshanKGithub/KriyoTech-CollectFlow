from datetime import date
from decimal import Decimal
from http import HTTPStatus

import pytest
from rest_framework.test import APIClient

from accounts.models import BranchMembership, Membership, User
from inventory.models import StockBalance, StockItem
from ledger.models import JournalEntry
from tenants.models import Branch, Tenant


@pytest.mark.django_db
def test_warehouse_search_and_balances_respect_tenant_and_branch_scope():
    tenant = Tenant.objects.create(name='Warehouse test', workspace_key='warehouse-test')
    other_tenant = Tenant.objects.create(name='Other warehouse', workspace_key='warehouse-other')
    main = tenant.branches.get(is_default=True)
    other = Branch.objects.create(tenant=tenant, name='Other depot', code='other')
    user = User.objects.create_user(username='store-register')
    membership = Membership.objects.create(
        user=user, tenant=tenant, role=Membership.Role.STORE, branch_scope_enabled=True
    )
    BranchMembership.objects.create(membership=membership, branch=main)
    item = StockItem.objects.create(tenant=tenant, branch=main, code='A1', name='Oil filter')
    StockItem.objects.create(tenant=tenant, branch=other, code='B1', name='Air filter')
    StockItem.objects.create(tenant=other_tenant, code='C1', name='Other filter')
    StockBalance.objects.create(tenant=tenant, branch=main, stock_item=item, quantity_on_hand=Decimal('8.25'))
    client = APIClient()
    client.force_authenticate(user=user)

    items = client.get('/api/v1/warehouse/items', {'search': 'filter'}, HTTP_X_WORKSPACE=tenant.workspace_key)
    assert items.status_code == HTTPStatus.OK
    assert [row['code'] for row in items.data['results']] == ['A1']
    balance = client.get(
        '/api/v1/warehouse/balances', HTTP_X_WORKSPACE=tenant.workspace_key, HTTP_X_BRANCH=str(main.id)
    )
    assert balance.status_code == HTTPStatus.OK
    assert balance.data['results'][0]['quantity_available'] == '8.250000'
    assert (
        client.get(
            '/api/v1/warehouse/items', HTTP_X_WORKSPACE=tenant.workspace_key, HTTP_X_BRANCH=str(other.id)
        ).status_code
        == HTTPStatus.FORBIDDEN
    )
    assert (
        client.get('/api/v1/accounting/accounts', HTTP_X_WORKSPACE=tenant.workspace_key).status_code
        == HTTPStatus.FORBIDDEN
    )


@pytest.mark.django_db
def test_accounting_returns_exact_decimal_totals_and_cannot_post():
    tenant = Tenant.objects.create(name='Ledger test', workspace_key='ledger-test')
    user = User.objects.create_user(username='ledger-register')
    Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.FINANCE)
    JournalEntry.objects.create(
        tenant=tenant,
        entry_number='JE-001',
        date=date(2026, 1, 1),
        description='Opening journal',
        period='2026-01',
        fiscal_year=2026,
        total_debit=Decimal('90071992547409.93'),
        total_credit=Decimal('90071992547409.93'),
    )
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get('/api/v1/accounting/journal', HTTP_X_WORKSPACE=tenant.workspace_key)
    assert response.status_code == HTTPStatus.OK
    assert response.data['results'][0]['total_debit'] == '90071992547409.93'
    assert (
        client.post('/api/v1/accounting/journal', {}, format='json', HTTP_X_WORKSPACE=tenant.workspace_key).status_code
        == HTTPStatus.METHOD_NOT_ALLOWED
    )
