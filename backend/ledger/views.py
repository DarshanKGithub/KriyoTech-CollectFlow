"""
General Ledger Views
"""
from decimal import Decimal
from datetime import date
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import HasTenantMembership
from accounts.models import Membership
from tenants.models import Branch
from .models import Account, AccountType, JournalEntry, JournalEntryLine, AccountBalance, FiscalPeriod
from .serializers import (
    AccountSerializer, AccountCreateSerializer,
    JournalEntrySerializer, JournalEntryLineSerializer,
    JournalEntryPostSerializer, JournalEntryReverseSerializer,
    AccountBalanceSerializer, FiscalPeriodSerializer,
    TrialBalanceSerializer, ProfitLossSerializer,
    BalanceSheetSerializer, CashFlowSerializer
)
from .services import (
    get_account_balance, get_account_balance_for_period,
    generate_trial_balance, generate_profit_loss,
    generate_balance_sheet, generate_cash_flow,
    create_journal_entry, create_reversing_entry, finalize_period_balances
)


class AccountViewSet(viewsets.ModelViewSet):
    """ViewSet for Chart of Accounts"""
    permission_classes = [HasTenantMembership]
    serializer_class = AccountSerializer
    queryset = Account.objects.all()
    filterset_fields = {
        "account_type": ["exact", "in"],
        "sub_type": ["exact", "in"],
        "is_active": ["exact"],
        "parent": ["exact", "isnull"],
    }
    ordering_fields = ["code", "name", "account_type", "created_at"]
    ordering = ["code"]
    
    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return AccountCreateSerializer
        return AccountSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tenant"] = self.request.tenant
        context["branch"] = getattr(self.request, "branch", None)
        context["request"] = self.request
        return context
    
    def get_queryset(self):
        queryset = Account.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related("parent", "branch").prefetch_related("children")
    
    def perform_create(self, serializer):
        branch = getattr(self.request, "branch", None)
        if not branch:
            from tenants.models import default_branch_for
            branch = default_branch_for(self.request.tenant.id)
        serializer.save(tenant=self.request.tenant, branch=branch, created_by=self.request.user)
    
    @action(detail=True, methods=["get"])
    def balance(self, request, pk=None):
        """Get account balance as of a specific date"""
        account = self.get_object()
        as_of_date = request.query_params.get("as_of_date")
        if as_of_date:
            from django.utils.dateparse import parse_date
            as_of_date = parse_date(as_of_date)
        balance = get_account_balance(account, as_of_date)
        return Response(balance)
    
    @action(detail=True, methods=["get"])
    def balance_history(self, request, pk=None):
        """Get account balance history for a period"""
        account = self.get_object()
        period_start = request.query_params.get("period_start")
        period_end = request.query_params.get("period_end")
        
        if not period_start or not period_end:
            raise ValidationError("period_start and period_end are required")
        
        from django.utils.dateparse import parse_date
        period_start = parse_date(period_start)
        period_end = parse_date(period_end)
        
        balance = get_account_balance_for_period(account, period_start, period_end)
        return Response(balance)
    
    @action(detail=False, methods=["get"])
    def trial_balance(self, request):
        """Generate trial balance"""
        as_of_date = request.query_params.get("as_of_date")
        branch_id = request.query_params.get("branch_id")
        include_zero = request.query_params.get("include_zero_balances", "false").lower() == "true"
        
        if as_of_date:
            from django.utils.dateparse import parse_date
            as_of_date = parse_date(as_of_date)
        
        branch = None
        if branch_id:
            branch = Branch.objects.filter(tenant=request.tenant, id=branch_id).first()
        
        data = generate_trial_balance(request.tenant, branch, as_of_date, include_zero)
        serializer = TrialBalanceSerializer(data)
        return Response(serializer.data)
    
    @action(detail=False, methods=["get"])
    def profit_loss(self, request):
        """Generate Profit & Loss statement"""
        period_start = request.query_params.get("period_start")
        period_end = request.query_params.get("period_end")
        branch_id = request.query_params.get("branch_id")
        
        if not period_start or not period_end:
            raise ValidationError("period_start and period_end are required")
        
        from django.utils.dateparse import parse_date
        period_start = parse_date(period_start)
        period_end = parse_date(period_end)
        
        branch = None
        if branch_id:
            branch = Branch.objects.filter(tenant=request.tenant, id=branch_id).first()
        
        data = generate_profit_loss(request.tenant, branch, period_start, period_end)
        serializer = ProfitLossSerializer(data)
        return Response(serializer.data)
    
    @action(detail=False, methods=["get"])
    def balance_sheet(self, request):
        """Generate Balance Sheet"""
        as_of_date = request.query_params.get("as_of_date")
        branch_id = request.query_params.get("branch_id")
        
        if as_of_date:
            from django.utils.dateparse import parse_date
            as_of_date = parse_date(as_of_date)
        
        branch = None
        if branch_id:
            branch = Branch.objects.filter(tenant=request.tenant, id=branch_id).first()
        
        data = generate_balance_sheet(request.tenant, branch, as_of_date)
        serializer = BalanceSheetSerializer(data)
        return Response(serializer.data)
    
    @action(detail=False, methods=["get"])
    def cash_flow(self, request):
        """Generate Cash Flow Statement"""
        period_start = request.query_params.get("period_start")
        period_end = request.query_params.get("period_end")
        branch_id = request.query_params.get("branch_id")
        
        if not period_start or not period_end:
            raise ValidationError("period_start and period_end are required")
        
        from django.utils.dateparse import parse_date
        period_start = parse_date(period_start)
        period_end = parse_date(period_end)
        
        branch = None
        if branch_id:
            branch = Branch.objects.filter(tenant=request.tenant, id=branch_id).first()
        
        data = generate_cash_flow(request.tenant, branch, period_start, period_end)
        serializer = CashFlowSerializer(data)
        return Response(serializer.data)


class JournalEntryViewSet(viewsets.ModelViewSet):
    """ViewSet for Journal Entries"""
    permission_classes = [HasTenantMembership]
    serializer_class = JournalEntrySerializer
    queryset = JournalEntry.objects.all()
    filterset_fields = {
        "status": ["exact", "in"],
        "source": ["exact", "in"],
        "date": ["exact", "gte", "lte"],
        "period": ["exact"],
    }
    ordering_fields = ["date", "entry_number", "created_at"]
    ordering = ["-date", "-entry_number"]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tenant"] = self.request.tenant
        context["branch"] = getattr(self.request, "branch", None)
        return context
    
    def get_queryset(self):
        queryset = JournalEntry.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related("branch", "created_by", "posted_by").prefetch_related("lines__account")
    
    def perform_create(self, serializer):
        branch = getattr(self.request, "branch", None)
        if not branch:
            from tenants.models import default_branch_for
            branch = default_branch_for(self.request.tenant.id)
        serializer.save(tenant=self.request.tenant, branch=branch, created_by=self.request.user)
    
    @action(detail=True, methods=["post"])
    def post(self, request, pk=None):
        """Post a draft journal entry"""
        entry = self.get_object()
        
        # Check permissions
        membership = request.membership
        if membership.role not in [Membership.Role.OWNER, Membership.Role.FINANCE]:
            raise PermissionDenied("Only Owner or Finance can post journal entries.")
        
        if entry.status != JournalEntry.Status.DRAFT:
            raise ValidationError("Only draft entries can be posted.")
        
        try:
            with transaction.atomic():
                entry.post(request.user)
        except ValidationError as e:
            raise ValidationError(str(e))
        
        serializer = self.get_serializer(entry)
        return Response(serializer.data)
    
    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        """Reverse a posted journal entry"""
        entry = self.get_object()
        
        # Check permissions
        membership = request.membership
        if membership.role not in [Membership.Role.OWNER, Membership.Role.FINANCE]:
            raise PermissionDenied("Only Owner or Finance can reverse journal entries.")
        
        serializer = JournalEntryReverseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data["reason"]
        
        if entry.status != JournalEntry.Status.POSTED:
            raise ValidationError("Only posted entries can be reversed.")
        
        try:
            with transaction.atomic():
                reversal = create_reversing_entry(entry, request.user, reason)
        except ValidationError as e:
            raise ValidationError(str(e))
        
        serializer = self.get_serializer(reversal)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        """Void a draft journal entry"""
        entry = self.get_object()
        
        if entry.status != JournalEntry.Status.DRAFT:
            raise ValidationError("Only draft entries can be voided.")
        
        entry.status = JournalEntry.Status.VOIDED
        entry.save(update_fields=["status", "updated_at"])
        
        serializer = self.get_serializer(entry)
        return Response(serializer.data)
    
    @action(detail=False, methods=["post"])
    def create_from_template(self, request):
        """Create a journal entry from a template (for recurring entries)"""
        # This would be used for recurring entries like depreciation
        # Implementation depends on specific requirements
        raise ValidationError("Not implemented yet")


class JournalEntryLineViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for Journal Entry Lines (read-only, accessed via parent)"""
    permission_classes = [HasTenantMembership]
    serializer_class = JournalEntryLineSerializer
    queryset = JournalEntryLine.objects.all()
    
    def get_queryset(self):
        queryset = JournalEntryLine.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(journal_entry__branch=branch)
        return queryset.select_related("account", "journal_entry")


class AccountBalanceViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for Account Balances"""
    permission_classes = [HasTenantMembership]
    serializer_class = AccountBalanceSerializer
    queryset = AccountBalance.objects.all()
    filterset_fields = {
        "period_type": ["exact"],
        "period_start": ["exact", "gte", "lte"],
        "period_end": ["exact", "gte", "lte"],
        "is_finalized": ["exact"],
    }
    ordering = ["-period_start", "account__code"]
    
    def get_queryset(self):
        queryset = AccountBalance.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related("account", "branch")


class FiscalPeriodViewSet(viewsets.ModelViewSet):
    """ViewSet for Fiscal Periods"""
    permission_classes = [HasTenantMembership]
    serializer_class = FiscalPeriodSerializer
    queryset = FiscalPeriod.objects.all()
    filterset_fields = {
        "status": ["exact", "in"],
        "fiscal_year": ["exact"],
        "quarter": ["exact"],
        "month": ["exact"],
    }
    ordering = ["-period_start"]
    
    def get_queryset(self):
        queryset = FiscalPeriod.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset
    
    def perform_create(self, serializer):
        branch = getattr(self.request, "branch", None)
        if not branch:
            from tenants.models import default_branch_for
            branch = default_branch_for(self.request.tenant.id)
        serializer.save(tenant=self.request.tenant, branch=branch)
    
    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """Close a fiscal period"""
        period = self.get_object()
        
        # Check permissions
        membership = request.membership
        if membership.role not in [Membership.Role.OWNER, Membership.Role.FINANCE]:
            raise PermissionDenied("Only Owner or Finance can close fiscal periods.")
        
        if period.status != FiscalPeriod.Status.OPEN:
            raise ValidationError("Only open periods can be closed.")
        
        period.close(request.user)
        serializer = self.get_serializer(period)
        return Response(serializer.data)
    
    @action(detail=True, methods=["post"])
    def lock(self, request, pk=None):
        """Lock a closed fiscal period"""
        period = self.get_object()
        
        membership = request.membership
        if membership.role != Membership.Role.OWNER:
            raise PermissionDenied("Only Owner can lock fiscal periods.")
        
        period.lock()
        serializer = self.get_serializer(period)
        return Response(serializer.data)
    
    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        """Reopen a closed fiscal period"""
        period = self.get_object()
        
        membership = request.membership
        if membership.role != Membership.Role.OWNER:
            raise PermissionDenied("Only Owner can reopen fiscal periods.")
        
        period.reopen()
        serializer = self.get_serializer(period)
        return Response(serializer.data)