from django.contrib import admin

from .models import (
    FreightLoad,
    LoadBid,
    LoadContract,
    LoadPayment,
    LoadReview,
    MarketplaceDispute,
    Shipper,
    Transporter,
)


@admin.register(Shipper)
class ShipperAdmin(admin.ModelAdmin):
    list_display = [
        'name',
        'contact_person',
        'phone',
        'email',
        'city',
        'state',
        'status',
        'is_verified',
        'total_loads_posted',
    ]
    list_filter = ['status', 'is_verified', 'tenant']
    search_fields = ['name', 'contact_person', 'phone', 'email', 'gstin']
    raw_id_fields = ['tenant', 'verified_by', 'created_by']


@admin.register(Transporter)
class TransporterAdmin(admin.ModelAdmin):
    list_display = [
        'name',
        'contact_person',
        'phone',
        'email',
        'city',
        'state',
        'status',
        'is_verified',
        'total_loads_won',
    ]
    list_filter = ['status', 'is_verified', 'tenant']
    search_fields = ['name', 'contact_person', 'phone', 'email', 'gstin']
    raw_id_fields = ['tenant', 'verified_by', 'created_by']


@admin.register(FreightLoad)
class FreightLoadAdmin(admin.ModelAdmin):
    list_display = [
        'load_number',
        'shipper',
        'load_type',
        'commodity',
        'origin',
        'destination',
        'status',
        'budget_freight',
        'pickup_from',
    ]
    list_filter = ['load_type', 'status', 'tenant']
    search_fields = ['load_number', 'commodity', 'origin', 'destination', 'shipper__name']
    raw_id_fields = ['tenant', 'shipper', 'awarded_transporter', 'awarded_bid', 'linked_trip', 'created_by']


@admin.register(LoadBid)
class LoadBidAdmin(admin.ModelAdmin):
    list_display = ['load', 'transporter', 'bid_amount', 'rate_per_km', 'status', 'submitted_at']
    list_filter = ['status', 'tenant']
    search_fields = ['load__load_number', 'transporter__name']
    raw_id_fields = ['tenant', 'load', 'transporter', 'responded_by', 'counter_by']


@admin.register(LoadContract)
class LoadContractAdmin(admin.ModelAdmin):
    list_display = ['contract_number', 'load', 'shipper', 'transporter', 'agreed_freight', 'status', 'activated_at']
    list_filter = ['status', 'tenant']
    search_fields = ['contract_number', 'load__load_number', 'shipper__name', 'transporter__name']
    raw_id_fields = ['tenant', 'load', 'shipper', 'transporter', 'bid', 'created_by']


@admin.register(LoadPayment)
class LoadPaymentAdmin(admin.ModelAdmin):
    list_display = ['contract', 'load', 'payment_type', 'amount', 'status', 'payment_mode', 'created_at']
    list_filter = ['payment_type', 'status', 'tenant']
    search_fields = ['contract__contract_number', 'load__load_number', 'payment_reference', 'utr_number']
    raw_id_fields = ['tenant', 'contract', 'load', 'escrow_released_by', 'triggered_by', 'released_by']


@admin.register(LoadReview)
class LoadReviewAdmin(admin.ModelAdmin):
    list_display = ['load', 'contract', 'transporter_rating', 'shipper_rating', 'created_at']
    list_filter = ['tenant']
    search_fields = ['load__load_number']
    raw_id_fields = ['tenant', 'load', 'contract']


@admin.register(MarketplaceDispute)
class MarketplaceDisputeAdmin(admin.ModelAdmin):
    list_display = ['dispute_number', 'load', 'dispute_type', 'status', 'raised_by', 'against_party', 'created_at']
    list_filter = ['dispute_type', 'status', 'resolution', 'tenant']
    search_fields = ['dispute_number', 'load__load_number', 'raised_by__email']
    raw_id_fields = ['tenant', 'load', 'contract', 'raised_by', 'assigned_mediator', 'resolved_by']
