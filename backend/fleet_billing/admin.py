from django.contrib import admin

from .models import (
    CustomerBillingContract,
    CustomerServiceRate,
    LorryReceipt,
    LorryReceiptSequence,
    LorryReceiptTemplate,
    TransportCollection,
    TransportCreditNote,
    TransportInvoice,
    TransportOrder,
    TripBillableService,
    TripCostCenter,
    TripDeliveryProof,
    TripExpenseLine,
    TripProfitabilitySummary,
    TripRevenueLine,
)


@admin.register(TransportOrder)
class TransportOrderAdmin(admin.ModelAdmin):
    list_display = ['order_number', 'customer', 'origin', 'destination', 'status', 'created_at']
    list_filter = ['status', 'tenant']
    search_fields = ['order_number', 'customer__name', 'customer_reference']
    raw_id_fields = ['tenant', 'branch', 'customer', 'created_by']


@admin.register(LorryReceiptSequence)
class LorryReceiptSequenceAdmin(admin.ModelAdmin):
    list_display = ['tenant', 'branch', 'year', 'next_number', 'prefix']
    list_filter = ['tenant', 'branch', 'year']
    raw_id_fields = ['tenant', 'branch']


@admin.register(LorryReceipt)
class LorryReceiptAdmin(admin.ModelAdmin):
    list_display = ['lr_number', 'order', 'customer_name', 'status', 'lr_date', 'total_amount']
    list_filter = ['status', 'payment_type', 'tenant', 'branch']
    search_fields = ['lr_number', 'customer_name', 'order__order_number']
    raw_id_fields = ['tenant', 'branch', 'order', 'trip', 'parent_lr', 'cancelled_by']


@admin.register(LorryReceiptTemplate)
class LorryReceiptTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'created_by', 'created_at']
    list_filter = ['is_active', 'tenant']
    search_fields = ['name']
    raw_id_fields = ['tenant', 'created_by']


@admin.register(TripRevenueLine)
class TripRevenueLineAdmin(admin.ModelAdmin):
    list_display = ['trip', 'description', 'amount', 'status']
    list_filter = ['status', 'tenant']
    search_fields = ['trip__trip_number', 'description']
    raw_id_fields = ['tenant', 'trip']


@admin.register(TripExpenseLine)
class TripExpenseLineAdmin(admin.ModelAdmin):
    list_display = ['trip', 'category', 'description', 'amount', 'status']
    list_filter = ['category', 'status', 'tenant']
    search_fields = ['trip__trip_number', 'description', 'payment_reference']
    raw_id_fields = ['tenant', 'trip', 'receipt', 'created_by']


@admin.register(TripProfitabilitySummary)
class TripProfitabilitySummaryAdmin(admin.ModelAdmin):
    list_display = ['trip', 'total_revenue', 'total_expense', 'gross_margin', 'margin_percentage', 'is_finalized']
    list_filter = ['period', 'is_finalized', 'tenant']
    search_fields = ['trip__trip_number']
    raw_id_fields = ['tenant', 'trip', 'vehicle', 'driver', 'customer', 'finalized_by']


@admin.register(TripCostCenter)
class TripCostCenterAdmin(admin.ModelAdmin):
    list_display = [
        'cost_center_type',
        'cost_center_name',
        'period_start',
        'period_end',
        'trip_count',
        'total_revenue',
        'margin_percentage',
    ]
    list_filter = ['cost_center_type', 'tenant']
    search_fields = ['cost_center_name', 'cost_center_code']
    raw_id_fields = ['tenant']


@admin.register(CustomerBillingContract)
class CustomerBillingContractAdmin(admin.ModelAdmin):
    list_display = ['customer', 'reference', 'starts_on', 'ends_on', 'freight_rate', 'payment_days']
    list_filter = ['tenant']
    search_fields = ['customer__name', 'reference']
    raw_id_fields = ['tenant', 'customer']


@admin.register(CustomerServiceRate)
class CustomerServiceRateAdmin(admin.ModelAdmin):
    list_display = ['contract', 'code', 'name', 'unit', 'unit_rate']
    list_filter = ['contract__tenant', 'contract']
    search_fields = ['code', 'name']
    raw_id_fields = ['contract']


@admin.register(TripBillableService)
class TripBillableServiceAdmin(admin.ModelAdmin):
    list_display = ['trip', 'order', 'rate', 'quantity', 'recorded_by', 'recorded_at']
    list_filter = ['trip__tenant']
    search_fields = ['trip__trip_number', 'order__order_number']
    raw_id_fields = ['trip', 'order', 'rate', 'recorded_by']


@admin.register(TransportInvoice)
class TransportInvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'customer', 'order', 'invoice_date', 'due_date', 'amount', 'status']
    list_filter = ['status', 'tenant']
    search_fields = ['invoice_number', 'customer__name', 'order__order_number']
    raw_id_fields = ['tenant', 'customer', 'order', 'trip', 'issued_by', 'created_by']


@admin.register(TransportCollection)
class TransportCollectionAdmin(admin.ModelAdmin):
    list_display = ['invoice', 'amount', 'received_date', 'method', 'reference']
    list_filter = ['method', 'tenant']
    search_fields = ['invoice__invoice_number', 'reference']
    raw_id_fields = ['tenant', 'invoice', 'source_account', 'created_by']


@admin.register(TransportCreditNote)
class TransportCreditNoteAdmin(admin.ModelAdmin):
    list_display = ['credit_note_number', 'invoice', 'credit_note_date', 'amount', 'status']
    list_filter = ['status', 'tenant']
    search_fields = ['credit_note_number', 'invoice__invoice_number', 'reason']
    raw_id_fields = ['tenant', 'invoice', 'created_by']


@admin.register(TripDeliveryProof)
class TripDeliveryProofAdmin(admin.ModelAdmin):
    list_display = ['trip', 'document', 'receiver_name', 'captured_at', 'shortage', 'damage']
    list_filter = ['verification_status', 'delivery_method']
    search_fields = ['trip__trip_number', 'receiver_name']
    raw_id_fields = ['trip', 'document', 'captured_by']
