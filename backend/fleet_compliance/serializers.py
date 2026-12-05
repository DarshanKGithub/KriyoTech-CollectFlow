from django.apps import apps
from rest_framework import serializers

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

Document = apps.get_model('documents', 'Document')
User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
Branch = apps.get_model('tenants', 'Branch')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')


class FleetVehicleDocumentSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    document_id = serializers.UUIDField(write_only=True)
    uploaded_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    branch_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = FleetVehicleDocument
        fields = [
            'id',
            'vehicle_id',
            'document_id',
            'kind',
            'document_number',
            'issued_on',
            'expires_on',
            'notes',
            'uploaded_by_id',
            'branch_id',
            'vehicle',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class VehicleDocumentReminderSerializer(serializers.ModelSerializer):
    vehicle_document_id = serializers.UUIDField(write_only=True)
    recipient_user_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = VehicleDocumentReminder
        fields = [
            'id',
            'vehicle_document_id',
            'reminder_type',
            'channel',
            'recipient_user_id',
            'scheduled_at',
            'sent_at',
            'status',
            'error_message',
            'retry_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class VehicleDocumentRenewalSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    old_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    initiated_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    reviewed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    new_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = VehicleDocumentRenewal
        fields = [
            'id',
            'vehicle_id',
            'document_type',
            'old_document_id',
            'status',
            'initiated_by_id',
            'initiated_at',
            'documents_submitted_at',
            'submitted_documents',
            'reviewed_by_id',
            'reviewed_at',
            'review_notes',
            'rejection_reason',
            'approved_by_id',
            'approved_at',
            'new_document_id',
            'issued_at',
            'renewal_cost',
            'cost_breakdown',
            'notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'initiated_at', 'created_at', 'updated_at']


class VehicleDocumentComplianceSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = VehicleDocumentCompliance
        fields = [
            'id',
            'vehicle_id',
            'compliance_status',
            'total_required',
            'total_valid',
            'total_expiring_30',
            'total_expired',
            'total_missing',
            'permit_status',
            'permit_expiry',
            'fitness_status',
            'fitness_expiry',
            'insurance_status',
            'insurance_expiry',
            'puc_status',
            'puc_expiry',
            'registration_status',
            'registration_expiry',
            'tax_status',
            'tax_expiry',
            'active_renewals',
            'last_calculated_at',
        ]
        read_only_fields = ['id', 'last_calculated_at']


# AIS140 Serializers
class AIS140DeviceSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    installed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    certificate_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = AIS140Device
        fields = [
            'id',
            'vehicle_id',
            'device_imei',
            'device_type',
            'manufacturer',
            'model',
            'firmware_version',
            'certificate_number',
            'certificate_issued_at',
            'certificate_expires_at',
            'irnss_enabled',
            'gps_enabled',
            'status',
            'last_heartbeat_at',
            'last_location_at',
            'heartbeat_interval_seconds',
            'panic_button_enabled',
            'geo_fencing_enabled',
            'installed_at',
            'installed_by_id',
            'installation_notes',
            'certificate_document_id',
            'notes',
            'created_by_id',
            'vehicle',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class AIS140AlertSerializer(serializers.ModelSerializer):
    device_id = serializers.UUIDField(write_only=True)
    vehicle_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    acknowledged_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    escalated_to_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = AIS140Alert
        fields = [
            'id',
            'device_id',
            'vehicle_id',
            'alert_type',
            'severity',
            'status',
            'title',
            'description',
            'occurred_at',
            'latitude',
            'longitude',
            'speed_kmh',
            'heading_degrees',
            'trip_id',
            'speed_limit_kmh',
            'acknowledged_by_id',
            'acknowledged_at',
            'resolved_by_id',
            'resolved_at',
            'resolution_notes',
            'resolution_action',
            'escalated',
            'escalated_at',
            'escalated_to_id',
            'raw_data',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class AIS140CertificateSerializer(serializers.ModelSerializer):
    device_id = serializers.UUIDField(write_only=True)
    issued_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    verified_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    certificate_file_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = AIS140Certificate
        fields = [
            'id',
            'device_id',
            'certificate_number',
            'issuing_authority',
            'issued_at',
            'expires_at',
            'device_imei',
            'device_type',
            'firmware_version',
            'status',
            'certificate_file_id',
            'renewal_initiated',
            'renewal_initiated_at',
            'renewal_notes',
            'issued_by_id',
            'verified_by_id',
            'verified_at',
            'notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class AIS140ComplianceReportSerializer(serializers.ModelSerializer):
    generated_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    reviewed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    report_file_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = AIS140ComplianceReport
        fields = [
            'id',
            'report_number',
            'report_type',
            'period_start',
            'period_end',
            'vehicles_covered',
            'devices_covered',
            'total_devices',
            'active_devices',
            'compliant_devices',
            'non_compliant_devices',
            'total_alerts',
            'critical_alerts',
            'resolved_alerts',
            'total_heartbeats',
            'missed_heartbeats',
            'generated_by_id',
            'reviewed_by_id',
            'reviewed_at',
            'status',
            'submitted_at',
            'authority_reference',
            'report_file_id',
            'notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
