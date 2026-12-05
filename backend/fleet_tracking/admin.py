from django.contrib import admin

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


@admin.register(FleetTripLocation)
class FleetTripLocationAdmin(admin.ModelAdmin):
    list_display = ['trip', 'source_provider', 'latitude', 'longitude', 'speed_kmh', 'captured_at', 'received_at']
    list_filter = ['source_provider', 'tenant']
    search_fields = ['trip__trip_number']
    raw_id_fields = ['tenant', 'trip', 'reported_by']


@admin.register(FleetTripLocationSample)
class FleetTripLocationSampleAdmin(admin.ModelAdmin):
    list_display = ['trip', 'source_provider', 'latitude', 'longitude', 'speed_kmh', 'captured_at', 'received_at']
    list_filter = ['source_provider', 'tenant']
    search_fields = ['trip__trip_number']
    raw_id_fields = ['tenant', 'trip', 'reported_by']


@admin.register(FleetGpsDevice)
class FleetGpsDeviceAdmin(admin.ModelAdmin):
    list_display = ['provider', 'device_id', 'vehicle', 'active', 'created_at']
    list_filter = ['active', 'provider', 'tenant']
    search_fields = ['device_id', 'provider', 'vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'created_by']


@admin.register(FleetGeofence)
class FleetGeofenceAdmin(admin.ModelAdmin):
    list_display = ['name', 'site_type', 'active', 'current_version', 'dwell_alert_minutes', 'tenant']
    list_filter = ['site_type', 'active', 'tenant']
    search_fields = ['name']
    raw_id_fields = ['tenant', 'created_by']
    readonly_fields = ['current_version', 'created_at', 'updated_at']


@admin.register(FleetGeofenceVersion)
class FleetGeofenceVersionAdmin(admin.ModelAdmin):
    list_display = ['geofence', 'version', 'shape', 'reason', 'created_by', 'created_at']
    list_filter = ['shape', 'geofence__tenant']
    search_fields = ['geofence__name', 'reason']
    raw_id_fields = ['geofence', 'created_by']


@admin.register(FleetGeofenceTripState)
class FleetGeofenceTripStateAdmin(admin.ModelAdmin):
    list_display = ['trip', 'geofence', 'version', 'inside', 'candidate_inside', 'candidate_count', 'updated_at']
    list_filter = ['tenant']
    search_fields = ['trip__trip_number', 'geofence__name']
    raw_id_fields = ['tenant', 'trip', 'geofence']


@admin.register(FleetGeofenceEvent)
class FleetGeofenceEventAdmin(admin.ModelAdmin):
    list_display = ['trip', 'geofence', 'event_type', 'latitude', 'longitude', 'occurred_at']
    list_filter = ['event_type', 'tenant']
    search_fields = ['trip__trip_number', 'geofence__name']
    raw_id_fields = ['tenant', 'trip', 'geofence', 'source_sample']


@admin.register(FleetStopEpisode)
class FleetStopEpisodeAdmin(admin.ModelAdmin):
    list_display = [
        'trip',
        'inside_geofence',
        'started_at',
        'ended_at',
        'status',
        'sample_count',
        'engine_idle_seconds',
    ]
    list_filter = ['status', 'tenant']
    search_fields = ['trip__trip_number']
    raw_id_fields = ['tenant', 'trip', 'inside_geofence', 'exception_case']


@admin.register(FleetGeofenceDwellEpisode)
class FleetGeofenceDwellEpisodeAdmin(admin.ModelAdmin):
    list_display = ['trip', 'geofence', 'version', 'started_at', 'ended_at', 'end_reason', 'sample_count']
    list_filter = ['end_reason', 'tenant']
    search_fields = ['trip__trip_number', 'geofence__name']
    raw_id_fields = ['tenant', 'trip', 'geofence', 'exception_case']


@admin.register(FleetRouteProviderAttempt)
class FleetRouteProviderAttemptAdmin(admin.ModelAdmin):
    list_display = ['trip', 'provider', 'status', 'requested_at', 'completed_at', 'distance_m', 'duration_ms']
    list_filter = ['status', 'provider', 'tenant']
    search_fields = ['trip__trip_number']
    raw_id_fields = ['tenant', 'trip']


@admin.register(FleetRouteSnapshot)
class FleetRouteSnapshotAdmin(admin.ModelAdmin):
    list_display = ['trip', 'version', 'provider', 'distance_m', 'duration_seconds', 'generated_at']
    list_filter = ['provider', 'tenant']
    search_fields = ['trip__trip_number', 'route_fingerprint']
    raw_id_fields = ['tenant', 'trip']


@admin.register(FleetRouteDeviationEpisode)
class FleetRouteDeviationEpisodeAdmin(admin.ModelAdmin):
    list_display = [
        'trip',
        'status',
        'end_reason',
        'threshold_m',
        'max_deviation_m',
        'candidate_since',
        'started_at',
        'ended_at',
    ]
    list_filter = ['status', 'end_reason', 'tenant']
    search_fields = ['trip__trip_number']
    raw_id_fields = ['tenant', 'trip', 'route_snapshot', 'exception_case']
