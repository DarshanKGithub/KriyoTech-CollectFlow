from django.apps import apps
from rest_framework import serializers

from .models import (
    FleetGeofence,
    FleetGeofenceDwellEpisode,
    FleetGeofenceEvent,
    FleetGeofenceTripState,
    FleetGeofenceVersion,
    FleetGpsDevice,
    FleetRouteDeviationEpisode,
    FleetRouteProviderAttempt,
    FleetRouteSnapshot,
    FleetStopEpisode,
    FleetTripLocation,
    FleetTripLocationSample,
)

User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')
FleetTripLocationSample = apps.get_model('fleet_tracking', 'FleetTripLocationSample')
FleetGeofence = apps.get_model('fleet_tracking', 'FleetGeofence')
FleetRouteSnapshot = apps.get_model('fleet_tracking', 'FleetRouteSnapshot')


class FleetTripLocationSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    reported_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetTripLocation
        fields = [
            'id',
            'trip_id',
            'reported_by_id',
            'source_provider',
            'latitude',
            'longitude',
            'accuracy_m',
            'speed_kmh',
            'heading_degrees',
            'ignition_on',
            'captured_at',
            'received_at',
            'client_event_id',
        ]
        read_only_fields = ['id', 'received_at']


class FleetTripLocationSampleSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    reported_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetTripLocationSample
        fields = [
            'id',
            'trip_id',
            'reported_by_id',
            'source_provider',
            'latitude',
            'longitude',
            'accuracy_m',
            'speed_kmh',
            'heading_degrees',
            'ignition_on',
            'captured_at',
            'received_at',
            'client_event_id',
        ]
        read_only_fields = ['id', 'received_at']


class FleetGpsDeviceSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    vehicle = serializers.SerializerMethodField()
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetGpsDevice
        fields = [
            'id',
            'provider',
            'device_id',
            'vehicle_id',
            'vehicle',
            'active',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


# Geofence Serializers
class FleetGeofenceVersionSerializer(serializers.ModelSerializer):
    geofence_id = serializers.UUIDField(write_only=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetGeofenceVersion
        fields = ['id', 'geofence_id', 'version', 'shape', 'geometry', 'reason', 'created_by_id', 'created_at']
        read_only_fields = ['id', 'created_at']


class FleetGeofenceSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    versions = FleetGeofenceVersionSerializer(many=True, read_only=True)
    current_version_detail = serializers.SerializerMethodField()

    class Meta:
        model = FleetGeofence
        fields = [
            'id',
            'name',
            'site_type',
            'active',
            'current_version',
            'dwell_alert_minutes',
            'created_by_id',
            'versions',
            'current_version_detail',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'current_version', 'created_at', 'updated_at']

    def get_current_version_detail(self, obj):
        version = obj.versions.filter(version=obj.current_version).first()
        if version:
            return FleetGeofenceVersionSerializer(version).data
        return None


class FleetGeofenceTripStateSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    geofence_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = FleetGeofenceTripState
        fields = [
            'id',
            'trip_id',
            'geofence_id',
            'version',
            'inside',
            'candidate_inside',
            'candidate_count',
            'candidate_since',
            'last_sample_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'updated_at']


class FleetGeofenceEventSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    geofence_id = serializers.UUIDField(write_only=True)
    source_sample_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = FleetGeofenceEvent
        fields = [
            'id',
            'trip_id',
            'geofence_id',
            'version',
            'source_sample_id',
            'event_type',
            'latitude',
            'longitude',
            'occurred_at',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


# Stop & Dwell Serializers
class FleetStopEpisodeSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    inside_geofence_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    exception_case_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetStopEpisode
        fields = [
            'id',
            'trip_id',
            'inside_geofence_id',
            'started_at',
            'last_sample_at',
            'ended_at',
            'status',
            'sample_count',
            'engine_idle_seconds',
            'last_ignition_on',
            'last_speed_kmh',
            'start_latitude',
            'start_longitude',
            'last_latitude',
            'last_longitude',
            'exception_case_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class FleetGeofenceDwellEpisodeSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    geofence_id = serializers.UUIDField(write_only=True)
    exception_case_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetGeofenceDwellEpisode
        fields = [
            'id',
            'trip_id',
            'geofence_id',
            'version',
            'started_at',
            'last_sample_at',
            'ended_at',
            'end_reason',
            'sample_count',
            'last_latitude',
            'last_longitude',
            'exception_case_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


# Route Serializers
class FleetRouteProviderAttemptSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = FleetRouteProviderAttempt
        fields = [
            'id',
            'trip_id',
            'provider',
            'status',
            'requested_at',
            'completed_at',
            'response_code',
            'duration_ms',
            'eta_at',
            'distance_m',
            'error_code',
        ]
        read_only_fields = ['id', 'requested_at']


class FleetRouteSnapshotSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = FleetRouteSnapshot
        fields = [
            'id',
            'trip_id',
            'version',
            'provider',
            'route_fingerprint',
            'route_path',
            'distance_m',
            'duration_seconds',
            'destination',
            'generated_at',
        ]
        read_only_fields = ['id', 'generated_at']


class FleetRouteDeviationEpisodeSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(write_only=True)
    route_snapshot_id = serializers.UUIDField(write_only=True)
    exception_case_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FleetRouteDeviationEpisode
        fields = [
            'id',
            'trip_id',
            'route_snapshot_id',
            'status',
            'end_reason',
            'threshold_m',
            'candidate_since',
            'started_at',
            'last_sample_at',
            'ended_at',
            'candidate_count',
            'sample_count',
            'max_deviation_m',
            'last_deviation_m',
            'first_latitude',
            'first_longitude',
            'last_latitude',
            'last_longitude',
            'exception_case_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']
