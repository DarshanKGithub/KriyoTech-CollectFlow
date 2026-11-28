import uuid
from decimal import Decimal

from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone

from accounts.models import User
from documents.models import Document
from tenants.models import Tenant, Branch, default_branch_for


class FleetVehicle(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    class PowertrainType(models.TextChoices):
        DIESEL = "DIESEL", "Diesel"
        PETROL = "PETROL", "Petrol"
        CNG = "CNG", "CNG"
        LNG = "LNG", "LNG"
        ELECTRIC = "ELECTRIC", "Electric (BEV)"
        HYBRID = "HYBRID", "Hybrid (HEV/PHEV)"
        HYDROGEN = "HYDROGEN", "Hydrogen Fuel Cell"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_vehicles")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_vehicles")
    registration_number = models.CharField(max_length=24)
    normalized_registration = models.CharField(max_length=24)
    make_model = models.CharField(max_length=120, blank=True)
    vehicle_type = models.CharField(max_length=40, blank=True)
    capacity_unit = models.CharField(max_length=16, blank=True)
    capacity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the vehicle.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)
    
    # Powertrain
    powertrain_type = models.CharField(max_length=16, choices=PowertrainType.choices, default=PowertrainType.DIESEL)
    expected_km_per_litre = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, help_text="Expected fuel efficiency used for trip alerts")
    
    # EV-specific fields
    battery_capacity_kwh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, help_text="Total battery capacity in kWh")
    usable_battery_capacity_kwh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, help_text="Usable battery capacity in kWh")
    energy_consumption_wh_per_km = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, help_text="Energy consumption in Wh/km")
    charging_port_type = models.CharField(max_length=32, blank=True, help_text="e.g., CCS2, CHAdeMO, GB/T, Type 2")
    max_charging_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, help_text="Maximum DC charging power in kW")
    max_ac_charging_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, help_text="Maximum AC charging power in kW")
    range_wltp_km = models.PositiveIntegerField(null=True, blank=True, help_text="WLTP rated range in km")
    range_real_world_km = models.PositiveIntegerField(null=True, blank=True, help_text="Real-world range estimate in km")
    
    # Battery health
    battery_health_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text="Current battery health percentage")
    battery_cycle_count = models.PositiveIntegerField(null=True, blank=True, help_text="Number of charge cycles")
    battery_last_calibrated_at = models.DateTimeField(null=True, blank=True, help_text="Last battery health calibration timestamp")
    battery_warranty_expires_at = models.DateField(null=True, blank=True, help_text="Battery warranty expiry date")
    battery_serial_number = models.CharField(max_length=64, blank=True, help_text="Battery pack serial number")
    battery_chemistry = models.CharField(max_length=32, blank=True, help_text="e.g., NMC, LFP, LTO")
    
    # Charging
    preferred_charging_networks = models.JSONField(default=list, blank=True, help_text="Preferred charging network IDs")
    home_charging_installed = models.BooleanField(default=False)
    home_charging_power_kw = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    depot_charging_installed = models.BooleanField(default=False)
    depot_charging_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    
    # Energy cost
    electricity_cost_per_kwh = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True, help_text="Cost per kWh for charging")
    preferred_charging_hours = models.JSONField(default=list, blank=True, help_text="Preferred charging time windows")
    
    ownership_type = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "normalized_registration"], name="uniq_fleet_vehicle_registration")]
        indexes = [models.Index(fields=["tenant", "status", "registration_number"]), models.Index(fields=["tenant", "powertrain_type", "status"])]


class FleetVehicleDocument(models.Model):
    class Kind(models.TextChoices):
        PUC = "PUC", "PUC certificate"
        INSURANCE = "INSURANCE", "Insurance"
        REGISTRATION = "REGISTRATION", "Registration certificate"
        PERMIT = "PERMIT", "Permit"
        FITNESS = "FITNESS", "Fitness certificate"
        TAX = "TAX", "Road tax"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_vehicle_documents")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_vehicle_documents")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="documents")
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="fleet_vehicle_records")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    document_number = models.CharField(max_length=100, blank=True)
    issued_on = models.DateField(null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="uploaded_vehicle_documents")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "vehicle", "kind"]), models.Index(fields=["tenant", "expires_on"]), models.Index(fields=["tenant", "branch", "vehicle"])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the vehicle document.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetMaintenanceRecord(models.Model):
    class Category(models.TextChoices):
        SERVICE = "SERVICE", "Routine service"
        REPAIR = "REPAIR", "Repair"
        TYRE = "TYRE", "Tyres"
        ENGINE = "ENGINE", "Engine"
        BRAKES = "BRAKES", "Brakes"
        ELECTRICAL = "ELECTRICAL", "Electrical"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_maintenance_records")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_maintenance_records")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="maintenance_records")
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.SERVICE)
    failure_code = models.CharField(max_length=64, blank=True)
    breakdown_at = models.DateTimeField(null=True, blank=True)
    returned_to_service_at = models.DateTimeField(null=True, blank=True)
    description = models.CharField(max_length=240)
    service_date = models.DateField()
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    vendor = models.CharField(max_length=180, blank=True)
    next_due_date = models.DateField(null=True, blank=True)
    next_due_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True)
    receipt = models.ForeignKey(Document, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_maintenance_receipts")
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fleet_maintenance_records_created")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "vehicle", "service_date"]), models.Index(fields=["tenant", "next_due_date"]), models.Index(fields=["tenant", "branch", "vehicle"])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the maintenance record.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetMaintenanceWorkOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        APPROVED = "APPROVED", "Booked"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="maintenance_work_orders")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="maintenance_work_orders")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="maintenance_work_orders")
    source_service = models.OneToOneField(FleetMaintenanceRecord, on_delete=models.PROTECT, related_name="reminder_work_order")
    completed_service = models.OneToOneField(FleetMaintenanceRecord, null=True, blank=True, on_delete=models.PROTECT,
        related_name="completed_work_order")
    description = models.CharField(max_length=240)
    due_odometer_km = models.DecimalField(max_digits=14, decimal_places=2)
    trigger_odometer_km = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    workshop = models.CharField(max_length=180, blank=True)
    notes = models.TextField(blank=True)
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="approved_maintenance_work_orders")
    approved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "vehicle", "status", "starts_at", "ends_at"], name="fleet_work_order_booking_idx"), models.Index(fields=["tenant", "branch", "vehicle"])]
        constraints = [
            models.CheckConstraint(condition=~Q(status="APPROVED") | (
                Q(starts_at__isnull=False, ends_at__isnull=False) & Q(ends_at__gt=models.F("starts_at"))
            ), name="fleet_work_order_valid_booking"),
            models.CheckConstraint(condition=~Q(status="COMPLETED") | Q(completed_service__isnull=False),
                name="fleet_work_order_completed_service"),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the work order.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetDriver(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        SUSPENDED = "SUSPENDED", "Suspended"

    class LicenceClass(models.TextChoices):
        LMV = "LMV", "Light Motor Vehicle"
        HMV = "HMV", "Heavy Motor Vehicle"
        HPMV = "HPMV", "Heavy Passenger Motor Vehicle"
        HTV = "HTV", "Heavy Transport Vehicle"
        TRAILER = "TRAILER", "Trailer"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_drivers")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_drivers")
    name = models.CharField(max_length=160)
    contact_phone = models.CharField(max_length=32, blank=True)
    reference_code = models.CharField(max_length=64, blank=True)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_driver_profiles")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    
    # Licence details
    licence_number = models.CharField(max_length=40, blank=True)
    licence_class = models.CharField(max_length=16, choices=LicenceClass.choices, blank=True)
    licence_issued_on = models.DateField(null=True, blank=True)
    licence_expires_on = models.DateField(null=True, blank=True)
    licence_state = models.CharField(max_length=40, blank=True)  # Issuing state
    badge_number = models.CharField(max_length=40, blank=True)  # Public service vehicle badge
    badge_expires_on = models.DateField(null=True, blank=True)
    
    # Medical certificate
    medical_certificate_number = models.CharField(max_length=80, blank=True)
    medical_issued_on = models.DateField(null=True, blank=True)
    medical_expires_on = models.DateField(null=True, blank=True)
    medical_doctor = models.CharField(max_length=120, blank=True)
    medical_hospital = models.CharField(max_length=180, blank=True)
    
    # Employment
    employee_id = models.CharField(max_length=64, blank=True)
    date_of_joining = models.DateField(null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    blood_group = models.CharField(max_length=8, blank=True)
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=32, blank=True)
    bank_account_number = models.CharField(max_length=40, blank=True)
    bank_ifsc = models.CharField(max_length=16, blank=True)
    bank_name = models.CharField(max_length=120, blank=True)
    pan_number = models.CharField(max_length=12, blank=True)
    aadhaar_number = models.CharField(max_length=16, blank=True)
    
    # Current assignment
    assigned_vehicle = models.ForeignKey(
        "FleetVehicle", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="assigned_driver"
    )
    assigned_branch = models.ForeignKey(
        "tenants.Branch", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="assigned_drivers"
    )
    shift_preference = models.CharField(max_length=20, blank=True)  # DAY, NIGHT, ROTATIONAL

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the driver.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)
    
    # Availability tracking
    last_rest_period_start = models.DateTimeField(null=True, blank=True)
    last_rest_period_end = models.DateTimeField(null=True, blank=True)
    cumulative_driving_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    last_driving_log_at = models.DateTimeField(null=True, blank=True)
    
    # Compliance
    is_compliant = models.BooleanField(default=True)
    compliance_notes = models.TextField(blank=True)
    
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "reference_code"], condition=~Q(reference_code=""), name="uniq_fleet_driver_reference")]
        indexes = [
            models.Index(fields=["tenant", "status", "name"]),
            models.Index(fields=["tenant", "licence_expires_on"]),
            models.Index(fields=["tenant", "medical_expires_on"]),
            models.Index(fields=["tenant", "badge_expires_on"]),
            models.Index(fields=["tenant", "assigned_vehicle"]),
            models.Index(fields=["tenant", "is_compliant"]),
        ]

    @property
    def is_licence_valid(self):
        if not self.licence_expires_on:
            return False
        return self.licence_expires_on >= timezone.localdate()

    @property
    def is_medical_valid(self):
        if not self.medical_expires_on:
            return False
        return self.medical_expires_on >= timezone.localdate()

    @property
    def is_badge_valid(self):
        if not self.badge_expires_on:
            return False
        return self.badge_expires_on >= timezone.localdate()

    @property
    def compliance_status(self):
        issues = []
        if not self.is_licence_valid:
            issues.append("Licence expired")
        if not self.is_medical_valid:
            issues.append("Medical certificate expired")
        if not self.is_badge_valid:
            issues.append("Badge expired")
        return {
            "is_compliant": len(issues) == 0,
            "issues": issues,
        }


class DriverLeave(models.Model):
    """Driver leave management with approval workflow."""
    class LeaveType(models.TextChoices):
        ANNUAL = "ANNUAL", "Annual Leave"
        SICK = "SICK", "Sick Leave"
        CASUAL = "CASUAL", "Casual Leave"
        COMPENSATORY = "COMPENSATORY", "Compensatory Off"
        MATERNITY = "MATERNITY", "Maternity Leave"
        PATERNITY = "PATERNITY", "Paternity Leave"
        UNPAID = "UNPAID", "Unpaid Leave"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="driver_leaves")
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name="leaves")
    leave_type = models.CharField(max_length=16, choices=LeaveType.choices)
    starts_on = models.DateField()
    ends_on = models.DateField()
    total_days = models.PositiveSmallIntegerField()
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    applied_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="driver_leaves_applied")
    applied_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="driver_leaves_approved")
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    replacement_driver = models.ForeignKey(FleetDriver, on_delete=models.SET_NULL, null=True, blank=True, related_name="replacement_leaves")
    attachment = models.ForeignKey("documents.Document", on_delete=models.SET_NULL, null=True, blank=True, related_name="driver_leave_attachments")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(ends_on__gte=models.F("starts_on")), name="driver_leave_valid_dates"),
        ]
        indexes = [
            models.Index(fields=["tenant", "driver", "starts_on", "ends_on"]),
            models.Index(fields=["tenant", "status", "starts_on"]),
            models.Index(fields=["tenant", "applied_by", "applied_at"]),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.starts_on and self.ends_on and self.starts_on > self.ends_on:
            raise ValidationError("End date must be after start date.")
        if self.starts_on and self.ends_on:
            delta = self.ends_on - self.starts_on
            self.total_days = delta.days + 1

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def is_active_today(self):
        today = timezone.localdate()
        return self.status == self.Status.APPROVED and self.starts_on <= today <= self.ends_on


class DriverRestPeriod(models.Model):
    """Driver rest period tracking for compliance with labour regulations."""
    class RestType(models.TextChoices):
        DAILY = "DAILY", "Daily Rest (11+ hours)"
        WEEKLY = "WEEKLY", "Weekly Rest (24+ hours)"
        SPLIT = "SPLIT", "Split Rest"
        EXTENDED = "EXTENDED", "Extended Rest"

    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        MISSED = "MISSED", "Missed/Insufficient"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="driver_rest_periods")
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name="rest_periods")
    rest_type = models.CharField(max_length=12, choices=RestType.choices, default=RestType.DAILY)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    required_hours = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("11.00"))
    actual_hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)
    trip = models.ForeignKey("FleetTrip", on_delete=models.SET_NULL, null=True, blank=True, related_name="rest_periods")
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="driver_rest_periods_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")), name="driver_rest_valid_dates"),
        ]
        indexes = [
            models.Index(fields=["tenant", "driver", "starts_at", "ends_at"]),
            models.Index(fields=["tenant", "status", "starts_at"]),
            models.Index(fields=["tenant", "trip"]),
        ]

    @property
    def duration_hours(self):
        if self.ends_at and self.starts_at:
            delta = self.ends_at - self.starts_at
            return Decimal(str(delta.total_seconds() / 3600)).quantize(Decimal("0.01"))
        return None

    @property
    def is_sufficient(self):
        if self.actual_hours:
            return self.actual_hours >= self.required_hours
        if self.duration_hours:
            return self.duration_hours >= self.required_hours
        return False


class FleetCustomer(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_customers")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_customers")
    name = models.CharField(max_length=180)
    contact_name = models.CharField(max_length=160, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=32, blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    billing_address = models.TextField(blank=True)
    dock_free_minutes = models.PositiveIntegerField(null=True, blank=True)
    detention_rate_per_hour = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "status", "name"]), models.Index(fields=["tenant", "branch", "name"])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the customer.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class CustomerScoreCard(models.Model):
    """Customer performance scorecard with OTD, POD turnaround, claims, detention, accuracy metrics."""
    class Rating(models.TextChoices):
        AAA = "AAA", "Excellent (90-100)"
        AA = "AA", "Very Good (80-89)"
        A = "A", "Good (70-79)"
        BBB = "BBB", "Average (60-69)"
        BB = "BB", "Below Average (50-59)"
        B = "B", "Poor (40-49)"
        C = "C", "Critical (<40)"

    class Period(models.TextChoices):
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        YEARLY = "YEARLY", "Yearly"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="customer_scorecards")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="customer_scorecards")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.CASCADE, related_name="scorecards")
    period = models.CharField(max_length=12, choices=Period.choices, default=Period.MONTHLY)
    period_start = models.DateField()
    period_end = models.DateField()

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the scorecard.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)

    # On-Time Delivery metrics
    total_orders = models.PositiveIntegerField(default=0)
    on_time_deliveries = models.PositiveIntegerField(default=0)
    late_deliveries = models.PositiveIntegerField(default=0)
    on_time_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))

    # POD Turnaround metrics
    total_deliveries = models.PositiveIntegerField(default=0)
    pod_received_count = models.PositiveIntegerField(default=0)
    pod_turnaround_avg_hours = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    pod_on_time_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))

    # Claims metrics
    total_claims = models.PositiveIntegerField(default=0)
    claims_resolved = models.PositiveIntegerField(default=0)
    claims_pending = models.PositiveIntegerField(default=0)
    claims_rejected = models.PositiveIntegerField(default=0)
    claims_turnaround_avg_days = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    claims_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    claims_resolved_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))

    # Detention metrics
    total_detention_incidents = models.PositiveIntegerField(default=0)
    detention_hours_total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    detention_charges = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    detention_recovered = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    avg_detention_hours = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    # Accuracy metrics
    invoice_accuracy_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    document_accuracy_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    communication_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)  # 1-5 scale

    # Composite scores
    on_time_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    pod_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    claims_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    detention_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    accuracy_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))

    # Rating
    rating = models.CharField(max_length=4, choices=Rating.choices, default=Rating.C)

    # Calculated at
    calculated_at = models.DateTimeField(auto_now_add=True)
    calculated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="customer_scorecards_calculated")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "customer", "period", "period_start"], name="uniq_customer_scorecard"),
        ]
        indexes = [
            models.Index(fields=["tenant", "customer", "period_start"]),
            models.Index(fields=["tenant", "period", "period_start"]),
            models.Index(fields=["tenant", "overall_score"]),
        ]


class TransportOrder(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ASSIGNED = "ASSIGNED", "Assigned"
        PARTIALLY_ASSIGNED = "PARTIALLY_ASSIGNED", "Partially assigned"
        LOADING = "LOADING", "At pickup"
        IN_TRANSIT = "IN_TRANSIT", "In transit"
        PARTIALLY_DELIVERED = "PARTIALLY_DELIVERED", "Partially delivered"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="transport_orders")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="transport_orders")
    order_number = models.CharField(max_length=64)
    customer = models.ForeignKey(FleetCustomer, on_delete=models.PROTECT, related_name="transport_orders")
    origin = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    pickup_due_at = models.DateTimeField(null=True, blank=True)
    delivery_due_at = models.DateTimeField(null=True, blank=True)
    cargo_description = models.CharField(max_length=240, blank=True)
    required_vehicle_type = models.CharField(max_length=40, blank=True)
    load_quantity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    load_unit = models.CharField(max_length=32, blank=True)
    agreed_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    customer_reference = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.OPEN)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="transport_orders_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "order_number"], name="uniq_transport_order_number"),
            models.CheckConstraint(condition=Q(origin_latitude__isnull=True, origin_longitude__isnull=True) | Q(origin_latitude__isnull=False, origin_longitude__isnull=False), name="order_origin_coordinates_pair"),
            models.CheckConstraint(condition=Q(destination_latitude__isnull=True, destination_longitude__isnull=True) | Q(destination_latitude__isnull=False, destination_longitude__isnull=False), name="order_destination_coordinates_pair"),
        ]
        indexes = [models.Index(fields=["tenant", "status", "created_at"]), models.Index(fields=["tenant", "customer", "created_at"])]


class LorryReceiptSequence(models.Model):
    """Tenant/branch/year counter. Receipt creation locks the tenant before advancing it."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="lorry_receipt_sequences")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="lorry_receipt_sequences")
    year = models.PositiveSmallIntegerField()
    next_number = models.PositiveIntegerField(default=1)
    prefix = models.CharField(max_length=8, default="LR")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "year"], name="uniq_lr_sequence_tenant_branch_year"),
            models.UniqueConstraint(fields=["tenant", "branch"], condition=models.Q(year__isnull=True), name="uniq_lr_sequence_tenant_branch_default"),
        ]
        indexes = [models.Index(fields=["tenant", "branch", "year"])]


class LorryReceipt(models.Model):
    class PaymentType(models.TextChoices):
        TO_PAY = "TO_PAY", "To Pay"
        PAID = "PAID", "Paid"
        TO_BE_BILLED = "TO_BE_BILLED", "To Be Billed"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        CANCELLED = "CANCELLED", "Cancelled"
        AMENDED = "AMENDED", "Amended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="lorry_receipts")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="lorry_receipts")
    lr_number = models.CharField(max_length=32)
    lr_number_prefix = models.CharField(max_length=8, default="LR")  # For template-based numbering
    lr_date = models.DateField()
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT, related_name="lorry_receipts")
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.PROTECT, related_name="lorry_receipts")
    customer_name = models.CharField(max_length=180)
    origin = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    trip_number = models.CharField(max_length=64, blank=True)
    vehicle_registration = models.CharField(max_length=24, blank=True)
    driver_name = models.CharField(max_length=180, blank=True)
    driver_license = models.CharField(max_length=40, blank=True)
    driver_phone = models.CharField(max_length=32, blank=True)

    # Consignor (Shipper/Sender)
    consignor_name = models.CharField(max_length=180)
    consignor_gstin = models.CharField(max_length=15, blank=True)
    consignor_pan = models.CharField(max_length=10, blank=True)
    consignor_address = models.TextField(blank=True)
    consignor_city = models.CharField(max_length=100, blank=True)
    consignor_state = models.CharField(max_length=2, blank=True)
    consignor_pincode = models.CharField(max_length=10, blank=True)
    consignor_contact_name = models.CharField(max_length=160, blank=True)
    consignor_phone = models.CharField(max_length=32, blank=True)
    consignor_email = models.EmailField(blank=True)

    # Consignee (Receiver)
    consignee_name = models.CharField(max_length=180)
    consignee_gstin = models.CharField(max_length=15, blank=True)
    consignee_pan = models.CharField(max_length=10, blank=True)
    consignee_address = models.TextField(blank=True)
    consignee_city = models.CharField(max_length=100, blank=True)
    consignee_state = models.CharField(max_length=2, blank=True)
    consignee_pincode = models.CharField(max_length=10, blank=True)
    consignee_contact_name = models.CharField(max_length=160, blank=True)
    consignee_phone = models.CharField(max_length=32, blank=True)
    consignee_email = models.EmailField(blank=True)

    # Goods
    goods_description = models.CharField(max_length=500)
    goods_hsn_code = models.CharField(max_length=8, blank=True)
    package_count = models.PositiveIntegerField(default=1)
    package_type = models.CharField(max_length=40, blank=True)  # Boxes, Pallets, Drums, etc.
    weight_kg = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    volume_cbm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    declared_value = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)  # For insurance

    # Freight
    freight_amount = models.DecimalField(max_digits=18, decimal_places=2)
    freight_currency = models.CharField(max_length=3, default="INR")
    payment_type = models.CharField(max_length=16, choices=PaymentType.choices, default=PaymentType.TO_BE_BILLED)
    freight_charges = models.JSONField(default=dict)  # Breakdown: base, fuel_surcharge, toll, detention, etc.
    additional_charges = models.JSONField(default=dict)  # Loading/unloading, handling, etc.
    total_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))  # Computed

    # Tax
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    cess_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_tax = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))

    # References
    eway_bill_number = models.CharField(max_length=80, blank=True)
    eway_bill_date = models.DateField(null=True, blank=True)
    invoice_reference = models.CharField(max_length=80, blank=True)
    purchase_order_reference = models.CharField(max_length=80, blank=True)
    delivery_instructions = models.TextField(blank=True)

    # Status & Versioning
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    version = models.PositiveIntegerField(default=1)
    parent_lr = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="amendments")
    amendment_number = models.PositiveIntegerField(default=0)
    amendment_reason = models.TextField(blank=True)

    # Cancellation
    cancellation_reason = models.CharField(max_length=300, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="lorry_receipts_cancelled")

    # Digital Signature & QR
    qr_code_data = models.TextField(blank=True)  # For QR code generation
    digital_signature = models.JSONField(default=dict)  # {consignor: {...}, driver: {...}, consignee: {...}}
    qr_code_image = models.BinaryField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "lr_number"], name="uniq_lorry_receipt_number"),
            models.CheckConstraint(condition=models.Q(package_count__gt=0), name="lr_package_count_positive"),
            models.CheckConstraint(condition=models.Q(freight_amount__gte=0), name="lr_freight_nonnegative"),
        ]
        indexes = [models.Index(fields=["tenant", "status", "lr_date"]), models.Index(fields=["tenant", "order", "lr_date"]), models.Index(fields=["tenant", "lr_number_prefix", "lr_number"])]


class LorryReceiptTemplate(models.Model):
    """Templates for quick LR creation with pre-filled defaults."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="lr_templates")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    
    # Default values for quick LR creation
    default_consignor_name = models.CharField(max_length=180, blank=True)
    default_consignor_gstin = models.CharField(max_length=15, blank=True)
    default_consignor_address = models.TextField(blank=True)
    default_consignor_city = models.CharField(max_length=100, blank=True)
    default_consignor_state = models.CharField(max_length=2, blank=True)
    default_consignor_pincode = models.CharField(max_length=10, blank=True)
    default_consignor_contact_name = models.CharField(max_length=160, blank=True)
    default_consignor_phone = models.CharField(max_length=32, blank=True)
    default_consignor_email = models.EmailField(blank=True)
    
    default_consignee_name = models.CharField(max_length=180, blank=True)
    default_consignee_gstin = models.CharField(max_length=15, blank=True)
    default_consignee_address = models.TextField(blank=True)
    default_consignee_city = models.CharField(max_length=100, blank=True)
    default_consignee_state = models.CharField(max_length=2, blank=True)
    default_consignee_pincode = models.CharField(max_length=10, blank=True)
    default_consignee_contact_name = models.CharField(max_length=160, blank=True)
    default_consignee_phone = models.CharField(max_length=32, blank=True)
    default_consignee_email = models.EmailField(blank=True)
    
    default_goods_description = models.CharField(max_length=500, blank=True)
    default_goods_hsn_code = models.CharField(max_length=8, blank=True)
    default_package_type = models.CharField(max_length=40, blank=True)
    default_freight_charges = models.JSONField(default=dict)  # base, fuel_surcharge, toll, etc.
    default_additional_charges = models.JSONField(default=dict)
    default_payment_type = models.CharField(max_length=16, choices=[
        ("TO_PAY", "To Pay"),
        ("PAID", "Paid"),
        ("TO_BE_BILLED", "To Be Billed"),
    ], default="TO_BE_BILLED")
    default_delivery_instructions = models.TextField(blank=True)
    
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="lr_templates_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "is_active"])]

class FleetDock(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_docks")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_docks")
    site_name = models.CharField(max_length=160)
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    parallel_capacity = models.PositiveSmallIntegerField(default=1)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "site_name", "code"], name="uniq_fleet_dock_code"),
            models.CheckConstraint(condition=models.Q(parallel_capacity__gt=0), name="fleet_dock_capacity_positive"),
        ]
        indexes = [models.Index(fields=["tenant", "active", "site_name"]), models.Index(fields=["tenant", "branch", "site_name"])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the dock.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class DockAppointment(models.Model):
    class AppointmentType(models.TextChoices):
        PICKUP = "PICKUP", "Pickup"
        DELIVERY = "DELIVERY", "Delivery"

    class Status(models.TextChoices):
        BOOKED = "BOOKED", "Booked"
        ARRIVED = "ARRIVED", "Arrived"
        LOADING = "LOADING", "Loading / unloading"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No show"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="dock_appointments")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="dock_appointments")
    dock = models.ForeignKey(FleetDock, on_delete=models.PROTECT, related_name="appointments")
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT, related_name="dock_appointments")
    appointment_type = models.CharField(max_length=10, choices=AppointmentType.choices, default=AppointmentType.PICKUP)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.BOOKED, db_index=True)
    idempotency_key = models.UUIDField()
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_out_at = models.DateTimeField(null=True, blank=True)
    loading_started_at = models.DateTimeField(null=True, blank=True)
    loading_finished_at = models.DateTimeField(null=True, blank=True)
    delay_reason = models.CharField(max_length=500, blank=True)
    free_minutes_snapshot = models.PositiveIntegerField(null=True, blank=True)
    rate_snapshot = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    detention_revenue = models.OneToOneField("TripRevenueLine", null=True, blank=True, on_delete=models.PROTECT, related_name="detention_appointment")
    notes = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="dock_appointments_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")), name="dock_appointment_end_after_start"),
            models.UniqueConstraint(fields=["tenant", "idempotency_key"], name="uniq_dock_appointment_idempotency"),
            models.UniqueConstraint(fields=["tenant", "order", "appointment_type"],
                condition=models.Q(status__in=["BOOKED", "ARRIVED", "LOADING"]), name="uniq_active_order_dock_appointment"),
        ]
        indexes = [models.Index(fields=["tenant", "status", "starts_at"]), models.Index(fields=["tenant", "dock", "starts_at", "ends_at"]), models.Index(fields=["tenant", "branch", "status"])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the dock appointment.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)

    def calculate_detention_hours(self):
        """Calculate detention hours based on loading/unloading completion vs free time."""
        if not self.loading_finished_at or not self.loading_started_at:
            return Decimal("0.00")
        if not self.free_minutes_snapshot:
            return Decimal("0.00")
        
        total_minutes = (self.loading_finished_at - self.loading_started_at).total_seconds() / 60
        detention_minutes = max(0, total_minutes - self.free_minutes_snapshot)
        return (detention_minutes / 60).quantize(Decimal("0.01"))

    def calculate_detention_amount(self):
        """Calculate detention revenue based on rate and hours."""
        if not self.rate_snapshot:
            return Decimal("0.00")
        hours = self.calculate_detention_hours()
        return (hours * self.rate_snapshot).quantize(Decimal("0.01"))


class DetentionRule(models.Model):
    """Configurable detention rules per customer/vehicle type."""
    class ChargeType(models.TextChoices):
        PER_HOUR = "PER_HOUR", "Per Hour"
        PER_DAY = "PER_DAY", "Per Day"
        SLAB = "SLAB", "Slab-based"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="detention_rules")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.CASCADE, related_name="detention_rules")
    vehicle_type = models.CharField(max_length=40, blank=True)  # Empty = all types
    charge_type = models.CharField(max_length=12, choices=ChargeType.choices, default=ChargeType.PER_HOUR)
    free_minutes = models.PositiveIntegerField(default=120)  # Default 2 hours free
    rate_per_hour = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    rate_per_day = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    # Slab rates: [{"from_hours": 0, "to_hours": 4, "rate_per_hour": 100}, ...]
    slab_rates = models.JSONField(default=list, blank=True)
    max_daily_cap = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="detention_rules_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "customer", "vehicle_type", "is_active"]),
            models.Index(fields=["tenant", "effective_from", "effective_to"]),
        ]


class DetentionClaim(models.Model):
    """Detention claim raised against customer for delayed loading/unloading."""
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted to Customer"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged by Customer"
        DISPUTED = "DISPUTED", "Disputed"
        SETTLED = "SETTLED", "Settled/Paid"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"

    class ClaimType(models.TextChoices):
        DETENTION = "DETENTION", "Detention (Loading/Unloading)"
        DEMURRAGE = "DEMURRAGE", "Demurrage (Vehicle held at port/terminal)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="detention_claims")
    claim_number = models.CharField(max_length=32)
    claim_type = models.CharField(max_length=12, choices=ClaimType.choices, default=ClaimType.DETENTION)
    customer = models.ForeignKey(FleetCustomer, on_delete=models.PROTECT, related_name="detention_claims")
    dock_appointment = models.ForeignKey(DockAppointment, on_delete=models.PROTECT, related_name="detention_claims")
    trip = models.ForeignKey("FleetTrip", on_delete=models.PROTECT, related_name="detention_claims")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="detention_claims")
    
    # Detention calculation
    detention_hours = models.DecimalField(max_digits=8, decimal_places=2)
    rate_applied = models.DecimalField(max_digits=12, decimal_places=2)
    claim_amount = models.DecimalField(max_digits=18, decimal_places=2)
    free_minutes_applied = models.PositiveIntegerField()
    rule_used = models.ForeignKey(DetentionRule, null=True, blank=True, on_delete=models.SET_NULL, related_name="claims")
    
    # Supporting evidence
    evidence_photos = models.JSONField(default=list, blank=True)
    evidence_notes = models.TextField(blank=True)
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="detention_claims_submitted")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="detention_claims_acknowledged")
    settled_at = models.DateTimeField(null=True, blank=True)
    settled_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    settlement_reference = models.CharField(max_length=120, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="detention_claims_rejected")
    rejection_reason = models.TextField(blank=True)
    
    # Dispute resolution
    dispute_notes = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)
    dispute_resolved_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="detention_claims_dispute_resolved")
    
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="detention_claims_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "claim_number"], name="uniq_detention_claim_number"),
            models.CheckConstraint(condition=models.Q(detention_hours__gte=0), name="detention_hours_nonnegative"),
        ]
        indexes = [
            models.Index(fields=["tenant", "customer", "status"]),
            models.Index(fields=["tenant", "trip", "claim_type"]),
            models.Index(fields=["tenant", "status", "created_at"]),
            models.Index(fields=["tenant", "claim_number"]),
        ]

    def calculate_claim_amount(self):
        """Calculate claim amount based on detention hours and applicable rule/rate."""
        if self.claim_type == self.ClaimType.DEMURRAGE:
            # Demurrage typically charged per day
            days = (self.detention_hours / 24).quantize(Decimal("1"), rounding="ROUND_UP")
            return (days * self.rate_applied).quantize(Decimal("0.01"))
        return (self.detention_hours * self.rate_applied).quantize(Decimal("0.01"))


class DetentionDebitNote(models.Model):
    """Debit note issued to customer for detention charges."""
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        PAID = "PAID", "Paid"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="detention_debit_notes")
    debit_note_number = models.CharField(max_length=32)
    customer = models.ForeignKey(FleetCustomer, on_delete=models.PROTECT, related_name="detention_debit_notes")
    claim = models.OneToOneField(DetentionClaim, on_delete=models.PROTECT, related_name="debit_note")
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="detention_debit_notes_issued")
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "debit_note_number"], name="uniq_detention_debit_note_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "customer", "status"]),
            models.Index(fields=["tenant", "issued_at"]),
        ]


class FreightImportBatch(models.Model):
    class Status(models.TextChoices):
        REVIEW = "REVIEW", "Needs review"
        PARTIAL = "PARTIAL", "Partially reconciled"
        COMPLETED = "COMPLETED", "Reconciled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="freight_import_batches")
    filename = models.CharField(max_length=255)
    checksum_sha256 = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REVIEW)
    uploaded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "checksum_sha256"], name="uniq_freight_import_checksum")]
        indexes = [models.Index(fields=["tenant", "status", "created_at"])]


class FreightImportRow(models.Model):
    class Kind(models.TextChoices):
        REVENUE = "REVENUE", "Freight revenue"
        EXPENSE = "EXPENSE", "Trip expense"

    class Status(models.TextChoices):
        NEEDS_REVIEW = "NEEDS_REVIEW", "Needs review"
        RECONCILED = "RECONCILED", "Reconciled"
        IGNORED = "IGNORED", "Ignored"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="freight_import_rows")
    batch = models.ForeignKey(FreightImportBatch, on_delete=models.CASCADE, related_name="rows")
    row_number = models.PositiveIntegerField()
    raw_data = models.JSONField(default=dict)
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.PROTECT, related_name="imported_freight_rows")
    kind = models.CharField(max_length=10, choices=Kind.choices, blank=True)
    category = models.CharField(max_length=20, blank=True)
    description = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    is_refund = models.BooleanField(default=False)
    quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    fuel_fill_type = models.CharField(max_length=10, choices=[("UNKNOWN", "Fill type not recorded"), ("FULL", "Full tank"), ("PARTIAL", "Partial fill")], default="UNKNOWN")
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    incurred_at = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEEDS_REVIEW)
    review_note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reconciled_at = models.DateTimeField(null=True, blank=True)
    created_revenue = models.ForeignKey("TripRevenueLine", null=True, blank=True, on_delete=models.SET_NULL, related_name="import_source_rows")
    created_expense = models.ForeignKey("TripExpenseLine", null=True, blank=True, on_delete=models.SET_NULL, related_name="import_source_rows")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "batch", "row_number"], name="uniq_freight_batch_row")]
        indexes = [models.Index(fields=["tenant", "status", "batch"])]


class FleetLogisticsDocument(models.Model):
    class Kind(models.TextChoices):
        EWAY_BILL = "EWAY_BILL", "E-way bill"
        CONSIGNMENT_NOTE = "CONSIGNMENT_NOTE", "Consignment note"
        PROOF_OF_DELIVERY = "PROOF_OF_DELIVERY", "Proof of delivery"

    class Status(models.TextChoices):
        EXTRACTING = "EXTRACTING", "Extracting"
        NEEDS_REVIEW = "NEEDS_REVIEW", "Needs review"
        CONFIRMED = "CONFIRMED", "Confirmed"
        FAILED = "FAILED", "Extraction failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_logistics_documents")
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="fleet_logistics_records")
    kind = models.CharField(max_length=24, choices=Kind.choices)
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.PROTECT, related_name="logistics_documents")
    transport_order = models.ForeignKey(TransportOrder, null=True, blank=True, on_delete=models.PROTECT, related_name="logistics_documents")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.EXTRACTING)
    extracted_fields = models.JSONField(default=dict, blank=True)
    confidence = models.JSONField(default=dict, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    confirmed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="confirmed_fleet_documents")
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "status", "kind", "created_at"])]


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
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="trips")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="trips")
    transport_order = models.OneToOneField(TransportOrder, null=True, blank=True, on_delete=models.PROTECT, related_name="trip")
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
    delivery_proof = models.ForeignKey(Document, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trip_delivery_proofs")
    delivery_signature_name = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    submitted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trips_submitted")
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trips_reviewed")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_trips_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "trip_number"], name="uniq_fleet_trip_number")]
        indexes = [models.Index(fields=["tenant", "status", "starts_at"]), models.Index(fields=["tenant", "vehicle", "starts_at"]), models.Index(fields=["tenant", "driver", "starts_at"])]


class FleetTripManifestItem(models.Model):
    """A shipment allocation carried by a trip; quantities may be split across trips."""
    class Status(models.TextChoices):
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_TRANSIT = "IN_TRANSIT", "In transit"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_manifest_items")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="manifest_items")
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT, related_name="manifest_items")
    quantity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    load_unit = models.CharField(max_length=32, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ASSIGNED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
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
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT, related_name="trip_stops")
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
        constraints = [
            models.UniqueConstraint(fields=["trip", "sequence"], name="uniq_trip_stop_sequence"),
            models.CheckConstraint(condition=Q(latitude__isnull=True, longitude__isnull=True) | Q(latitude__isnull=False, longitude__isnull=False), name="trip_stop_coordinates_pair"),
            models.CheckConstraint(condition=Q(window_end__isnull=True) | Q(window_start__isnull=True) | Q(window_end__gte=models.F("window_start")), name="trip_stop_window_valid"),
        ]
        indexes = [models.Index(fields=["tenant", "trip", "sequence"]), models.Index(fields=["tenant", "order", "kind"])]


class FleetDriverSchedule(models.Model):
    class Kind(models.TextChoices):
        SHIFT = "SHIFT", "Available shift"
        LEAVE = "LEAVE", "Leave"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_schedules")
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name="schedule_entries")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    note = models.CharField(max_length=240, blank=True)
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fleet_driver_schedules_created")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="driver_schedule_end_after_start")]
        indexes = [models.Index(fields=["tenant", "driver", "kind", "starts_at", "ends_at"])]


class FleetResourceReservation(models.Model):
    """Confirmed dispatch horizon reservation; protected by locked resource checks."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_resource_reservations")
    trip = models.OneToOneField(FleetTrip, on_delete=models.CASCADE, related_name="dispatch_reservation")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="dispatch_reservations")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="dispatch_reservations")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    released_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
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
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fleet_dispatch_plans_created")
    confirmed_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fleet_dispatch_plans_confirmed_by")
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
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
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT, related_name="return_load_offers")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OFFERED, db_index=True)
    proposed_amount = models.DecimalField(max_digits=18, decimal_places=2)
    accepted_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    notes = models.CharField(max_length=500, blank=True)
    offered_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="return_load_offers_recorded")
    accepted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="return_load_offers_accepted")
    accepted_at = models.DateTimeField(null=True, blank=True)
    trip = models.OneToOneField(FleetTrip, null=True, blank=True, on_delete=models.PROTECT, related_name="return_load_booking")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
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
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)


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
        constraints = [models.UniqueConstraint(fields=["link", "event_key", "channel"], name="uniq_shipment_notice_event")]


class FleetTripLocation(models.Model):
    """Latest GPS fix projection for a trip; append-only raw history lives in FleetTripLocationSample."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_locations")
    trip = models.OneToOneField(FleetTrip, on_delete=models.CASCADE, related_name="latest_phone_location")
    reported_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_trip_locations_reported")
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
        constraints = [
            models.UniqueConstraint(fields=["tenant", "client_event_id"], name="uniq_fleet_location_event"),
            models.CheckConstraint(condition=models.Q(latitude__gte=-90, latitude__lte=90), name="fleet_location_latitude_range"),
            models.CheckConstraint(condition=models.Q(longitude__gte=-180, longitude__lte=180), name="fleet_location_longitude_range"),
        ]
        indexes = [models.Index(fields=["tenant", "captured_at"])]


class FleetTripLocationSample(models.Model):
    """Append-only GPS history used for trip playback and audit."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_location_samples")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="location_samples")
    reported_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_trip_location_samples")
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
        constraints = [
            models.UniqueConstraint(fields=["tenant", "client_event_id"], name="uniq_fleet_location_sample_event"),
            models.CheckConstraint(condition=models.Q(latitude__gte=-90, latitude__lte=90), name="fleet_sample_latitude_range"),
            models.CheckConstraint(condition=models.Q(longitude__gte=-180, longitude__lte=180), name="fleet_sample_longitude_range"),
        ]
        indexes = [models.Index(fields=["tenant", "trip", "captured_at"]) ]


class FleetGpsDevice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_gps_devices")
    provider = models.CharField(max_length=32)
    device_id = models.CharField(max_length=128)
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="gps_devices")
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_gps_devices_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider", "device_id"], name="uniq_fleet_gps_provider_device")]
        indexes = [models.Index(fields=["tenant", "active", "provider"])]


class FleetGeofence(models.Model):
    class SiteType(models.TextChoices):
        FACTORY = "FACTORY", "Factory"
        WAREHOUSE = "WAREHOUSE", "Warehouse"
        CUSTOMER = "CUSTOMER", "Customer"
        OTHER = "OTHER", "Other"

    class Shape(models.TextChoices):
        CIRCLE = "CIRCLE", "Circle"
        POLYGON = "POLYGON", "Polygon"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_geofences")
    name = models.CharField(max_length=160)
    site_type = models.CharField(max_length=16, choices=SiteType.choices, default=SiteType.OTHER)
    active = models.BooleanField(default=True)
    current_version = models.PositiveIntegerField(default=1)
    dwell_alert_minutes = models.PositiveSmallIntegerField(default=60, help_text="Raise a review case after this many minutes inside; zero disables dwell alerts.")
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fleet_geofences_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_fleet_geofence_name")]
        indexes = [models.Index(fields=["tenant", "active", "site_type"])]


class FleetGeofenceVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    geofence = models.ForeignKey(FleetGeofence, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    shape = models.CharField(max_length=12, choices=FleetGeofence.Shape.choices)
    geometry = models.JSONField()
    reason = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fleet_geofence_versions_created")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["geofence", "version"], name="uniq_fleet_geofence_version")]
        ordering = ["geofence_id", "-version"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Geofence versions are immutable; create a new version instead.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Geofence versions are immutable.")


class FleetGeofenceTripState(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_geofence_trip_states")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="geofence_states")
    geofence = models.ForeignKey(FleetGeofence, on_delete=models.CASCADE, related_name="trip_states")
    version = models.PositiveIntegerField()
    inside = models.BooleanField(null=True, blank=True)
    candidate_inside = models.BooleanField(null=True, blank=True)
    candidate_count = models.PositiveSmallIntegerField(default=0)
    candidate_since = models.DateTimeField(null=True, blank=True)
    last_sample_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "trip", "geofence"], name="uniq_fleet_geofence_trip_state")]
        indexes = [models.Index(fields=["tenant", "trip", "updated_at"])]


class FleetGeofenceEvent(models.Model):
    class EventType(models.TextChoices):
        ARRIVAL = "ARRIVAL", "Arrival"
        DEPARTURE = "DEPARTURE", "Departure"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_geofence_events")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="geofence_events")
    geofence = models.ForeignKey(FleetGeofence, on_delete=models.PROTECT, related_name="events")
    version = models.PositiveIntegerField()
    source_sample = models.ForeignKey(FleetTripLocationSample, on_delete=models.PROTECT, related_name="geofence_events")
    event_type = models.CharField(max_length=12, choices=EventType.choices)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    occurred_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "geofence", "source_sample"], name="uniq_fleet_geofence_event_sample")]
        indexes = [models.Index(fields=["tenant", "occurred_at"]), models.Index(fields=["tenant", "trip", "occurred_at"])]


class FleetStopEpisode(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"
        INTERRUPTED = "INTERRUPTED", "Interrupted by GPS gap"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_stop_episodes")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="stop_episodes")
    inside_geofence = models.ForeignKey(FleetGeofence, null=True, blank=True, on_delete=models.SET_NULL, related_name="stop_episodes")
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
    exception_case = models.ForeignKey("fleet.FleetExceptionCase", null=True, blank=True, on_delete=models.SET_NULL, related_name="stop_episodes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "trip"], condition=models.Q(ended_at__isnull=True), name="uniq_open_fleet_stop_episode")]
        indexes = [models.Index(fields=["tenant", "started_at"]), models.Index(fields=["tenant", "trip", "status"])]


class FleetGeofenceDwellEpisode(models.Model):
    class EndReason(models.TextChoices):
        DEPARTURE = "DEPARTURE", "Departure"
        GPS_GAP = "GPS_GAP", "GPS gap"
        BOUNDARY_CHANGED = "BOUNDARY_CHANGED", "Boundary changed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_geofence_dwell_episodes")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="geofence_dwell_episodes")
    geofence = models.ForeignKey(FleetGeofence, on_delete=models.PROTECT, related_name="dwell_episodes")
    version = models.PositiveIntegerField()
    started_at = models.DateTimeField()
    last_sample_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    end_reason = models.CharField(max_length=24, choices=EndReason.choices, blank=True)
    sample_count = models.PositiveIntegerField(default=1)
    last_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    last_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    exception_case = models.ForeignKey("fleet.FleetExceptionCase", null=True, blank=True, on_delete=models.SET_NULL, related_name="geofence_dwell_episodes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "trip", "geofence"], condition=models.Q(ended_at__isnull=True), name="uniq_open_fleet_geofence_dwell")]
        indexes = [models.Index(fields=["tenant", "started_at"]), models.Index(fields=["tenant", "trip", "geofence", "ended_at"])]


class FleetRouteProviderAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        UPDATED = "UPDATED", "Updated"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_route_provider_attempts")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="route_provider_attempts")
    provider = models.CharField(max_length=32, default="GOOGLE_ROUTES")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    requested_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    response_code = models.PositiveSmallIntegerField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    eta_at = models.DateTimeField(null=True, blank=True)
    distance_m = models.PositiveIntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=32, blank=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "requested_at"]), models.Index(fields=["tenant", "trip", "requested_at"]), models.Index(fields=["tenant", "status", "requested_at"])]


class FleetRouteSnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_route_snapshots")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="route_snapshots")
    version = models.PositiveIntegerField()
    provider = models.CharField(max_length=32, default="GOOGLE_ROUTES")
    route_fingerprint = models.CharField(max_length=64)
    route_path = models.JSONField()
    distance_m = models.PositiveIntegerField()
    duration_seconds = models.PositiveIntegerField()
    destination = models.CharField(max_length=240)
    generated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["trip", "version"], name="uniq_fleet_route_snapshot_version"),
            models.UniqueConstraint(fields=["trip", "route_fingerprint"], name="uniq_fleet_route_snapshot_fingerprint"),
        ]
        indexes = [models.Index(fields=["tenant", "trip", "version"])]


class FleetRouteDeviationEpisode(models.Model):
    class Status(models.TextChoices):
        CANDIDATE = "CANDIDATE", "Candidate"
        ACTIVE = "ACTIVE", "Confirmed deviation"
        CLOSED = "CLOSED", "Rejoined route"
        INTERRUPTED = "INTERRUPTED", "Interrupted by GPS gap"
        EXEMPTED = "EXEMPTED", "Planned site stop"
        SUPERSEDED = "SUPERSEDED", "Route plan changed"

    class EndReason(models.TextChoices):
        REJOINED = "REJOINED", "Rejoined route"
        GPS_GAP = "GPS_GAP", "GPS gap"
        PLANNED_SITE = "PLANNED_SITE", "Inside planned site"
        ROUTE_UPDATED = "ROUTE_UPDATED", "Route updated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_route_deviation_episodes")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="route_deviation_episodes")
    route_snapshot = models.ForeignKey(FleetRouteSnapshot, on_delete=models.PROTECT, related_name="deviation_episodes")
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
    exception_case = models.ForeignKey("fleet.FleetExceptionCase", null=True, blank=True, on_delete=models.SET_NULL, related_name="route_deviation_episodes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "trip"], condition=models.Q(status__in=["CANDIDATE", "ACTIVE"]), name="uniq_open_fleet_route_deviation")]
        indexes = [models.Index(fields=["tenant", "trip", "status"]), models.Index(fields=["tenant", "candidate_since"])]


class TripRevenueLine(models.Model):
    class ReviewStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_revenue")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="revenue_lines")
    description = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    is_estimated = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)


class TripExpenseLine(models.Model):
    class Category(models.TextChoices):
        FUEL = "FUEL", "Fuel"
        TOLL = "TOLL", "Toll / FASTag"
        LOADING = "LOADING", "Loading / unloading"
        ALLOWANCE = "ALLOWANCE", "Food / allowance"
        PERMIT = "PERMIT", "Permit"
        REPAIR = "REPAIR", "Repair / maintenance"
        PARKING = "PARKING", "Parking"
        COMMISSION = "COMMISSION", "Commission"
        OTHER = "OTHER", "Other"

    class ReviewStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class FuelFillType(models.TextChoices):
        UNKNOWN = "UNKNOWN", "Fill type not recorded"
        FULL = "FULL", "Full tank"
        PARTIAL = "PARTIAL", "Partial fill"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_trip_expenses")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="expense_lines")
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    is_refund = models.BooleanField(default=False, help_text="Fuel card or station credit; reduces net fuel spend and is not a new fill.")
    budgeted_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    fuel_fill_type = models.CharField(max_length=10, choices=FuelFillType.choices, default=FuelFillType.UNKNOWN)
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    incurred_at = models.DateField(null=True, blank=True)
    payee = models.CharField(max_length=160, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    paid_by_driver = models.BooleanField(default=False, help_text="Mark expenses paid personally by the driver; approved lines are reimbursable through salary.")
    idempotency_key = models.UUIDField(null=True, blank=True)
    receipt = models.ForeignKey(Document, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_expenses")
    is_estimated = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.DRAFT)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "idempotency_key"], condition=models.Q(idempotency_key__isnull=False), name="uniq_fleet_expense_idempotency")]
        indexes = [models.Index(fields=["tenant", "status", "category"]), models.Index(fields=["tenant", "trip", "incurred_at"])]


class TripProfitabilitySummary(models.Model):
    """Aggregated profitability metrics per trip, vehicle, driver, customer, and lane."""
    class Period(models.TextChoices):
        TRIP = "TRIP", "Per Trip"
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        YEARLY = "YEARLY", "Yearly"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="trip_profitability_summaries")
    trip = models.OneToOneField(FleetTrip, on_delete=models.CASCADE, related_name="profitability_summary")
    period = models.CharField(max_length=12, choices=Period.choices, default=Period.TRIP)
    period_start = models.DateField()
    period_end = models.DateField()
    
    # Revenue breakdown
    freight_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    detention_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    additional_service_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Expense breakdown
    fuel_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    toll_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    loading_unloading_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    allowance_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    permit_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    repair_maintenance_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    parking_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    commission_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    other_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    driver_salary_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    detention_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Calculated metrics
    gross_margin = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    margin_percentage = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
    revenue_per_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    expense_per_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    margin_per_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    fuel_efficiency_kmpl = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    
    # Cost center dimensions
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="profitability_summaries")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="profitability_summaries")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.PROTECT, related_name="profitability_summaries")
    origin = models.CharField(max_length=180, blank=True)
    destination = models.CharField(max_length=180, blank=True)
    lane_key = models.CharField(max_length=360, blank=True)  # origin|destination hash
    
    # Status
    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="finalized_profitability")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "period", "period_start", "period_end"]),
            models.Index(fields=["tenant", "vehicle", "period_start"]),
            models.Index(fields=["tenant", "driver", "period_start"]),
            models.Index(fields=["tenant", "customer", "period_start"]),
            models.Index(fields=["tenant", "lane_key", "period_start"]),
            models.Index(fields=["tenant", "is_finalized"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "trip"], name="uniq_trip_profitability"),
        ]

    def calculate_margin(self):
        self.gross_margin = self.total_revenue - self.total_expense
        if self.total_revenue > 0:
            self.margin_percentage = (self.gross_margin / self.total_revenue * 100).quantize(Decimal("0.01"))
        if self.trip.route_distance_m:
            distance_km = Decimal(self.trip.route_distance_m) / Decimal("1000")
            if distance_km > 0:
                self.revenue_per_km = (self.total_revenue / distance_km).quantize(Decimal("0.01"))
                self.expense_per_km = (self.total_expense / distance_km).quantize(Decimal("0.01"))
                self.margin_per_km = (self.gross_margin / distance_km).quantize(Decimal("0.01"))


class TripCostCenter(models.Model):
    """Cost center tracking for detailed allocation and analysis."""
    class CostCenterType(models.TextChoices):
        VEHICLE = "VEHICLE", "Vehicle"
        DRIVER = "DRIVER", "Driver"
        CUSTOMER = "CUSTOMER", "Customer"
        LANE = "LANE", "Lane (Route)"
        BRANCH = "BRANCH", "Branch"
        PROJECT = "PROJECT", "Project"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="trip_cost_centers")
    cost_center_type = models.CharField(max_length=16, choices=CostCenterType.choices)
    cost_center_id = models.UUIDField()  # References Vehicle/Driver/Customer/Lane
    cost_center_name = models.CharField(max_length=180)
    cost_center_code = models.CharField(max_length=64, blank=True)
    
    period_start = models.DateField()
    period_end = models.DateField()
    
    # Aggregated metrics
    trip_count = models.PositiveIntegerField(default=0)
    total_distance_km = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    gross_margin = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    margin_percentage = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
    
    # Detailed breakdowns (JSON for flexibility)
    revenue_breakdown = models.JSONField(default=dict, blank=True)
    expense_breakdown = models.JSONField(default=dict, blank=True)
    
    # Top trips
    top_profitable_trips = models.JSONField(default=list, blank=True)  # [{trip_id, margin, margin_pct}]
    top_loss_trips = models.JSONField(default=list, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "cost_center_type", "period_start", "period_end"]),
            models.Index(fields=["tenant", "cost_center_type", "cost_center_id"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "cost_center_type", "cost_center_id", "period_start", "period_end"],
                name="uniq_trip_cost_center"
            ),
        ]


class FleetTollTransaction(models.Model):
    class MatchStatus(models.TextChoices):
        MATCHED = "MATCHED", "Matched to Trip"
        UNMATCHED = "UNMATCHED", "Unmatched"
        IGNORED = "IGNORED", "Ignored"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_toll_transactions")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="toll_transactions")
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL, related_name="toll_transactions")
    expense_line = models.ForeignKey("TripExpenseLine", null=True, blank=True, on_delete=models.SET_NULL, related_name="toll_transactions")
    toll_plaza = models.CharField(max_length=180)
    transaction_id = models.CharField(max_length=100)
    tag_id = models.CharField(max_length=80, blank=True)
    transaction_time = models.DateTimeField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    lane = models.CharField(max_length=40, blank=True)
    match_status = models.CharField(max_length=16, choices=MatchStatus.choices, default=MatchStatus.UNMATCHED)
    raw_payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "transaction_id"], name="uniq_fleet_toll_tx_id")
        ]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "transaction_time"]),
            models.Index(fields=["tenant", "match_status"]),
        ]


class FleetFuelBudget(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_fuel_budgets")
    vehicle = models.OneToOneField(FleetVehicle, on_delete=models.CASCADE, related_name="fuel_budget")
    monthly_budget = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    trip_budget = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    expected_efficiency_km_per_litre = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    updated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "vehicle"], name="uniq_tenant_vehicle_fuel_budget")]


class FuelIndentRequest(models.Model):
    """Driver fuel indent requests with approval workflow."""
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        FULFILLED = "FULFILLED", "Fulfilled"
        CANCELLED = "CANCELLED", "Cancelled"

    class FuelType(models.TextChoices):
        DIESEL = "DIESEL", "Diesel"
        PETROL = "PETROL", "Petrol"
        CNG = "CNG", "CNG"
        EV_CHARGE = "EV_CHARGE", "EV Charging"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fuel_indent_requests")
    indent_number = models.CharField(max_length=32)
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="fuel_indent_requests")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="fuel_indent_requests")
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.SET_NULL, related_name="fuel_indent_requests")
    
    requested_quantity_litres = models.DecimalField(max_digits=10, decimal_places=2)
    fuel_type = models.CharField(max_length=12, choices=FuelType.choices, default=FuelType.DIESEL)
    estimated_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    current_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    expected_efficiency_kmpl = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    preferred_station = models.CharField(max_length=180, blank=True)
    location_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    urgency = models.CharField(max_length=12, choices=[
        ("LOW", "Low"), ("NORMAL", "Normal"), ("HIGH", "High"), ("EMERGENCY", "Emergency")
    ], default="NORMAL")
    notes = models.TextField(blank=True)
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    requested_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="fuel_indents_requested")
    requested_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="fuel_indents_approved")
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    approved_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    # Fulfillment
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    fulfilled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="fuel_indents_fulfilled")
    actual_quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    actual_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    station_name = models.CharField(max_length=180, blank=True)
    station_receipt_number = models.CharField(max_length=80, blank=True)
    receipt_document = models.ForeignKey("documents.Document", on_delete=models.SET_NULL, null=True, blank=True, related_name="fuel_indent_receipts")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "indent_number"], name="uniq_fuel_indent_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "driver", "status"]),
            models.Index(fields=["tenant", "status", "requested_at"]),
        ]


class FuelWallet(models.Model):
    """Fuel wallet for vehicles/drivers - holds pre-approved fuel balance."""
    class WalletType(models.TextChoices):
        VEHICLE = "VEHICLE", "Vehicle Wallet"
        DRIVER = "DRIVER", "Driver Wallet"
        FLEET = "FLEET", "Fleet Wallet"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fuel_wallets")
    wallet_type = models.CharField(max_length=12, choices=WalletType.choices, default=WalletType.VEHICLE)
    vehicle = models.OneToOneField(FleetVehicle, on_delete=models.CASCADE, null=True, blank=True, related_name="fuel_wallet")
    driver = models.OneToOneField(FleetDriver, on_delete=models.CASCADE, null=True, blank=True, related_name="fuel_wallet")
    wallet_name = models.CharField(max_length=120)
    balance = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="INR")
    credit_limit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    is_active = models.BooleanField(default=True)
    last_transaction_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fuel_wallets_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "wallet_type", "is_active"]),
            models.Index(fields=["tenant", "vehicle"]),
            models.Index(fields=["tenant", "driver"]),
        ]


class FuelWalletTransaction(models.Model):
    """Transactions on fuel wallet - credit, debit, refund, adjustment."""
    class TransactionType(models.TextChoices):
        CREDIT = "CREDIT", "Credit (Top-up)"
        DEBIT = "DEBIT", "Debit (Fuel Purchase)"
        REFUND = "REFUND", "Refund"
        ADJUSTMENT = "ADJUSTMENT", "Manual Adjustment"
        TRANSFER = "TRANSFER", "Transfer between wallets"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        REVERSED = "REVERSED", "Reversed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fuel_wallet_transactions")
    wallet = models.ForeignKey(FuelWallet, on_delete=models.CASCADE, related_name="transactions")
    transaction_type = models.CharField(max_length=12, choices=TransactionType.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    balance_before = models.DecimalField(max_digits=18, decimal_places=2)
    balance_after = models.DecimalField(max_digits=18, decimal_places=2)
    description = models.CharField(max_length=240)
    reference_type = models.CharField(max_length=40, blank=True)  # 'indent', 'card', 'manual'
    reference_id = models.UUIDField(null=True, blank=True)
    fuel_card_transaction = models.ForeignKey("FleetFuelCardTransaction", null=True, blank=True, on_delete=models.SET_NULL, related_name="wallet_transactions")
    processed_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fuel_wallet_transactions_processed")
    processed_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "idempotency_key"], condition=models.Q(idempotency_key__isnull=False), name="uniq_fuel_wallet_tx_idempotency"),
        ]
        indexes = [
            models.Index(fields=["tenant", "wallet", "created_at"]),
            models.Index(fields=["tenant", "reference_type", "reference_id"]),
        ]


class FleetFuelCardTransaction(models.Model):
    """Fuel card transactions imported from card provider."""
    class MatchStatus(models.TextChoices):
        MATCHED = "MATCHED", "Matched to Indent"
        UNMATCHED = "UNMATCHED", "Unmatched"
        IGNORED = "IGNORED", "Ignored"
        DISPUTED = "DISPUTED", "Disputed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_fuel_card_transactions")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="fuel_card_transactions")
    driver = models.ForeignKey(FleetDriver, null=True, blank=True, on_delete=models.SET_NULL, related_name="fuel_card_transactions")
    indent = models.ForeignKey(FuelIndentRequest, null=True, blank=True, on_delete=models.SET_NULL, related_name="card_transactions")
    
    card_number = models.CharField(max_length=20)  # Masked
    card_provider = models.CharField(max_length=80)  # e.g., "IOCL", "HP", "BPCL", "Shell"
    transaction_id = models.CharField(max_length=100)
    station_name = models.CharField(max_length=180)
    station_code = models.CharField(max_length=40, blank=True)
    station_address = models.TextField(blank=True)
    station_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    station_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    fuel_type = models.CharField(max_length=20, default="DIESEL")
    quantity_litres = models.DecimalField(max_digits=10, decimal_places=2)
    rate_per_litre = models.DecimalField(max_digits=10, decimal_places=2)
    gross_amount = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    net_amount = models.DecimalField(max_digits=14, decimal_places=2)
    
    transaction_datetime = models.DateTimeField()
    vehicle_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    vehicle_registration = models.CharField(max_length=24, blank=True)
    
    match_status = models.CharField(max_length=12, choices=MatchStatus.choices, default=MatchStatus.UNMATCHED)
    matched_at = models.DateTimeField(null=True, blank=True)
    matched_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="fuel_card_matches")
    
    raw_payload = models.JSONField(default=dict, blank=True)
    imported_batch_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "card_provider", "transaction_id"], name="uniq_fleet_fuel_card_tx"),
        ]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "transaction_datetime"]),
            models.Index(fields=["tenant", "match_status"]),
            models.Index(fields=["tenant", "card_provider", "transaction_datetime"]),
        ]


class FleetFASTagTransaction(models.Model):
    """FASTag toll transactions imported from provider (e.g., NHAI, ICICI, HDFC)."""
    class MatchStatus(models.TextChoices):
        MATCHED = "MATCHED", "Matched to Trip"
        UNMATCHED = "UNMATCHED", "Unmatched"
        IGNORED = "IGNORED", "Ignored"
        DISPUTED = "DISPUTED", "Disputed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_fastag_transactions")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="fastag_transactions")
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL, related_name="fastag_transactions")
    expense_line = models.ForeignKey("TripExpenseLine", null=True, blank=True, on_delete=models.SET_NULL, related_name="fastag_transactions")
    
    tag_id = models.CharField(max_length=80)
    vehicle_registration = models.CharField(max_length=24)
    toll_plaza = models.CharField(max_length=180)
    plaza_code = models.CharField(max_length=40, blank=True)
    transaction_id = models.CharField(max_length=100)
    transaction_datetime = models.DateTimeField()
    entry_lane = models.CharField(max_length=40, blank=True)
    exit_lane = models.CharField(max_length=40, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    vehicle_class = models.CharField(max_length=20, blank=True)
    match_status = models.CharField(max_length=16, choices=MatchStatus.choices, default=MatchStatus.UNMATCHED)
    raw_payload = models.JSONField(default=dict, blank=True)
    imported_batch_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "transaction_id"], name="uniq_fleet_fastag_tx_id"),
        ]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "transaction_datetime"]),
            models.Index(fields=["tenant", "match_status"]),
        ]


class DriverSalaryRecord(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Awaiting approval"
        APPROVED = "APPROVED", "Approved"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially paid"
        PAID = "PAID", "Paid"
        SETTLED = "SETTLED", "Settled by advance recovery"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_salaries")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="salary_records")
    period_start = models.DateField(help_text="First day of the salary month")
    settlement_number = models.PositiveSmallIntegerField(default=1)
    salary_amount = models.DecimalField(max_digits=18, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    submitted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="driver_salaries_submitted")
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="driver_salaries_approved")
    approved_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=240, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "driver", "period_start", "settlement_number"], name="uniq_fleet_driver_salary_settlement")]
        indexes = [models.Index(fields=["tenant", "period_start"]), models.Index(fields=["tenant", "status", "period_start"])]

    @property
    def trip_earnings_amount(self):
        return self.trip_earnings.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    @property
    def gross_earnings_amount(self):
        return self.salary_amount + self.trip_earnings_amount + self.driver_expense_reimbursement_amount

    @property
    def driver_expense_reimbursement_amount(self):
        return self.expense_settlements.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")


class DriverExpenseSettlement(models.Model):
    """Immutable amount snapshot for an approved expense reimbursed to its driver."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_expense_settlements")
    salary_record = models.ForeignKey(DriverSalaryRecord, on_delete=models.PROTECT, related_name="expense_settlements")
    expense = models.OneToOneField(TripExpenseLine, on_delete=models.PROTECT, related_name="driver_settlement")
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "salary_record"])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Driver expense settlement snapshots are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Driver expense settlement snapshots are immutable.")


class DriverSalaryPayment(models.Model):
    source_account = models.ForeignKey("settlements.SourceAccount", null=True, blank=True, on_delete=models.PROTECT)
    currency = models.CharField(max_length=3, blank=True, default="")
    provenance_note = models.CharField(max_length=500, blank=True)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_salary_payments")
    salary_record = models.ForeignKey(DriverSalaryRecord, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    payment_date = models.DateField(default=timezone.localdate)
    payment_reference = models.CharField(max_length=120, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "idempotency_key"], condition=models.Q(idempotency_key__isnull=False), name="uniq_fleet_salary_payment_idempotency")]
        indexes = [models.Index(fields=["tenant", "payment_date"])]


class DriverSalaryAdjustment(models.Model):
    class Kind(models.TextChoices):
        DEDUCTION = "DEDUCTION", "Deduction"
        PAYMENT_REVERSAL = "PAYMENT_REVERSAL", "Payment reversal"

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Awaiting approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_salary_adjustments")
    salary_record = models.ForeignKey(DriverSalaryRecord, on_delete=models.PROTECT, related_name="adjustments")
    kind = models.CharField(max_length=24, choices=Kind.choices)
    category = models.CharField(max_length=60, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    reason = models.CharField(max_length=240)
    evidence = models.ForeignKey(Document, null=True, blank=True, on_delete=models.SET_NULL, related_name="driver_salary_adjustments")
    original_payment = models.ForeignKey(DriverSalaryPayment, null=True, blank=True, on_delete=models.PROTECT, related_name="reversals")
    adjustment_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    submitted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="driver_salary_adjustments_submitted")
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="driver_salary_adjustments_approved")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=240, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "idempotency_key"], condition=Q(idempotency_key__isnull=False), name="uniq_fleet_salary_adjustment_idempotency")]
        indexes = [models.Index(fields=["tenant", "status", "adjustment_date"])]


class DriverAdvance(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED", "Partially recovered"
        RECOVERED = "RECOVERED", "Recovered"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_advances")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="advances")
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    given_date = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=120, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "idempotency_key"], condition=Q(idempotency_key__isnull=False), name="uniq_fleet_driver_advance_idempotency")]
        indexes = [models.Index(fields=["tenant", "driver", "given_date"])]


class DriverAdvanceRecovery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_advance_recoveries")
    advance = models.ForeignKey(DriverAdvance, on_delete=models.PROTECT, related_name="recoveries")
    salary_record = models.ForeignKey(DriverSalaryRecord, on_delete=models.PROTECT, related_name="advance_recoveries")
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    idempotency_key = models.UUIDField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "idempotency_key"], condition=Q(idempotency_key__isnull=False), name="uniq_fleet_advance_recovery_idempotency")]
        indexes = [models.Index(fields=["tenant", "salary_record", "created_at"]), models.Index(fields=["tenant", "advance", "created_at"])]


class DriverPayPolicy(models.Model):
    class Basis(models.TextChoices):
        MONTHLY = "MONTHLY", "Monthly salary"
        PER_TRIP = "PER_TRIP", "Per trip"
        PER_KILOMETRE = "PER_KILOMETRE", "Per kilometre"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_pay_policies")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="pay_policies")
    basis = models.CharField(max_length=20, choices=Basis.choices)
    rate = models.DecimalField(max_digits=18, decimal_places=2)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "driver", "effective_from"], name="uniq_driver_pay_policy_effective_start")]
        indexes = [models.Index(fields=["tenant", "driver", "effective_from"])]


class DriverTripEarning(models.Model):
    class Basis(models.TextChoices):
        PER_TRIP = "PER_TRIP", "Per trip"
        PER_KILOMETRE = "PER_KILOMETRE", "Per kilometre"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_trip_earnings")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="trip_earnings")
    trip = models.OneToOneField(FleetTrip, on_delete=models.PROTECT, related_name="driver_earning")
    policy = models.ForeignKey(DriverPayPolicy, on_delete=models.PROTECT, related_name="earnings")
    salary_record = models.ForeignKey(DriverSalaryRecord, null=True, blank=True, on_delete=models.PROTECT, related_name="trip_earnings")
    basis = models.CharField(max_length=20, choices=Basis.choices)
    trip_date = models.DateField()
    units = models.DecimalField(max_digits=12, decimal_places=2)
    rate_snapshot = models.DecimalField(max_digits=18, decimal_places=2)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "driver", "trip_date"])]


class FleetExceptionCase(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_exception_cases")
    source_key = models.CharField(max_length=160)
    category = models.CharField(max_length=64)
    evidence = models.JSONField(default=dict)
    status = models.CharField(max_length=16, default="OPEN", choices=[("OPEN", "Open"), ("CONFIRMED", "Confirmed"), ("DISMISSED", "Dismissed"), ("RESOLVED", "Resolved")])
    owner = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_fleet_exceptions")
    due_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=1000, blank=True)
    public_resolution = models.CharField(max_length=1000, blank=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_fleet_exceptions")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "source_key"], name="uniq_fleet_exception_source")]
        indexes = [models.Index(fields=["tenant", "status", "due_at"])]


class FleetReminderDelivery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_reminder_deliveries")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="fleet_reminder_deliveries")
    reminder_key = models.CharField(max_length=100)
    reminder_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "recipient", "reminder_key", "reminder_date"], name="uniq_fleet_reminder_delivery")]


class TripDeliveryProof(models.Model):
    class VerificationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending Verification"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class DeliveryMethod(models.TextChoices):
        DRIVER_APP = "DRIVER_APP", "Driver Mobile App"
        DRIVER_LINK = "DRIVER_LINK", "Secure Driver Link"
        CUSTOMER_PORTAL = "CUSTOMER_PORTAL", "Customer Portal"
        MANUAL = "MANUAL", "Manual Entry"

    class OTPStatus(models.TextChoices):
        PENDING = "PENDING", "OTP Pending"
        VERIFIED = "VERIFIED", "OTP Verified"
        EXPIRED = "EXPIRED", "OTP Expired"
        FAILED = "FAILED", "OTP Failed"

    trip = models.OneToOneField(FleetTrip, on_delete=models.CASCADE, related_name="epod")
    receiver_name = models.CharField(max_length=160)
    receiver_phone = models.CharField(max_length=32, blank=True)
    shortage = models.CharField(max_length=500, blank=True)
    damage = models.CharField(max_length=500, blank=True)
    photo_count = models.PositiveSmallIntegerField(default=0)
    pdf = models.BinaryField()
    captured_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    captured_at = models.DateTimeField(auto_now_add=True)
    delivery_method = models.CharField(max_length=20, choices=DeliveryMethod.choices, default=DeliveryMethod.DRIVER_APP)
    
    # GPS Geo-stamp
    delivery_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_accuracy_m = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    delivery_altitude_m = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    gps_captured_at = models.DateTimeField(null=True, blank=True)
    gps_source = models.CharField(max_length=20, blank=True)  # 'device', 'photo_exif', 'manual'
    
    # Customer Signature
    signature_image = models.BinaryField(null=True, blank=True)
    signature_captured_at = models.DateTimeField(null=True, blank=True)
    signature_device_info = models.JSONField(default=dict, blank=True)
    
    # OTP Verification
    otp_status = models.CharField(max_length=16, choices=OTPStatus.choices, default=OTPStatus.PENDING)
    otp_code = models.CharField(max_length=6, blank=True)
    otp_sent_at = models.DateTimeField(null=True, blank=True)
    otp_verified_at = models.DateTimeField(null=True, blank=True)
    otp_attempts = models.PositiveSmallIntegerField(default=0)
    max_otp_attempts = models.PositiveSmallIntegerField(default=3)
    
    # Verification
    verification_status = models.CharField(max_length=24, choices=VerificationStatus.choices, default=VerificationStatus.PENDING)
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="pod_verifications")
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_notes = models.TextField(blank=True)
    shortage_claim_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    damage_claim_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    
    # Auto-invoice trigger
    invoice_generated = models.BooleanField(default=False)
    invoice_generated_at = models.DateTimeField(null=True, blank=True)
    generated_invoice = models.ForeignKey("TransportInvoice", null=True, blank=True, on_delete=models.SET_NULL, related_name="source_pod")
    
    # Metadata
    device_info = models.JSONField(default=dict, blank=True)
    photo_metadata = models.JSONField(default=list, blank=True)  # EXIF data from photos

    class Meta:
        indexes = [
            models.Index(fields=["trip", "verification_status"]),
            models.Index(fields=["trip", "otp_status"]),
            models.Index(fields=["captured_at"]),
            models.Index(fields=["invoice_generated"]),
        ]

    def is_delivery_location_verified(self, geofence_radius_m=100):
        """Check if delivery location matches expected destination within radius."""
        if not self.delivery_latitude or not self.delivery_longitude:
            return False
        if not self.trip.destination_latitude or not self.trip.destination_longitude:
            return False
        from math import radians, sin, cos, sqrt, atan2
        R = 6371000  # Earth radius in meters
        lat1, lon1 = radians(float(self.delivery_latitude)), radians(float(self.delivery_longitude))
        lat2, lon2 = radians(float(self.trip.destination_latitude)), radians(float(self.trip.destination_longitude))
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        distance = R * c
        return distance <= geofence_radius_m


class CustomerBillingContract(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    customer = models.ForeignKey(FleetCustomer, on_delete=models.PROTECT, related_name="billing_contracts")
    reference = models.CharField(max_length=80)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    freight_rate = models.DecimalField(max_digits=12, decimal_places=2)
    payment_days = models.PositiveSmallIntegerField(default=30)
    terms = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["customer", "reference"], name="fleet_unique_customer_contract_ref")]


class CustomerServiceRate(models.Model):
    contract = models.ForeignKey(CustomerBillingContract, on_delete=models.CASCADE, related_name="rates")
    code = models.SlugField(max_length=40)
    name = models.CharField(max_length=120)
    unit = models.CharField(max_length=32)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["contract", "code"], name="fleet_unique_contract_service_code")]


class TripBillableService(models.Model):
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="billable_services")
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT)
    rate = models.ForeignKey(CustomerServiceRate, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=9, decimal_places=3)
    note = models.CharField(max_length=240, blank=True)
    recorded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["trip", "order", "rate"], name="fleet_unique_trip_order_service")]


class TransportInvoice(models.Model):
    """Customer receivable generated from a completed, evidenced transport trip."""
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially paid"
        PAID = "PAID", "Paid"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="transport_invoices")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.PROTECT, related_name="transport_invoices")
    order = models.OneToOneField(TransportOrder, on_delete=models.PROTECT, related_name="customer_invoice")
    trip = models.ForeignKey(FleetTrip, on_delete=models.PROTECT, related_name="customer_invoices")
    invoice_number = models.CharField(max_length=64)
    invoice_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    is_rcm = models.BooleanField(default=False)
    irn = models.CharField(max_length=80, blank=True)
    ack_number = models.CharField(max_length=64, blank=True)
    billing_snapshot = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    notes = models.CharField(max_length=240, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="transport_invoices_issued")
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="transport_invoices_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "invoice_number"], name="uniq_transport_invoice_number")]
        indexes = [models.Index(fields=["tenant", "status", "due_date"])]


class TransportCollection(models.Model):
    class Method(models.TextChoices):
        BANK = "BANK", "Bank transfer"
        CASH = "CASH", "Cash"
        UPI = "UPI", "UPI"
        CHEQUE = "CHEQUE", "Cheque"
        OTHER = "OTHER", "Other"

    source_account = models.ForeignKey("settlements.SourceAccount", null=True, blank=True, on_delete=models.PROTECT)
    currency = models.CharField(max_length=3, blank=True, default="")
    provenance_note = models.CharField(max_length=500, blank=True)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="transport_collections")
    invoice = models.ForeignKey(TransportInvoice, on_delete=models.PROTECT, related_name="collections")
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    received_date = models.DateField(default=timezone.localdate)
    method = models.CharField(max_length=12, choices=Method.choices, default=Method.BANK)
    reference = models.CharField(max_length=120, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "idempotency_key"], condition=Q(idempotency_key__isnull=False), name="uniq_transport_collection_idempotency")]
        indexes = [models.Index(fields=["tenant", "received_date"])]


class TransportCreditNote(models.Model):
    class Status(models.TextChoices):
        ISSUED = "ISSUED", "Issued"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="transport_credit_notes")
    invoice = models.ForeignKey(TransportInvoice, on_delete=models.PROTECT, related_name="credit_notes")
    credit_note_number = models.CharField(max_length=64)
    credit_note_date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ISSUED)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "credit_note_number"], name="uniq_transport_credit_note_number")]
        indexes = [models.Index(fields=["tenant", "invoice", "credit_note_date"])]


# =============================================================================
# TYRE LIFECYCLE & RETREADING TRACKER
# =============================================================================

class TyreBrand(models.Model):
    """Tyre brand/master data for cost tracking."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tyre_brands")
    name = models.CharField(max_length=100)
    manufacturer = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_tyre_brand_tenant")]
        indexes = [models.Index(fields=["tenant", "is_active"])]

    def __str__(self):
        return self.name


class TyreModel(models.Model):
    """Specific tyre model/pattern within a brand."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tyre_models")
    brand = models.ForeignKey(TyreBrand, on_delete=models.PROTECT, related_name="models")
    name = models.CharField(max_length=100)
    size = models.CharField(max_length=50)  # e.g., "295/80R22.5"
    ply_rating = models.CharField(max_length=20, blank=True)
    load_index = models.CharField(max_length=10, blank=True)
    speed_symbol = models.CharField(max_length=5, blank=True)
    original_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2)
    max_retreads_allowed = models.PositiveSmallIntegerField(default=3)
    cost_new = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cost_retread = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "brand", "name", "size"], name="uniq_tyre_model")]
        indexes = [models.Index(fields=["tenant", "brand", "is_active"])]

    def __str__(self):
        return f"{self.brand.name} {self.name} {self.size}"


class TyrePosition(models.TextChoices):
    FRONT_LEFT = "FL", "Front Left"
    FRONT_RIGHT = "FR", "Front Right"
    REAR_LEFT_OUTER = "RLO", "Rear Left Outer"
    REAR_LEFT_INNER = "RLI", "Rear Left Inner"
    REAR_RIGHT_OUTER = "RRO", "Rear Right Outer"
    REAR_RIGHT_INNER = "RRI", "Rear Right Inner"
    SPARE = "SP", "Spare"


class TyreStatus(models.TextChoices):
    NEW = "NEW", "New"
    IN_USE = "IN_USE", "In Use"
    RETREADED = "RETREADED", "Retreaded"
    DAMAGED = "DAMAGED", "Damaged"
    SCRAPPED = "SCRAPPED", "Scrapped"
    SPARE = "SPARE", "Spare"


class Tyre(models.Model):
    """Individual tyre tracking by serial number."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tyres")
    brand = models.ForeignKey(TyreBrand, on_delete=models.PROTECT, related_name="tyres")
    model = models.ForeignKey(TyreModel, on_delete=models.PROTECT, related_name="tyres")
    serial_number = models.CharField(max_length=100)
    manufacture_date = models.DateField()
    original_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2)
    current_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2)
    status = models.CharField(max_length=16, choices=TyreStatus.choices, default=TyreStatus.NEW)
    position = models.CharField(max_length=3, choices=TyrePosition.choices, blank=True)
    vehicle = models.ForeignKey(FleetVehicle, null=True, blank=True, on_delete=models.SET_NULL, related_name="tyres")
    axle_number = models.PositiveSmallIntegerField(null=True, blank=True)
    retread_count = models.PositiveSmallIntegerField(default=0)
    last_retread_date = models.DateField(null=True, blank=True)
    last_retread_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    total_km_run = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cost_per_km = models.DecimalField(max_digits=10, decimal_places=4, default=Decimal("0.00"))
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_retread_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    scrapped_at = models.DateTimeField(null=True, blank=True)
    scrap_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "serial_number"], name="uniq_tyre_serial_tenant"),
        ]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "brand", "model", "status"]),
            models.Index(fields=["tenant", "status"]),
        ]

    def __str__(self):
        return f"{self.serial_number} ({self.brand.name} {self.model.name})"

    def calculate_cost_per_km(self):
        """Calculate cost per km including retreads."""
        if self.total_km_run > 0:
            total_cost = self.purchase_cost + self.total_retread_cost
            self.cost_per_km = (total_cost / self.total_km_run).quantize(Decimal("0.0001"))
            self.save(update_fields=["cost_per_km"])


class TyreRotation(models.Model):
    """Track tyre rotation schedules and history."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tyre_rotations")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="tyre_rotations")
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL, related_name="tyre_rotations")
    rotation_date = models.DateField()
    odometer_km = models.DecimalField(max_digits=12, decimal_places=2)
    performed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    rotation_pattern = models.JSONField(default=dict)  # {old_position: new_position}
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "-rotation_date"]),
        ]


class TyreRetread(models.Model):
    """Track retreading cycles for each tyre."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tyre_retreads")
    tyre = models.ForeignKey(Tyre, on_delete=models.PROTECT, related_name="retreads")
    retread_date = models.DateField()
    retread_number = models.PositiveSmallIntegerField()  # 1st, 2nd, 3rd retread
    tread_depth_before_mm = models.DecimalField(max_digits=5, decimal_places=2)
    tread_depth_after_mm = models.DecimalField(max_digits=5, decimal_places=2)
    retread_cost = models.DecimalField(max_digits=12, decimal_places=2)
    retreader_name = models.CharField(max_length=200)
    retreader_location = models.CharField(max_length=200, blank=True)
    warranty_km = models.PositiveIntegerField(default=0)
    warranty_months = models.PositiveSmallIntegerField(default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tyre", "retread_number"], name="uniq_tyre_retread_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "tyre", "-retread_date"]),
        ]


class TyreRotationSchedule(models.Model):
    """Define rotation schedules for vehicle types."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tyre_rotation_schedules")
    name = models.CharField(max_length=100)
    vehicle_type = models.CharField(max_length=50)  # e.g., "6x4", "4x2", "8x4"
    rotation_interval_km = models.PositiveIntegerField(default=30000)
    rotation_pattern = models.JSONField(default=dict)  # Position mapping
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "vehicle_type", "is_active"])]

    def __str__(self):
        return f"{self.name} ({self.vehicle_type})"


# =============================================================================
# WORKSHOP, SPARE PARTS & INVENTORY LEDGER
# =============================================================================

class PartCategory(models.Model):
    """Spare parts categories."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="part_categories")
    name = models.CharField(max_length=100)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_part_category_tenant")]
        indexes = [models.Index(fields=["tenant", "is_active"])]

    def __str__(self):
        return self.name


class UnitOfMeasure(models.TextChoices):
    PCS = "PCS", "Pieces"
    LTR = "LTR", "Litres"
    KG = "KG", "Kilograms"
    MTR = "MTR", "Meters"
    SET = "SET", "Set"
    BOX = "BOX", "Box"


class SparePart(models.Model):
    """Master spare parts data."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="spare_parts")
    category = models.ForeignKey(PartCategory, on_delete=models.PROTECT, related_name="parts")
    part_number = models.CharField(max_length=100)
    oem_part_number = models.CharField(max_length=100, blank=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    uom = models.CharField(max_length=10, choices=UnitOfMeasure.choices, default=UnitOfMeasure.PCS)
    brand = models.CharField(max_length=100, blank=True)
    compatible_vehicles = models.ManyToManyField(FleetVehicle, blank=True, related_name="compatible_parts")
    compatible_vehicle_types = models.JSONField(default=list)  # e.g., ["6x4", "4x2"]
    min_stock_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    max_stock_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    reorder_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    reorder_quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    standard_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    selling_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"))
    hsnsac_code = models.CharField(max_length=20, blank=True)
    is_critical = models.BooleanField(default=False)
    is_consumable = models.BooleanField(default=True)
    lead_time_days = models.PositiveSmallIntegerField(default=7)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "part_number"], name="uniq_spare_part_number")]
        indexes = [
            models.Index(fields=["tenant", "category", "is_active"]),
            models.Index(fields=["tenant", "is_critical", "is_active"]),
        ]

    def __str__(self):
        return f"{self.part_number} - {self.name}"


class Workshop(models.Model):
    """Internal workshop locations."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="workshops")
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20)
    address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=50)
    pincode = models.CharField(max_length=10)
    contact_person = models.CharField(max_length=100, blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="uniq_workshop_code")]
        indexes = [models.Index(fields=["tenant", "is_active"])]

    def __str__(self):
        return f"{self.name} ({self.code})"


class WorkshopStock(models.Model):
    """Stock levels per workshop."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="workshop_stocks")
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="stocks")
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name="workshop_stocks")
    quantity_on_hand = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    quantity_reserved = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    quantity_on_order = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    last_verified_at = models.DateTimeField(null=True, blank=True)
    last_verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workshop", "part"], name="uniq_workshop_part_stock")]
        indexes = [
            models.Index(fields=["tenant", "workshop", "part"]),
            models.Index(fields=["tenant", "quantity_on_hand"]),
        ]

    @property
    def available_quantity(self):
        return self.quantity_on_hand - self.quantity_reserved

    @property
    def is_below_reorder(self):
        return self.available_quantity <= self.part.reorder_level

    @property
    def is_below_min(self):
        return self.available_quantity <= self.part.min_stock_level


class StockMovement(models.Model):
    """Track all stock movements (in/out/adjustments)."""
    class MovementType(models.TextChoices):
        RECEIPT = "RECEIPT", "Purchase Receipt"
        ISSUE = "ISSUE", "Work Order Issue"
        RETURN = "RETURN", "Return to Stock"
        ADJUSTMENT_IN = "ADJUSTMENT_IN", "Adjustment In"
        ADJUSTMENT_OUT = "ADJUSTMENT_OUT", "Adjustment Out"
        TRANSFER_IN = "TRANSFER_IN", "Transfer In"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfer Out"
        PHYSICAL_COUNT = "PHYSICAL_COUNT", "Physical Count"

    class SourceType(models.TextChoices):
        PURCHASE_ORDER = "PO", "Purchase Order"
        WORK_ORDER = "WO", "Work Order"
        MANUAL = "MANUAL", "Manual Entry"
        TRANSFER = "TRANSFER", "Inter-Workshop Transfer"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="stock_movements")
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="stock_movements")
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name="stock_movements")
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    source_type = models.CharField(max_length=20, choices=SourceType.choices, default=SourceType.MANUAL)
    source_reference = models.CharField(max_length=100, blank=True)  # PO/WO/Transfer ID
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    reference_number = models.CharField(max_length=100, blank=True)
    remarks = models.TextField(blank=True)
    performed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "workshop", "-created_at"]),
            models.Index(fields=["tenant", "part", "-created_at"]),
            models.Index(fields=["tenant", "movement_type", "-created_at"]),
        ]


class StockAlert(models.Model):
    """Low stock and critical alerts."""
    class AlertType(models.TextChoices):
        BELOW_MIN = "BELOW_MIN", "Below Minimum"
        BELOW_REORDER = "BELOW_REORDER", "Below Reorder Level"
        CRITICAL_PART = "CRITICAL_PART", "Critical Part Low"
        OUT_OF_STOCK = "OUT_OF_STOCK", "Out of Stock"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        RESOLVED = "RESOLVED", "Resolved"
        AUTO_RESOLVED = "AUTO_RESOLVED", "Auto Resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="stock_alerts")
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="stock_alerts")
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name="stock_alerts")
    alert_type = models.CharField(max_length=20, choices=AlertType.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    current_quantity = models.DecimalField(max_digits=10, decimal_places=2)
    threshold_quantity = models.DecimalField(max_digits=10, decimal_places=2)
    message = models.TextField()
    acknowledged_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="acknowledged_stock_alerts")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "workshop", "status"]),
            models.Index(fields=["tenant", "part", "status"]),
        ]


# =============================================================================
# ACCIDENT, BREAKDOWN & SOS INCIDENT MANAGEMENT
# =============================================================================

class IncidentType(models.TextChoices):
    ACCIDENT = "ACCIDENT", "Accident"
    BREAKDOWN = "BREAKDOWN", "Breakdown"
    FLAT_TYRE = "FLAT_TYRE", "Flat Tyre"
    FUEL_EMPTY = "FUEL_EMPTY", "Fuel Empty"
    MECHANICAL = "MECHANICAL", "Mechanical Failure"
    ELECTRICAL = "ELECTRICAL", "Electrical Failure"
    OTHER = "OTHER", "Other"


class IncidentSeverity(models.TextChoices):
    LOW = "LOW", "Low"
    MEDIUM = "MEDIUM", "Medium"
    HIGH = "HIGH", "High"
    CRITICAL = "CRITICAL", "Critical"


class IncidentStatus(models.TextChoices):
    REPORTED = "REPORTED", "Reported"
    ASSIGNED = "ASSIGNED", "Assigned"
    EN_ROUTE = "EN_ROUTE", "Assistance En Route"
    ON_SITE = "ON_SITE", "On Site"
    RESOLVED = "RESOLVED", "Resolved"
    CLOSED = "CLOSED", "Closed"
    CANCELLED = "CANCELLED", "Cancelled"


class Incident(models.Model):
    """Accident, breakdown, and SOS incidents."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="incidents")
    incident_number = models.CharField(max_length=50)
    incident_type = models.CharField(max_length=20, choices=IncidentType.choices)
    severity = models.CharField(max_length=10, choices=IncidentSeverity.choices, default=IncidentSeverity.MEDIUM)
    status = models.CharField(max_length=16, choices=IncidentStatus.choices, default=IncidentStatus.REPORTED)
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="incidents")
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL, related_name="incidents")
    driver = models.ForeignKey(FleetDriver, null=True, blank=True, on_delete=models.SET_NULL, related_name="incidents")
    reported_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="reported_incidents")
    reported_at = models.DateTimeField(auto_now_add=True)
    occurred_at = models.DateTimeField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    address = models.TextField(blank=True)
    description = models.TextField()
    damage_description = models.TextField(blank=True)
    third_party_involved = models.BooleanField(default=False)
    third_party_details = models.TextField(blank=True)
    police_report_filed = models.BooleanField(default=False)
    police_report_number = models.CharField(max_length=100, blank=True)
    insurance_claim_initiated = models.BooleanField(default=False)
    insurance_claim_number = models.CharField(max_length=100, blank=True)
    assigned_mechanic_vendor = models.ForeignKey("vendors.Vendor", null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_incidents")
    assigned_at = models.DateTimeField(null=True, blank=True)
    mechanic_arrived_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="resolved_incidents")
    resolution_notes = models.TextField(blank=True)
    towing_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    repair_cost_estimate = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    repair_cost_actual = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    downtime_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "incident_number"], name="uniq_incident_number")]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "-occurred_at"]),
            models.Index(fields=["tenant", "status", "-occurred_at"]),
            models.Index(fields=["tenant", "driver", "-occurred_at"]),
        ]


class IncidentAttachment(models.Model):
    """Photos, documents for incidents."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="incident_attachments")
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="incidents/attachments/")
    file_type = models.CharField(max_length=50)  # photo, document, video
    description = models.CharField(max_length=300, blank=True)
    uploaded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)


class IncidentTimeline(models.Model):
    """Timeline of incident events."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="incident_timeline")
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="timeline")
    event_type = models.CharField(max_length=50)
    description = models.TextField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["incident", "-created_at"])]


class RoadsideAssistanceVendor(models.Model):
    """Empaneled roadside assistance vendors."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="roadside_vendors")
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.PROTECT, related_name="roadside_tenants")
    service_radius_km = models.PositiveIntegerField(default=100)
    services_offered = models.JSONField(default=list)  # ["towing", "mechanic", "tyre", "fuel", "battery"]
    available_24x7 = models.BooleanField(default=True)
    response_time_sla_minutes = models.PositiveIntegerField(default=60)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "is_active"])]


# =============================================================================
# DRIVER SCORECARD & SAFETY ANALYTICS
# =============================================================================

class DriverSafetyEventType(models.TextChoices):
    HARSH_BRAKING = "HARSH_BRAKING", "Harsh Braking"
    HARSH_ACCELERATION = "HARSH_ACCELERATION", "Harsh Acceleration"
    OVER_SPEEDING = "OVER_SPEEDING", "Over Speeding"
    SHARP_TURN = "SHARP_TURN", "Sharp Turn"
    LANE_DEVIATION = "LANE_DEVIATION", "Lane Deviation"
    DISTRACTED_DRIVING = "DISTRACTED_DRIVING", "Distracted Driving"
    FATIGUE_ALERT = "FATIGUE_ALERT", "Fatigue Alert"
    SEATBELT_VIOLATION = "SEATBELT_VIOLATION", "Seatbelt Violation"
    PHONE_USAGE = "PHONE_USAGE", "Phone Usage"


class DriverSafetyEvent(models.Model):
    """Individual safety events from telematics."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="driver_safety_events")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="safety_events")
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL, related_name="safety_events")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="safety_events")
    event_type = models.CharField(max_length=30, choices=DriverSafetyEventType.choices)
    severity = models.CharField(max_length=10, choices=IncidentSeverity.choices, default=IncidentSeverity.MEDIUM)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    speed_kmph = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    threshold_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    actual_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    g_force = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    occurred_at = models.DateTimeField()
    source = models.CharField(max_length=50, default="TELEMATICS")  # TELEMATICS, MANUAL, MOBILE_APP
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "driver", "-occurred_at"]),
            models.Index(fields=["tenant", "vehicle", "-occurred_at"]),
            models.Index(fields=["tenant", "event_type", "-occurred_at"]),
        ]


class DriverScoreCard(models.Model):
    """Periodic driver scorecard (monthly/quarterly)."""
    class Period(models.TextChoices):
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        YEARLY = "YEARLY", "Yearly"

    class Rating(models.TextChoices):
        EXCELLENT = "EXCELLENT", "Excellent (5★)"
        GOOD = "GOOD", "Good (4★)"
        AVERAGE = "AVERAGE", "Average (3★)"
        BELOW_AVERAGE = "BELOW_AVERAGE", "Below Average (2★)"
        POOR = "POOR", "Poor (1★)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="driver_scorecards")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="scorecards")
    period = models.CharField(max_length=10, choices=Period.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    total_trips = models.PositiveIntegerField(default=0)
    total_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))

    # Safety metrics
    harsh_braking_count = models.PositiveIntegerField(default=0)
    harsh_acceleration_count = models.PositiveIntegerField(default=0)
    over_speeding_count = models.PositiveIntegerField(default=0)
    sharp_turn_count = models.PositiveIntegerField(default=0)
    total_safety_events = models.PositiveIntegerField(default=0)
    safety_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("100.00"))  # 0-100

    # Operational metrics
    on_time_delivery_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    fuel_efficiency_kmpl = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    fuel_efficiency_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    idle_time_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))

    # Composite scores
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    rating = models.CharField(max_length=20, choices=Rating.choices, default=Rating.AVERAGE)

    # Bonuses/penalties
    bonus_eligible = models.BooleanField(default=False)
    bonus_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    penalty_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    calculated_at = models.DateTimeField(auto_now_add=True)
    calculated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "driver", "period", "period_start"], name="uniq_driver_scorecard")]
        indexes = [
            models.Index(fields=["tenant", "driver", "-period_start"]),
            models.Index(fields=["tenant", "period", "-period_start"]),
            models.Index(fields=["tenant", "rating", "-period_start"]),
        ]


class DriverBonus(models.Model):
    """Driver bonus/payout based on scorecard."""
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        PAID = "PAID", "Paid"
        REJECTED = "REJECTED", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="driver_bonuses")
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name="bonuses")
    scorecard = models.ForeignKey(DriverScoreCard, on_delete=models.PROTECT, related_name="bonuses")
    bonus_type = models.CharField(max_length=50)  # safety, fuel_efficiency, on_time, overall
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "driver", "-created_at"]),
            models.Index(fields=["tenant", "status", "-created_at"]),
        ]


class FleetFollowUp(models.Model):
    """Follow-up items for trips - missing receipts, budget variances, etc."""
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        RESOLVED = "RESOLVED", "Resolved"
        WAIVED = "WAIVED", "Waived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_follow_ups")
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.CASCADE, related_name="follow_ups")
    category = models.CharField(max_length=40)
    description = models.CharField(max_length=240)
    due_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolution_note = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_followups_created")
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fleet_followups_resolved")
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "status", "due_at"])]


# =============================================================================
# MARKET TRUCK / OWNER-OPERATOR MANAGEMENT
# =============================================================================

class MarketTruckOwner(models.Model):
    """Owner of hired trucks (market vehicles) - individual or company."""
    class OwnerType(models.TextChoices):
        INDIVIDUAL = "INDIVIDUAL", "Individual Owner"
        COMPANY = "COMPANY", "Company / Fleet Owner"
        AGGREGATOR = "AGGREGATOR", "Vehicle Aggregator"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        BLACKLISTED = "BLACKLISTED", "Blacklisted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="market_truck_owners")
    owner_type = models.CharField(max_length=16, choices=OwnerType.choices, default=OwnerType.INDIVIDUAL)
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=32)
    alt_phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    pan_number = models.CharField(max_length=12, blank=True)
    aadhaar_number = models.CharField(max_length=16, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=40, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    
    # Banking
    bank_account_number = models.CharField(max_length=40, blank=True)
    bank_ifsc = models.CharField(max_length=16, blank=True)
    bank_name = models.CharField(max_length=120, blank=True)
    account_holder_name = models.CharField(max_length=160, blank=True)
    
    # Compliance
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_owners_verified")
    
    # Performance metrics
    total_vehicles = models.PositiveIntegerField(default=0)
    active_vehicles = models.PositiveIntegerField(default=0)
    total_trips = models.PositiveIntegerField(default=0)
    on_time_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.00"))
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_owners_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "status", "owner_type"]),
            models.Index(fields=["tenant", "phone"]),
            models.Index(fields=["tenant", "is_verified"]),
        ]


class MarketTruck(models.Model):
    """Hired truck (market vehicle) registered under an owner."""
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        MAINTENANCE = "MAINTENANCE", "Under Maintenance"
        OFF_HIRE = "OFF_HIRE", "Off Hire"

    class OwnershipType(models.TextChoices):
        FULL_OWNER = "FULL_OWNER", "Fully Owned by Owner"
        LEASED = "LEASED", "Leased"
        EMI = "EMI", "On EMI/Loan"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="market_trucks")
    owner = models.ForeignKey(MarketTruckOwner, on_delete=models.PROTECT, related_name="trucks")
    vehicle_number = models.CharField(max_length=24)
    normalized_registration = models.CharField(max_length=24)
    make_model = models.CharField(max_length=120, blank=True)
    vehicle_type = models.CharField(max_length=40, blank=True)  # e.g., "TRUCK", "TRAILER", "CONTAINER"
    capacity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    capacity_unit = models.CharField(max_length=16, blank=True)
    
    ownership_type = models.CharField(max_length=16, choices=OwnershipType.choices, default=OwnershipType.FULL_OWNER)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    
    # Compliance documents
    rc_expiry = models.DateField(null=True, blank=True)
    fitness_expiry = models.DateField(null=True, blank=True)
    insurance_expiry = models.DateField(null=True, blank=True)
    permit_expiry = models.DateField(null=True, blank=True)
    puc_expiry = models.DateField(null=True, blank=True)
    
    # Commercial terms
    daily_hire_charge = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    km_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    monthly_minimum_km = models.PositiveIntegerField(default=0)
    fuel_surcharge_per_km = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    
    # Current assignment
    assigned_driver = models.ForeignKey("FleetDriver", null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_market_trucks")
    current_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Performance
    total_trips = models.PositiveIntegerField(default=0)
    total_km = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_earnings = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_trucks_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "normalized_registration"], name="uniq_market_truck_registration")]
        indexes = [
            models.Index(fields=["tenant", "owner", "status"]),
            models.Index(fields=["tenant", "vehicle_number"]),
            models.Index(fields=["tenant", "status", "vehicle_type"]),
        ]


class MarketTruckAdvance(models.Model):
    """Advances given to owner/driver for market truck operations."""
    class AdvanceType(models.TextChoices):
        OWNER_ADVANCE = "OWNER_ADVANCE", "Owner Advance"
        DRIVER_ADVANCE = "DRIVER_ADVANCE", "Driver Advance"
        FUEL_ADVANCE = "FUEL_ADVANCE", "Fuel Advance"
        REPAIR_ADVANCE = "REPAIR_ADVANCE", "Repair Advance"
        EMERGENCY_ADVANCE = "EMERGENCY_ADVANCE", "Emergency Advance"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        DISBURSED = "DISBURSED", "Disbursed"
        RECOVERED = "RECOVERED", "Fully Recovered"
        PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED", "Partially Recovered"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="market_truck_advances")
    advance_number = models.CharField(max_length=32)
    owner = models.ForeignKey(MarketTruckOwner, on_delete=models.PROTECT, related_name="advances")
    truck = models.ForeignKey(MarketTruck, null=True, blank=True, on_delete=models.SET_NULL, related_name="advances")
    driver = models.ForeignKey("FleetDriver", null=True, blank=True, on_delete=models.SET_NULL, related_name="market_truck_advances")
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.SET_NULL, related_name="market_truck_advances")
    
    advance_type = models.CharField(max_length=20, choices=AdvanceType.choices, default=AdvanceType.OWNER_ADVANCE)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    purpose = models.CharField(max_length=240)
    disbursed_at = models.DateTimeField(null=True, blank=True)
    disbursed_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="market_advances_disbursed")
    
    # Recovery
    recovery_mode = models.CharField(max_length=20, choices=[
        ("PER_TRIP", "Per Trip"),
        ("PER_KM", "Per KM"),
        ("PERCENTAGE", "Percentage of Trip Value"),
        ("FIXED_MONTHLY", "Fixed Monthly"),
        ("MANUAL", "Manual"),
    ], default="PER_TRIP")
    recovery_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))  # Amount per trip/km or percentage
    total_recovered = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    recovery_count = models.PositiveIntegerField(default=0)
    
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_advances_approved")
    approved_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.TextField(blank=True)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_advances_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "advance_number"], name="uniq_market_advance_number")]
        indexes = [
            models.Index(fields=["tenant", "owner", "status"]),
            models.Index(fields=["tenant", "truck", "status"]),
            models.Index(fields=["tenant", "driver", "status"]),
        ]


class MarketTruckTripSettlement(models.Model):
    """Trip-wise settlement for market trucks."""
    class SettlementType(models.TextChoices):
        FULL = "FULL", "Full Settlement"
        PARTIAL = "PARTIAL", "Partial Settlement"
        ADVANCE_RECOVERY = "ADVANCE_RECOVERY", "Advance Recovery Only"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        GENERATED = "GENERATED", "Generated"
        SENT = "SENT", "Sent to Owner"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged by Owner"
        PAID = "PAID", "Paid"
        DISPUTED = "DISPUTED", "Disputed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="market_truck_settlements")
    settlement_number = models.CharField(max_length=32)
    owner = models.ForeignKey(MarketTruckOwner, on_delete=models.PROTECT, related_name="trip_settlements")
    truck = models.ForeignKey(MarketTruck, on_delete=models.PROTECT, related_name="trip_settlements")
    driver = models.ForeignKey("FleetDriver", null=True, blank=True, on_delete=models.SET_NULL, related_name="market_trip_settlements")
    trip = models.ForeignKey("FleetTrip", on_delete=models.PROTECT, related_name="market_truck_settlement")
    
    settlement_type = models.CharField(max_length=16, choices=SettlementType.choices, default=SettlementType.FULL)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    
    # Period
    period_start = models.DateField()
    period_end = models.DateField()
    
    # Revenue
    trip_freight = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    detention_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    other_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    gross_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Deductions
    hire_charge = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))  # Daily hire * days
    km_charge = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))  # Km rate * km
    fuel_surcharge = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    toll_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    repair_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    damage_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    penalty_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tds_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    other_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Advance Recovery
    advance_recovery = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    advances_recovered = models.JSONField(default=list, blank=True)  # List of {advance_id, amount}
    
    # Net Payable
    net_payable = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # TDS
    tds_applicable = models.BooleanField(default=True)
    tds_section = models.CharField(max_length=20, default="194C")
    tds_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("1.00"))
    tds_certificate_number = models.CharField(max_length=40, blank=True)
    
    generated_at = models.DateTimeField(null=True, blank=True)
    generated_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="market_settlements_generated")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="market_settlements_paid")
    payment_reference = models.CharField(max_length=120, blank=True)
    
    dispute_notes = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)
    dispute_resolved_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="market_settlements_dispute_resolved")
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_settlements_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "settlement_number"], name="uniq_market_truck_settlement_number")]
        indexes = [
            models.Index(fields=["tenant", "owner", "status"]),
            models.Index(fields=["tenant", "truck", "period_start", "period_end"]),
            models.Index(fields=["tenant", "trip"]),
        ]


class MarketTruckPayment(models.Model):
    """Payment made to market truck owner."""
    class PaymentType(models.TextChoices):
        TRIP_SETTLEMENT = "TRIP_SETTLEMENT", "Trip Settlement"
        ADVANCE_RECOVERY = "ADVANCE_RECOVERY", "Advance Recovery"
        REIMBURSEMENT = "REIMBURSEMENT", "Reimbursement"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="market_truck_payments")
    owner = models.ForeignKey(MarketTruckOwner, on_delete=models.PROTECT, related_name="payments")
    settlement = models.ForeignKey(MarketTruckTripSettlement, null=True, blank=True, on_delete=models.SET_NULL, related_name="payments")
    advance = models.ForeignKey(MarketTruckAdvance, null=True, blank=True, on_delete=models.SET_NULL, related_name="recovery_payments")
    
    payment_type = models.CharField(max_length=20, choices=PaymentType.choices, default=PaymentType.TRIP_SETTLEMENT)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    tds_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    net_amount = models.DecimalField(max_digits=18, decimal_places=2)
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    payment_mode = models.CharField(max_length=20, choices=[
        ("BANK", "Bank Transfer"),
        ("UPI", "UPI"),
        ("CHEQUE", "Cheque"),
        ("CASH", "Cash"),
        ("WALLET", "Wallet"),
    ], default="BANK")
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)
    
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="market_payments_made")
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_payments_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "owner", "status"]),
            models.Index(fields=["tenant", "settlement"]),
            models.Index(fields=["tenant", "paid_at"]),
        ]


class MarketTruckDeductionRule(models.Model):
    """Configurable deduction rules for market truck settlements."""
    class DeductionType(models.TextChoices):
        HIRE_CHARGE = "HIRE_CHARGE", "Daily Hire Charge"
        KM_CHARGE = "KM_CHARGE", "Per KM Charge"
        FUEL_SURCHARGE = "FUEL_SURCHARGE", "Fuel Surcharge"
        TOLL = "TOLL", "Toll Deduction"
        REPAIR = "REPAIR", "Repair Deduction"
        DAMAGE = "DAMAGE", "Damage Deduction"
        PENALTY = "PENALTY", "Penalty"
        TDS = "TDS", "TDS Deduction"
        ADVANCE_RECOVERY = "ADVANCE_RECOVERY", "Advance Recovery"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="market_truck_deduction_rules")
    owner = models.ForeignKey(MarketTruckOwner, null=True, blank=True, on_delete=models.SET_NULL, related_name="deduction_rules")  # None = global
    truck = models.ForeignKey(MarketTruck, null=True, blank=True, on_delete=models.SET_NULL, related_name="deduction_rules")
    deduction_type = models.CharField(max_length=20, choices=DeductionType.choices)
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    
    # Calculation
    is_percentage = models.BooleanField(default=False)
    rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))  # Amount per unit or percentage
    unit = models.CharField(max_length=20, blank=True)  # "DAY", "KM", "TRIP", "PERCENTAGE"
    
    # Conditions
    min_trips = models.PositiveIntegerField(default=0)
    max_amount_per_trip = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    applies_to = models.CharField(max_length=20, choices=[
        ("ALL", "All Trips"),
        ("LOCAL", "Local Only"),
        ("OUTSTATION", "Outstation Only"),
    ], default="ALL")
    
    is_active = models.BooleanField(default=True)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    priority = models.PositiveIntegerField(default=0)  # Higher = applied first
    
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="market_deduction_rules_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "owner", "is_active"]),
            models.Index(fields=["tenant", "deduction_type", "is_active"]),
        ]


# =============================================================================
# LOAD MARKETPLACE
# =============================================================================

class Shipper(models.Model):
    """Shipper/customer who posts loads on the marketplace."""
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        VERIFIED = "VERIFIED", "Verified"
        SUSPENDED = "SUSPENDED", "Suspended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="shippers")
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    pan_number = models.CharField(max_length=12, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=40, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    
    # Banking
    bank_account_number = models.CharField(max_length=40, blank=True)
    bank_ifsc = models.CharField(max_length=16, blank=True)
    bank_name = models.CharField(max_length=120, blank=True)
    account_holder_name = models.CharField(max_length=160, blank=True)
    
    # Verification
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="shippers_verified")
    kyc_documents = models.JSONField(default=list, blank=True)  # List of document IDs
    
    # Performance
    total_loads_posted = models.PositiveIntegerField(default=0)
    total_loads_matched = models.PositiveIntegerField(default=0)
    total_freight_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.00"))
    on_time_payment_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    
    # Preferences
    preferred_payment_terms = models.PositiveIntegerField(default=30)  # Days
    auto_accept_bids = models.BooleanField(default=False)
    min_bid_margin = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="shippers_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "status", "is_verified"]),
            models.Index(fields=["tenant", "city", "state"]),
        ]


class Transporter(models.Model):
    """Transporter/fleet owner who bids on loads."""
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        VERIFIED = "VERIFIED", "Verified"
        SUSPENDED = "SUSPENDED", "Suspended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="transporters")
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    pan_number = models.CharField(max_length=12, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=40, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    
    # Fleet info
    owned_vehicles = models.PositiveIntegerField(default=0)
    hired_vehicles = models.PositiveIntegerField(default=0)
    vehicle_types = models.JSONField(default=list, blank=True)  # ["TRUCK", "TRAILER", "CONTAINER"]
    
    # Verification
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="transporters_verified")
    
    # Performance
    total_bids_placed = models.PositiveIntegerField(default=0)
    total_loads_won = models.PositiveIntegerField(default=0)
    total_loads_completed = models.PositiveIntegerField(default=0)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.00"))
    on_time_delivery_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    
    # Preferences
    preferred_routes = models.JSONField(default=list, blank=True)  # [{"origin": "Delhi", "destination": "Mumbai"}]
    preferred_vehicle_types = models.JSONField(default=list, blank=True)
    min_load_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="transporters_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "status", "is_verified"]),
            models.Index(fields=["tenant", "city", "state"]),
        ]


class FreightLoad(models.Model):
    """Load posted by shipper on marketplace."""
    class LoadType(models.TextChoices):
        FTL = "FTL", "Full Truck Load"
        LTL = "LTL", "Less Than Truck Load"
        CONTAINER = "CONTAINER", "Container"
        REEFER = "REEFER", "Reefer/Cold Chain"
        OVERSIZE = "OVERSIZE", "Oversize/Overweight"
        HAZARDOUS = "HAZARDOUS", "Hazardous Materials"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published - Open for Bids"
        BIDDING = "BIDDING", "Bidding in Progress"
        AWARDED = "AWARDED", "Awarded to Transporter"
        CONFIRMED = "CONFIRMED", "Confirmed by Transporter"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        DELIVERED = "DELIVERED", "Delivered"
        COMPLETED = "COMPLETED", "Completed & Paid"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired (No bids)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="freight_loads")
    load_number = models.CharField(max_length=32)
    shipper = models.ForeignKey(Shipper, on_delete=models.PROTECT, related_name="posted_loads")
    
    # Load details
    load_type = models.CharField(max_length=16, choices=LoadType.choices, default=LoadType.FTL)
    commodity = models.CharField(max_length=120)
    commodity_description = models.TextField(blank=True)
    weight_kg = models.DecimalField(max_digits=12, decimal_places=3)
    volume_cbm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    package_count = models.PositiveIntegerField(default=1)
    package_type = models.CharField(max_length=40, blank=True)  # Pallets, Boxes, Drums, etc.
    
    # Dimensions for oversize
    length_cm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    width_cm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Route
    origin = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination = models.CharField(max_length=180)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    distance_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    route_waypoints = models.JSONField(default=list, blank=True)  # Intermediate points
    
    # Timing
    pickup_from = models.DateTimeField()
    pickup_to = models.DateTimeField()
    delivery_by = models.DateTimeField()
    estimated_transit_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    
    # Vehicle requirements
    required_vehicle_type = models.CharField(max_length=40, blank=True)  # TRUCK, TRAILER, CONTAINER, REEFER
    required_capacity_kg = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    requires_reefer = models.BooleanField(default=False)
    reefer_temp_min = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    reefer_temp_max = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    requires_hazardous_permit = models.BooleanField(default=False)
    hazardous_class = models.CharField(max_length=20, blank=True)
    
    # Pricing
    budget_freight = models.DecimalField(max_digits=14, decimal_places=2)  # Shipper's budget
    min_expected_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    payment_terms_days = models.PositiveIntegerField(default=30)
    payment_mode = models.CharField(max_length=20, choices=[
        ("BANK", "Bank Transfer"),
        ("UPI", "UPI"),
        ("CHEQUE", "Cheque"),
        ("ESCROW", "Platform Escrow"),
    ], default="ESCROW")
    
    # Bidding
    bidding_ends_at = models.DateTimeField()
    min_bid_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    auto_award = models.BooleanField(default=False)
    auto_award_criteria = models.CharField(max_length=20, choices=[
        ("LOWEST", "Lowest Bid"),
        ("HIGHEST_RATED", "Highest Rated Transporter"),
        ("FASTEST", "Fastest Transit"),
    ], default="LOWEST")
    
    # Documents
    documents = models.JSONField(default=list, blank=True)  # List of document IDs: LR, Invoice, E-way bill, etc.
    
    # Status & Assignment
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    awarded_transporter = models.ForeignKey(Transporter, null=True, blank=True, on_delete=models.SET_NULL, related_name="awarded_loads")
    awarded_bid = models.ForeignKey("LoadBid", null=True, blank=True, on_delete=models.SET_NULL, related_name="awarded_loads")
    awarded_at = models.DateTimeField(null=True, blank=True)
    
    # Trip linkage
    linked_trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.SET_NULL, related_name="marketplace_loads")
    
    # Metrics
    view_count = models.PositiveIntegerField(default=0)
    bid_count = models.PositiveIntegerField(default=0)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="loads_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "load_number"], name="uniq_freight_load_number")]
        indexes = [
            models.Index(fields=["tenant", "shipper", "status"]),
            models.Index(fields=["tenant", "status", "pickup_from"]),
            models.Index(fields=["tenant", "origin", "destination", "status"]),
            models.Index(fields=["tenant", "required_vehicle_type", "status"]),
            models.Index(fields=["tenant", "bidding_ends_at", "status"]),
        ]


class LoadBid(models.Model):
    """Bid placed by transporter on a freight load."""
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"
        REJECTED = "REJECTED", "Rejected"
        ACCEPTED = "ACCEPTED", "Accepted"
        COUNTERED = "COUNTERED", "Counter-offered"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="load_bids")
    load = models.ForeignKey(FreightLoad, on_delete=models.CASCADE, related_name="bids")
    transporter = models.ForeignKey(Transporter, on_delete=models.PROTECT, related_name="bids")
    
    # Bid pricing
    bid_amount = models.DecimalField(max_digits=14, decimal_places=2)
    rate_per_km = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    includes_toll = models.BooleanField(default=True)
    includes_loading_unloading = models.BooleanField(default=True)
    includes_gst = models.BooleanField(default=True)
    
    # Operational
    proposed_vehicle_type = models.CharField(max_length=40, blank=True)
    proposed_vehicle_number = models.CharField(max_length=24, blank=True)
    proposed_driver_name = models.CharField(max_length=160, blank=True)
    estimated_transit_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    
    # Terms
    payment_terms_days = models.PositiveIntegerField(null=True, blank=True)
    advance_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    advance_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    
    # Documents
    vehicle_documents = models.JSONField(default=list, blank=True)  # RC, Insurance, Fitness, Permit
    driver_documents = models.JSONField(default=list, blank=True)  # License, Medical, Badge
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    submitted_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    responded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="bid_responses")
    response_notes = models.TextField(blank=True)
    
    # Counter-offer
    counter_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    counter_notes = models.TextField(blank=True)
    counter_at = models.DateTimeField(null=True, blank=True)
    counter_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="bid_counters")
    
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["load", "transporter"], name="uniq_transporter_bid_per_load"),
        ]
        indexes = [
            models.Index(fields=["tenant", "load", "status"]),
            models.Index(fields=["tenant", "transporter", "status"]),
            models.Index(fields=["tenant", "bid_amount"]),
        ]


class LoadContract(models.Model):
    """Contract between shipper and transporter for awarded load."""
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        DISPUTED = "DISPUTED", "Disputed"
        TERMINATED = "TERMINATED", "Terminated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="load_contracts")
    contract_number = models.CharField(max_length=32)
    load = models.OneToOneField(FreightLoad, on_delete=models.PROTECT, related_name="contract")
    shipper = models.ForeignKey(Shipper, on_delete=models.PROTECT, related_name="contracts")
    transporter = models.ForeignKey(Transporter, on_delete=models.PROTECT, related_name="contracts")
    bid = models.ForeignKey(LoadBid, on_delete=models.PROTECT, related_name="contracts")
    
    # Terms
    agreed_freight = models.DecimalField(max_digits=14, decimal_places=2)
    payment_terms_days = models.PositiveIntegerField()
    advance_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    advance_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    penalty_per_day_delay = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    detention_free_hours = models.PositiveIntegerField(default=2)
    detention_rate_per_hour = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    
    # Insurance
    transit_insurance_required = models.BooleanField(default=True)
    insurance_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    insurance_policy_number = models.CharField(max_length=80, blank=True)
    
    # Performance
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    activated_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Dispute
    dispute_notes = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="load_contracts_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "contract_number"], name="uniq_load_contract_number")]
        indexes = [
            models.Index(fields=["tenant", "shipper", "status"]),
            models.Index(fields=["tenant", "transporter", "status"]),
        ]


class LoadPayment(models.Model):
    """Payment tracking for marketplace loads."""
    class PaymentType(models.TextChoices):
        ADVANCE = "ADVANCE", "Advance Payment"
        MILESTONE = "MILESTONE", "Milestone Payment"
        FINAL = "FINAL", "Final Payment"
        DETENTION = "DETENTION", "Detention Payment"
        PENALTY = "PENALTY", "Penalty"
        REFUND = "REFUND", "Refund"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        HELD = "HELD", "Held in Escrow"
        RELEASED = "RELEASED", "Released to Transporter"
        REFUNDED = "REFUNDED", "Refunded to Shipper"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="load_payments")
    contract = models.ForeignKey(LoadContract, on_delete=models.PROTECT, related_name="payments")
    load = models.ForeignKey(FreightLoad, on_delete=models.PROTECT, related_name="payments")
    
    payment_type = models.CharField(max_length=12, choices=PaymentType.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    
    # Escrow
    held_in_escrow = models.BooleanField(default=False)
    escrow_released_at = models.DateTimeField(null=True, blank=True)
    escrow_released_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="load_escrow_releases")
    
    # Payment details
    payment_mode = models.CharField(max_length=20, choices=[
        ("BANK", "Bank Transfer"),
        ("UPI", "UPI"),
        ("CHEQUE", "Cheque"),
        ("ESCROW", "Platform Escrow"),
    ], default="ESCROW")
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)
    
    # TDS
    tds_deducted = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tds_section = models.CharField(max_length=20, default="194C")
    tds_certificate_number = models.CharField(max_length=40, blank=True)
    
    triggered_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="load_payments_triggered")
    released_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="load_payments_released")
    released_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "contract", "payment_type"]),
            models.Index(fields=["tenant", "load", "status"]),
            models.Index(fields=["tenant", "status", "created_at"]),
        ]


class LoadReview(models.Model):
    """Review/rating for completed loads."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="load_reviews")
    load = models.OneToOneField(FreightLoad, on_delete=models.CASCADE, related_name="review")
    contract = models.ForeignKey(LoadContract, on_delete=models.PROTECT, related_name="reviews")
    
    # Shipper rates Transporter
    transporter_rating = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)  # 1-5
    transporter_punctuality = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_communication = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_vehicle_condition = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_driver_behavior = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_feedback = models.TextField(blank=True)
    
    # Transporter rates Shipper
    shipper_rating = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    shipper_payment_timeliness = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    shipper_loading_facility = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    shipper_documentation = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    shipper_feedback = models.TextField(blank=True)
    
    submitted_by_shipper = models.BooleanField(default=False)
    submitted_by_transporter = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "load"]),
        ]


class MarketplaceDispute(models.Model):
    """Dispute resolution for marketplace transactions."""
    class DisputeType(models.TextChoices):
        PAYMENT = "PAYMENT", "Payment Dispute"
        DELIVERY = "DELIVERY", "Delivery Issue"
        DAMAGE = "DAMAGE", "Cargo Damage/Shortage"
        QUALITY = "QUALITY", "Quality/Commodity Dispute"
        DOCUMENTATION = "DOCUMENTATION", "Documentation Issue"
        PENALTY = "PENALTY", "Penalty/Charge Dispute"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        MEDIATION = "MEDIATION", "In Mediation"
        RESOLVED = "RESOLVED", "Resolved"
        ESCALATED = "ESCALATED", "Escalated to Arbitration"
        CLOSED = "CLOSED", "Closed"

    class Resolution(models.TextChoices):
        FAVOR_SHIPPER = "FAVOR_SHIPPER", "In Favor of Shipper"
        FAVOR_TRANSPORTER = "FAVOR_TRANSPORTER", "In Favor of Transporter"
        SPLIT = "SPLIT", "Split Liability"
        DISMISSED = "DISMISSED", "Dismissed"
        SETTLED = "SETTLED", "Mutually Settled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="marketplace_disputes")
    dispute_number = models.CharField(max_length=32)
    load = models.ForeignKey(FreightLoad, on_delete=models.PROTECT, related_name="disputes")
    contract = models.ForeignKey(LoadContract, on_delete=models.PROTECT, related_name="disputes")
    
    raised_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="disputes_raised")
    against_party = models.CharField(max_length=20, choices=[
        ("SHIPPER", "Shipper"),
        ("TRANSPORTER", "Transporter"),
    ])
    
    dispute_type = models.CharField(max_length=16, choices=DisputeType.choices)
    description = models.TextField()
    claimed_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    evidence_documents = models.JSONField(default=list, blank=True)
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    assigned_mediator = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="disputes_mediated")
    
    resolution = models.CharField(max_length=20, choices=Resolution.choices, null=True, blank=True)
    resolution_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    resolution_notes = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="disputes_resolved")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "dispute_number"], name="uniq_marketplace_dispute_number")]
        indexes = [
            models.Index(fields=["tenant", "load", "status"]),
            models.Index(fields=["tenant", "raised_by", "status"]),
        ]


# =============================================================================
# PREDICTIVE MAINTENANCE
# =============================================================================

class MaintenancePrediction(models.Model):
    """ML-based maintenance failure predictions."""
    class Component(models.TextChoices):
        ENGINE = "ENGINE", "Engine"
        TRANSMISSION = "TRANSMISSION", "Transmission"
        BRAKES = "BRAKES", "Brakes"
        TYRES = "TYRES", "Tyres"
        SUSPENSION = "SUSPENSION", "Suspension"
        COOLING = "COOLING", "Cooling System"
        ELECTRICAL = "ELECTRICAL", "Electrical System"
        FUEL_SYSTEM = "FUEL_SYSTEM", "Fuel System"
        EXHAUST = "EXHAUST", "Exhaust System"
        CLUTCH = "CLUTCH", "Clutch"
        STEERING = "STEERING", "Steering"
        OTHER = "OTHER", "Other"

    class Severity(models.TextChoices):
        LOW = "LOW", "Low - Monitor"
        MEDIUM = "MEDIUM", "Medium - Schedule Soon"
        HIGH = "HIGH", "High - Immediate Attention"
        CRITICAL = "CRITICAL", "Critical - Safety Risk"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active Prediction"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged by Fleet Manager"
        WORK_ORDER_CREATED = "WORK_ORDER_CREATED", "Work Order Created"
        RESOLVED = "RESOLVED", "Resolved - Maintenance Done"
        FALSE_POSITIVE = "FALSE_POSITIVE", "False Positive"
        EXPIRED = "EXPIRED", "Expired (Time Window Passed)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="maintenance_predictions")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="maintenance_predictions")
    
    # Prediction details
    component = models.CharField(max_length=16, choices=Component.choices)
    component_detail = models.CharField(max_length=120, blank=True)  # e.g., "Fuel injector #3"
    severity = models.CharField(max_length=12, choices=Severity.choices)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.ACTIVE)
    
    # ML Model info
    model_name = models.CharField(max_length=80)  # e.g., "GradientBoost_v2.1"
    model_version = models.CharField(max_length=20)
    confidence_score = models.DecimalField(max_digits=5, decimal_places=2)  # 0-100%
    prediction_horizon_days = models.PositiveIntegerField()  # Days until predicted failure
    predicted_failure_date = models.DateField()
    
    # Feature importance (JSON)
    top_features = models.JSONField(default=list)  # [{"feature": "oil_pressure_drop", "importance": 0.34}, ...]
    
    # Current sensor readings that triggered prediction
    sensor_readings = models.JSONField(default=dict)  # {"oil_pressure": 2.1, "coolant_temp": 98, ...}
    
    # Historical context
    similar_past_failures = models.PositiveIntegerField(default=0)
    avg_days_to_failure = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    
    # Recommended action
    recommended_action = models.TextField()
    recommended_workshop = models.CharField(max_length=180, blank=True)
    estimated_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    estimated_downtime_hours = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    
    # Status tracking
    acknowledged_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="maintenance_predictions_acknowledged")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    work_order = models.ForeignKey("FleetMaintenanceWorkOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="predictions")
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="maintenance_predictions_resolved")
    resolution_notes = models.TextField(blank=True)
    actual_failure_date = models.DateField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "component", "severity", "status"]),
            models.Index(fields=["tenant", "predicted_failure_date", "status"]),
            models.Index(fields=["tenant", "status", "created_at"]),
        ]


class VehicleHealthScore(models.Model):
    """Overall vehicle health score computed from multiple factors."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="vehicle_health_scores")
    vehicle = models.OneToOneField(FleetVehicle, on_delete=models.CASCADE, related_name="health_score")
    
    # Component scores (0-100)
    engine_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    transmission_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    brakes_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    tyres_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    suspension_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    cooling_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    electrical_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    fuel_system_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    
    # Overall score (0-100)
    overall_score = models.DecimalField(max_digits=5, decimal_places=1)
    
    # Risk level
    class RiskLevel(models.TextChoices):
        EXCELLENT = "EXCELLENT", "Excellent (90-100)"
        GOOD = "GOOD", "Good (75-89)"
        FAIR = "FAIR", "Fair (60-74)"
        POOR = "POOR", "Poor (40-59)"
        CRITICAL = "CRITICAL", "Critical (0-39)"
    
    risk_level = models.CharField(max_length=12, choices=RiskLevel.choices)
    
    # Contributing factors
    active_predictions = models.PositiveIntegerField(default=0)
    overdue_maintenance_count = models.PositiveIntegerField(default=0)
    days_since_last_service = models.PositiveIntegerField(null=True, blank=True)
    km_since_last_service = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)
    
    # Trend
    score_trend_7d = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)  # + or -
    score_trend_30d = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    
    last_computed_at = models.DateTimeField(auto_now=True)
    computed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "overall_score"]),
            models.Index(fields=["tenant", "risk_level"]),
        ]


class MaintenanceSensorReading(models.Model):
    """Raw sensor readings from vehicle for ML model input."""
    class SensorType(models.TextChoices):
        OIL_PRESSURE = "OIL_PRESSURE", "Oil Pressure (bar)"
        OIL_TEMPERATURE = "OIL_TEMPERATURE", "Oil Temperature (°C)"
        COOLANT_TEMPERATURE = "COOLANT_TEMPERATURE", "Coolant Temperature (°C)"
        COOLANT_LEVEL = "COOLANT_LEVEL", "Coolant Level (%)"
        FUEL_PRESSURE = "FUEL_PRESSURE", "Fuel Pressure (bar)"
        FUEL_TEMPERATURE = "FUEL_TEMPERATURE", "Fuel Temperature (°C)"
        BOOST_PRESSURE = "BOOST_PRESSURE", "Boost Pressure (bar)"
        EXHAUST_TEMPERATURE = "EXHAUST_TEMPERATURE", "Exhaust Temperature (°C)"
        RPM = "RPM", "Engine RPM"
        SPEED = "SPEED", "Vehicle Speed (km/h)"
        VIBRATION = "VIBRATION", "Engine Vibration (g)"
        BATTERY_VOLTAGE = "BATTERY_VOLTAGE", "Battery Voltage (V)"
        ALTERNATOR_OUTPUT = "ALTERNATOR_OUTPUT", "Alternator Output (A)"
        BRAKE_PRESSURE = "BRAKE_PRESSURE", "Brake Pressure (bar)"
        TYRE_PRESSURE = "TYRE_PRESSURE", "Tyre Pressure (bar)"
        TYRE_TEMPERATURE = "TYRE_TEMPERATURE", "Tyre Temperature (°C)"
        LOAD_WEIGHT = "LOAD_WEIGHT", "Load Weight (kg)"
        GPS_LATITUDE = "GPS_LATITUDE", "GPS Latitude"
        GPS_LONGITUDE = "GPS_LONGITUDE", "GPS Longitude"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="maintenance_sensor_readings")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="sensor_readings")
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.SET_NULL, related_name="sensor_readings")
    
    sensor_type = models.CharField(max_length=24, choices=SensorType.choices)
    value = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=16)
    
    # Metadata
    timestamp = models.DateTimeField()
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Data quality
    is_anomaly = models.BooleanField(default=False)
    anomaly_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Source
    source = models.CharField(max_length=40, default="TELEMATICS")  # TELEMATICS, OBD, MANUAL, MOBILE_APP
    device_id = models.CharField(max_length=80, blank=True)
    
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "sensor_type", "timestamp"]),
            models.Index(fields=["tenant", "vehicle", "timestamp"]),
            models.Index(fields=["tenant", "sensor_type", "is_anomaly"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "vehicle", "sensor_type", "timestamp", "device_id"],
                name="uniq_sensor_reading"
            ),
        ]


class MaintenanceRule(models.Model):
    """Configurable rules for maintenance alerts and work order generation."""
    class TriggerType(models.TextChoices):
        ODOMETER = "ODOMETER", "Odometer Threshold"
        TIME = "TIME", "Time Interval"
        SENSOR_THRESHOLD = "SENSOR_THRESHOLD", "Sensor Threshold Breach"
        PREDICTION = "PREDICTION", "ML Prediction Trigger"
        COMBINED = "COMBINED", "Combined Conditions"

    class ActionType(models.TextChoices):
        CREATE_WORK_ORDER = "CREATE_WORK_ORDER", "Create Work Order"
        SEND_ALERT = "SEND_ALERT", "Send Alert"
        BOTH = "BOTH", "Create Work Order & Send Alert"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="maintenance_rules")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    
    # Applicability
    vehicle_type = models.CharField(max_length=40, blank=True)  # Empty = all
    make_model = models.CharField(max_length=120, blank=True)  # Empty = all
    
    # Trigger conditions
    trigger_type = models.CharField(max_length=20, choices=TriggerType.choices)
    
    # Odometer trigger
    odometer_interval_km = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)
    odometer_offset_km = models.DecimalField(max_digits=10, decimal_places=1, default=Decimal("0.00"))
    
    # Time trigger
    time_interval_days = models.PositiveIntegerField(null=True, blank=True)
    time_interval_months = models.PositiveIntegerField(null=True, blank=True)
    
    # Sensor threshold trigger
    sensor_type = models.CharField(max_length=24, blank=True)
    threshold_operator = models.CharField(max_length=10, choices=[
        ("GT", ">"), ("LT", "<"), ("GTE", ">="), ("LTE", "<="), ("EQ", "=="), ("NE", "!=")
    ], blank=True)
    threshold_value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    consecutive_breaches = models.PositiveIntegerField(default=1)
    
    # Prediction trigger
    min_severity = models.CharField(max_length=12, choices=MaintenancePrediction.Severity.choices, blank=True)
    min_confidence = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Action
    action_type = models.CharField(max_length=20, choices=ActionType.choices, default=ActionType.CREATE_WORK_ORDER)
    work_order_category = models.CharField(max_length=16, choices=FleetMaintenanceRecord.Category.choices, default=FleetMaintenanceRecord.Category.SERVICE)
    work_order_description_template = models.TextField(blank=True)
    assigned_workshop = models.CharField(max_length=180, blank=True)
    
    # Notification
    notify_users = models.ManyToManyField(User, blank=True, related_name="maintenance_rule_notifications")
    notify_roles = models.JSONField(default=list)  # ["FLEET_MANAGER", "DRIVER"]
    
    # Scheduling
    is_active = models.BooleanField(default=True)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    max_work_orders_per_vehicle_per_month = models.PositiveIntegerField(default=5)
    
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="maintenance_rules_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle_type", "is_active"]),
            models.Index(fields=["tenant", "trigger_type", "is_active"]),
        ]


class MaintenanceAlert(models.Model):
    """Alerts generated from maintenance rules or predictions."""
    class Priority(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        RESOLVED = "RESOLVED", "Resolved"
        DISMISSED = "DISMISSED", "Dismissed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="maintenance_alerts")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="maintenance_alerts")
    
    rule = models.ForeignKey(MaintenanceRule, null=True, blank=True, on_delete=models.SET_NULL, related_name="alerts")
    prediction = models.ForeignKey(MaintenancePrediction, null=True, blank=True, on_delete=models.SET_NULL, related_name="alerts")
    
    title = models.CharField(max_length=200)
    message = models.TextField()
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.WARNING)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    
    # Context
    sensor_reading = models.ForeignKey(MaintenanceSensorReading, null=True, blank=True, on_delete=models.SET_NULL)
    odometer_at_alert = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    
    # Resolution
    acknowledged_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="maintenance_alerts_acknowledged")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="maintenance_alerts_resolved")
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "status", "priority", "created_at"]),
        ]


class MaintenanceWorkOrderTemplate(models.Model):
    """Templates for recurring maintenance work orders."""
    class Frequency(models.TextChoices):
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        SEMI_ANNUAL = "SEMI_ANNUAL", "Semi-Annual"
        ANNUAL = "ANNUAL", "Annual"
        ODOMETER_BASED = "ODOMETER_BASED", "Odometer-Based"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="maintenance_work_order_templates")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    
    # Applicability
    vehicle_type = models.CharField(max_length=40, blank=True)
    make_model = models.CharField(max_length=120, blank=True)
    
    # Frequency
    frequency = models.CharField(max_length=16, choices=Frequency.choices)
    frequency_value = models.PositiveIntegerField(default=1)  # e.g., every 3 months
    odometer_interval_km = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)
    
    # Work order details
    category = models.CharField(max_length=16, choices=FleetMaintenanceRecord.Category.choices, default=FleetMaintenanceRecord.Category.SERVICE)
    description_template = models.TextField()
    checklist = models.JSONField(default=list)  # [{"item": "Check oil level", "type": "checkbox"}, ...]
    estimated_duration_hours = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal("1.0"))
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    default_workshop = models.CharField(max_length=180, blank=True)
    
    # Parts required
    parts = models.JSONField(default=list)  # [{"part_number": "FLT-001", "name": "Oil Filter", "quantity": 1, "estimated_cost": 250}]
    
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="work_order_templates_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle_type", "is_active"]),
            models.Index(fields=["tenant", "frequency", "is_active"]),
        ]


# =============================================================================
# COLD-CHAIN MONITORING
# =============================================================================

class ColdChainDevice(models.Model):
    """IoT temperature/humidity monitoring device for cold-chain."""
    class DeviceType(models.TextChoices):
        DATA_LOGGER = "DATA_LOGGER", "Data Logger (USB/Bluetooth)"
        GSM_GPS = "GSM_GPS", "GSM + GPS Real-time Tracker"
        LORA = "LORA", "LoRaWAN Long-range Sensor"
        NB_IOT = "NB_IOT", "NB-IoT Cellular Sensor"
        RFID = "RFID", "RFID Temperature Tag"
        WIRED = "WIRED", "Wired Probe"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active & Reporting"
        INACTIVE = "INACTIVE", "Inactive"
        LOW_BATTERY = "LOW_BATTERY", "Low Battery"
        NO_SIGNAL = "NO_SIGNAL", "No Signal"
        MAINTENANCE = "MAINTENANCE", "Under Maintenance"
        CALIBRATION_DUE = "CALIBRATION_DUE", "Calibration Due"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="cold_chain_devices")
    device_id = models.CharField(max_length=64, unique=True)  # Manufacturer serial/IoT ID
    name = models.CharField(max_length=120)
    device_type = models.CharField(max_length=16, choices=DeviceType.choices)
    
    # Specifications
    temperature_min = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("-40.00"))
    temperature_max = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("85.00"))
    humidity_min = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    humidity_max = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("100.00"))
    accuracy_temperature = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.50"))
    accuracy_humidity = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("3.00"))
    
    # Calibration
    last_calibrated_at = models.DateTimeField(null=True, blank=True)
    calibration_due_at = models.DateTimeField(null=True, blank=True)
    calibration_certificate = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_calibrations")
    
    # Assignment
    vehicle = models.ForeignKey(FleetVehicle, null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_devices")
    container = models.CharField(max_length=80, blank=True)  # Container/box ID
    
    # Status
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    battery_level = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    firmware_version = models.CharField(max_length=40, blank=True)
    
    # Configuration
    sampling_interval_seconds = models.PositiveIntegerField(default=300)  # 5 minutes
    upload_interval_seconds = models.PositiveIntegerField(default=900)  # 15 minutes
    alert_recipients = models.JSONField(default=list)  # [{"user_id": "...", "channels": ["email", "sms", "push"]}]
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_devices_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "status", "last_seen_at"]),
        ]


class ColdChainShipment(models.Model):
    """Cold-chain shipment with temperature requirements and monitoring."""
    class CommodityCategory(models.TextChoices):
        PHARMACEUTICAL = "PHARMACEUTICAL", "Pharmaceuticals/Vaccines"
        FROZEN_FOOD = "FROZEN_FOOD", "Frozen Food (-18°C or below)"
        CHILLED_FOOD = "CHILLED_FOOD", "Chilled Food (0-4°C)"
        DAIRY = "DAIRY", "Dairy Products"
        MEAT_POULTRY = "MEAT_POULTRY", "Meat & Poultry"
        SEAFOOD = "SEAFOOD", "Seafood"
        FRUITS_VEGETABLES = "FRUITS_VEGETABLES", "Fruits & Vegetables"
        FLOWERS = "FLOWERS", "Flowers/Plants"
        CHEMICALS = "CHEMICALS", "Temperature-sensitive Chemicals"
        BIOTECH = "BIOTECH", "Biotech/Lab Samples"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        LOADED = "LOADED", "Loaded & Monitoring"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        ARRIVED = "ARRIVED", "Arrived at Destination"
        DELIVERED = "DELIVERED", "Delivered & Verified"
        EXCURSION = "EXCURSION", "Temperature Excursion Detected"
        COMPLETED = "COMPLETED", "Completed Successfully"
        REJECTED = "REJECTED", "Rejected due to Excursion"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="cold_chain_shipments")
    shipment_number = models.CharField(max_length=32)
    
    # Trip linkage
    trip = models.OneToOneField("FleetTrip", null=True, blank=True, on_delete=models.PROTECT, related_name="cold_chain_shipment")
    
    # Commodity
    commodity_category = models.CharField(max_length=20, choices=CommodityCategory.choices)
    commodity_name = models.CharField(max_length=180)
    commodity_description = models.TextField(blank=True)
    batch_number = models.CharField(max_length=80, blank=True)
    lot_number = models.CharField(max_length=80, blank=True)
    
    # Quantity
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=32)  # kg, units, pallets, boxes
    packaging_type = models.CharField(max_length=80, blank=True)  # Insulated boxes, gel packs, dry ice, etc.
    
    # Temperature requirements
    temp_min_required = models.DecimalField(max_digits=6, decimal_places=2)
    temp_max_required = models.DecimalField(max_digits=6, decimal_places=2)
    humidity_min_required = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    humidity_max_required = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Allowed excursion (time-temperature tolerance)
    max_excursion_duration_minutes = models.PositiveIntegerField(default=30)  # Max minutes outside range
    max_excursion_temp_deviation = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("2.00"))  # °C deviation allowed
    
    # Route
    origin = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination = models.CharField(max_length=180)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Timing
    loaded_at = models.DateTimeField(null=True, blank=True)
    departed_at = models.DateTimeField(null=True, blank=True)
    eta_at_destination = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    
    # Device
    device = models.ForeignKey(ColdChainDevice, null=True, blank=True, on_delete=models.SET_NULL, related_name="shipments")
    
    # Status
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)
    
    # Excursion tracking
    has_excursion = models.BooleanField(default=False)
    excursion_count = models.PositiveIntegerField(default=0)
    total_excursion_duration_minutes = models.PositiveIntegerField(default=0)
    max_temp_recorded = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    min_temp_recorded = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    
    # Compliance
    is_compliant = models.BooleanField(default=True)
    compliance_report = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_compliance_reports")
    compliance_generated_at = models.DateTimeField(null=True, blank=True)
    
    # Documents
    documents = models.JSONField(default=list)  # CoA, CoC, insurance, etc.
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_shipments_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "shipment_number"], name="uniq_cold_chain_shipment_number")]
        indexes = [
            models.Index(fields=["tenant", "status", "departed_at"]),
            models.Index(fields=["tenant", "trip"]),
            models.Index(fields=["tenant", "device", "status"]),
            models.Index(fields=["tenant", "commodity_category"]),
        ]


class ColdChainTemperatureReading(models.Model):
    """Individual temperature/humidity reading from device during shipment."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="cold_chain_temperature_readings")
    shipment = models.ForeignKey(ColdChainShipment, on_delete=models.CASCADE, related_name="temperature_readings")
    device = models.ForeignKey(ColdChainDevice, on_delete=models.CASCADE, related_name="temperature_readings")
    
    # Readings
    temperature_celsius = models.DecimalField(max_digits=6, decimal_places=2)
    humidity_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Location
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    altitude_meters = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Status
    is_excursion = models.BooleanField(default=False)
    excursion_type = models.CharField(max_length=20, choices=[
        ("TEMP_HIGH", "Temperature Above Max"),
        ("TEMP_LOW", "Temperature Below Min"),
        ("HUMIDITY_HIGH", "Humidity Above Max"),
        ("HUMIDITY_LOW", "Humidity Below Min"),
    ], blank=True)
    excursion_duration_minutes = models.PositiveIntegerField(default=0)
    
    # Data quality
    battery_level = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    signal_strength = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  # RSSI
    
    recorded_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "shipment", "recorded_at"]),
            models.Index(fields=["tenant", "device", "recorded_at"]),
            models.Index(fields=["tenant", "is_excursion", "recorded_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "shipment", "device", "recorded_at"],
                name="uniq_cold_chain_reading"
            ),
        ]


class ColdChainExcursion(models.Model):
    """Temperature excursion event with details and resolution."""
    class Severity(models.TextChoices):
        MINOR = "MINOR", "Minor (Brief, Small Deviation)"
        MAJOR = "MAJOR", "Major (Extended or Large Deviation)"
        CRITICAL = "CRITICAL", "Critical (Product Safety Risk)"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open - Under Investigation"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        INVESTIGATING = "INVESTIGATING", "Investigating Root Cause"
        RESOLVED = "RESOLVED", "Resolved - Corrective Action Taken"
        PRODUCT_QUARANTINED = "PRODUCT_QUARANTINED", "Product Quarantined"
        PRODUCT_REJECTED = "PRODUCT_REJECTED", "Product Rejected/Destroyed"
        CLOSED = "CLOSED", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="cold_chain_excursions")
    shipment = models.ForeignKey(ColdChainShipment, on_delete=models.CASCADE, related_name="excursions")
    device = models.ForeignKey(ColdChainDevice, on_delete=models.CASCADE, related_name="excursions")
    
    # Excursion details
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(default=0)
    
    # Temperature details
    temp_at_start = models.DecimalField(max_digits=6, decimal_places=2)
    temp_at_end = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    max_temp_during = models.DecimalField(max_digits=6, decimal_places=2)
    min_temp_during = models.DecimalField(max_digits=6, decimal_places=2)
    temp_deviation_max = models.DecimalField(max_digits=5, decimal_places=2)  # Max deviation from allowed range
    
    # Humidity (if applicable)
    humidity_at_start = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    humidity_at_end = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    max_humidity_during = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    min_humidity_during = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    severity = models.CharField(max_length=12, choices=Severity.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    
    # Impact assessment
    affected_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.00"))
    estimated_loss_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    product_disposition = models.CharField(max_length=40, choices=[
        ("RELEASE", "Release - No Impact"),
        ("QUARANTINE", "Quarantine for Testing"),
        ("REWORK", "Rework/Reprocess"),
        ("REJECT", "Reject/Destroy"),
        ("RETURN", "Return to Sender"),
        ("PENDING", "Pending Assessment"),
    ], default="PENDING")
    
    # Root cause
    root_cause = models.TextField(blank=True)
    root_cause_category = models.CharField(max_length=40, choices=[
        ("DEVICE_FAILURE", "Device/Sensor Failure"),
        ("POWER_LOSS", "Power Loss / Battery Dead"),
        ("DOOR_OPEN", "Door Left Open / Seal Failure"),
        ("REFRIGERATION_FAILURE", "Refrigeration Unit Failure"),
        ("LOADING_ERROR", "Incorrect Loading / Pre-cooling"),
        ("AMBIENT_EXTREME", "Extreme Ambient Conditions"),
        ("HANDLING_ERROR", "Improper Handling"),
        ("UNKNOWN", "Unknown"),
    ], blank=True)
    
    # Resolution
    corrective_action = models.TextField(blank=True)
    preventive_action = models.TextField(blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_excursions_resolved")
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    # Documentation
    photos = models.JSONField(default=list)  # Evidence photos
    documents = models.JSONField(default=list)  # Reports, CoA, etc.
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "shipment", "status"]),
            models.Index(fields=["tenant", "device", "started_at"]),
            models.Index(fields=["tenant", "severity", "status"]),
        ]


class ColdChainComplianceReport(models.Model):
    """GDP/GMP/WHO compliant temperature compliance report."""
    class ReportType(models.TextChoices):
        TRANSIT = "TRANSIT", "Transit Temperature Report"
        DELIVERY = "DELIVERY", "Delivery Compliance Certificate"
        EXCURSION = "EXCURSION", "Excursion Investigation Report"
        PERIODIC = "PERIODIC", "Periodic Compliance Summary"
        REGULATORY = "REGULATORY", "Regulatory Submission (CDSCO/FDA/EMA)"

    class Standard(models.TextChoices):
        GDP = "GDP", "Good Distribution Practice (EU GDP)"
        GMP = "GMP", "Good Manufacturing Practice"
        WHO = "WHO", "WHO TRS 961 / Annex 9"
        FDA = "FDA", "FDA 21 CFR Part 11"
        CDSCO = "CDSCO", "CDSCO (India)"
        CUSTOM = "CUSTOM", "Custom Standard"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="cold_chain_compliance_reports")
    report_number = models.CharField(max_length=32)
    report_type = models.CharField(max_length=16, choices=ReportType.choices)
    standard = models.CharField(max_length=16, choices=Standard.choices, default=Standard.GDP)
    
    shipment = models.ForeignKey(ColdChainShipment, on_delete=models.CASCADE, related_name="compliance_reports")
    
    # Period
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    
    # Summary statistics
    total_readings = models.PositiveIntegerField(default=0)
    compliant_readings = models.PositiveIntegerField(default=0)
    excursion_readings = models.PositiveIntegerField(default=0)
    compliance_percentage = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("100.00"))
    
    avg_temperature = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    min_temperature = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    max_temperature = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    avg_humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    min_humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    max_humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Excursion summary
    total_excursions = models.PositiveIntegerField(default=0)
    total_excursion_duration_minutes = models.PositiveIntegerField(default=0)
    max_excursion_deviation = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Verdict
    is_compliant = models.BooleanField(default=True)
    non_compliance_reasons = models.JSONField(default=list)
    
    # Digital signature
    signed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_reports_signed")
    signed_at = models.DateTimeField(null=True, blank=True)
    signature_hash = models.CharField(max_length=128, blank=True)
    
    # PDF document
    pdf_document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_report_pdfs")
    
    generated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="cold_chain_reports_generated")
    generated_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "shipment", "report_type"]),
            models.Index(fields=["tenant", "is_compliant"]),
        ]


# =============================================================================
# INDIA TDS AUTOMATION
# =============================================================================

class TDSConfig(models.Model):
    """TDS configuration per tenant."""
    class TDSSection(models.TextChoices):
        SEC_194C = "194C", "Section 194C - Contractor/Sub-contractor"
        SEC_194J = "194J", "Section 194J - Professional/Technical Services"
        SEC_194I = "194I", "Section 194I - Rent"
        SEC_194H = "194H", "Section 194H - Commission/Brokerage"
        SEC_194IB = "194IB", "Section 194IB - Rent (Individual/HUF)"
        SEC_194IA = "194IA", "Section 194IA - Immovable Property"
        SEC_194O = "194O", "Section 194O - E-commerce"
        SEC_194Q = "194Q", "Section 194Q - Purchase of Goods"
        SEC_206AA = "206AA", "Section 206AA - No PAN (Higher Rate)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name="tds_config")
    
    # Section 194C - Contractor payments (most relevant for transporters)
    sec_194c_enabled = models.BooleanField(default=True)
    sec_194c_threshold = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("30000"))  # Single payment
    sec_194c_aggregate_threshold = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("100000"))  # Aggregate in FY
    sec_194c_rate_individual = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("1.00"))  # 1% for individual/HUF
    sec_194c_rate_company = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("2.00"))  # 2% for others
    sec_194c_rate_transporter = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("1.00"))  # 1% for transporters (goods carriage)
    
    # Section 194J - Professional services
    sec_194j_enabled = models.BooleanField(default=True)
    sec_194j_threshold = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("30000"))
    sec_194j_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("10.00"))  # 10%
    
    # Default PAN for vendor without PAN (Section 206AA)
    default_no_pan_rate_multiplier = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("2.00"))  # 2x rate
    
    # TAN details
    tan_number = models.CharField(max_length=12, blank=True)
    tan_name = models.CharField(max_length=180, blank=True)
    
    # Compliance
    auto_deduct = models.BooleanField(default=True)  # Auto-deduct TDS on payments
    generate_form16a = models.BooleanField(default=True)  # Auto-generate Form 16A
    generate_form26q = models.BooleanField(default=True)  # Auto-generate Form 26Q
    
    # Reminders
    deposit_reminder_days = models.PositiveIntegerField(default=7)  # Days before due date
    filing_reminder_days = models.PositiveIntegerField(default=15)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_configs_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant"]),
        ]


class VendorTDSProfile(models.Model):
    """Vendor-specific TDS profile for payment processing."""
    class VendorType(models.TextChoices):
        INDIVIDUAL = "INDIVIDUAL", "Individual/Proprietorship"
        HUF = "HUF", "Hindu Undivided Family"
        PARTNERSHIP = "PARTNERSHIP", "Partnership Firm"
        LLP = "LLP", "Limited Liability Partnership"
        COMPANY = "COMPANY", "Company (Private/Public)"
        TRUST = "TRUST", "Trust/Society"
        GOVERNMENT = "GOVERNMENT", "Government Entity"
        OTHER = "OTHER", "Other"

    class PANStatus(models.TextChoices):
        VALID = "VALID", "Valid PAN"
        INVALID = "INVALID", "Invalid PAN"
        NOT_PROVIDED = "NOT_PROVIDED", "PAN Not Provided"
        APPLIED_FOR = "APPLIED_FOR", "Applied For PAN"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="vendor_tds_profiles")
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="tds_profile")
    
    vendor_type = models.CharField(max_length=16, choices=VendorType.choices, default=VendorType.INDIVIDUAL)
    pan_number = models.CharField(max_length=10, blank=True)
    pan_status = models.CharField(max_length=16, choices=PANStatus.choices, default=PANStatus.NOT_PROVIDED)
    pan_verified_at = models.DateTimeField(null=True, blank=True)
    
    # TDS Section applicable
    default_tds_section = models.CharField(max_length=8, choices=TDSConfig.TDSSection.choices, default=TDSConfig.TDSSection.SEC_194C)
    
    # Custom rates (override defaults)
    custom_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  # Override default rate
    is_lower_deduction = models.BooleanField(default=False)  # Lower deduction certificate
    lower_deduction_cert_number = models.CharField(max_length=64, blank=True)
    lower_deduction_valid_till = models.DateField(null=True, blank=True)
    
    # Transporter specific
    is_transporter = models.BooleanField(default=False)
    transporter_category = models.CharField(max_length=20, choices=[
        ("GOODS_CARRIAGE", "Goods Carriage"),
        ("PASSENGER", "Passenger Transport"),
    ], blank=True)
    
    # Compliance
    is_blacklisted = models.BooleanField(default=False)
    blacklist_reason = models.TextField(blank=True)
    
    # TDS Certificate tracking
    last_certificate_issued = models.DateField(null=True, blank=True)
    certificates_issued_fy = models.PositiveIntegerField(default=0)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="vendor_tds_profiles_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "vendor"], name="uniq_vendor_tds_profile")]
        indexes = [
            models.Index(fields=["tenant", "pan_status"]),
            models.Index(fields=["tenant", "is_transporter"]),
        ]


class TDSDeduction(models.Model):
    """TDS deduction record for each payment."""
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Deduction"
        DEDUCTED = "DEDUCTED", "TDS Deducted"
        DEPOSITED = "DEPOSITED", "Deposited to Govt"
        FILED = "FILED", "Return Filed"
        ERROR = "ERROR", "Error in Processing"
        REVERSED = "REVERSED", "Reversed/Refunded"

    class PaymentType(models.TextChoices):
        CONTRACTOR = "CONTRACTOR", "Contractor Payment (194C)"
        PROFESSIONAL = "PROFESSIONAL", "Professional Fees (194J)"
        RENT = "RENT", "Rent (194I)"
        COMMISSION = "COMMISSION", "Commission (194H)"
        GOODS_PURCHASE = "GOODS_PURCHASE", "Goods Purchase (194Q)"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tds_deductions")
    vendor_tds_profile = models.ForeignKey(VendorTDSProfile, on_delete=models.PROTECT, related_name="tds_deductions")
    
    # Payment reference
    payment_reference = models.CharField(max_length=120)  # Invoice/Bill reference
    payment_date = models.DateField()
    payment_amount = models.DecimalField(max_digits=18, decimal_places=2)
    payment_type = models.CharField(max_length=20, choices=PaymentType.choices, default=PaymentType.CONTRACTOR)
    
    # TDS calculation
    tds_section = models.CharField(max_length=8, choices=TDSConfig.TDSSection.choices)
    tds_rate = models.DecimalField(max_digits=5, decimal_places=2)  # Actual rate applied
    tdsable_amount = models.DecimalField(max_digits=18, decimal_places=2)  # Amount on which TDS calculated
    tds_amount = models.DecimalField(max_digits=18, decimal_places=2)  # TDS deducted
    surcharge_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    health_cess_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_tds = models.DecimalField(max_digits=18, decimal_places=2)  # TDS + Surcharge + Cess
    net_payment = models.DecimalField(max_digits=18, decimal_places=2)  # Payment - Total TDS
    
    # Threshold checks
    is_threshold_exceeded = models.BooleanField(default=False)
    aggregate_fy_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Status tracking
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    deducted_at = models.DateTimeField(null=True, blank=True)
    deposited_at = models.DateTimeField(null=True, blank=True)
    deposited_challan_number = models.CharField(max_length=24, blank=True)
    deposited_bsr_code = models.CharField(max_length=7, blank=True)
    filed_at = models.DateTimeField(null=True, blank=True)
    
    # Return filing
    quarter = models.CharField(max_length=2, blank=True)  # Q1/Q2/Q3/Q4
    financial_year = models.CharField(max_length=7, blank=True)  # 2024-25
    return_ack_number = models.CharField(max_length=64, blank=True)
    
    # Form 16A
    form16a_generated = models.BooleanField(default=False)
    form16a_number = models.CharField(max_length=32, blank=True)
    form16a_generated_at = models.DateTimeField(null=True, blank=True)
    form16a_pdf = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_form16a_pdfs")
    
    # Links to source documents
    source_invoice = models.ForeignKey("fleet.TransportInvoice", null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_deductions")
    source_payment = models.ForeignKey("settlements.SettlementRecord", null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_deductions")
    
    # Error handling
    error_message = models.TextField(blank=True)
    retry_count = models.PositiveIntegerField(default=0)
    
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="tds_deductions_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vendor_tds_profile", "status"]),
            models.Index(fields=["tenant", "financial_year", "quarter", "status"]),
            models.Index(fields=["tenant", "payment_date", "status"]),
            models.Index(fields=["tenant", "tds_section", "status"]),
        ]


class TDSReturn(models.Model):
    """TDS Return filing (Form 26Q/24Q)."""
    class FormType(models.TextChoices):
        FORM_24Q = "24Q", "Form 24Q - Salary TDS"
        FORM_26Q = "26Q", "Form 26Q - Non-Salary TDS"
        FORM_27Q = "27Q", "Form 27Q - NRI TDS"
        FORM_27EQ = "27EQ", "Form 27EQ - TCS"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        VALIDATED = "VALIDATED", "Validated (FVU)"
        SUBMITTED = "SUBMITTED", "Submitted to TIN"
        ACCEPTED = "ACCEPTED", "Accepted by TIN"
        REJECTED = "REJECTED", "Rejected by TIN"
        CORRECTED = "CORRECTED", "Correction Filed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tds_returns")
    form_type = models.CharField(max_length=4, choices=FormType.choices, default=FormType.FORM_26Q)
    financial_year = models.CharField(max_length=7)  # 2024-25
    quarter = models.CharField(max_length=2)  # Q1/Q2/Q3/Q4
    
    # Filing details
    return_period_start = models.DateField()
    return_period_end = models.DateField()
    due_date = models.DateField()
    
    # Stats
    total_deductions = models.PositiveIntegerField(default=0)
    total_tds_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_deductees = models.PositiveIntegerField(default=0)
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    fvu_file = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_return_fvu")
    fvu_generated_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_returns_submitted")
    ack_number = models.CharField(max_length=64, blank=True)
    ack_date = models.DateTimeField(null=True, blank=True)
    token_number = models.CharField(max_length=32, blank=True)
    
    # Rejection handling
    rejection_reason = models.TextField(blank=True)
    correction_filed = models.BooleanField(default=False)
    original_return = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="corrections")
    
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_returns_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "form_type", "financial_year", "quarter"], name="uniq_tds_return")]
        indexes = [
            models.Index(fields=["tenant", "financial_year", "quarter", "status"]),
        ]


class TDSReconciliation(models.Model):
    """TDS reconciliation between books and Form 26AS/Traces."""
    class Status(models.TextChoices):
        MATCHED = "MATCHED", "Fully Matched"
        PARTIAL = "PARTIAL", "Partial Match"
        MISMATCH = "MISMATCH", "Mismatch"
        MISSING_IN_BOOKS = "MISSING_IN_BOOKS", "Missing in Books"
        MISSING_IN_26AS = "MISSING_IN_26AS", "Missing in 26AS"
        PENDING = "PENDING", "Pending Review"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tds_reconciliations")
    vendor_tds_profile = models.ForeignKey(VendorTDSProfile, on_delete=models.PROTECT, related_name="reconciliations")
    financial_year = models.CharField(max_length=7)
    quarter = models.CharField(max_length=2)
    
    # Book records
    book_tds_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    book_deductions_count = models.PositiveIntegerField(default=0)
    
    # 26AS/Traces records
    traces_tds_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    traces_deductions_count = models.PositiveIntegerField(default=0)
    
    # Difference
    difference_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    difference_count = models.IntegerField(default=0)
    
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    matched_at = models.DateTimeField(null=True, blank=True)
    matched_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="tds_reconciliations_matched")
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "financial_year", "quarter", "status"]),
            models.Index(fields=["tenant", "vendor_tds_profile", "financial_year"]),
        ]


# =============================================================================
# INDIA GST FREIGHT RECONCILIATION
# =============================================================================

class GSTReconciliationConfig(models.Model):
    """GST reconciliation configuration per tenant."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name="gst_recon_config")
    
    # Auto-fetch from GST portal
    auto_fetch_gstr2a = models.BooleanField(default=True)
    auto_fetch_gstr2b = models.BooleanField(default=True)
    auto_fetch_einvoices = models.BooleanField(default=True)
    auto_fetch_ewaybills = models.BooleanField(default=True)
    
    # Credentials (encrypted in production)
    gst_portal_username = models.CharField(max_length=120, blank=True)
    gst_portal_password_encrypted = models.TextField(blank=True)
    einvoice_api_key = models.CharField(max_length=200, blank=True)
    ewaybill_api_key = models.CharField(max_length=200, blank=True)
    
    # Reconciliation rules
    amount_tolerance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("1.00"))  # ₹1 tolerance
    date_tolerance_days = models.PositiveIntegerField(default=3)  # ±3 days
    auto_match_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("95.00"))  # 95% match
    
    # Scheduling
    fetch_frequency_hours = models.PositiveIntegerField(default=6)
    last_fetch_at = models.DateTimeField(null=True, blank=True)
    
    # Compliance
    auto_generate_mismatch_report = models.BooleanField(default=True)
    mismatch_alert_threshold = models.PositiveIntegerField(default=10)  # Alert if >10 mismatches
    
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_configs_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant"]),
        ]


class GSTInvoice(models.Model):
    """GST Invoice from supplier/customer or e-invoice portal."""
    class Source(models.TextChoices):
        MANUAL = "MANUAL", "Manual Entry"
        GSTR1 = "GSTR1", "GSTR-1 Upload"
        GSTR2A = "GSTR2A", "GSTR-2A Auto-fetch"
        GSTR2B = "GSTR2B", "GSTR-2B Auto-fetch"
        EINVOICE = "EINVOICE", "E-Invoice Portal"
        SUPPLIER_PORTAL = "SUPPLIER_PORTAL", "Supplier Portal"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        VALIDATED = "VALIDATED", "Validated"
        MATCHED = "MATCHED", "Matched with E-way bill/Freight bill"
        MISMATCH = "MISMATCH", "Mismatch Detected"
        RECONCILED = "RECONCILED", "Fully Reconciled"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="gst_invoices")
    
    # Invoice details
    invoice_number = models.CharField(max_length=64)
    invoice_date = models.DateField()
    irn = models.CharField(max_length=80, blank=True)  # Invoice Reference Number
    ack_number = models.CharField(max_length=64, blank=True)  # Acknowledgment number
    ack_date = models.DateTimeField(null=True, blank=True)
    
    # Supplier details
    supplier_gstin = models.CharField(max_length=15)
    supplier_name = models.CharField(max_length=180)
    supplier_address = models.TextField(blank=True)
    supplier_state = models.CharField(max_length=2, blank=True)
    
    # Recipient details (us)
    recipient_gstin = models.CharField(max_length=15)
    recipient_name = models.CharField(max_length=180, blank=True)
    recipient_address = models.TextField(blank=True)
    recipient_state = models.CharField(max_length=2, blank=True)
    
    # Place of supply
    place_of_supply = models.CharField(max_length=2, blank=True)
    supply_type = models.CharField(max_length=16, choices=[
        ("INTRA", "Intra-state"),
        ("INTER", "Inter-state"),
        ("EXPORT", "Export"),
        ("IMPORT", "Import"),
    ], default="INTRA")
    
    # Financial
    taxable_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    cess_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cess_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_tax = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Items (JSON)
    items = models.JSONField(default=list)  # [{"description": "", "hsn": "", "qty": "", "unit": "", "rate": "", "taxable": "", "cgst": "", "sgst": "", "igst": "", "cess": ""}]
    
    # Transport
    transporter_gstin = models.CharField(max_length=15, blank=True)
    transporter_name = models.CharField(max_length=180, blank=True)
    vehicle_number = models.CharField(max_length=24, blank=True)
    eway_bill_number = models.CharField(max_length=80, blank=True)
    eway_bill_date = models.DateField(null=True, blank=True)
    
    # Document
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.MANUAL)
    source_file = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_invoice_sources")
    pdf_document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_invoice_pdfs")
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    mismatch_reasons = models.JSONField(default=list)  # List of mismatch descriptions
    
    # Reconciliation links
    matched_ewaybill = models.ForeignKey("GSTEwayBill", null=True, blank=True, on_delete=models.SET_NULL, related_name="matched_invoices")
    matched_freight_bill = models.ForeignKey("fleet.FreightImportRow", null=True, blank=True, on_delete=models.SET_NULL, related_name="matched_gst_invoices")
    matched_lorry_receipt = models.ForeignKey("fleet.LorryReceipt", null=True, blank=True, on_delete=models.SET_NULL, related_name="matched_gst_invoices")
    
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_invoices_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "invoice_number", "supplier_gstin", "invoice_date"], name="uniq_gst_invoice"),
        ]
        indexes = [
            models.Index(fields=["tenant", "supplier_gstin", "invoice_date"]),
            models.Index(fields=["tenant", "recipient_gstin", "invoice_date"]),
            models.Index(fields=["tenant", "irn"]),
            models.Index(fields=["tenant", "eway_bill_number"]),
            models.Index(fields=["tenant", "status", "invoice_date"]),
        ]


class GSTEwayBill(models.Model):
    """E-Way Bill from portal or manual entry."""
    class Source(models.TextChoices):
        MANUAL = "MANUAL", "Manual Entry"
        PORTAL = "PORTAL", "E-Way Bill Portal"
        API = "API", "API Integration"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"
        EXTENDED = "EXTENDED", "Extended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="gst_ewaybills")
    
    eway_bill_number = models.CharField(max_length=80)
    eway_bill_date = models.DateField()
    validity_start = models.DateTimeField()
    validity_end = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    
    # Generator
    generator_gstin = models.CharField(max_length=15)
    generator_name = models.CharField(max_length=180)
    
    # From/To
    from_gstin = models.CharField(max_length=15)
    from_name = models.CharField(max_length=180)
    from_address = models.TextField(blank=True)
    from_state = models.CharField(max_length=2)
    from_place = models.CharField(max_length=120)
    
    to_gstin = models.CharField(max_length=15)
    to_name = models.CharField(max_length=180)
    to_address = models.TextField(blank=True)
    to_state = models.CharField(max_length=2)
    to_place = models.CharField(max_length=120)
    
    # Transport
    distance_km = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    vehicle_number = models.CharField(max_length=24)
    transporter_gstin = models.CharField(max_length=15, blank=True)
    transporter_name = models.CharField(max_length=180, blank=True)
    transporter_id = models.CharField(max_length=80, blank=True)
    
    # Goods
    goods_description = models.CharField(max_length=240)
    hsn_code = models.CharField(max_length=8, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.00"))
    unit = models.CharField(max_length=32, blank=True)
    value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    taxable_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    cgst = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    sgst = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    igst = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    cess = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Document
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.MANUAL)
    source_file = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_ewaybill_sources")
    pdf_document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_ewaybill_pdfs")
    
    # Reconciliation
    matched_invoice = models.ForeignKey(GSTInvoice, null=True, blank=True, on_delete=models.SET_NULL, related_name="matched_ewaybills")
    matched_freight_bill = models.ForeignKey("fleet.FreightImportRow", null=True, blank=True, on_delete=models.SET_NULL, related_name="matched_ewaybills")
    matched_lorry_receipt = models.ForeignKey("fleet.LorryReceipt", null=True, blank=True, on_delete=models.SET_NULL, related_name="matched_ewaybills")
    
    mismatch_reasons = models.JSONField(default=list)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_ewaybills_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "eway_bill_number"], name="uniq_gst_ewaybill_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "generator_gstin", "eway_bill_date"]),
            models.Index(fields=["tenant", "to_gstin", "eway_bill_date"]),
            models.Index(fields=["tenant", "vehicle_number", "eway_bill_date"]),
            models.Index(fields=["tenant", "status", "eway_bill_date"]),
        ]


class GSTReconciliation(models.Model):
    """GST reconciliation between invoices, e-way bills, and freight bills."""
    class ReconciliationType(models.TextChoices):
        INVOICE_EWAYBILL = "INVOICE_EWAYBILL", "Invoice ↔ E-Way Bill"
        INVOICE_FREIGHT = "INVOICE_FREIGHT", "Invoice ↔ Freight Bill"
        INVOICE_LR = "INVOICE_LR", "Invoice ↔ Lorry Receipt"
        EWAYBILL_FREIGHT = "EWAYBILL_FREIGHT", "E-Way Bill ↔ Freight Bill"
        INVOICE_GSTR2B = "INVOICE_GSTR2B", "Invoice ↔ GSTR-2B"
        INVOICE_EINVOICE = "INVOICE_EINVOICE", "Invoice ↔ E-Invoice"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        MATCHED = "MATCHED", "Fully Matched"
        PARTIAL = "PARTIAL", "Partially Matched"
        MISMATCH = "MISMATCH", "Mismatch Found"
        MANUAL_REVIEW = "MANUAL_REVIEW", "Requires Manual Review"
        RESOLVED = "RESOLVED", "Resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="gst_reconciliations")
    reconciliation_type = models.CharField(max_length=20, choices=ReconciliationType.choices)
    
    # Period
    financial_year = models.CharField(max_length=7)  # 2024-25
    month = models.PositiveSmallIntegerField()  # 1-12
    
    # Primary records
    invoice = models.ForeignKey(GSTInvoice, null=True, blank=True, on_delete=models.SET_NULL, related_name="reconciliations")
    ewaybill = models.ForeignKey(GSTEwayBill, null=True, blank=True, on_delete=models.SET_NULL, related_name="reconciliations")
    freight_bill = models.ForeignKey("fleet.FreightImportRow", null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_reconciliations")
    lorry_receipt = models.ForeignKey("fleet.LorryReceipt", null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_reconciliations")
    
    # Mismatch details
    mismatched_fields = models.JSONField(default=list)  # [{"field": "taxable_value", "invoice": "1000", "ewaybill": "950", "diff": "50"}]
    amount_difference = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    gst_difference = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    auto_resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_reconciliations_resolved")
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "financial_year", "month", "status"]),
            models.Index(fields=["tenant", "reconciliation_type", "status"]),
            models.Index(fields=["tenant", "invoice", "ewaybill"]),
        ]


class GSTComplianceReport(models.Model):
    """GST compliance report for filing."""
    class ReportType(models.TextChoices):
        GSTR1 = "GSTR1", "GSTR-1"
        GSTR2A = "GSTR2A", "GSTR-2A Reconciliation"
        GSTR2B = "GSTR2B", "GSTR-2B Reconciliation"
        GSTR3B = "GSTR3B", "GSTR-3B"
        GSTR9 = "GSTR9", "GSTR-9 Annual"
        EWAYBILL = "EWAYBILL", "E-Way Bill Compliance"
        EINVOICE = "EINVOICE", "E-Invoice Compliance"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        GENERATED = "GENERATED", "Generated"
        FILED = "FILED", "Filed"
        ERROR = "ERROR", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="gst_compliance_reports")
    report_type = models.CharField(max_length=16, choices=ReportType.choices)
    financial_year = models.CharField(max_length=7)
    period = models.CharField(max_length=20)  # e.g., "2024-01", "2024-Q1"
    
    # Data summary
    total_invoices = models.PositiveIntegerField(default=0)
    total_b2b_invoices = models.PositiveIntegerField(default=0)
    total_b2c_invoices = models.PositiveIntegerField(default=0)
    total_export_invoices = models.PositiveIntegerField(default=0)
    total_taxable_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_tax = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_cgst = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_sgst = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_igst = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_cess = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # E-way bills
    total_ewaybills = models.PositiveIntegerField(default=0)
    total_ewaybill_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # E-invoices
    total_einvoices = models.PositiveIntegerField(default=0)
    einvoice_irn_count = models.PositiveIntegerField(default=0)
    
    # Reconciliation
    matched_count = models.PositiveIntegerField(default=0)
    mismatched_count = models.PositiveIntegerField(default=0)
    pending_review_count = models.PositiveIntegerField(default=0)
    
    # Compliance
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    file_path = models.CharField(max_length=500, blank=True)  # JSON/Excel/CSV file
    filed_at = models.DateTimeField(null=True, blank=True)
    filed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_compliance_filed")
    acknowledgment_number = models.CharField(max_length=64, blank=True)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="gst_compliance_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "financial_year", "report_type"]),
            models.Index(fields=["tenant", "status", "created_at"]),
        ]


class GSTVendorScore(models.Model):
    """GST compliance score for vendors."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="gst_vendor_scores")
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="gst_scores")
    
    # Period
    financial_year = models.CharField(max_length=7)
    month = models.PositiveSmallIntegerField()
    
    # Scores (0-100)
    filing_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))  # Timely filing
    accuracy_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))  # Data accuracy
    compliance_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))  # Overall compliance
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    
    # Metrics
    invoices_received = models.PositiveIntegerField(default=0)
    invoices_matched = models.PositiveIntegerField(default=0)
    invoices_mismatched = models.PositiveIntegerField(default=0)
    invoices_missing_in_gstr2b = models.PositiveIntegerField(default=0)
    ewaybills_received = models.PositiveIntegerField(default=0)
    ewaybills_matched = models.PositiveIntegerField(default=0)
    ewaybills_mismatched = models.PositiveIntegerField(default=0)
    
    # Penalties
    late_filing_penalties = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    interest_paid = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Rating
    class Rating(models.TextChoices):
        AAA = "AAA", "Excellent (90-100)"
        AA = "AA", "Very Good (80-89)"
        A = "A", "Good (70-79)"
        BBB = "BBB", "Average (60-69)"
        BB = "BB", "Below Average (50-59)"
        B = "B", "Poor (40-49)"
        C = "C", "Critical (<40)"
    
    rating = models.CharField(max_length=4, choices=Rating.choices, default=Rating.C)
    
    calculated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "vendor", "financial_year", "month"], name="uniq_gst_vendor_score"),
        ]
        indexes = [
            models.Index(fields=["tenant", "financial_year", "month"]),
            models.Index(fields=["tenant", "overall_score"]),
        ]


# =============================================================================
# INSURANCE & CLAIMS WORKSPACE
# =============================================================================

class InsurancePolicy(models.Model):
    """Insurance policy for vehicles, cargo, liability, etc."""
    class PolicyType(models.TextChoices):
        VEHICLE_COMPREHENSIVE = "VEHICLE_COMPREHENSIVE", "Vehicle Comprehensive"
        VEHICLE_THIRD_PARTY = "VEHICLE_THIRD_PARTY", "Vehicle Third Party Liability"
        CARGO_TRANSIT = "CARGO_TRANSIT", "Cargo/Transit Insurance"
        CARRIER_LIABILITY = "CARRIER_LIABILITY", "Carrier Legal Liability"
        PUBLIC_LIABILITY = "PUBLIC_LIABILITY", "Public Liability"
        EMPLOYER_LIABILITY = "EMPLOYER_LIABILITY", "Employer Liability (Workmen's Comp)"
        CONSEQUENTIAL_LOSS = "CONSEQUENTIAL_LOSS", "Consequential Loss / Business Interruption"
        TYRE = "TYRE", "Tyre Insurance"
        ENGINE_PROTECTOR = "ENGINE_PROTECTOR", "Engine Protector"
        ZERO_DEP = "ZERO_DEP", "Zero Depreciation"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"
        PENDING_RENEWAL = "PENDING_RENEWAL", "Pending Renewal"
        LAPSED = "LAPSED", "Lapsed"

    class PaymentFrequency(models.TextChoices):
        ANNUAL = "ANNUAL", "Annual"
        SEMI_ANNUAL = "SEMI_ANNUAL", "Semi-Annual"
        QUARTERLY = "QUARTERLY", "Quarterly"
        MONTHLY = "MONTHLY", "Monthly"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="insurance_policies")
    policy_number = models.CharField(max_length=64)
    policy_type = models.CharField(max_length=24, choices=PolicyType.choices)
    
    # Insurer details
    insurer_name = models.CharField(max_length=180)
    insurer_branch = models.CharField(max_length=180, blank=True)
    insurer_contact_person = models.CharField(max_length=160, blank=True)
    insurer_phone = models.CharField(max_length=32, blank=True)
    insurer_email = models.EmailField(blank=True)
    
    # Coverage
    sum_insured = models.DecimalField(max_digits=18, decimal_places=2)
    premium_amount = models.DecimalField(max_digits=14, decimal_places=2)
    gst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_premium = models.DecimalField(max_digits=14, decimal_places=2)
    
    # Period
    start_date = models.DateField()
    end_date = models.DateField()
    payment_frequency = models.CharField(max_length=16, choices=PaymentFrequency.choices, default=PaymentFrequency.ANNUAL)
    
    # Assignment
    vehicle = models.ForeignKey(FleetVehicle, null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_policies")
    driver = models.ForeignKey("FleetDriver", null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_policies")
    
    # Coverage details
    deductible_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    coverage_details = models.JSONField(default=dict, blank=True)  # Specific coverages, limits, exclusions
    addon_covers = models.JSONField(default=list, blank=True)  # List of addon cover names
    
    # Documents
    policy_document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_policy_documents")
    endorsement_documents = models.JSONField(default=list, blank=True)  # List of endorsement document IDs
    
    # Renewal
    auto_renew = models.BooleanField(default=False)
    renewal_notice_days = models.PositiveIntegerField(default=30)
    last_renewal_date = models.DateField(null=True, blank=True)
    next_renewal_date = models.DateField(null=True, blank=True)
    
    # Status
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    cancellation_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_policies_cancelled")
    
    # Financial
    paid_premium = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    outstanding_premium = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    last_premium_paid_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_policies_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "policy_number"], name="uniq_insurance_policy_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "status", "end_date"]),
            models.Index(fields=["tenant", "policy_type", "status"]),
        ]

    def is_renewal_due(self, days_ahead=30):
        if self.end_date:
            return self.end_date <= timezone.localdate() + timezone.timedelta(days=days_ahead)
        return False


class InsuranceClaim(models.Model):
    """Insurance claim for accidents, damage, theft, cargo loss, etc."""
    class ClaimType(models.TextChoices):
        ACCIDENT = "ACCIDENT", "Vehicle Accident"
        THEFT = "THEFT", "Vehicle Theft"
        CARGO_DAMAGE = "CARGO_DAMAGE", "Cargo Damage"
        CARGO_LOSS = "CARGO_LOSS", "Cargo Loss/Theft"
        FIRE = "FIRE", "Fire Damage"
        NATURAL_CALAMITY = "NATURAL_CALAMITY", "Natural Calamity (Flood, Storm, etc.)"
        THIRD_PARTY = "THIRD_PARTY", "Third Party Liability"
        PERSONAL_INJURY = "PERSONAL_INJURY", "Personal Injury / Driver Injury"
        TYRE_BURST = "TYRE_BURST", "Tyre Burst"
        WINDSHIELD = "WINDSHIELD", "Windshield/Glass Breakage"
        ENGINE_DAMAGE = "ENGINE_DAMAGE", "Engine Damage (Hydrostatic Lock, etc.)"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        INTIMATED = "INTIMATED", "Intimated to Insurer"
        REGISTERED = "REGISTERED", "Claim Registered (Claim Number Generated)"
        DOCUMENTS_PENDING = "DOCUMENTS_PENDING", "Documents Pending"
        UNDER_SURVEY = "UNDER_SURVEY", "Under Survey/Assessment"
        SURVEY_COMPLETED = "SURVEY_COMPLETED", "Survey Completed"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        SETTLED = "SETTLED", "Settled/Paid"
        CLOSED = "CLOSED", "Closed"
        REOPENED = "REOPENED", "Reopened"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical (Injury/Fatality)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="insurance_claims")
    claim_number = models.CharField(max_length=32)
    insurer_claim_number = models.CharField(max_length=64, blank=True)  # Number given by insurer
    
    # Policy linkage
    policy = models.ForeignKey(InsurancePolicy, on_delete=models.PROTECT, related_name="claims")
    
    # Incident details
    claim_type = models.CharField(max_length=20, choices=ClaimType.choices)
    incident_date = models.DateTimeField()
    incident_location = models.CharField(max_length=240)
    incident_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    incident_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Vehicle/Trip context
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="insurance_claims")
    driver = models.ForeignKey("FleetDriver", null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_claims")
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_claims")
    
    # Description
    description = models.TextField()
    cause_of_loss = models.TextField(blank=True)
    
    # Damage/Loss assessment
    estimated_loss = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    assessed_loss = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    salvage_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    deductible_applied = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    claim_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))  # Net claim = assessed - deductible - salvage
    approved_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    settled_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Third party (if applicable)
    third_party_involved = models.BooleanField(default=False)
    third_party_name = models.CharField(max_length=180, blank=True)
    third_party_contact = models.CharField(max_length=160, blank=True)
    third_party_vehicle = models.CharField(max_length=180, blank=True)
    third_party_insurer = models.CharField(max_length=180, blank=True)
    fir_number = models.CharField(max_length=64, blank=True)
    fir_date = models.DateField(null=True, blank=True)
    police_station = models.CharField(max_length=180, blank=True)
    
    # Injuries
    injuries = models.BooleanField(default=False)
    injury_details = models.TextField(blank=True)
    fatalities = models.PositiveIntegerField(default=0)
    hospitalized = models.PositiveIntegerField(default=0)
    
    # Survey
    surveyor_name = models.CharField(max_length=160, blank=True)
    surveyor_contact = models.CharField(max_length=32, blank=True)
    surveyor_appointment_date = models.DateTimeField(null=True, blank=True)
    survey_report = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="claim_survey_reports")
    survey_remarks = models.TextField(blank=True)
    
    # Documents
    documents = models.JSONField(default=list, blank=True)  # Photos, estimates, invoices, etc.
    
    # Status tracking
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INTIMATED)
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.MEDIUM)
    
    # Timeline
    intimated_at = models.DateTimeField(auto_now_add=True)
    registered_at = models.DateTimeField(null=True, blank=True)
    documents_submitted_at = models.DateTimeField(null=True, blank=True)
    survey_completed_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    
    # Settlement
    settlement_mode = models.CharField(max_length=24, choices=[
        ("CASHLESS", "Cashless (Network Garage)"),
        ("REIMBURSEMENT", "Reimbursement"),
        ("TOTAL_LOSS", "Total Loss Settlement"),
        ("CONSTRUCTIVE_TOTAL_LOSS", "Constructive Total Loss"),
    ], blank=True)
    garage_name = models.CharField(max_length=180, blank=True)
    garage_contact = models.CharField(max_length=32, blank=True)  # CharField for phone
    repair_started_at = models.DateTimeField(null=True, blank=True)
    repair_completed_at = models.DateTimeField(null=True, blank=True)
    
    # Dispute
    is_disputed = models.BooleanField(default=False)
    dispute_reason = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)
    dispute_resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="claim_disputes_resolved")
    
    # Subrogation
    subrogation_potential = models.BooleanField(default=False)
    subrogation_notes = models.TextField(blank=True)
    
    # TPA (Third Party Administrator)
    tpa_name = models.CharField(max_length=180, blank=True)
    tpa_claim_number = models.CharField(max_length=64, blank=True)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_claims_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "claim_number"], name="uniq_insurance_claim_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "policy", "status"]),
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "claim_type", "status"]),
            models.Index(fields=["tenant", "incident_date"]),
            models.Index(fields=["tenant", "status", "created_at"]),
        ]


class ClaimDocument(models.Model):
    """Document attached to insurance claim."""
    class DocumentType(models.TextChoices):
        CLAIM_FORM = "CLAIM_FORM", "Claim Form"
        FIR = "FIR", "FIR / Police Report"
        DRIVING_LICENSE = "DRIVING_LICENSE", "Driving License"
        RC = "RC", "Registration Certificate"
        POLICY_DOC = "POLICY_DOC", "Policy Document"
        ESTIMATE = "ESTIMATE", "Repair Estimate"
        INVOICE = "INVOICE", "Repair Invoice / Bills"
        SURVEY_REPORT = "SURVEY_REPORT", "Survey Report"
        PHOTOS = "PHOTOS", "Damage Photos"
        MEDICAL = "MEDICAL", "Medical Reports / Bills"
        DEATH_CERT = "DEATH_CERT", "Death Certificate"
        POSTMORTEM = "POSTMORTEM", "Post-mortem Report"
        DISCHARGE = "DISCHARGE", "Discharge Summary"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="claim_documents")
    claim = models.ForeignKey(InsuranceClaim, on_delete=models.CASCADE, related_name="claim_documents")
    document_type = models.CharField(max_length=20, choices=DocumentType.choices)
    document = models.ForeignKey("documents.Document", on_delete=models.PROTECT, related_name="claim_document_links")
    description = models.CharField(max_length=240, blank=True)
    is_mandatory = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="claim_documents_uploaded")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "claim", "document_type"]),
        ]


class ClaimSettlement(models.Model):
    """Settlement/payment record for insurance claim."""
    class SettlementType(models.TextChoices):
        INTERIM = "INTERIM", "Interim Payment"
        FINAL = "FINAL", "Final Settlement"
        SALVAGE = "SALVAGE", "Salvage Sale Proceeds"
        THIRD_PARTY = "THIRD_PARTY", "Third Party Payment"
        LEGAL = "LEGAL", "Legal/Court Award"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        PROCESSING = "PROCESSING", "Processing Payment"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Payment Failed"
        REVERSED = "REVERSED", "Reversed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="claim_settlements")
    claim = models.ForeignKey(InsuranceClaim, on_delete=models.PROTECT, related_name="settlements")
    
    settlement_number = models.CharField(max_length=32)
    settlement_type = models.CharField(max_length=12, choices=SettlementType.choices, default=SettlementType.FINAL)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    tds_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    net_amount = models.DecimalField(max_digits=18, decimal_places=2)
    
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="claim_settlements_approved")
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="claim_settlements_paid")
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)
    bank_account = models.CharField(max_length=180, blank=True)  # Beneficiary account
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="claim_settlements_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "settlement_number"], name="uniq_claim_settlement_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "claim", "status"]),
            models.Index(fields=["tenant", "paid_at"]),
        ]


class InsurancePremiumPayment(models.Model):
    """Premium payment tracking for insurance policies."""
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        PARTIAL = "PARTIAL", "Partially Paid"
        WAIVED = "WAIVED", "Waived"
        REFUNDED = "REFUNDED", "Refunded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="insurance_premium_payments")
    policy = models.ForeignKey(InsurancePolicy, on_delete=models.PROTECT, related_name="premium_payments")
    
    installment_number = models.PositiveIntegerField()
    due_date = models.DateField()
    amount_due = models.DecimalField(max_digits=14, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="premium_payments_paid")
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)
    payment_mode = models.CharField(max_length=20, choices=[
        ("BANK", "Bank Transfer"),
        ("UPI", "UPI"),
        ("CHEQUE", "Cheque"),
        ("CASH", "Cash"),
        ("CARD", "Card"),
    ], blank=True)
    
    late_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    penalty_interest = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    
    receipt_document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="premium_payment_receipts")
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="premium_payments_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "policy", "due_date"]),
            models.Index(fields=["tenant", "status", "due_date"]),
        ]


class InsuranceRenewal(models.Model):
    """Insurance policy renewal tracking."""
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        QUOTED = "QUOTED", "Quoted"
        NEGOTIATING = "NEGOTIATING", "Negotiating"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        RENEWED = "RENEWED", "Renewed"
        LAPSED = "LAPSED", "Lapsed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="insurance_renewals")
    policy = models.ForeignKey(InsurancePolicy, on_delete=models.PROTECT, related_name="renewals")
    
    renewal_number = models.CharField(max_length=32)
    renewal_due_date = models.DateField()
    
    # Renewal terms
    quoted_premium = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    quoted_sum_insured = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    premium_change_percentage = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    
    # Quotation
    insurer_quotation_ref = models.CharField(max_length=64, blank=True)
    quotation_date = models.DateField(null=True, blank=True)
    quotation_valid_till = models.DateField(null=True, blank=True)
    quotation_document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="renewal_quotations")
    
    # Negotiation
    negotiated_premium = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    negotiation_notes = models.TextField(blank=True)
    
    # Decision
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    decision_date = models.DateField(null=True, blank=True)
    decided_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="renewal_decisions")
    decline_reason = models.TextField(blank=True)
    
    # Renewal
    renewed_policy = models.ForeignKey(InsurancePolicy, null=True, blank=True, on_delete=models.SET_NULL, related_name="renewed_from")
    renewed_at = models.DateTimeField(null=True, blank=True)
    new_policy_number = models.CharField(max_length=64, blank=True)
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_renewals_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "policy", "status"]),
            models.Index(fields=["tenant", "renewal_due_date", "status"]),
        ]


class InsuranceBroker(models.Model):
    """Insurance broker/agent details."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="insurance_brokers")
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    license_number = models.CharField(max_length=64, blank=True)  # IRDA license
    license_expiry = models.DateField(null=True, blank=True)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))  # Percentage
    is_active = models.BooleanField(default=True)
    preferred_insurers = models.JSONField(default=list, blank=True)  # List of insurer names
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="insurance_brokers_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "is_active"]),
        ]


# =============================================================================
# DOCUMENT LIFECYCLE MANAGEMENT
# =============================================================================

class VehicleDocumentReminder(models.Model):
    """Automated reminders for document expiry."""
    class ReminderType(models.TextChoices):
        EXPIRY_90 = "EXPIRY_90", "90 days before expiry"
        EXPIRY_60 = "EXPIRY_60", "60 days before expiry"
        EXPIRY_30 = "EXPIRY_30", "30 days before expiry"
        EXPIRY_15 = "EXPIRY_15", "15 days before expiry"
        EXPIRY_7 = "EXPIRY_7", "7 days before expiry"
        EXPIRY_1 = "EXPIRY_1", "1 day before expiry"
        EXPIRED = "EXPIRED", "Already expired"
        RENEWAL_DUE = "RENEWAL_DUE", "Renewal due"

    class Channel(models.TextChoices):
        EMAIL = "EMAIL", "Email"
        SMS = "SMS", "SMS"
        WHATSAPP = "WHATSAPP", "WhatsApp"
        IN_APP = "IN_APP", "In-App Notification"
        PUSH = "PUSH", "Push Notification"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        DELIVERED = "DELIVERED", "Delivered"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="vehicle_document_reminders")
    vehicle_document = models.ForeignKey(FleetVehicleDocument, on_delete=models.CASCADE, related_name="reminders")
    reminder_type = models.CharField(max_length=16, choices=ReminderType.choices)
    channel = models.CharField(max_length=12, choices=Channel.choices, default=Channel.IN_APP)
    recipient_user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="vehicle_doc_reminders")
    scheduled_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    error_message = models.TextField(blank=True)
    retry_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "status", "scheduled_at"]),
            models.Index(fields=["tenant", "vehicle_document", "reminder_type"]),
        ]


class VehicleDocumentRenewal(models.Model):
    """Track document renewal workflow."""
    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Renewal Initiated"
        DOCUMENTS_SUBMITTED = "DOCUMENTS_SUBMITTED", "Documents Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review by Authority"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        ISSUED = "ISSUED", "New Document Issued"
        COMPLETED = "COMPLETED", "Renewal Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class DocumentType(models.TextChoices):
        PERMIT = "PERMIT", "Permit"
        FITNESS = "FITNESS", "Fitness Certificate"
        INSURANCE = "INSURANCE", "Insurance"
        PUC = "PUC", "PUC Certificate"
        REGISTRATION = "REGISTRATION", "Registration Certificate"
        TAX = "TAX", "Road Tax"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="vehicle_document_renewals")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="document_renewals")
    document_type = models.CharField(max_length=16, choices=DocumentType.choices)
    old_document = models.ForeignKey(FleetVehicleDocument, on_delete=models.SET_NULL, null=True, blank=True, related_name="renewals")
    
    # Renewal workflow
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.INITIATED)
    initiated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="renewals_initiated")
    initiated_at = models.DateTimeField(auto_now_add=True)
    
    # Document submission
    documents_submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_documents = models.JSONField(default=list)  # List of document IDs
    
    # Authority review
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="renewals_reviewed")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    
    # Approval
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="renewals_approved")
    
    # New document
    new_document = models.ForeignKey(FleetVehicleDocument, on_delete=models.SET_NULL, null=True, blank=True, related_name="renewal_created")
    issued_at = models.DateTimeField(null=True, blank=True)
    
    # Completion
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Cost tracking
    renewal_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    cost_breakdown = models.JSONField(default=dict)
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "document_type", "status"]),
            models.Index(fields=["tenant", "initiated_at"]),
        ]


class VehicleDocumentCompliance(models.Model):
    """Vehicle-level document compliance tracking."""
    class ComplianceStatus(models.TextChoices):
        COMPLIANT = "COMPLIANT", "Fully Compliant"
        EXPIRING_SOON = "EXPIRING_SOON", "Expiring Soon (30 days)"
        EXPIRED = "EXPIRED", "One or More Expired"
        MISSING = "MISSING", "Missing Required Documents"
        PENDING_RENEWAL = "PENDING_RENEWAL", "Renewal in Progress"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="vehicle_document_compliance")
    vehicle = models.OneToOneField(FleetVehicle, on_delete=models.CASCADE, related_name="document_compliance")
    
    # Overall status
    compliance_status = models.CharField(max_length=16, choices=ComplianceStatus.choices, default=ComplianceStatus.COMPLIANT)
    
    # Document counts
    total_required = models.PositiveIntegerField(default=0)
    total_valid = models.PositiveIntegerField(default=0)
    total_expiring_30 = models.PositiveIntegerField(default=0)
    total_expired = models.PositiveIntegerField(default=0)
    total_missing = models.PositiveIntegerField(default=0)
    
    # Per document type
    permit_status = models.CharField(max_length=16, blank=True)
    permit_expiry = models.DateField(null=True, blank=True)
    fitness_status = models.CharField(max_length=16, blank=True)
    fitness_expiry = models.DateField(null=True, blank=True)
    insurance_status = models.CharField(max_length=16, blank=True)
    insurance_expiry = models.DateField(null=True, blank=True)
    puc_status = models.CharField(max_length=16, blank=True)
    puc_expiry = models.DateField(null=True, blank=True)
    registration_status = models.CharField(max_length=16, blank=True)
    registration_expiry = models.DateField(null=True, blank=True)
    tax_status = models.CharField(max_length=16, blank=True)
    tax_expiry = models.DateField(null=True, blank=True)
    
    # Renewal tracking
    active_renewals = models.PositiveIntegerField(default=0)
    
    # Last updated
    last_calculated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "compliance_status"]),
        ]


# =============================================================================
# AIS-140 COMPLIANCE
# =============================================================================

class AIS140Device(models.Model):
    """AIS-140 compliant GPS device for commercial vehicles."""
    class DeviceType(models.TextChoices):
        AIS140 = "AIS140", "AIS-140 Compliant Device"
        AIS140_IRNSS = "AIS140_IRNSS", "AIS-140 with IRNSS (NavIC)"
        OTHER = "OTHER", "Other GPS Device"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        MAINTENANCE = "MAINTENANCE", "Under Maintenance"
        NON_COMPLIANT = "NON_COMPLIANT", "Non-Compliant"
        EXPIRED_CERT = "EXPIRED_CERT", "Certificate Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ais140_devices")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="ais140_devices")
    
    # Device identification
    device_imei = models.CharField(max_length=20, unique=True)
    device_type = models.CharField(max_length=16, choices=DeviceType.choices, default=DeviceType.AIS140_IRNSS)
    manufacturer = models.CharField(max_length=120, blank=True)
    model = models.CharField(max_length=80, blank=True)
    firmware_version = models.CharField(max_length=40, blank=True)
    
    # Certificate
    certificate_number = models.CharField(max_length=64, blank=True)
    certificate_issued_at = models.DateField(null=True, blank=True)
    certificate_expires_at = models.DateField(null=True, blank=True)
    
    # IRNSS/NavIC capability
    irnss_enabled = models.BooleanField(default=True)
    gps_enabled = models.BooleanField(default=True)
    
    # Status
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    last_heartbeat_at = models.DateTimeField(null=True, blank=True)
    last_location_at = models.DateTimeField(null=True, blank=True)
    
    # Configuration
    heartbeat_interval_seconds = models.PositiveIntegerField(default=60)
    panic_button_enabled = models.BooleanField(default=True)
    geo_fencing_enabled = models.BooleanField(default=False)
    
    # Installation
    installed_at = models.DateTimeField(null=True, blank=True)
    installed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_devices_installed")
    installation_notes = models.TextField(blank=True)
    
    # Certificates
    certificate_document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_certificates")
    
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_devices_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "device_imei"], name="uniq_ais140_device_imei")]
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "certificate_expires_at"]),
            models.Index(fields=["tenant", "status", "last_heartbeat_at"]),
        ]


class AIS140Alert(models.Model):
    """AIS-140 compliance alerts and emergency events."""
    class AlertType(models.TextChoices):
        EMERGENCY = "EMERGENCY", "Emergency/Panic Button"
        SPEED_VIOLATION = "SPEED_VIOLATION", "Speed Violation"
        GEOFENCE_BREACH = "GEOFENCE_BREACH", "Geofence Breach"
        DEVICE_OFFLINE = "DEVICE_OFFLINE", "Device Offline/No Heartbeat"
        CERTIFICATE_EXPIRY = "CERTIFICATE_EXPIRY", "Certificate Expiring/Expired"
        ROUTE_DEVIATION = "ROUTE_DEVIATION", "Route Deviation"
        IGNITION_TAMPER = "IGNITION_TAMPER", "Ignition Tamper"
        POWER_LOSS = "POWER_LOSS", "Power Loss/Disconnect"
        GPS_JAMMING = "GPS_JAMMING", "GPS Jamming Detected"
        TAMPER = "TAMPER", "Device Tamper"
        OTHER = "OTHER", "Other"

    class Severity(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        INVESTIGATING = "INVESTIGATING", "Investigating"
        RESOLVED = "RESOLVED", "Resolved"
        FALSE_ALARM = "FALSE_ALARM", "False Alarm"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ais140_alerts")
    device = models.ForeignKey("AIS140Device", on_delete=models.CASCADE, related_name="alerts")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="ais140_alerts")
    
    alert_type = models.CharField(max_length=24, choices=AlertType.choices)
    severity = models.CharField(max_length=12, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    
    # Alert details
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    occurred_at = models.DateTimeField()
    
    # Location
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    speed_kmh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    heading_degrees = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    
    # Context
    trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_alerts")
    speed_limit_kmh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Resolution
    acknowledged_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_alerts_acknowledged")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_alerts_resolved")
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)
    resolution_action = models.CharField(max_length=50, blank=True)
    
    # Escalation
    escalated = models.BooleanField(default=False)
    escalated_at = models.DateTimeField(null=True, blank=True)
    escalated_to = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_alerts_escalated")
    
    # Metadata
    raw_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "device", "status", "occurred_at"]),
            models.Index(fields=["tenant", "vehicle", "status", "occurred_at"]),
            models.Index(fields=["tenant", "alert_type", "severity", "status"]),
            models.Index(fields=["tenant", "status", "occurred_at"]),
        ]


class AIS140Certificate(models.Model):
    """AIS-140 device certificate management."""
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        EXPIRING = "EXPIRING", "Expiring Soon"
        EXPIRED = "EXPIRED", "Expired"
        REVOKED = "REVOKED", "Revoked"
        PENDING = "PENDING", "Pending Issuance"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ais140_certificates")
    device = models.OneToOneField("AIS140Device", on_delete=models.CASCADE, related_name="certificate")
    
    certificate_number = models.CharField(max_length=64, unique=True)
    issuing_authority = models.CharField(max_length=180)  # e.g., "ARAI", "ICAT", "ACMA"
    issued_at = models.DateField()
    expires_at = models.DateField()
    
    # Device specs at time of certification
    device_imei = models.CharField(max_length=20)
    device_type = models.CharField(max_length=16)
    firmware_version = models.CharField(max_length=40)
    
    # Certificate details
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    certificate_file = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_certificate_files")
    
    # Renewal
    renewal_initiated = models.BooleanField(default=False)
    renewal_initiated_at = models.DateTimeField(null=True, blank=True)
    renewal_notes = models.TextField(blank=True)
    
    issued_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_certificates_issued")
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_certificates_verified")
    verified_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "device", "status"]),
            models.Index(fields=["tenant", "expires_at", "status"]),
        ]


class AIS140ComplianceReport(models.Model):
    """Periodic AIS-140 compliance report for regulatory submission."""
    class ReportType(models.TextChoices):
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        ANNUAL = "ANNUAL", "Annual"
        ADHOC = "ADHOC", "Ad-hoc"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        GENERATED = "GENERATED", "Generated"
        SUBMITTED = "SUBMITTED", "Submitted to Authority"
        ACCEPTED = "ACCEPTED", "Accepted by Authority"
        REJECTED = "REJECTED", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ais140_compliance_reports")
    
    report_number = models.CharField(max_length=32, unique=True)
    report_type = models.CharField(max_length=12, choices=ReportType.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    
    # Scope
    vehicles_covered = models.PositiveIntegerField(default=0)
    devices_covered = models.PositiveIntegerField(default=0)
    
    # Statistics
    total_devices = models.PositiveIntegerField(default=0)
    active_devices = models.PositiveIntegerField(default=0)
    inactive_devices = models.PositiveIntegerField(default=0)
    non_compliant_devices = models.PositiveIntegerField(default=0)
    expired_certificates = models.PositiveIntegerField(default=0)
    
    # Alerts
    total_alerts = models.PositiveIntegerField(default=0)
    critical_alerts = models.PositiveIntegerField(default=0)
    high_alerts = models.PositiveIntegerField(default=0)
    resolved_alerts = models.PositiveIntegerField(default=0)
    open_alerts = models.PositiveIntegerField(default=0)
    
    # Emergency events
    emergency_events = models.PositiveIntegerField(default=0)
    emergency_resolved = models.PositiveIntegerField(default=0)
    avg_response_time_minutes = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Certificate status
    valid_certificates = models.PositiveIntegerField(default=0)
    expiring_certificates = models.PositiveIntegerField(default=0)
    expired_certificates = models.PositiveIntegerField(default=0)
    
    # Compliance score
    compliance_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    compliance_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    report_file = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_report_files")
    
    generated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_reports_generated")
    generated_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ais140_reports_submitted")
    submitted_to = models.CharField(max_length=120, blank=True)  # e.g., "Ministry of Road Transport"
    acknowledgment_number = models.CharField(max_length=64, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "report_number"], name="uniq_ais140_report_number")]
        indexes = [
            models.Index(fields=["tenant", "period_start", "period_end"]),
            models.Index(fields=["tenant", "status"]),
        ]


# =============================================================================
# EV FLEET MODULE
# =============================================================================

class EVChargingStation(models.Model):
    """Charging station/network information."""
    class ConnectorType(models.TextChoices):
        CCS2 = "CCS2", "CCS2 (Combo 2)"
        CHADEMO = "CHADEMO", "CHAdeMO"
        GBT = "GBT", "GB/T"
        TYPE2 = "TYPE2", "Type 2 (Mennekes)"
        TYPE1 = "TYPE1", "Type 1 (J1772)"
        TESLA = "TESLA", "Tesla Supercharger (NACS)"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        MAINTENANCE = "MAINTENANCE", "Under Maintenance"
        OFFLINE = "OFFLINE", "Offline"
        PLANNED = "PLANNED", "Planned"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ev_charging_stations")
    station_id = models.CharField(max_length=64, help_text="External station ID from provider")
    name = models.CharField(max_length=180)
    network = models.CharField(max_length=120, blank=True, help_text="Charging network name (e.g., ChargeZone, Statiq, Zeon)")
    
    # Location
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=50, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    
    # Technical specs
    connector_types = models.JSONField(default=list, help_text="List of connector types available")
    power_output_kw = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
    number_of_ports = models.PositiveIntegerField(default=1)
    voltage_v = models.PositiveIntegerField(null=True, blank=True)
    max_current_a = models.PositiveIntegerField(null=True, blank=True)
    
    # Pricing
    pricing_per_kwh = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    pricing_per_minute = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    session_fee = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="INR")
    
    # Access
    access_type = models.CharField(max_length=20, choices=[
        ("PUBLIC", "Public"),
        ("PRIVATE", "Private/Depot"),
        ("SEMI_PUBLIC", "Semi-Public (App/Card Required)"),
    ], default="PUBLIC")
    access_restrictions = models.TextField(blank=True)
    
    # Availability
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_24x7 = models.BooleanField(default=True)
    operating_hours = models.JSONField(default=dict, blank=True)  # {"mon": {"open": "06:00", "close": "22:00"}, ...}
    
    # Network integration
    provider = models.CharField(max_length=64, blank=True)  # e.g., "ChargeZone", "Statiq"
    provider_station_id = models.CharField(max_length=64, blank=True)
    api_endpoint = models.CharField(max_length=256, blank=True)
    api_credentials = models.JSONField(default=dict, blank=True)  # Encrypted credentials
    
    # Real-time
    last_status_update = models.DateTimeField(null=True, blank=True)
    last_availability_check = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="ev_stations_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "station_id"], name="uniq_ev_station")]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["tenant", "latitude", "longitude"]),
        ]


class EVChargingSession(models.Model):
    """Individual charging session record."""
    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        AUTHORIZING = "AUTHORIZING", "Authorizing"
        CHARGING = "CHARGING", "Charging"
        COMPLETED = "COMPLETED", "Completed"
        INTERRUPTED = "INTERRUPTED", "Interrupted"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    class PaymentMethod(models.TextChoices):
        WALLET = "WALLET", "Wallet Balance"
        CARD = "CARD", "Credit/Debit Card"
        UPI = "UPI", "UPI"
        RFID = "RFID", "RFID Card/Tag"
        APP = "APP", "Mobile App"
        POSTPAID = "POSTPAID", "Postpaid/Invoice"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ev_charging_sessions")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="charging_sessions")
    charging_station = models.ForeignKey(EVChargingStation, on_delete=models.PROTECT, related_name="charging_sessions")
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL, related_name="charging_sessions")
    
    # Session identification
    session_id = models.CharField(max_length=64, help_text="External session ID from charging network")
    session_start = models.DateTimeField()
    session_end = models.DateTimeField(null=True, blank=True)
    
    # Energy
    energy_delivered_kwh = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal("0.000"))
    energy_start_kwh = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    energy_end_kwh = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    initial_soc_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    final_soc_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Power
    avg_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    peak_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    avg_charging_rate_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    
    # Time
    charging_duration_minutes = models.PositiveIntegerField(default=0)
    total_duration_minutes = models.PositiveIntegerField(default=0)
    
    # Cost
    energy_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    session_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="INR")
    
    # Payment
    payment_method = models.CharField(max_length=16, choices=PaymentMethod.choices, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    
    # Status
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INITIATED)
    failure_reason = models.TextField(blank=True)
    
    # Location
    start_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    start_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    end_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    end_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Environmental
    ambient_temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    battery_temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Metadata
    raw_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "session_start"]),
            models.Index(fields=["tenant", "charging_station", "session_start"]),
            models.Index(fields=["tenant", "status", "session_start"]),
        ]


class EVBatteryHealthLog(models.Model):
    """Battery health monitoring and degradation tracking."""
    class MeasurementType(models.TextChoices):
        MANUAL = "MANUAL", "Manual Inspection"
        BMS_REPORT = "BMS_REPORT", "BMS Report"
        DIAGNOSTIC_TOOL = "DIAGNOSTIC_TOOL", "Diagnostic Tool"
        OBD = "OBD", "OBD Scanner"
        FLEET_ANALYTICS = "FLEET_ANALYTICS", "Fleet Analytics Estimate"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ev_battery_health_logs")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="battery_health_logs")
    
    # Measurement
    measured_at = models.DateTimeField()
    measurement_type = models.CharField(max_length=16, choices=MeasurementType.choices, default=MeasurementType.BMS_REPORT)
    
    # Health metrics
    soh_pct = models.DecimalField(max_digits=5, decimal_places=2, help_text="State of Health %")
    soh_confidence = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text="Confidence in SOH measurement")
    cycle_count = models.PositiveIntegerField(null=True, blank=True)
    equivalent_full_cycles = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    
    # Capacity
    nominal_capacity_kwh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    usable_capacity_kwh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    capacity_loss_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    
    # Cell-level
    cell_voltage_min_v = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    cell_voltage_max_v = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    cell_voltage_avg_v = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    cell_impedance_max_mohm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    cell_temp_min_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cell_temp_max_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cell_temp_avg_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Temperature
    pack_temp_min_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pack_temp_max_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pack_temp_avg_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Resistance
    internal_resistance_mohm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    dc_resistance_mohm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Source
    measurement_type = models.CharField(max_length=16, choices=MeasurementType.choices, default=MeasurementType.BMS_REPORT)
    source_device = models.CharField(max_length=120, blank=True)
    source_reference = models.CharField(max_length=120, blank=True)
    
    # Degradation analysis
    degradation_rate_pct_per_year = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    projected_eol_date = models.DateField(null=True, blank=True, help_text="Projected End of Life date")
    
    notes = models.TextField(blank=True)
    measured_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="battery_health_measured")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "measured_at"]),
            models.Index(fields=["tenant", "vehicle", "soh_pct"]),
        ]


class EVChargingCost(models.Model):
    """Track energy costs for EV charging."""
    class CostType(models.TextChoices):
        CHARGING = "CHARGING", "Charging Session"
        SUBSCRIPTION = "SUBSCRIPTION", "Subscription Fee"
        DEMAND_CHARGE = "DEMAND_CHARGE", "Demand Charge"
        TIME_OF_USE = "TIME_OF_USE", "Time-of-Use Rate"
        NETWORK_FEE = "NETWORK_FEE", "Network Fee"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ev_charging_costs")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="charging_costs")
    charging_session = models.ForeignKey(EVChargingSession, null=True, blank=True, on_delete=models.SET_NULL, related_name="cost_records")
    
    cost_type = models.CharField(max_length=16, choices=CostType.choices)
    cost_date = models.DateField()
    cost_time = models.TimeField(null=True, blank=True)
    
    # Energy
    energy_kwh = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal("0.000"))
    
    # Rates
    rate_per_kwh = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    rate_per_minute = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    demand_charge_per_kw = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    
    # Costs
    energy_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    demand_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    fixed_fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    taxes = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Time of use
    tou_period = models.CharField(max_length=20, blank=True)  # PEAK, OFF_PEAK, SHOULDER
    
    # References
    charging_session = models.ForeignKey(EVChargingSession, null=True, blank=True, on_delete=models.SET_NULL, related_name="cost_records")
    charging_station = models.ForeignKey(EVChargingStation, null=True, blank=True, on_delete=models.SET_NULL, related_name="cost_records")
    invoice_reference = models.CharField(max_length=120, blank=True)
    
    # Payment
    paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "cost_date"]),
            models.Index(fields=["tenant", "cost_type", "cost_date"]),
        ]


class EVRoutePlan(models.Model):
    """Energy-aware route planning for EVs."""
    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        ACTIVE = "ACTIVE", "Active"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        REPLANNED = "REPLANNED", "Replanned"
        CANCELLED = "CANCELLED", "Cancelled"

    class OptimizationGoal(models.TextChoices):
        MIN_TIME = "MIN_TIME", "Minimum Time"
        MIN_ENERGY = "MIN_ENERGY", "Minimum Energy Consumption"
        MIN_COST = "MIN_COST", "Minimum Cost"
        BALANCED = "BALANCED", "Balanced (Time/Energy/Cost)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ev_route_plans")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name="ev_route_plans")
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL, related_name="ev_route_plans")
    
    # Route
    origin = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    
    # Waypoints
    waypoints = models.JSONField(default=list, blank=True)  # [{"lat": ..., "lng": ..., "address": "...", "type": "charging|waypoint"}]
    
    # Optimization
    optimization_goal = models.CharField(max_length=16, choices=OptimizationGoal.choices, default=OptimizationGoal.BALANCED)
    min_soc_buffer_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("15.00"))
    max_charging_stops = models.PositiveIntegerField(default=3)
    preferred_networks = models.JSONField(default=list, blank=True)
    
    # Vehicle state
    start_soc_pct = models.DecimalField(max_digits=5, decimal_places=2)
    min_soc_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("10.00"))
    
    # Calculated
    total_distance_km = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    estimated_energy_kwh = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal("0.000"))
    estimated_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    estimated_duration_minutes = models.PositiveIntegerField(default=0)
    charging_stops = models.JSONField(default=list, blank=True)  # [{"station_id": ..., "arrival_soc": ..., "departure_soc": ..., "duration_min": ..., "cost": ...}]
    
    # Constraints
    avoid_tolls = models.BooleanField(default=False)
    avoid_highways = models.BooleanField(default=False)
    max_detour_km = models.PositiveIntegerField(default=0)
    
    # Status
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="ev_routes_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Execution tracking
    actual_energy_kwh = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    actual_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    actual_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    deviation_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    deviation_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "status"]),
            models.Index(fields=["tenant", "status", "created_at"]),
        ]


class EVRangeEstimate(models.Model):
    """Real-time range estimation for EV vehicles."""
    class EstimationMethod(models.TextChoices):
        WLTP = "WLTP", "WLTP Rated"
        REAL_WORLD = "REAL_WORLD", "Real World Average"
        ML_PREDICTION = "ML_PREDICTION", "ML Prediction"
        DRIVER_BEHAVIOR = "DRIVER_BEHAVIOR", "Driver Behavior Based"
        COMBINED = "COMBINED", "Combined Model"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="ev_range_estimates")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="range_estimates")
    
    estimated_at = models.DateTimeField(auto_now_add=True)
    
    # Estimates
    range_km = models.DecimalField(max_digits=8, decimal_places=2)
    confidence_pct = models.DecimalField(max_digits=5, decimal_places=2)
    method = models.CharField(max_length=16, choices=EstimationMethod.choices)
    
    # Inputs
    current_soc_pct = models.DecimalField(max_digits=5, decimal_places=2)
    current_temp_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    payload_weight_kg = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    elevation_gain_m = models.PositiveIntegerField(default=0)
    avg_speed_kmh = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    hvac_on = models.BooleanField(default=False)
    
    # Model inputs
    energy_consumption_wh_per_km = models.DecimalField(max_digits=7, decimal_places=2)
    usable_battery_kwh = models.DecimalField(max_digits=8, decimal_places=2)
    
    # Breakdown
    base_consumption = models.DecimalField(max_digits=7, decimal_places=2)
    hvac_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
    elevation_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
    payload_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
    auxiliary_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal("0.00"))
     
    created_at = models.DateTimeField(auto_now_add=True)
     
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "vehicle", "estimated_at"]),
        ]


# =====================================================================
# MISSING MODELS FOR COMPLETE TRANSPORT ERP
# =====================================================================

class FleetCustomerLocation(models.Model):
    """Multiple locations for a fleet customer (shipping, billing, warehouses)."""
    class LocationType(models.TextChoices):
        BILLING = "BILLING", "Billing Address"
        SHIPPING = "SHIPPING", "Shipping Address"
        WAREHOUSE = "WAREHOUSE", "Warehouse"
        PICKUP = "PICKUP", "Pickup Point"
        DELIVERY = "DELIVERY", "Delivery Point"
        OTHER = "OTHER", "Other"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_customer_locations")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_customer_locations")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.CASCADE, related_name="locations")
    
    location_type = models.CharField(max_length=16, choices=LocationType.choices, default=LocationType.SHIPPING)
    name = models.CharField(max_length=120)  # e.g., "Main Warehouse", "Mumbai Depot"
    contact_name = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    
    address = models.TextField()
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=2, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Operational
    is_primary = models.BooleanField(default=False)
    dock_free_minutes = models.PositiveIntegerField(null=True, blank=True)
    detention_rate_per_hour = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    operating_hours = models.JSONField(default=dict, blank=True)  # {"mon": "09:00-18:00", ...}
    
    # Geofence
    geofence_radius_m = models.PositiveIntegerField(default=100)
    
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_customer_locations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "customer", "location_type", "is_primary"], 
                                  condition=models.Q(is_primary=True), name="uniq_primary_customer_location"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "customer", "location_type"]),
            models.Index(fields=["tenant", "branch", "is_active"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the customer location.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetCustomerPricing(models.Model):
    """Customer-specific pricing agreements and rate cards."""
    class PricingType(models.TextChoices):
        PER_KM = "PER_KM", "Per Kilometer"
        PER_TRIP = "PER_TRIP", "Per Trip"
        PER_TONNE_KM = "PER_TONNE_KM", "Per Tonne-Kilometer"
        PER_HOUR = "PER_HOUR", "Per Hour"
        FLAT_RATE = "FLAT_RATE", "Flat Rate"
        CONTRACT = "CONTRACT", "Contract Rate"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_customer_pricing")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_customer_pricing")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.CASCADE, related_name="pricing_agreements")
    
    name = models.CharField(max_length=120)
    pricing_type = models.CharField(max_length=16, choices=PricingType.choices)
    
    # Rate details
    base_rate = models.DecimalField(max_digits=14, decimal_places=2)
    fuel_surcharge_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    toll_inclusive = models.BooleanField(default=False)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"))
    
    # Conditions
    min_chargeable_weight_kg = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.00"))
    min_chargeable_distance_km = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    applicable_vehicle_types = models.JSONField(default=list, blank=True)
    applicable_lanes = models.JSONField(default=list, blank=True)  # [{"origin": "...", "destination": "..."}]
    
    # Validity
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    # Priority for overlapping agreements
    priority = models.PositiveSmallIntegerField(default=100)
    
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_customer_pricing")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "branch", "customer", "is_active"]),
            models.Index(fields=["tenant", "branch", "effective_from", "effective_to"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the pricing agreement.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetCustomerCredit(models.Model):
    """Credit terms and limits for fleet customers."""
    class CreditStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ON_HOLD = "ON_HOLD", "On Hold"
        SUSPENDED = "SUSPENDED", "Suspended"
        EXCEEDED = "EXCEEDED", "Limit Exceeded"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_customer_credits")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_customer_credits")
    customer = models.OneToOneField(FleetCustomer, on_delete=models.CASCADE, related_name="credit_profile")
    
    # Credit limits
    credit_limit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    available_credit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    used_credit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Payment terms
    payment_terms_days = models.PositiveSmallIntegerField(default=30)
    grace_period_days = models.PositiveSmallIntegerField(default=0)
    
    # Status
    status = models.CharField(max_length=16, choices=CreditStatus.choices, default=CreditStatus.ACTIVE)
    hold_reason = models.TextField(blank=True)
    
    # Risk
    credit_rating = models.CharField(max_length=10, blank=True)  # AAA, AA, A, BBB, etc.
    last_review_date = models.DateField(null=True, blank=True)
    next_review_date = models.DateField(null=True, blank=True)
    
    # Alerts
    alert_at_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("80.00"))
    alert_enabled = models.BooleanField(default=True)
    
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_customer_credits")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "branch", "status"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the credit profile.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetCustomerDocument(models.Model):
    """Documents for fleet customers (contracts, KYC, agreements)."""
    class Kind(models.TextChoices):
        CONTRACT = "CONTRACT", "Contract Agreement"
        KYC = "KYC", "KYC Documents"
        INSURANCE = "INSURANCE", "Insurance Certificate"
        GST = "GST", "GST Certificate"
        PAN = "PAN", "PAN Card"
        ADDRESS_PROOF = "ADDRESS_PROOF", "Address Proof"
        BANK = "BANK", "Bank Details"
        OTHER = "OTHER", "Other"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_customer_documents")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_customer_documents")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.CASCADE, related_name="documents")
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="fleet_customer_records")
    
    kind = models.CharField(max_length=20, choices=Kind.choices)
    document_number = models.CharField(max_length=100, blank=True)
    issued_on = models.DateField(null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    
    uploaded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="uploaded_customer_documents")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "customer", "kind"]),
            models.Index(fields=["tenant", "expires_on"]),
            models.Index(fields=["tenant", "branch", "customer"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the customer document.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetCustomerCommunication(models.Model):
    """Communication history with fleet customers."""
    class Channel(models.TextChoices):
        EMAIL = "EMAIL", "Email"
        PHONE = "PHONE", "Phone Call"
        MEETING = "MEETING", "Meeting"
        WHATSAPP = "WHATSAPP", "WhatsApp"
        SMS = "SMS", "SMS"
        PORTAL = "PORTAL", "Customer Portal"
        OTHER = "OTHER", "Other"
    
    class Direction(models.TextChoices):
        INBOUND = "INBOUND", "Inbound"
        OUTBOUND = "OUTBOUND", "Outbound"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_customer_communications")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_customer_communications")
    customer = models.ForeignKey(FleetCustomer, on_delete=models.CASCADE, related_name="communications")
    
    channel = models.CharField(max_length=16, choices=Channel.choices)
    direction = models.CharField(max_length=10, choices=Direction.choices)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    
    communicated_at = models.DateTimeField()
    communicated_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="communicated_customer_messages")
    
    # Related objects
    related_order = models.ForeignKey("TransportOrder", null=True, blank=True, on_delete=models.SET_NULL)
    related_invoice = models.ForeignKey("TransportInvoice", null=True, blank=True, on_delete=models.SET_NULL)
    related_trip = models.ForeignKey("FleetTrip", null=True, blank=True, on_delete=models.SET_NULL)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "branch", "customer", "communicated_at"]),
            models.Index(fields=["tenant", "branch", "channel", "direction"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the communication.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetDriverViolation(models.Model):
    """Driver violations and accidents record."""
    class ViolationType(models.TextChoices):
        SPEEDING = "SPEEDING", "Speeding"
        RED_LIGHT = "RED_LIGHT", "Red Light Violation"
        WRONG_LANE = "WRONG_LANE", "Wrong Lane"
        OVERLOADING = "OVERLOADING", "Overloading"
        FATIGUE = "FATIGUE", "Fatigue/Driver Hours Violation"
        ACCIDENT = "ACCIDENT", "Accident"
        NEAR_MISS = "NEAR_MISS", "Near Miss"
        DOCUMENT = "DOCUMENT", "Document Violation"
        OTHER = "OTHER", "Other"
    
    class Severity(models.TextChoices):
        MINOR = "MINOR", "Minor"
        MAJOR = "MAJOR", "Major"
        CRITICAL = "CRITICAL", "Critical"
        FATAL = "FATAL", "Fatal"
    
    class Status(models.TextChoices):
        REPORTED = "REPORTED", "Reported"
        UNDER_INVESTIGATION = "UNDER_INVESTIGATION", "Under Investigation"
        CONFIRMED = "CONFIRMED", "Confirmed"
        DISPUTED = "DISPUTED", "Disputed"
        CLOSED = "CLOSED", "Closed"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_violations")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_driver_violations")
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name="violations")
    
    violation_type = models.CharField(max_length=16, choices=ViolationType.choices)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.MINOR)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.REPORTED)
    
    occurred_at = models.DateTimeField()
    location = models.CharField(max_length=200, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    description = models.TextField()
    police_report_number = models.CharField(max_length=50, blank=True)
    fine_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    
    # Vehicle context
    vehicle = models.ForeignKey(FleetVehicle, null=True, blank=True, on_delete=models.SET_NULL)
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL)
    
    # Evidence
    photos = models.JSONField(default=list, blank=True)
    documents = models.JSONField(default=list, blank=True)
    
    # Resolution
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="resolved_driver_violations")
    resolution_notes = models.TextField(blank=True)
    corrective_action = models.TextField(blank=True)
    
    reported_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="reported_driver_violations")
    reported_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "branch", "driver", "occurred_at"]),
            models.Index(fields=["tenant", "branch", "status", "occurred_at"]),
            models.Index(fields=["tenant", "branch", "violation_type"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the violation.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetDriverAttendance(models.Model):
    """Driver attendance tracking."""
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "Late"
        HALF_DAY = "HALF_DAY", "Half Day"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        HOLIDAY = "HOLIDAY", "Holiday"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_driver_attendance")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_driver_attendance")
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name="attendance_records")
    
    date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PRESENT)
    
    check_in_time = models.TimeField(null=True, blank=True)
    check_out_time = models.TimeField(null=True, blank=True)
    shift_start = models.TimeField(null=True, blank=True)
    shift_end = models.TimeField(null=True, blank=True)
    
    # GPS verification
    check_in_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_in_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_out_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    check_out_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Leave reference
    leave = models.ForeignKey("DriverLeave", null=True, blank=True, on_delete=models.SET_NULL)
    
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="recorded_driver_attendance")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "driver", "date"], name="uniq_driver_attendance_date"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "driver", "date"]),
            models.Index(fields=["tenant", "branch", "status", "date"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the attendance record.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetDispatchChecklist(models.Model):
    """Dispatch checklist and loading verification."""
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        WAIVED = "WAIVED", "Waived"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_dispatch_checklists")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_dispatch_checklists")
    dispatch_plan = models.ForeignKey("FleetDispatchPlan", on_delete=models.CASCADE, related_name="checklists")
    trip = models.ForeignKey(FleetTrip, on_delete=models.CASCADE, related_name="dispatch_checklists")
    
    # Checklist template
    template = models.ForeignKey("FleetDispatchChecklistTemplate", null=True, blank=True, on_delete=models.SET_NULL)
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    
    # Verification
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="verified_dispatch_checklists")
    verified_at = models.DateTimeField(null=True, blank=True)
    
    # Loading verification
    loading_started_at = models.DateTimeField(null=True, blank=True)
    loading_completed_at = models.DateTimeField(null=True, blank=True)
    loaded_weight_kg = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    seal_number = models.CharField(max_length=50, blank=True)
    seal_verified = models.BooleanField(default=False)
    
    # Notes
    notes = models.TextField(blank=True)
    failure_reason = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "branch", "trip", "status"]),
            models.Index(fields=["tenant", "branch", "dispatch_plan"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the dispatch checklist.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetDispatchChecklistTemplate(models.Model):
    """Templates for dispatch checklists."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_dispatch_checklist_templates")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_dispatch_checklist_templates")
    
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    
    # Checklist items as JSON
    items = models.JSONField(default=list)  # [{"id": "...", "text": "...", "required": true, "category": "..."}]
    
    vehicle_types = models.JSONField(default=list, blank=True)  # Applicable vehicle types
    cargo_types = models.JSONField(default=list, blank=True)    # Applicable cargo types
    
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_dispatch_templates")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch"], condition=models.Q(is_default=True), name="uniq_default_dispatch_template"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "is_active"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the template.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetDispatchChecklistItem(models.Model):
    """Individual items in a dispatch checklist."""
    class Category(models.TextChoices):
        VEHICLE = "VEHICLE", "Vehicle Checks"
        DRIVER = "DRIVER", "Driver Checks"
        LOADING = "LOADING", "Loading Checks"
        DOCUMENTS = "DOCUMENTS", "Document Checks"
        SAFETY = "SAFETY", "Safety Checks"
        CUSTOMER = "CUSTOMER", "Customer Checks"
        OTHER = "OTHER", "Other"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_dispatch_checklist_items")
    checklist = models.ForeignKey(FleetDispatchChecklist, on_delete=models.CASCADE, related_name="items")
    
    sequence = models.PositiveIntegerField()
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.VEHICLE)
    description = models.CharField(max_length=200)
    required = models.BooleanField(default=True)
    
    # Verification
    is_completed = models.BooleanField(default=False)
    completed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Evidence
    photo = models.ForeignKey(Document, null=True, blank=True, on_delete=models.SET_NULL)
    notes = models.TextField(blank=True)
    
    # Numeric checks
    expected_value = models.CharField(max_length=100, blank=True)
    actual_value = models.CharField(max_length=100, blank=True)
    unit = models.CharField(max_length=20, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["checklist", "sequence"], name="uniq_checklist_item_sequence"),
        ]
        ordering = ["checklist", "sequence"]
    
    def save(self, *args, **kwargs):
        if not self.tenant_id and self.checklist_id:
            self.tenant_id = self.checklist.tenant_id
        if not self.branch_id and self.checklist_id:
            self.branch_id = self.checklist.branch_id
        super().save(*args, **kwargs)


class FleetTripReschedule(models.Model):
    """Trip rescheduling history and management."""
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
    
    # Original schedule
    original_start = models.DateTimeField()
    original_end = models.DateTimeField(null=True, blank=True)
    
    # New schedule
    new_start = models.DateTimeField()
    new_end = models.DateTimeField(null=True, blank=True)
    
    # Impact
    delay_hours = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    cost_impact = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Approval
    requested_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="requested_trip_reschedules")
    requested_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_trip_reschedules")
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    # Notification
    customer_notified = models.BooleanField(default=False)
    customer_notified_at = models.DateTimeField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    
    class Meta:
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


class FleetDispatchException(models.Model):
    """Dispatch exceptions and incident management."""
    class ExceptionType(models.TextChoices):
        VEHICLE_BREAKDOWN = "VEHICLE_BREAKDOWN", "Vehicle Breakdown"
        DRIVER_ISSUE = "DRIVER_ISSUE", "Driver Issue"
        LOADING_ISSUE = "LOADING_ISSUE", "Loading Issue"
        CUSTOMER_ISSUE = "CUSTOMER_ISSUE", "Customer Issue"
        ROUTE_DEVIATION = "ROUTE_DEVIATION", "Route Deviation"
        ACCIDENT = "ACCIDENT", "Accident"
        DELAY = "DELAY", "Delay"
        DOCUMENT_MISSING = "DOCUMENT_MISSING", "Missing Document"
        OTHER = "OTHER", "Other"
    
    class Severity(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"
    
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        RESOLVED = "RESOLVED", "Resolved"
        ESCALATED = "ESCALATED", "Escalated"
        CLOSED = "CLOSED", "Closed"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_dispatch_exceptions")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_dispatch_exceptions")
    
    # Context
    dispatch_plan = models.ForeignKey("FleetDispatchPlan", null=True, blank=True, on_delete=models.SET_NULL)
    trip = models.ForeignKey(FleetTrip, null=True, blank=True, on_delete=models.SET_NULL)
    vehicle = models.ForeignKey(FleetVehicle, null=True, blank=True, on_delete=models.SET_NULL)
    driver = models.ForeignKey(FleetDriver, null=True, blank=True, on_delete=models.SET_NULL)
    customer = models.ForeignKey(FleetCustomer, null=True, blank=True, on_delete=models.SET_NULL)
    order = models.ForeignKey(TransportOrder, null=True, blank=True, on_delete=models.SET_NULL)
    
    exception_type = models.CharField(max_length=24, choices=ExceptionType.choices)
    severity = models.CharField(max_length=12, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    
    title = models.CharField(max_length=200)
    description = models.TextField()
    
    occurred_at = models.DateTimeField()
    detected_at = models.DateTimeField(auto_now_add=True)
    
    # Location
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location_name = models.CharField(max_length=200, blank=True)
    
    # Assignment
    assigned_to = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_dispatch_exceptions")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    
    # Resolution
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="resolved_dispatch_exceptions")
    resolution_notes = models.TextField(blank=True)
    root_cause = models.TextField(blank=True)
    corrective_action = models.TextField(blank=True)
    
    # Impact
    delay_minutes = models.PositiveIntegerField(default=0)
    cost_impact = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    customer_impact = models.BooleanField(default=False)
    
    # Escalation
    escalated = models.BooleanField(default=False)
    escalated_at = models.DateTimeField(null=True, blank=True)
    escalated_to = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="escalated_dispatch_exceptions")
    
    # Evidence
    photos = models.JSONField(default=list, blank=True)
    documents = models.JSONField(default=list, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "branch", "status", "occurred_at"]),
            models.Index(fields=["tenant", "branch", "trip", "status"]),
            models.Index(fields=["tenant", "branch", "exception_type", "severity"]),
            models.Index(fields=["tenant", "branch", "assigned_to", "status"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the dispatch exception.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetVehicleRegistration(models.Model):
    """Vehicle registration, ownership and FASTag details."""
    class OwnershipType(models.TextChoices):
        OWNED = "OWNED", "Owned"
        LEASED = "LEASED", "Leased"
        HIRED = "HIRED", "Hired/Contract"
        OWNER_OPERATOR = "OWNER_OPERATOR", "Owner Operator"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_vehicle_registrations")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_vehicle_registrations")
    vehicle = models.OneToOneField(FleetVehicle, on_delete=models.CASCADE, related_name="registration_details")
    
    # Registration
    registration_number = models.CharField(max_length=24)
    registration_date = models.DateField()
    registration_expiry = models.DateField()
    registration_authority = models.CharField(max_length=100, blank=True)  # RTO
    registration_state = models.CharField(max_length=2, blank=True)
    
    # Ownership
    ownership_type = models.CharField(max_length=20, choices=OwnershipType.choices, default=OwnershipType.OWNED)
    owner_name = models.CharField(max_length=180, blank=True)
    owner_pan = models.CharField(max_length=10, blank=True)
    owner_address = models.TextField(blank=True)
    
    # Financing
    financier_name = models.CharField(max_length=180, blank=True)
    financier_address = models.TextField(blank=True)
    loan_account_number = models.CharField(max_length=50, blank=True)
    loan_outstanding = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    loan_emi = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    loan_end_date = models.DateField(null=True, blank=True)
    
    # FASTag
    fastag_id = models.CharField(max_length=50, blank=True)
    fastag_provider = models.CharField(max_length=50, blank=True)
    fastag_vehicle_class = models.CharField(max_length=20, blank=True)
    fastag_wallet_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    fastag_linked_bank = models.CharField(max_length=100, blank=True)
    fastag_status = models.CharField(max_length=20, blank=True)
    fastag_kyc_status = models.CharField(max_length=20, blank=True)
    
    # Acquisition
    acquisition_date = models.DateField(null=True, blank=True)
    acquisition_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    acquisition_type = models.CharField(max_length=20, blank=True)  # NEW, USED, RECONDITIONED
    dealer_name = models.CharField(max_length=180, blank=True)
    dealer_address = models.TextField(blank=True)
    
    # Performance tracking
    total_km_run = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_fuel_consumed_ltr = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_maintenance_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_toll_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    
    # Insurance
    insurance_policy_number = models.CharField(max_length=100, blank=True)
    insurance_provider = models.CharField(max_length=180, blank=True)
    insurance_expiry = models.DateField(null=True, blank=True)
    insurance_premium = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    insurance_type = models.CharField(max_length=20, blank=True)  # COMPREHENSIVE, THIRD_PARTY
    
    # Permits
    national_permit_number = models.CharField(max_length=50, blank=True)
    national_permit_expiry = models.DateField(null=True, blank=True)
    state_permits = models.JSONField(default=dict, blank=True)  # {"MH": {"number": "...", "expiry": "..."}}
    
    # Fitness
    fitness_certificate_number = models.CharField(max_length=100, blank=True)
    fitness_expiry = models.DateField(null=True, blank=True)
    
    # PUC
    puc_certificate_number = models.CharField(max_length=100, blank=True)
    puc_expiry = models.DateField(null=True, blank=True)
    
    # Tax
    road_tax_paid_upto = models.DateField(null=True, blank=True)
    road_tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Metadata
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_vehicle_registrations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["tenant", "branch", "vehicle"]),
            models.Index(fields=["tenant", "branch", "registration_expiry"]),
            models.Index(fields=["tenant", "branch", "fastag_id"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the vehicle registration.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)


class FleetVehiclePerformance(models.Model):
    """Vehicle performance metrics and tracking."""
    class Period(models.TextChoices):
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        YEARLY = "YEARLY", "Yearly"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fleet_vehicle_performance")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="fleet_vehicle_performance")
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name="performance_records")
    
    period = models.CharField(max_length=12, choices=Period.choices, default=Period.MONTHLY)
    period_start = models.DateField()
    period_end = models.DateField()
    
    # Utilization
    total_days = models.PositiveIntegerField(default=0)
    active_days = models.PositiveIntegerField(default=0)
    utilization_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    
    # Distance & Time
    total_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_trips = models.PositiveIntegerField(default=0)
    total_hours = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    loaded_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    empty_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    
    # Fuel
    fuel_consumed_ltr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    fuel_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    avg_km_per_ltr = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    
    # Revenue & Cost
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    total_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    fuel_cost_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    toll_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    maintenance_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    driver_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    other_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    
    # Profitability
    gross_profit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal("0.00"))
    profit_margin_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    revenue_per_km = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    cost_per_km = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    
    # Maintenance
    breakdowns = models.PositiveIntegerField(default=0)
    breakdown_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    maintenance_events = models.PositiveIntegerField(default=0)
    
    # Compliance
    challans = models.PositiveIntegerField(default=0)
    challan_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    
    # Status
    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "vehicle", "period", "period_start"], name="uniq_vehicle_performance"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "vehicle", "period_start"]),
            models.Index(fields=["tenant", "branch", "period", "period_start"]),
        ]
    
    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list("tenant_id", flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError("Branch must belong to the same tenant as the performance record.")
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"branch"}
        super().save(*args, **kwargs)
