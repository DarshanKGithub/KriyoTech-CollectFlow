"""
Inventory Admin
"""

from django.contrib import admin
from django.utils import timezone

from .models import StockBalance, StockItem, StockLocation, StockMovement, StockTake, StockTakeLine


@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    list_display = [
        'code',
        'name',
        'category',
        'branch',
        'base_unit',
        'is_active',
        'is_stocked',
        'reorder_level',
        'current_stock_display',
    ]
    list_filter = ['category', 'is_active', 'is_stocked', 'branch', 'tenant']
    search_fields = ['code', 'name', 'part_number', 'oem_number', 'description']
    readonly_fields = ['id', 'created_at', 'updated_at', 'created_by', 'last_purchase_cost', 'last_purchase_date']
    autocomplete_fields = []
    ordering = ['tenant', 'branch', 'code']
    list_select_related = ['branch', 'tenant', 'preferred_vendor', 'created_by']

    def current_stock_display(self, obj):
        from .services import get_stock_balance

        balance = get_stock_balance(obj)
        return f'{balance["quantity_on_hand"]} {obj.base_unit}'

    current_stock_display.short_description = 'Current Stock'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('branch', 'tenant', 'preferred_vendor', 'created_by')


@admin.register(StockLocation)
class StockLocationAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'location_type', 'branch', 'parent', 'is_active']
    list_filter = ['location_type', 'is_active', 'branch', 'tenant']
    search_fields = ['code', 'name']
    readonly_fields = ['id', 'created_at', 'updated_at']
    autocomplete_fields = ['parent']
    ordering = ['tenant', 'branch', 'code']
    list_select_related = ['branch', 'tenant', 'parent', 'manager']


class StockMovementLineInline(admin.TabularInline):
    model = StockMovement
    extra = 0
    readonly_fields = ['id', 'created_at', 'updated_at']
    autocomplete_fields = [
        'stock_item',
        'from_location',
        'to_location',
        'from_branch',
        'to_branch',
        'document',
        'requested_by',
        'approved_by',
    ]
    fields = [
        'movement_number',
        'date',
        'movement_type',
        'status',
        'stock_item',
        'quantity',
        'unit',
        'unit_cost',
        'from_location',
        'to_location',
        'status',
    ]
    ordering = ['-date', '-movement_number']


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = [
        'movement_number',
        'date',
        'movement_type',
        'status',
        'branch',
        'stock_item',
        'quantity',
        'unit',
        'unit_cost',
        'from_location',
        'to_location',
    ]
    list_filter = ['movement_type', 'status', 'branch', 'tenant', 'reference_type']
    search_fields = ['movement_number', 'stock_item__code', 'stock_item__name', 'reference_number', 'batch_number']
    readonly_fields = [
        'id',
        'movement_number',
        'total_cost',
        'created_at',
        'updated_at',
        'created_by',
        'approved_by',
        'approved_at',
        'posted_by',
        'posted_at',
        'is_reversed',
        'reversed_by',
        'reversed_at',
    ]
    autocomplete_fields = ['stock_item', 'from_location', 'to_location', 'original_movement']
    ordering = ['-date', '-movement_number']
    list_select_related = [
        'branch',
        'tenant',
        'stock_item',
        'from_location',
        'to_location',
        'from_branch',
        'to_branch',
        'requested_by',
        'approved_by',
        'posted_by',
    ]
    date_hierarchy = 'date'

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related(
                'branch',
                'tenant',
                'stock_item',
                'from_location',
                'to_location',
                'from_branch',
                'to_branch',
                'requested_by',
                'approved_by',
                'posted_by',
            )
        )


@admin.register(StockBalance)
class StockBalanceAdmin(admin.ModelAdmin):
    list_display = [
        'stock_item',
        'branch',
        'location',
        'quantity_on_hand',
        'quantity_allocated',
        'quantity_available',
        'average_cost',
        'stock_value',
    ]
    list_filter = ['branch', 'tenant', 'location']
    search_fields = ['stock_item__code', 'stock_item__name']
    readonly_fields = ['id', 'created_at', 'updated_at', 'finalized_at', 'finalized_by']
    autocomplete_fields = ['stock_item']
    ordering = ['-last_movement_date', 'stock_item__code']
    list_select_related = ['stock_item', 'branch', 'tenant', 'location']

    def stock_value(self, obj):
        return obj.quantity_on_hand * obj.average_cost

    stock_value.short_description = 'Stock Value'


class StockTakeLineInline(admin.TabularInline):
    model = StockTakeLine
    extra = 0
    readonly_fields = ['id', 'variance_quantity', 'variance_value', 'created_at', 'updated_at']
    autocomplete_fields = ['stock_item']
    fields = ['stock_item', 'location', 'system_quantity', 'counted_quantity', 'unit_cost', 'counted_by', 'notes']


@admin.register(StockTake)
class StockTakeAdmin(admin.ModelAdmin):
    list_display = [
        'take_number',
        'name',
        'branch',
        'status',
        'planned_date',
        'started_at',
        'completed_at',
        'total_items_counted',
        'total_variance_items',
        'total_variance_value',
    ]
    list_filter = ['status', 'branch', 'tenant', 'planned_date']
    search_fields = ['take_number', 'name']
    readonly_fields = [
        'id',
        'take_number',
        'total_items_counted',
        'total_variance_items',
        'total_variance_value',
        'created_at',
        'updated_at',
        'created_by',
        'started_at',
        'completed_at',
        'conducted_by',
        'reviewed_by',
        'approved_by',
    ]
    autocomplete_fields = ['location']
    inlines = [StockTakeLineInline]
    ordering = ['-planned_date', '-take_number']
    list_select_related = ['branch', 'tenant', 'location', 'conducted_by', 'reviewed_by', 'approved_by']

    actions = ['start_takes', 'complete_takes', 'approve_takes']

    def start_takes(self, request, queryset):
        for take in queryset.filter(status=StockTake.Status.PLANNED):
            take.status = StockTake.Status.IN_PROGRESS
            take.started_at = timezone.now()
            take.conducted_by = request.user
            take.save(update_fields=['status', 'started_at', 'conducted_by', 'updated_at'])
        self.message_user(request, f'Started {queryset.count()} stock take(s).')

    start_takes.short_description = 'Start selected stock takes'

    def complete_takes(self, request, queryset):
        for take in queryset.filter(status=StockTake.Status.IN_PROGRESS):
            take.status = StockTake.Status.COMPLETED
            take.completed_at = timezone.now()
            take.save(update_fields=['status', 'completed_at', 'updated_at'])
        self.message_user(request, f'Completed {queryset.count()} stock take(s).')

    complete_takes.short_description = 'Complete selected stock takes'

    def approve_takes(self, request, queryset):
        for take in queryset.filter(status=StockTake.Status.COMPLETED):
            take.status = StockTake.Status.APPROVED
            take.approved_by = request.user
            # Calculate variances
            from inventory.services import apply_stock_take_adjustments

            apply_stock_take_adjustments(take, request.user)
        self.message_user(request, f'Approved {queryset.count()} stock take(s).')

    approve_takes.short_description = 'Approve selected stock takes'

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related('branch', 'tenant', 'location', 'conducted_by', 'reviewed_by', 'approved_by')
        )


@admin.register(StockTakeLine)
class StockTakeLineAdmin(admin.ModelAdmin):
    list_display = [
        'stock_take',
        'stock_item',
        'location',
        'system_quantity',
        'counted_quantity',
        'variance_quantity',
        'variance_value',
        'counted_by',
    ]
    list_filter = ['stock_take__status', 'stock_take__branch', 'stock_item__category', 'tenant']
    search_fields = ['stock_take__take_number', 'stock_item__code', 'stock_item__name']
    readonly_fields = ['id', 'variance_quantity', 'variance_value', 'created_at', 'updated_at']
    autocomplete_fields = ['stock_item']
    ordering = ['stock_take', 'stock_item__code']
    list_select_related = ['stock_take', 'stock_item', 'location', 'counted_by']
