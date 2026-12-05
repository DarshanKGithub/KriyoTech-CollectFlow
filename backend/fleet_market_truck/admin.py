from django.contrib import admin

from .models import (
    MarketTruck,
    MarketTruckAdvance,
    MarketTruckDeductionRule,
    MarketTruckOwner,
    MarketTruckPayment,
    MarketTruckTripSettlement,
)


@admin.register(MarketTruckOwner)
class MarketTruckOwnerAdmin(admin.ModelAdmin):
    list_display = [
        'name',
        'owner_type',
        'contact_person',
        'phone',
        'city',
        'state',
        'status',
        'is_verified',
        'total_vehicles',
        'active_vehicles',
    ]
    list_filter = ['owner_type', 'status', 'is_verified', 'tenant']
    search_fields = ['name', 'contact_person', 'phone', 'email', 'gstin', 'pan_number']
    raw_id_fields = ['tenant', 'verified_by', 'created_by']


@admin.register(MarketTruck)
class MarketTruckAdmin(admin.ModelAdmin):
    list_display = [
        'vehicle_number',
        'owner',
        'vehicle_type',
        'status',
        'ownership_type',
        'rc_expiry',
        'insurance_expiry',
    ]
    list_filter = ['status', 'ownership_type', 'tenant']
    search_fields = ['vehicle_number', 'normalized_registration', 'make_model', 'owner__name']
    raw_id_fields = ['tenant', 'owner', 'assigned_driver', 'created_by']


@admin.register(MarketTruckAdvance)
class MarketTruckAdvanceAdmin(admin.ModelAdmin):
    list_display = ['advance_number', 'owner', 'truck', 'advance_type', 'amount', 'status', 'total_recovered']
    list_filter = ['advance_type', 'status', 'tenant']
    search_fields = ['advance_number', 'owner__name', 'truck__vehicle_number', 'purpose']
    raw_id_fields = ['tenant', 'owner', 'truck', 'driver', 'trip', 'disbursed_by', 'approved_by', 'created_by']


@admin.register(MarketTruckTripSettlement)
class MarketTruckTripSettlementAdmin(admin.ModelAdmin):
    list_display = ['settlement_number', 'owner', 'truck', 'trip', 'status', 'net_payable', 'generated_at', 'paid_at']
    list_filter = ['status', 'settlement_type', 'tenant']
    search_fields = ['settlement_number', 'owner__name', 'truck__vehicle_number', 'trip__trip_number']
    raw_id_fields = [
        'tenant',
        'owner',
        'truck',
        'driver',
        'trip',
        'generated_by',
        'paid_by',
        'dispute_resolved_by',
        'created_by',
    ]


@admin.register(MarketTruckPayment)
class MarketTruckPaymentAdmin(admin.ModelAdmin):
    list_display = ['owner', 'settlement', 'payment_type', 'amount', 'status', 'payment_mode', 'paid_at']
    list_filter = ['payment_type', 'status', 'payment_mode', 'tenant']
    search_fields = ['owner__name', 'settlement__settlement_number', 'payment_reference', 'utr_number']
    raw_id_fields = ['tenant', 'owner', 'settlement', 'advance', 'paid_by', 'created_by']


@admin.register(MarketTruckDeductionRule)
class MarketTruckDeductionRuleAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'truck', 'deduction_type', 'rate', 'unit', 'is_active', 'priority']
    list_filter = ['deduction_type', 'is_active', 'applies_to', 'tenant']
    search_fields = ['name', 'owner__name', 'truck__vehicle_number']
    raw_id_fields = ['tenant', 'owner', 'truck', 'created_by']
