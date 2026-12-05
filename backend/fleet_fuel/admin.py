from django.contrib import admin

from .models import (
    FleetFASTagTransaction,
    FleetFuelBudget,
    FleetFuelCardTransaction,
    FleetTollTransaction,
    FuelIndentRequest,
    FuelWallet,
    FuelWalletTransaction,
)


@admin.register(FleetTollTransaction)
class FleetTollTransactionAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'toll_plaza', 'transaction_id', 'amount', 'match_status', 'transaction_time']
    list_filter = ['match_status', 'tenant']
    search_fields = ['transaction_id', 'toll_plaza', 'vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'trip', 'expense_line']


@admin.register(FleetFuelBudget)
class FleetFuelBudgetAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'monthly_budget', 'trip_budget', 'expected_efficiency_km_per_litre', 'updated_at']
    list_filter = ['tenant']
    search_fields = ['vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'updated_by']


@admin.register(FuelIndentRequest)
class FuelIndentRequestAdmin(admin.ModelAdmin):
    list_display = ['indent_number', 'vehicle', 'driver', 'status', 'requested_quantity_litres', 'requested_at']
    list_filter = ['status', 'fuel_type', 'tenant']
    search_fields = ['indent_number', 'vehicle__registration_number', 'driver__name']
    raw_id_fields = [
        'tenant',
        'vehicle',
        'driver',
        'trip',
        'requested_by',
        'approved_by',
        'fulfilled_by',
        'receipt_document',
    ]


@admin.register(FuelWallet)
class FuelWalletAdmin(admin.ModelAdmin):
    list_display = ['wallet_name', 'wallet_type', 'vehicle', 'driver', 'balance', 'is_active']
    list_filter = ['wallet_type', 'is_active', 'tenant']
    search_fields = ['wallet_name', 'vehicle__registration_number', 'driver__name']
    raw_id_fields = ['tenant', 'vehicle', 'driver', 'created_by']


@admin.register(FuelWalletTransaction)
class FuelWalletTransactionAdmin(admin.ModelAdmin):
    list_display = ['wallet', 'transaction_type', 'amount', 'status', 'reference_type', 'created_at']
    list_filter = ['transaction_type', 'status', 'tenant']
    search_fields = ['wallet__wallet_name', 'reference_id']
    raw_id_fields = ['tenant', 'wallet', 'fuel_card_transaction', 'processed_by']


@admin.register(FleetFuelCardTransaction)
class FleetFuelCardTransactionAdmin(admin.ModelAdmin):
    list_display = [
        'card_provider',
        'vehicle',
        'transaction_id',
        'quantity_litres',
        'net_amount',
        'match_status',
        'transaction_datetime',
    ]
    list_filter = ['match_status', 'card_provider', 'tenant']
    search_fields = ['transaction_id', 'card_number', 'vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'driver', 'indent', 'matched_by']


@admin.register(FleetFASTagTransaction)
class FleetFASTagTransactionAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'toll_plaza', 'transaction_id', 'amount', 'match_status', 'transaction_datetime']
    list_filter = ['match_status', 'tenant']
    search_fields = ['transaction_id', 'tag_id', 'vehicle__registration_number', 'toll_plaza']
    raw_id_fields = ['tenant', 'vehicle', 'trip', 'expense_line']
