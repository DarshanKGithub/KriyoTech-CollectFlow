"""
General Ledger Module

This module provides a complete double-entry bookkeeping system with:
- Chart of Accounts
- Journal Entries (with lines)
- Trial Balance
- Profit & Loss Statement
- Balance Sheet
- Cash Flow Statement
- Account reconciliation
"""

import uuid
from decimal import Decimal
from django.db import models
from django.db.models import Sum, Q
from django.utils import timezone
from django.core.exceptions import ValidationError

from tenants.models import Tenant, Branch
from accounts.models import User


class AccountType(models.TextChoices):
    ASSET = "ASSET", "Asset"
    LIABILITY = "LIABILITY", "Liability"
    EQUITY = "EQUITY", "Equity"
    REVENUE = "REVENUE", "Revenue"
    EXPENSE = "EXPENSE", "Expense"
    COGS = "COGS", "Cost of Goods Sold"


class AccountSubType(models.TextChoices):
    # Asset sub-types
    CURRENT_ASSET = "CURRENT_ASSET", "Current Asset"
    FIXED_ASSET = "FIXED_ASSET", "Fixed Asset"
    INTANGIBLE_ASSET = "INTANGIBLE_ASSET", "Intangible Asset"
    
    # Liability sub-types
    CURRENT_LIABILITY = "CURRENT_LIABILITY", "Current Liability"
    LONG_TERM_LIABILITY = "LONG_TERM_LIABILITY", "Long-term Liability"
    
    # Equity sub-types
    OWNER_EQUITY = "OWNER_EQUITY", "Owner's Equity"
    RETAINED_EARNINGS = "RETAINED_EARNINGS", "Retained Earnings"
    
    # Revenue sub-types
    OPERATING_REVENUE = "OPERATING_REVENUE", "Operating Revenue"
    NON_OPERATING_REVENUE = "NON_OPERATING_REVENUE", "Non-operating Revenue"
    
    # Expense sub-types
    OPERATING_EXPENSE = "OPERATING_EXPENSE", "Operating Expense"
    NON_OPERATING_EXPENSE = "NON_OPERATING_EXPENSE", "Non-operating Expense"
    DEPRECIATION = "DEPRECIATION", "Depreciation & Amortization"


class Account(models.Model):
    """Chart of Accounts - Core ledger accounts"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ledger_accounts")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="ledger_accounts")
    
    # Account identification
    code = models.CharField(max_length=20)  # e.g., "1000", "4000", "5000"
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    
    # Account classification
    account_type = models.CharField(max_length=20, choices=AccountType.choices)
    sub_type = models.CharField(max_length=30, choices=AccountSubType.choices, blank=True)
    
    # Hierarchy
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    level = models.PositiveSmallIntegerField(default=1)  # 1=top level, 2=sub-account, etc.
    
    # Behavior
    is_active = models.BooleanField(default=True)
    is_system = models.BooleanField(default=False)  # System accounts cannot be deleted
    allow_manual_entry = models.BooleanField(default=True)
    
    # Normal balance side
    normal_balance = models.CharField(
        max_length=6,
        choices=[("DEBIT", "Debit"), ("CREDIT", "Credit")],
        help_text="Normal balance side for this account type"
    )
    
    # Tax/GST
    gst_applicable = models.BooleanField(default=False)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Opening balance (for migration)
    opening_balance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    opening_balance_date = models.DateField(null=True, blank=True)
    opening_balance_side = models.CharField(
        max_length=6,
        choices=[("DEBIT", "Debit"), ("CREDIT", "Credit")],
        default="DEBIT"
    )
    
    # Metadata
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_accounts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "code"], name="uniq_tenant_branch_account_code"),
            models.CheckConstraint(condition=~Q(parent=models.F("id")), name="account_no_self_parent"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "account_type", "code"]),
            models.Index(fields=["tenant", "branch", "parent"]),
            models.Index(fields=["tenant", "branch", "is_active"]),
        ]
        ordering = ["tenant", "branch", "code"]
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def clean(self):
        if self.parent:
            if self.parent.tenant_id != self.tenant_id:
                raise ValidationError("Parent account must belong to the same tenant.")
            if self.parent.branch_id != self.branch_id:
                raise ValidationError("Parent account must belong to the same branch.")
            self.level = self.parent.level + 1
    
    def save(self, *args, **kwargs):
        # Set normal balance based on account type
        if not self.normal_balance:
            debit_types = {AccountType.ASSET, AccountType.EXPENSE, AccountType.COGS}
            self.normal_balance = "DEBIT" if self.account_type in debit_types else "CREDIT"
        super().save(*args, **kwargs)
    
    @property
    def balance(self):
        """Get current balance of this account"""
        from .services import get_account_balance
        return get_account_balance(self)
    
    @property
    def full_code(self):
        """Get full hierarchical code"""
        if self.parent:
            return f"{self.parent.full_code}.{self.code}"
        return self.code
    
    def get_children(self):
        return self.children.filter(is_active=True).order_by("code")
    
    def get_descendants(self):
        """Get all descendant accounts recursively"""
        descendants = []
        for child in self.get_children():
            descendants.append(child)
            descendants.extend(child.get_descendants())
        return descendants


class JournalEntry(models.Model):
    """Journal Entry - Header for a double-entry transaction"""
    
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        POSTED = "POSTED", "Posted"
        REVERSED = "REVERSED", "Reversed"
        VOIDED = "VOIDED", "Voided"
    
    class Source(models.TextChoices):
        MANUAL = "MANUAL", "Manual Entry"
        INVOICE = "INVOICE", "From Invoice"
        PAYMENT = "PAYMENT", "From Payment"
        PAYROLL = "PAYROLL", "From Payroll"
        BANK_RECONCILIATION = "BANK_RECONCILIATION", "From Bank Reconciliation"
        ASSET = "ASSET", "From Asset"
        DEPRECIATION = "DEPRECIATION", "Depreciation"
        ACCRUAL = "ACCRUAL", "Accrual"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"
        OPENING_BALANCE = "OPENING_BALANCE", "Opening Balance"
        IMPORT = "IMPORT", "Imported"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="journal_entries")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="journal_entries")
    
    # Entry identification
    entry_number = models.CharField(max_length=50)  # e.g., "JE-2026-001"
    date = models.DateField()
    reference = models.CharField(max_length=200, blank=True)  # External reference
    description = models.TextField()
    
    # Source tracking
    source = models.CharField(max_length=30, choices=Source.choices, default=Source.MANUAL)
    source_object_type = models.CharField(max_length=100, blank=True)  # e.g., "Invoice", "Payment"
    source_object_id = models.UUIDField(null=True, blank=True)
    
    # Status
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    
    # Totals (cached for performance)
    total_debit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_credit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    
    # Period
    period = models.CharField(max_length=7, db_index=True)  # YYYY-MM
    fiscal_year = models.PositiveSmallIntegerField()
    
    # Approval workflow
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_journal_entries")
    posted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="posted_journal_entries")
    posted_at = models.DateTimeField(null=True, blank=True)
    reversed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="reversed_journal_entries")
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversal_reason = models.TextField(blank=True)
    original_entry = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="reversal_entries")
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "entry_number"], name="uniq_tenant_branch_journal_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "date", "status"]),
            models.Index(fields=["tenant", "branch", "period", "status"]),
            models.Index(fields=["tenant", "branch", "source_object_type", "source_object_id"]),
            models.Index(fields=["tenant", "branch", "created_by", "created_at"]),
        ]
        ordering = ["-date", "-entry_number"]
    
    def __str__(self):
        return f"{self.entry_number} - {self.date} - {self.description[:50]}"
    
    def clean(self):
        if self.status == self.Status.POSTED:
            if self.total_debit != self.total_credit:
                raise ValidationError("Posted journal entries must have equal debits and credits.")
            if not self.lines.exists():
                raise ValidationError("Posted journal entries must have at least one line.")
            # Check each line has either debit or credit (not both, not neither)
            for line in self.lines.all():
                if (line.debit and line.credit) or (not line.debit and not line.credit):
                    raise ValidationError(f"Line {line.line_number}: Must have either debit or credit amount, not both or neither.")
    
    def is_balanced(self):
        return self.total_debit == self.total_credit
    
    def post(self, user):
        """Post the journal entry"""
        if self.status != self.Status.DRAFT:
            raise ValidationError("Only draft entries can be posted.")
        self.clean()
        self.status = self.Status.POSTED
        self.posted_by = user
        self.posted_at = timezone.now()
        self.save(update_fields=["status", "posted_by", "posted_at", "updated_at"])
        
        # Update account balances (handled by signals or services)
        from .services import update_account_balances_for_entry
        update_account_balances_for_entry(self)
    
    def reverse(self, user, reason):
        """Create a reversing entry"""
        if self.status != self.Status.POSTED:
            raise ValidationError("Only posted entries can be reversed.")
        
        from .services import create_reversing_entry
        return create_reversing_entry(self, user, reason)
    
    def recalculate_totals(self):
        """Recalculate debit/credit totals from lines"""
        aggregates = self.lines.aggregate(
            total_debit=Sum("debit"),
            total_credit=Sum("credit")
        )
        self.total_debit = aggregates["total_debit"] or Decimal("0")
        self.total_credit = aggregates["total_credit"] or Decimal("0")
        self.save(update_fields=["total_debit", "total_credit", "updated_at"])


class JournalEntryLine(models.Model):
    """Journal Entry Line - Individual debit/credit in a journal entry"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="journal_entry_lines")
    journal_entry = models.ForeignKey(JournalEntry, related_name="lines", on_delete=models.CASCADE)
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="journal_lines")
    
    line_number = models.PositiveIntegerField()
    description = models.CharField(max_length=500, blank=True)
    
    # Amounts (one must be zero)
    debit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    
    # Optional dimensions for reporting
    cost_center = models.CharField(max_length=50, blank=True)
    project = models.CharField(max_length=50, blank=True)
    department = models.CharField(max_length=50, blank=True)
    
    # Reconciliation
    is_reconciled = models.BooleanField(default=False)
    reconciled_at = models.DateTimeField(null=True, blank=True)
    reconciled_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["journal_entry", "line_number"], name="uniq_journal_line_number"),
            models.CheckConstraint(
                condition=(
                    (models.Q(debit__gt=0, credit=0) | models.Q(debit=0, credit__gt=0))
                ),
                name="journal_line_one_sided"
            ),
            models.CheckConstraint(
                condition=models.Q(debit__gte=0, credit__gte=0),
                name="journal_line_nonnegative"
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "account", "journal_entry"]),
            models.Index(fields=["tenant", "account", "is_reconciled"]),
            models.Index(fields=["tenant", "journal_entry", "line_number"]),
        ]
        ordering = ["journal_entry", "line_number"]
    
    def __str__(self):
        side = "Dr" if self.debit else "Cr"
        amount = self.debit or self.credit
        return f"{self.account.code} - {side} {amount}"
    
    @property
    def net_amount(self):
        """Get signed amount (positive for debit, negative for credit)"""
        return self.debit - self.credit


class AccountBalance(models.Model):
    """Cached account balances for reporting performance"""
    
    class PeriodType(models.TextChoices):
        DAILY = "DAILY", "Daily"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        YEARLY = "YEARLY", "Yearly"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="account_balances")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="account_balances")
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="balances")
    
    period_type = models.CharField(max_length=12, choices=PeriodType.choices, default=PeriodType.MONTHLY)
    period_start = models.DateField()
    period_end = models.DateField()
    
    opening_balance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    opening_balance_side = models.CharField(max_length=6, choices=[("DEBIT", "Debit"), ("CREDIT", "Credit")], default="DEBIT")
    
    period_debit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    period_credit = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    
    closing_balance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    closing_balance_side = models.CharField(max_length=6, choices=[("DEBIT", "Debit"), ("CREDIT", "Credit")], default="DEBIT")
    
    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "branch", "account", "period_type", "period_start"],
                name="uniq_account_balance_period"
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "period_type", "period_start", "period_end"]),
            models.Index(fields=["tenant", "branch", "account", "period_start"]),
        ]
    
    def __str__(self):
        return f"{self.account.code} - {self.period_start} to {self.period_end}: {self.closing_balance}"


class FiscalPeriod(models.Model):
    """Fiscal periods for closing and reporting"""
    
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"
        LOCKED = "LOCKED", "Locked"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fiscal_periods")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fiscal_periods")
    
    name = models.CharField(max_length=50)  # e.g., "FY2026-Q1", "2026-01"
    period_start = models.DateField()
    period_end = models.DateField()
    fiscal_year = models.PositiveSmallIntegerField()
    quarter = models.PositiveSmallIntegerField(null=True, blank=True)  # 1-4
    month = models.PositiveSmallIntegerField(null=True, blank=True)  # 1-12
    
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    
    closed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="closed_fiscal_periods")
    closed_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "name"], name="uniq_fiscal_period_name"),
            models.CheckConstraint(condition=models.Q(period_end__gte=models.F("period_start")), name="fiscal_period_valid_dates"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "fiscal_year", "period_start"]),
            models.Index(fields=["tenant", "branch", "status"]),
        ]
        ordering = ["-period_start"]
    
    def __str__(self):
        return f"{self.name} ({self.period_start} - {self.period_end})"
    
    def close(self, user):
        if self.status != self.Status.OPEN:
            raise ValidationError("Only open periods can be closed.")
        self.status = self.Status.CLOSED
        self.closed_by = user
        self.closed_at = timezone.now()
        self.save(update_fields=["status", "closed_by", "closed_at", "updated_at"])
        
        # Finalize account balances for this period
        from .services import finalize_period_balances
        finalize_period_balances(self)
    
    def lock(self):
        if self.status != self.Status.CLOSED:
            raise ValidationError("Only closed periods can be locked.")
        self.status = self.Status.LOCKED
        self.save(update_fields=["status", "updated_at"])
    
    def reopen(self):
        if self.status != self.Status.CLOSED:
            raise ValidationError("Only closed periods can be reopened.")
        self.status = self.Status.OPEN
        self.closed_by = None
        self.closed_at = None
        self.save(update_fields=["status", "closed_by", "closed_at", "updated_at"])