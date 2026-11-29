import uuid
from decimal import Decimal
from django.db import models
from django.db.models import Q
from django.utils import timezone

from tenants.models import Tenant, Branch, default_branch_for


class FleetTrip(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    class LoadState(models.TextChoices):
        UNKNOWN = "UNKNOWN", "Not classified"
        LOADED = "LOADED", "Carrying cargo"
        EMPTY = "EMPTY", "Running empty"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trips")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="trips")
    trip_number = models.CharField(max_length=64)
    vehicle = models.ForeignKey("fleet.FleetVehicle", on_delete=models.PROTECT, related_name="trips")
    driver = models.ForeignKey("fleet.FleetDriver", on_delete=models.PROTECT, related_name="trips")
    transport_order = models.OneToOneField("fleet.TransportOrder", null=True, blank=True, on_delete=models.PROTECT, related_name="trip")
    load_state = models.CharField(max_length=10, choices=LoadState.choices, default=LoadState.UNKNOWN)
    customer_reference = models.CharField(max_length=160, blank=True)
    origin = models.CharField(max_length=180, blank=True)
    destination = models.CharField(max_length=180, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    pickup_at = models.DateTimeField(null=True, blank=True)
    loaded_at = models.DateTimeField(null=True, blank=True)
    delivery_at = models.DateTimeField(null=True, blank=True)
    predicted_arrival_at = models.DateTimeField(null=True, blank=True)
    eta_source = models.CharField(max_length=32, blank=True)
    delay_reason = models.CharField(max_length=500, blank=True)
    route_refreshed_at = models.DateTimeField(null=True, blank=True)
    route_attempted_at = models.DateTimeField(null=True, blank=True)
    route_distance_m = models.PositiveIntegerField(null=True, blank=True)
    route_error = models.CharField(max_length=200, blank=True)
    odometer_start = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    odometer_end = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    delivery_proof = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trip_delivery_proofs")
    delivery_signature_name = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    submitted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trips_submitted")
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trips_reviewed")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trips_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleettrip'
        app_label = 'fleet_trips'
        constraints = [models.UniqueConstraint(fields=["tenant", "trip_number"], name="uniq_fleet_trip_number")]
        indexes = [models.Index(fields=["tenant", "status", "starts_at"]), models.Index(fields=["tenant", "vehicle", "starts_at"]), models.Index(fields=["tenant", "driver", "starts_at"])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the trip.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetTripManifestItem(models.Model):
    class Status(models.TextChoices):
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_TRANSIT = "IN_TRANSIT", "In transit"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_manifest_items")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="manifest_items")
    order = models.ForeignKey("fleet.TransportOrder", on_delete=models.PROTECT, related_name="manifest_items")
    quantity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    load_unit = models.CharField(max_length=32, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ASSIGNED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleettripmanifestitem'
        app_label = 'fleet_trips'
        constraints = [
            models.UniqueConstraint(fields=["trip", "order"], name="uniq_trip_manifest_order"),
            models.CheckConstraint(condition=Q(quantity__isnull=True) | Q(quantity__gt=0), name="manifest_quantity_positive"),
        ]
        indexes = [models.Index(fields=["tenant", "order", "trip"])]


class FleetTripStop(models.Model):
    class Kind(models.TextChoices):
        PICKUP = "PICKUP", "Pickup"
        DELIVERY = "DELIVERY", "Delivery"

    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        ARRIVED = "ARRIVED", "Arrived"
        COMPLETED = "COMPLETED", "Completed"
        SKIPPED = "SKIPPED", "Skipped"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_stops")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="stops")
    order = models.ForeignKey("fleet.TransportOrder", on_delete=models.PROTECT, related_name="trip_stops")
    sequence = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=10, choices=Kind.choices)
    address = models.CharField(max_length=240)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    window_start = models.DateTimeField(null=True, blank=True)
    window_end = models.DateTimeField(null=True, blank=True)
    service_minutes = models.PositiveSmallIntegerField(default=30)
    planned_at = models.DateTimeField(null=True, blank=True)
    actual_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLANNED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleettripstop'
        app_label = 'fleet_trips'
        constraints = [
            models.UniqueConstraint(fields=["trip", "sequence"], name="uniq_trip_stop_sequence"),
            models.CheckConstraint(condition=Q(latitude__isnull=True, longitude__isnull=True) | Q(latitude__isnull=False, longitude__isnull=False), name="trip_stop_coordinates_pair"),
            models.CheckConstraint(condition=Q(window_end__isnull=True) | Q(window_start__isnull=True) | Q(window_end__gte=models.F("window_start")), name="trip_stop_window_valid"),
        ]
        indexes = [models.Index(fields=["tenant", "trip", "sequence"]), models.Index(fields=["tenant", "order", "kind"])]
        ordering = ['sequence']


class FleetDriverSchedule(models.Model):
    class Kind(models.TextChoices):
        SHIFT = "SHIFT", "Available shift"
        LEAVE = "LEAVE", "Leave"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_schedules")
    driver = models.ForeignKey("fleet.FleetDriver", on_delete=models.CASCADE, related_name="schedule_entries")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    note = models.CharField(max_length=240, blank=True)
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL, related_name="fleet_driver_schedules_created")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetdriverschedule'
        app_label = 'fleet_trips'
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="driver_schedule_end_after_start")]
        indexes = [models.Index(fields=["tenant", "driver", "kind", "starts_at", "ends_at"])]


class FleetResourceReservation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_resource_reservations")
    trip = models.OneToOneField(FleetTrip, on_delete=models.CASCADE, related_name="dispatch_reservation")
    vehicle = models.ForeignKey("fleet.FleetVehicle", on_delete=models.PROTECT, related_name="dispatch_reservations")
    driver = models.ForeignKey("fleet.FleetDriver", on_delete=models.PROTECT, related_name="dispatch_reservations")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    released_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetresourcereservation'
        app_label = 'fleet_trips'
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="resource_reservation_end_after_start")]
        indexes = [models.Index(fields=["tenant", "vehicle", "released_at", "starts_at", "ends_at"]), models.Index(fields=["tenant", "driver", "released_at", "starts_at", "ends_at"])]


class FleetDispatchPlan(models.Model):
    class Status(models.TextChoices):
        PROPOSED = "PROPOSED", "Awaiting confirmation"
        CONFIRMED = "CONFIRMED", "Confirmed"
        EXPIRED = "EXPIRED", "Expired"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_dispatch_plans")
    request_key = models.UUIDField()
    input_fingerprint = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PROPOSED)
    snapshot = models.JSONField(default=dict)
    selected_option = models.JSONField(default=dict, blank=True)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    confirmed_trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.PROTECT, related_name="dispatch_plans_confirmed")
    created_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL, related_name="fleet_dispatch_plans_created")
    confirmed_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL, related_name="fleet_dispatch_plans_confirmed_by")
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetdispatchplan'
        app_label = 'fleet_trips'
        constraints = [models.UniqueConstraint(fields=["tenant", "request_key"], name="uniq_fleet_dispatch_request")]
        indexes = [models.Index(fields=["tenant", "status", "expires_at"])]


class FleetDispatchRouteAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        UPDATED = "UPDATED", "Updated"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_dispatch_route_attempts")
    plan = models.ForeignKey(FleetDispatchPlan, on_delete=models.CASCADE, related_name="route_attempts")
    assignment_index = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    requested_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    response_code = models.PositiveSmallIntegerField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    distance_m = models.PositiveIntegerField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=32, blank=True)

    class Meta:
        db_table = 'fleet_fleetdispatchrouteattempt'
        app_label = 'fleet_trips'
        constraints = [models.UniqueConstraint(fields=["plan", "assignment_index"], name="uniq_dispatch_route_attempt")]
        indexes = [models.Index(fields=["tenant", "requested_at"]), models.Index(fields=["tenant", "status", "requested_at"])]


class ReturnLoadOffer(models.Model):
    class Status(models.TextChoices):
        OFFERED = "OFFERED", "Offer recorded"
        DECLINED = "DECLINED", "Declined"
        BOOKED = "BOOKED", "Booked"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="return_load_offers")
    source_trip = models.ForeignKey(FleetTrip, on_delete=models.PROTECT, related_name="return_load_offers")
    order = models.ForeignKey("fleet.TransportOrder", on_delete=models.PROTECT, related_name="return_load_offers")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OFFERED, db_index=True)
    proposed_amount = models.DecimalField(max_digits=18, decimal_places=2)
    accepted_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    notes = models.CharField(max_length=500, blank=True)
    offered_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL, related_name="return_load_offers_recorded")
    accepted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="return_load_offers_accepted")
    accepted_at = models.DateTimeField(null=True, blank=True)
    trip = models.OneToOneField(FleetTrip, null=True, blank=True, on_delete=models.PROTECT, related_name="return_load_booking")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_returnloadoffer'
        app_label = 'fleet_trips'
        constraints = [models.UniqueConstraint(fields=["tenant", "source_trip", "order"], condition=~Q(status="CANCELLED"), name="uniq_return_load_offer_pair")]
        indexes = [models.Index(fields=["tenant", "status", "created_at"])]


class ShipmentAccessLink(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    trip = models.ForeignKey(FleetTrip, on_delete=models.PROTECT, related_name="shipment_links")
    token_hash = models.CharField(max_length=64, unique=True)
    notify_email = models.EmailField(blank=True)
    notify_phone = models.CharField(max_length=20, blank=True)
    consent_note = models.CharField(max_length=500, blank=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_shipmentaccesslink'
        app_label = 'fleet_trips'


class ShipmentNotice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    link = models.ForeignKey(ShipmentAccessLink, on_delete=models.CASCADE, related_name="notices")
    event_key = models.CharField(max_length=100)
    delivery_key = models.CharField(max_length=64, unique=True)
    channel = models.CharField(max_length=12)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=12, default="PENDING")
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    last_error = models.CharField(max_length=200, blank=True)
    provider_reference = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_shipmentnotice'
        app_label = 'fleet_trips'
        constraints = [models.UniqueConstraint(fields=["link", "event_key", "channel"], name="uniq_shipment_notice_event")]


class FleetTripLocation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_locations")
    trip = models.OneToOneField(FleetTrip, on_delete=models.CASCADE, related_name="latest_phone_location")
    reported_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_trip_locations_reported")
    source_provider = models.CharField(max_length=32, default="PHONE")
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
        db_table = 'fleet_fleettiplocation'
        app_label = 'fleet_trips'
        constraints = [
            models.UniqueConstraint(fields=["tenant", "client_event_id"], name="uniq_fleet_location_event"),
            models.CheckConstraint(condition=models.Q(latitude__gte=-90, latitude__lte=90), name="fleet_location_latitude_range"),
            models.CheckConstraint(condition=models.Q(longitude__gte=-180, longitude__lte=180), name="fleet_location_longitude_range"),
        ]
        indexes = [models.Index(fields=["tenant", "captured_at"])]


class FleetTripLocationSample(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_location_samples")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="location_samples")
    reported_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_trip_location_samples")
    source_provider = models.CharField(max_length=32, default="PHONE")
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
        db_table = 'fleet_fleettiplocationsample'
        app_label = 'fleet_trips'
        constraints = [
            models.UniqueConstraint(fields=["tenant", "client_event_id"], name="uniq_fleet_location_sample_event"),
            models.CheckConstraint(condition=models.Q(latitude__gte=-90, latitude__lte=90), name="fleet_sample_latitude_range"),
            models.CheckConstraint(condition=models.Q(longitude__gte=-180, longitude__lte=180), name="fleet_sample_longitude_range"),
        ]
        indexes = [models.Index(fields=["tenant", "trip", "captured_at"]) ]


class FleetTripReschedule(models.Model):
    class Reason(models.TextChoices):
        VEHICLE_BREAKDOWN = "VEHICLE_BREAKDOWN", "Vehicle Breakdown"
        DRIVER_UNAVAILABLE = "DRIVER_UNAVAILABLE", "Driver Unavailable"
        CUSTOMER_REQUEST = "CUSTOMER_REQUEST", "Customer Request"
        WEATHER = "WEATHER", "Weather Conditions"
        TRAFFIC = "TRAFFIC", "Traffic/Delay"
        LOADING_DELAY = "LOADING_DELAY", "Loading Delay"
        DOCUMENT_ISSUE = "DOCUMENT_ISSUE", "Document Issue"
        OTHER = "OTHER", "Other"
    
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_reschedules")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_trip_reschedules")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="reschedules")
    
    reason = models.CharField(max_length=24, choices=Reason.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED)
    
    original_start = models.DateTimeField()
    original_end = models.DateTimeField(null=True, blank=True)
    new_start = models.DateTimeField()
    new_end = models.DateTimeField(null=True, blank=True)
    
    delay_hours = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    cost_impact = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    requested_by = models.ForeignKey("accounts.User", null=True, on_delete=models.SET_NULL, related_name="requested_trip_reschedules")
    requested_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_trip_reschedules")
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    customer_notified = models.BooleanField(default=False)
    customer_notified_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    
    class Meta:
        db_table = 'fleet_fleettripreschedule'
        app_label = 'fleet_trips'
        indexes = [
            models.Index(fields=["tenant", "branch", "trip", "status"]),
            models.Index(fields=["tenant", "branch", "requested_at"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the reschedule.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)