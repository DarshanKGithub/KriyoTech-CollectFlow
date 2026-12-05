from decimal import Decimal
from uuid import UUID

from django.db.models import Q
from rest_framework.exceptions import ValidationError
from rest_framework.generics import GenericAPIView

from accounts.permissions import HasTenantMembership
from config.branch_scope import apply_branch_filter, get_branch_from_request, validate_branch_access
from inventory.models import StockBalance, StockItem, StockLocation
from ledger.models import Account, JournalEntry


class WorkspaceRegister(GenericAPIView):
    permission_classes = [HasTenantMembership]
    columns = ()
    search_fields = ()

    def get(self, request):
        rows = self.get_queryset().filter(tenant=request.tenant)
        rows = apply_branch_filter(rows, request)
        branch_id = get_branch_from_request(request)
        if branch_id:
            try:
                branch_id = UUID(branch_id)
            except ValueError:
                raise ValidationError({'branch': 'Choose a valid branch.'}) from None
            branch = validate_branch_access(request, branch_id, request.tenant)
            rows = rows.filter(branch=branch)
        search = request.query_params.get('search', '').strip()[:200]
        if search:
            rows = rows.filter(Q(*[(f'{field}__icontains', search) for field in self.search_fields], _connector=Q.OR))
        page = self.paginate_queryset(rows.values('id', *self.columns))
        return self.get_paginated_response(
            [
                {field: str(value) if isinstance(value, Decimal) else value for field, value in row.items()}
                for row in page
            ]
        )


class WarehouseItems(WorkspaceRegister):
    queryset = StockItem.objects.order_by('code', 'id')
    columns = ('code', 'name', 'category', 'is_active')
    search_fields = ('code', 'name')


class WarehouseLocations(WorkspaceRegister):
    queryset = StockLocation.objects.order_by('code', 'id')
    columns = ('code', 'name', 'location_type', 'is_active')
    search_fields = ('code', 'name')


class WarehouseBalances(WorkspaceRegister):
    queryset = StockBalance.objects.order_by('stock_item__code', 'location__code', 'id')
    columns = (
        'stock_item__code',
        'stock_item__name',
        'location__name',
        'quantity_on_hand',
        'quantity_allocated',
        'quantity_available',
    )
    search_fields = ('stock_item__code', 'stock_item__name', 'location__name')

    def get_queryset(self):
        tenant = self.request.tenant
        return (
            super()
            .get_queryset()
            .filter(stock_item__tenant=tenant)
            .filter(Q(location__isnull=True) | Q(location__tenant=tenant))
        )


class AccountingAccounts(WorkspaceRegister):
    queryset = Account.objects.order_by('code', 'id')
    columns = ('code', 'name', 'account_type', 'normal_balance', 'is_active')
    search_fields = ('code', 'name')


class AccountingJournal(WorkspaceRegister):
    queryset = JournalEntry.objects.order_by('-date', '-entry_number', 'id')
    columns = ('entry_number', 'date', 'description', 'status', 'total_debit', 'total_credit')
    search_fields = ('entry_number', 'description', 'reference')
