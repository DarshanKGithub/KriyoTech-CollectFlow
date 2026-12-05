"""
General Ledger Admin
"""

from django.contrib import admin
from django.utils.html import format_html

from .models import Account, AccountBalance, FiscalPeriod, JournalEntry, JournalEntryLine


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'account_type', 'sub_type', 'branch', 'is_active', 'is_system', 'level']
    list_filter = ['account_type', 'sub_type', 'is_active', 'is_system', 'branch', 'tenant']
    search_fields = ['code', 'name', 'description']
    readonly_fields = ['id', 'level', 'created_at', 'updated_at', 'created_by']
    autocomplete_fields = ['parent']
    ordering = ['tenant', 'branch', 'code']
    list_select_related = ['parent', 'branch', 'tenant', 'created_by']

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('parent', 'branch', 'tenant', 'created_by')


class JournalEntryLineInline(admin.TabularInline):
    model = JournalEntryLine
    extra = 0
    readonly_fields = ['id', 'net_amount', 'created_at', 'updated_at']
    autocomplete_fields = ['account']
    fields = [
        'line_number',
        'account',
        'description',
        'debit',
        'credit',
        'cost_center',
        'project',
        'department',
        'is_reconciled',
    ]
    ordering = ['line_number']


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = [
        'entry_number',
        'date',
        'status',
        'branch',
        'total_debit',
        'total_credit',
        'is_balanced_display',
        'created_by',
        'posted_by',
        'created_at',
    ]
    list_filter = ['status', 'source', 'branch', 'tenant', 'period', 'fiscal_year']
    search_fields = ['entry_number', 'reference', 'description']
    readonly_fields = [
        'id',
        'entry_number',
        'total_debit',
        'total_credit',
        'created_at',
        'updated_at',
        'created_by',
        'posted_by',
        'posted_at',
    ]
    autocomplete_fields = ['original_entry']
    inlines = [JournalEntryLineInline]
    ordering = ['-date', '-entry_number']
    list_select_related = ['branch', 'tenant', 'created_by', 'posted_by']
    date_hierarchy = 'date'

    def is_balanced_display(self, obj):
        is_balanced = obj.is_balanced()
        color = 'green' if is_balanced else 'red'
        return format_html('<span style="color: {};">{}</span>', color, '✓ Balanced' if is_balanced else '✗ Unbalanced')

    is_balanced_display.short_description = 'Balanced'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('branch', 'tenant', 'created_by', 'posted_by')


@admin.register(JournalEntryLine)
class JournalEntryLineAdmin(admin.ModelAdmin):
    list_display = ['journal_entry', 'line_number', 'account', 'debit', 'credit', 'net_amount', 'is_reconciled']
    list_filter = ['is_reconciled', 'journal_entry__status', 'journal_entry__branch', 'account__account_type', 'tenant']
    search_fields = ['journal_entry__entry_number', 'account__code', 'account__name', 'description']
    readonly_fields = ['id', 'net_amount', 'created_at', 'updated_at']
    autocomplete_fields = ['journal_entry', 'account']
    ordering = ['journal_entry', 'line_number']
    list_select_related = ['journal_entry', 'account', 'tenant']


@admin.register(AccountBalance)
class AccountBalanceAdmin(admin.ModelAdmin):
    list_display = [
        'account',
        'branch',
        'period_type',
        'period_start',
        'period_end',
        'closing_balance',
        'closing_balance_side',
        'is_finalized',
    ]
    list_filter = ['period_type', 'is_finalized', 'branch', 'tenant']
    search_fields = ['account__code', 'account__name']
    readonly_fields = ['id', 'created_at', 'updated_at', 'finalized_at', 'finalized_by']
    autocomplete_fields = ['account']
    ordering = ['-period_start', 'account__code']
    list_select_related = ['account', 'branch', 'tenant', 'finalized_by']


@admin.register(FiscalPeriod)
class FiscalPeriodAdmin(admin.ModelAdmin):
    list_display = [
        'name',
        'branch',
        'period_start',
        'period_end',
        'fiscal_year',
        'quarter',
        'month',
        'status',
        'closed_by',
        'closed_at',
    ]
    list_filter = ['status', 'fiscal_year', 'quarter', 'month', 'branch', 'tenant']
    search_fields = ['name']
    readonly_fields = ['id', 'created_at', 'updated_at', 'closed_at', 'closed_by']
    autocomplete_fields = []
    ordering = ['-period_start']
    list_select_related = ['branch', 'tenant', 'closed_by']

    actions = ['close_periods', 'lock_periods', 'reopen_periods']

    def close_periods(self, request, queryset):
        for period in queryset.filter(status=FiscalPeriod.Status.OPEN):
            period.close(request.user)
        self.message_user(request, f'Closed {queryset.count()} period(s).')

    close_periods.short_description = 'Close selected periods'

    def lock_periods(self, request, queryset):
        for period in queryset.filter(status=FiscalPeriod.Status.CLOSED):
            period.lock()
        self.message_user(request, f'Locked {queryset.count()} period(s).')

    lock_periods.short_description = 'Lock selected periods'

    def reopen_periods(self, request, queryset):
        for period in queryset.filter(status=FiscalPeriod.Status.CLOSED):
            period.reopen()
        self.message_user(request, f'Reopened {queryset.count()} period(s).')

    reopen_periods.short_description = 'Reopen selected periods'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('branch', 'tenant', 'closed_by')
