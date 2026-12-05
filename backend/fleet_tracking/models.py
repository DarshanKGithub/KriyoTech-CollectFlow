import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone

from accounts.models import User
from tenants.models import Tenant


class FleetTripLocation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_trip_locations')
    trip = models.OneToOneField('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='latest_phone_location')
    reported_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_trip_locations_reported'
    )
    source_provider = models.CharField(max_length=32, default='PHONE')
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    accuracy_m = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    speed_kmh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    heading_degrees = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    ignition_on = models.BooleanField(null=True, blank=True)
    captured_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now=True)
    client_event_id = models.UUIDField()

    class Meta:
        db_table = 'fleet_fleettriplocation'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'client_event_id'], name='uniq_fleet_location_event'),
            models.CheckConstraint(
                condition=models.Q(latitude__gte=-90, latitude__lte=90), name='fleet_location_latitude_range'
            ),
            models.CheckConstraint(
                condition=models.Q(longitude__gte=-180, longitude__lte=180), name='fleet_location_longitude_range'
            ),
        ]
        indexes = [models.Index(fields=['tenant', 'captured_at'])]


class FleetTripLocationSample(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_trip_location_samples')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='location_samples')
    reported_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_trip_location_samples'
    )
    source_provider = models.CharField(max_length=32, default='PHONE')
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    accuracy_m = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    speed_kmh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    heading_degrees = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    ignition_on = models.BooleanField(null=True, blank=True)
    captured_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    client_event_id = models.UUIDField()

    class Meta:
        db_table = 'fleet_fleettriplocationsample'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'client_event_id'], name='uniq_fleet_location_sample_event'),
            models.CheckConstraint(
                condition=models.Q(latitude__gte=-90, latitude__lte=90), name='fleet_sample_latitude_range'
            ),
            models.CheckConstraint(
                condition=models.Q(longitude__gte=-180, longitude__lte=180), name='fleet_sample_longitude_range'
            ),
        ]
        indexes = [models.Index(fields=['tenant', 'trip', 'captured_at'])]


class FleetGpsDevice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_gps_devices')
    provider = models.CharField(max_length=32)
    device_id = models.CharField(max_length=128)
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='gps_devices')
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='fleet_gps_devices_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetgpsdevice'
        app_label = 'fleet_tracking'
        constraints = [models.UniqueConstraint(fields=['provider', 'device_id'], name='uniq_fleet_gps_provider_device')]
        indexes = [models.Index(fields=['tenant', 'active', 'provider'])]


# =============================================================================
# GEOFENCING
# =============================================================================


class FleetGeofence(models.Model):
    class SiteType(models.TextChoices):
        FACTORY = 'FACTORY', 'Factory'
        WAREHOUSE = 'WAREHOUSE', 'Warehouse'
        CUSTOMER = 'CUSTOMER', 'Customer'
        OTHER = 'OTHER', 'Other'

    class Shape(models.TextChoices):
        CIRCLE = 'CIRCLE', 'Circle'
        POLYGON = 'POLYGON', 'Polygon'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_geofences')
    name = models.CharField(max_length=160)
    site_type = models.CharField(max_length=16, choices=SiteType.choices, default=SiteType.OTHER)
    active = models.BooleanField(default=True)
    current_version = models.PositiveIntegerField(default=1)
    dwell_alert_minutes = models.PositiveSmallIntegerField(
        default=60, help_text='Raise a review case after this many minutes inside; zero disables dwell alerts.'
    )
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='fleet_geofences_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetgeofence'
        app_label = 'fleet_tracking'
        constraints = [models.UniqueConstraint(fields=['tenant', 'name'], name='uniq_fleet_geofence_name')]
        indexes = [models.Index(fields=['tenant', 'active', 'site_type'])]


class FleetGeofenceVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    geofence = models.ForeignKey('FleetGeofence', on_delete=models.CASCADE, related_name='versions')
    version = models.PositiveIntegerField()
    shape = models.CharField(max_length=12, choices=FleetGeofence.Shape.choices)
    geometry = models.JSONField()
    reason = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='fleet_geofence_versions_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetgeofenceversion'
        app_label = 'fleet_tracking'
        constraints = [models.UniqueConstraint(fields=['geofence', 'version'], name='uniq_fleet_geofence_version')]
        ordering = ['geofence_id', '-version']

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError('Geofence versions are immutable; create a new version instead.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError('Geofence versions are immutable.')


class FleetGeofenceTripState(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_geofence_trip_states')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='geofence_states')
    geofence = models.ForeignKey('FleetGeofence', on_delete=models.CASCADE, related_name='trip_states')
    version = models.PositiveIntegerField()
    inside = models.BooleanField(null=True, blank=True)
    candidate_inside = models.BooleanField(null=True, blank=True)
    candidate_count = models.PositiveSmallIntegerField(default=0)
    candidate_since = models.DateTimeField(null=True, blank=True)
    last_sample_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetgeofencetripstate'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'trip', 'geofence'], name='uniq_fleet_geofence_trip_state')
        ]
        indexes = [models.Index(fields=['tenant', 'trip', 'updated_at'])]


class FleetGeofenceEvent(models.Model):
    class EventType(models.TextChoices):
        ARRIVAL = 'ARRIVAL', 'Arrival'
        DEPARTURE = 'DEPARTURE', 'Departure'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_geofence_events')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='geofence_events')
    geofence = models.ForeignKey('FleetGeofence', on_delete=models.PROTECT, related_name='events')
    version = models.PositiveIntegerField()
    source_sample = models.ForeignKey(
        'FleetTripLocationSample', on_delete=models.PROTECT, related_name='geofence_events'
    )
    event_type = models.CharField(max_length=12, choices=EventType.choices)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    occurred_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetgeofenceevent'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'geofence', 'source_sample'], name='uniq_fleet_geofence_event_sample'
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'occurred_at']),
            models.Index(fields=['tenant', 'trip', 'occurred_at']),
        ]


# =============================================================================
# STOP & DWELL TRACKING
# =============================================================================


class FleetStopEpisode(models.Model):
    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        CLOSED = 'CLOSED', 'Closed'
        INTERRUPTED = 'INTERRUPTED', 'Interrupted by GPS gap'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_stop_episodes')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='stop_episodes')
    inside_geofence = models.ForeignKey(
        'FleetGeofence', null=True, blank=True, on_delete=models.SET_NULL, related_name='stop_episodes'
    )
    started_at = models.DateTimeField()
    last_sample_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    sample_count = models.PositiveIntegerField(default=1)
    engine_idle_seconds = models.PositiveIntegerField(default=0)
    last_ignition_on = models.BooleanField(null=True, blank=True)
    last_speed_kmh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    start_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    start_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    last_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    last_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    exception_case = models.ForeignKey(
        'fleet.FleetExceptionCase', null=True, blank=True, on_delete=models.SET_NULL, related_name='stop_episodes'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetstopepisode'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'trip'],
                condition=models.Q(ended_at__isnull=True),
                name='uniq_open_fleet_stop_episode',
            )
        ]
        indexes = [models.Index(fields=['tenant', 'started_at']), models.Index(fields=['tenant', 'trip', 'status'])]


class FleetGeofenceDwellEpisode(models.Model):
    class EndReason(models.TextChoices):
        DEPARTURE = 'DEPARTURE', 'Departure'
        GPS_GAP = 'GPS_GAP', 'GPS gap'
        BOUNDARY_CHANGED = 'BOUNDARY_CHANGED', 'Boundary changed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_geofence_dwell_episodes')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='geofence_dwell_episodes')
    geofence = models.ForeignKey('FleetGeofence', on_delete=models.PROTECT, related_name='dwell_episodes')
    version = models.PositiveIntegerField()
    started_at = models.DateTimeField()
    last_sample_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    end_reason = models.CharField(max_length=24, choices=EndReason.choices, blank=True)
    sample_count = models.PositiveIntegerField(default=1)
    last_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    last_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    exception_case = models.ForeignKey(
        'fleet.FleetExceptionCase',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='geofence_dwell_episodes',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetgeofencedwellepisode'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'trip', 'geofence'],
                condition=models.Q(ended_at__isnull=True),
                name='uniq_open_fleet_geofence_dwell',
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'started_at']),
            models.Index(fields=['tenant', 'trip', 'geofence', 'ended_at']),
        ]


# =============================================================================
# ROUTE TRACKING
# =============================================================================


class FleetRouteProviderAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        UPDATED = 'UPDATED', 'Updated'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_route_provider_attempts')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='route_provider_attempts')
    provider = models.CharField(max_length=32, default='GOOGLE_ROUTES')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    requested_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    response_code = models.PositiveSmallIntegerField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    eta_at = models.DateTimeField(null=True, blank=True)
    distance_m = models.PositiveIntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=32, blank=True)

    class Meta:
        db_table = 'fleet_fleetrouteproviderattempt'
        app_label = 'fleet_tracking'
        indexes = [
            models.Index(fields=['tenant', 'requested_at']),
            models.Index(fields=['tenant', 'trip', 'requested_at']),
            models.Index(fields=['tenant', 'status', 'requested_at']),
        ]


class FleetRouteSnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_route_snapshots')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='route_snapshots')
    version = models.PositiveIntegerField()
    provider = models.CharField(max_length=32, default='GOOGLE_ROUTES')
    route_fingerprint = models.CharField(max_length=64)
    route_path = models.JSONField()
    distance_m = models.PositiveIntegerField()
    duration_seconds = models.PositiveIntegerField()
    destination = models.CharField(max_length=240)
    generated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'fleet_fleetroutesnapshot'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(fields=['trip', 'version'], name='uniq_fleet_route_snapshot_version'),
            models.UniqueConstraint(fields=['trip', 'route_fingerprint'], name='uniq_fleet_route_snapshot_fingerprint'),
        ]
        indexes = [models.Index(fields=['tenant', 'trip', 'version'])]


class FleetRouteDeviationEpisode(models.Model):
    class Status(models.TextChoices):
        CANDIDATE = 'CANDIDATE', 'Candidate'
        ACTIVE = 'ACTIVE', 'Confirmed deviation'
        CLOSED = 'CLOSED', 'Rejoined route'
        INTERRUPTED = 'INTERRUPTED', 'Interrupted by GPS gap'
        EXEMPTED = 'EXEMPTED', 'Planned site stop'
        SUPERSEDED = 'SUPERSEDED', 'Route plan changed'

    class EndReason(models.TextChoices):
        REJOINED = 'REJOINED', 'Rejoined route'
        GPS_GAP = 'GPS_GAP', 'GPS gap'
        PLANNED_SITE = 'PLANNED_SITE', 'Inside planned site'
        ROUTE_UPDATED = 'ROUTE_UPDATED', 'Route updated'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_route_deviation_episodes')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='route_deviation_episodes')
    route_snapshot = models.ForeignKey(
        'FleetRouteSnapshot', on_delete=models.PROTECT, related_name='deviation_episodes'
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CANDIDATE)
    end_reason = models.CharField(max_length=20, choices=EndReason.choices, blank=True)
    threshold_m = models.PositiveIntegerField(default=2000)
    candidate_since = models.DateTimeField()
    started_at = models.DateTimeField(null=True, blank=True)
    last_sample_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    candidate_count = models.PositiveSmallIntegerField(default=1)
    sample_count = models.PositiveIntegerField(default=1)
    max_deviation_m = models.PositiveIntegerField(default=0)
    last_deviation_m = models.PositiveIntegerField(default=0)
    first_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    first_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    last_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    last_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    exception_case = models.ForeignKey(
        'fleet.FleetExceptionCase',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='route_deviation_episodes',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetroutedeviationepisode'
        app_label = 'fleet_tracking'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'trip'],
                condition=Q(status__in=['CANDIDATE', 'ACTIVE']),
                name='uniq_open_fleet_route_deviation',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'trip', 'status']),
            models.Index(fields=['tenant', 'candidate_since']),
        ]
