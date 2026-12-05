from django.contrib import admin

from .models import (
    ColdChainComplianceReport,
    ColdChainDevice,
    ColdChainExcursion,
    ColdChainShipment,
    ColdChainTemperatureReading,
)


@admin.register(ColdChainDevice)
class ColdChainDeviceAdmin(admin.ModelAdmin):
    list_display = ['device_id', 'name', 'device_type', 'status', 'vehicle', 'last_seen_at', 'calibration_due_at']
    list_filter = ['device_type', 'status', 'tenant']
    search_fields = ['device_id', 'name', 'vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'calibration_certificate', 'created_by']


@admin.register(ColdChainShipment)
class ColdChainShipmentAdmin(admin.ModelAdmin):
    list_display = [
        'shipment_number',
        'commodity_category',
        'commodity_name',
        'status',
        'origin',
        'destination',
        'departed_at',
    ]
    list_filter = ['status', 'commodity_category', 'tenant']
    search_fields = ['shipment_number', 'commodity_name', 'origin', 'destination']
    raw_id_fields = ['tenant', 'trip', 'device', 'created_by', 'compliance_report']


@admin.register(ColdChainTemperatureReading)
class ColdChainTemperatureReadingAdmin(admin.ModelAdmin):
    list_display = ['shipment', 'device', 'temperature_celsius', 'humidity_percent', 'is_excursion', 'recorded_at']
    list_filter = ['is_excursion', 'excursion_type', 'tenant']
    search_fields = ['shipment__shipment_number', 'device__device_id']
    raw_id_fields = ['tenant', 'shipment', 'device']


@admin.register(ColdChainExcursion)
class ColdChainExcursionAdmin(admin.ModelAdmin):
    list_display = [
        'shipment',
        'severity',
        'status',
        'started_at',
        'duration_minutes',
        'temp_deviation_max',
        'product_disposition',
    ]
    list_filter = ['severity', 'status', 'product_disposition', 'tenant']
    search_fields = ['shipment__shipment_number', 'device__device_id']
    raw_id_fields = ['tenant', 'shipment', 'device', 'resolved_by']


@admin.register(ColdChainComplianceReport)
class ColdChainComplianceReportAdmin(admin.ModelAdmin):
    list_display = [
        'report_number',
        'shipment',
        'report_type',
        'standard',
        'is_compliant',
        'compliance_percentage',
        'generated_at',
    ]
    list_filter = ['report_type', 'standard', 'is_compliant', 'tenant']
    search_fields = ['report_number', 'shipment__shipment_number']
    raw_id_fields = ['tenant', 'shipment', 'signed_by', 'pdf_document', 'generated_by']
