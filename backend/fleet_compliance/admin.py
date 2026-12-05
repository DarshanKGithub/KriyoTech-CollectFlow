from django.contrib import admin

from .models import (
    AIS140Alert,
    AIS140Certificate,
    AIS140ComplianceReport,
    AIS140Device,
    FleetVehicleDocument,
    VehicleDocumentCompliance,
    VehicleDocumentReminder,
    VehicleDocumentRenewal,
)


@admin.register(FleetVehicleDocument)
class FleetVehicleDocumentAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'kind', 'document_number', 'issued_on', 'expires_on', 'uploaded_by']
    list_filter = ['kind', 'tenant']
    search_fields = ['vehicle__registration_number', 'document_number']
    raw_id_fields = ['tenant', 'branch', 'vehicle', 'document', 'uploaded_by']


@admin.register(VehicleDocumentReminder)
class VehicleDocumentReminderAdmin(admin.ModelAdmin):
    list_display = ['vehicle_document', 'reminder_type', 'channel', 'status', 'scheduled_at']
    list_filter = ['reminder_type', 'channel', 'status', 'tenant']
    search_fields = ['vehicle_document__vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle_document', 'recipient_user']


@admin.register(VehicleDocumentRenewal)
class VehicleDocumentRenewalAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'document_type', 'status', 'initiated_at', 'initiated_by']
    list_filter = ['document_type', 'status', 'tenant']
    search_fields = ['vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'old_document', 'new_document', 'initiated_by', 'reviewed_by', 'approved_by']


@admin.register(VehicleDocumentCompliance)
class VehicleDocumentComplianceAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'compliance_status', 'total_required', 'total_valid', 'total_expired', 'total_missing']
    list_filter = ['compliance_status', 'tenant']
    search_fields = ['vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle']


@admin.register(AIS140Device)
class AIS140DeviceAdmin(admin.ModelAdmin):
    list_display = ['device_imei', 'vehicle', 'device_type', 'status', 'certificate_expires_at', 'last_heartbeat_at']
    list_filter = ['device_type', 'status', 'tenant']
    search_fields = ['device_imei', 'vehicle__registration_number', 'certificate_number']
    raw_id_fields = ['tenant', 'vehicle', 'installed_by', 'certificate_document', 'created_by']


@admin.register(AIS140Alert)
class AIS140AlertAdmin(admin.ModelAdmin):
    list_display = ['device', 'alert_type', 'severity', 'status', 'occurred_at', 'acknowledged_at']
    list_filter = ['alert_type', 'severity', 'status', 'tenant']
    search_fields = ['device__device_imei', 'vehicle__registration_number', 'title']
    raw_id_fields = ['tenant', 'device', 'vehicle', 'trip', 'acknowledged_by', 'resolved_by', 'escalated_to']


@admin.register(AIS140Certificate)
class AIS140CertificateAdmin(admin.ModelAdmin):
    list_display = ['device', 'certificate_number', 'issuing_authority', 'issued_at', 'expires_at', 'status']
    list_filter = ['status', 'tenant']
    search_fields = ['certificate_number', 'device__device_imei', 'issuing_authority']
    raw_id_fields = ['tenant', 'device', 'certificate_file', 'issued_by', 'verified_by']


@admin.register(AIS140ComplianceReport)
class AIS140ComplianceReportAdmin(admin.ModelAdmin):
    list_display = ['report_number', 'report_type', 'period_start', 'period_end', 'status', 'generated_by']
    list_filter = ['report_type', 'status', 'tenant']
    search_fields = ['report_number']
    raw_id_fields = ['tenant', 'generated_by', 'reviewed_by', 'report_file']
