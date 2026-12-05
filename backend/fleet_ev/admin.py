from django.contrib import admin

from .models import (
    EVBatteryHealthLog,
    EVChargingCost,
    EVChargingSession,
    EVChargingStation,
    EVRangeEstimate,
    EVRoutePlan,
)


@admin.register(EVChargingStation)
class EVChargingStationAdmin(admin.ModelAdmin):
    list_display = ['name', 'network', 'provider', 'status', 'power_output_kw', 'city', 'state']
    list_filter = ['status', 'provider', 'tenant']
    search_fields = ['name', 'station_id', 'network', 'city', 'state']
    raw_id_fields = ['tenant', 'created_by']


@admin.register(EVChargingSession)
class EVChargingSessionAdmin(admin.ModelAdmin):
    list_display = [
        'vehicle',
        'charging_station',
        'session_start',
        'session_end',
        'energy_delivered_kwh',
        'total_cost',
        'status',
    ]
    list_filter = ['status', 'payment_method', 'tenant']
    search_fields = ['session_id', 'vehicle__registration_number', 'charging_station__name']
    raw_id_fields = ['tenant', 'vehicle', 'charging_station', 'trip']


@admin.register(EVBatteryHealthLog)
class EVBatteryHealthLogAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'measured_at', 'soh_pct', 'cycle_count', 'capacity_loss_pct', 'measurement_type']
    list_filter = ['measurement_type', 'tenant']
    search_fields = ['vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'measured_by']


@admin.register(EVChargingCost)
class EVChargingCostAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'cost_type', 'cost_date', 'energy_kwh', 'total_cost', 'paid']
    list_filter = ['cost_type', 'paid', 'tenant']
    search_fields = ['vehicle__registration_number', 'invoice_reference']
    raw_id_fields = ['tenant', 'vehicle', 'charging_session', 'charging_station']


@admin.register(EVRoutePlan)
class EVRoutePlanAdmin(admin.ModelAdmin):
    list_display = [
        'vehicle',
        'origin',
        'destination',
        'status',
        'estimated_energy_kwh',
        'estimated_cost',
        'optimization_goal',
    ]
    list_filter = ['status', 'optimization_goal', 'tenant']
    search_fields = ['origin', 'destination', 'vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'trip', 'created_by']


@admin.register(EVRangeEstimate)
class EVRangeEstimateAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'range_km', 'confidence_pct', 'method', 'estimated_at']
    list_filter = ['method', 'tenant']
    search_fields = ['vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle']
