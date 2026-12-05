from django.apps import apps
from rest_framework import serializers

from .models import (
    ColdChainComplianceReport,
    ColdChainDevice,
    ColdChainExcursion,
    ColdChainShipment,
    ColdChainTemperatureReading,
)

Document = apps.get_model('documents', 'Document')
User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')


class ColdChainDeviceSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    calibration_certificate_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = ColdChainDevice
        fields = [
            'id',
            'device_id',
            'name',
            'device_type',
            'temperature_min',
            'temperature_max',
            'humidity_min',
            'humidity_max',
            'accuracy_temperature',
            'accuracy_humidity',
            'last_calibrated_at',
            'calibration_due_at',
            'calibration_certificate_id',
            'vehicle_id',
            'vehicle',
            'container',
            'status',
            'battery_level',
            'last_seen_at',
            'firmware_version',
            'sampling_interval_seconds',
            'upload_interval_seconds',
            'alert_recipients',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class ColdChainShipmentSerializer(serializers.ModelSerializer):
    device_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    compliance_report_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    device = serializers.SerializerMethodField()
    trip = serializers.SerializerMethodField()

    class Meta:
        model = ColdChainShipment
        fields = [
            'id',
            'shipment_number',
            'trip_id',
            'trip',
            'commodity_category',
            'commodity_name',
            'commodity_description',
            'batch_number',
            'lot_number',
            'quantity',
            'unit',
            'packaging_type',
            'temp_min_required',
            'temp_max_required',
            'humidity_min_required',
            'humidity_max_required',
            'max_excursion_duration_minutes',
            'max_excursion_temp_deviation',
            'origin',
            'origin_latitude',
            'origin_longitude',
            'destination',
            'destination_latitude',
            'destination_longitude',
            'loaded_at',
            'departed_at',
            'eta_at_destination',
            'delivered_at',
            'device_id',
            'device',
            'status',
            'has_excursion',
            'excursion_count',
            'total_excursion_duration_minutes',
            'max_temp_recorded',
            'min_temp_recorded',
            'is_compliant',
            'compliance_report_id',
            'compliance_generated_at',
            'documents',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_device(self, obj):
        if obj.device_id:
            return {'id': str(obj.device_id), 'name': obj.device.name, 'device_id': obj.device.device_id}
        return None

    def get_trip(self, obj):
        if obj.trip_id:
            return {'id': str(obj.trip_id), 'trip_number': obj.trip.trip_number}
        return None


class ColdChainTemperatureReadingSerializer(serializers.ModelSerializer):
    shipment_id = serializers.UUIDField(write_only=True)
    device_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = ColdChainTemperatureReading
        fields = [
            'id',
            'shipment_id',
            'device_id',
            'temperature_celsius',
            'humidity_percent',
            'latitude',
            'longitude',
            'altitude_meters',
            'is_excursion',
            'excursion_type',
            'excursion_duration_minutes',
            'battery_level',
            'signal_strength',
            'recorded_at',
            'received_at',
        ]
        read_only_fields = ['id', 'received_at']


class ColdChainExcursionSerializer(serializers.ModelSerializer):
    shipment_id = serializers.UUIDField(write_only=True)
    device_id = serializers.UUIDField(write_only=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = ColdChainExcursion
        fields = [
            'id',
            'shipment_id',
            'device_id',
            'started_at',
            'ended_at',
            'duration_minutes',
            'temp_at_start',
            'temp_at_end',
            'max_temp_during',
            'min_temp_during',
            'temp_deviation_max',
            'humidity_at_start',
            'humidity_at_end',
            'max_humidity_during',
            'min_humidity_during',
            'severity',
            'status',
            'affected_quantity',
            'estimated_loss_value',
            'product_disposition',
            'root_cause',
            'root_cause_category',
            'corrective_action',
            'preventive_action',
            'resolved_by_id',
            'resolved_at',
            'photos',
            'documents',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ColdChainComplianceReportSerializer(serializers.ModelSerializer):
    shipment_id = serializers.UUIDField(write_only=True)
    signed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    pdf_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    generated_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = ColdChainComplianceReport
        fields = [
            'id',
            'report_number',
            'report_type',
            'standard',
            'shipment_id',
            'period_start',
            'period_end',
            'total_readings',
            'compliant_readings',
            'excursion_readings',
            'compliance_percentage',
            'avg_temperature',
            'min_temperature',
            'max_temperature',
            'avg_humidity',
            'min_humidity',
            'max_humidity',
            'total_excursions',
            'total_excursion_duration_minutes',
            'max_excursion_deviation',
            'is_compliant',
            'non_compliance_reasons',
            'signed_by_id',
            'signed_at',
            'signature_hash',
            'pdf_document_id',
            'generated_by_id',
            'generated_at',
        ]
        read_only_fields = ['id', 'generated_at']
