import uuid
from decimal import Decimal

from django.db import models
from django.db.models import Q

from accounts.models import User
from documents.models import Document
from tenants.models import Branch, Tenant, default_branch_for


class FleetVehicle(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'

    class PowertrainType(models.TextChoices):
        DIESEL = 'DIESEL', 'Diesel'
        PETROL = 'PETROL', 'Petrol'
        CNG = 'CNG', 'CNG'
        LNG = 'LNG', 'LNG'
        ELECTRIC = 'ELECTRIC', 'Electric (BEV)'
        HYBRID = 'HYBRID', 'Hybrid (HEV/PHEV)'
        HYDROGEN = 'HYDROGEN', 'Hydrogen Fuel Cell'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_vehicles')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_vehicles')
    registration_number = models.CharField(max_length=24)
    normalized_registration = models.CharField(max_length=24)
    make_model = models.CharField(max_length=120, blank=True)
    vehicle_type = models.CharField(max_length=40, blank=True)
    capacity_unit = models.CharField(max_length=16, blank=True)
    capacity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the vehicle.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)

    # Powertrain
    powertrain_type = models.CharField(max_length=16, choices=PowertrainType.choices, default=PowertrainType.DIESEL)
    expected_km_per_litre = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True, help_text='Expected fuel efficiency used for trip alerts'
    )

    # EV-specific fields
    battery_capacity_kwh = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True, help_text='Total battery capacity in kWh'
    )
    usable_battery_capacity_kwh = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True, help_text='Usable battery capacity in kWh'
    )
    energy_consumption_wh_per_km = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True, help_text='Energy consumption in Wh/km'
    )
    charging_port_type = models.CharField(max_length=32, blank=True, help_text='e.g., CCS2, CHAdeMO, GB/T, Type 2')
    max_charging_power_kw = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True, help_text='Maximum DC charging power in kW'
    )
    max_ac_charging_power_kw = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True, help_text='Maximum AC charging power in kW'
    )
    range_wltp_km = models.PositiveIntegerField(null=True, blank=True, help_text='WLTP rated range in km')
    range_real_world_km = models.PositiveIntegerField(
        null=True, blank=True, help_text='Real-world range estimate in km'
    )

    # Battery health
    battery_health_pct = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, help_text='Current battery health percentage'
    )
    battery_cycle_count = models.PositiveIntegerField(null=True, blank=True, help_text='Number of charge cycles')
    battery_last_calibrated_at = models.DateTimeField(
        null=True, blank=True, help_text='Last battery health calibration timestamp'
    )
    battery_warranty_expires_at = models.DateField(null=True, blank=True, help_text='Battery warranty expiry date')
    battery_serial_number = models.CharField(max_length=64, blank=True, help_text='Battery pack serial number')
    battery_chemistry = models.CharField(max_length=32, blank=True, help_text='e.g., NMC, LFP, LTO')

    # Charging
    preferred_charging_networks = models.JSONField(default=list, blank=True, help_text='Preferred charging network IDs')
    home_charging_installed = models.BooleanField(default=False)
    home_charging_power_kw = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    depot_charging_installed = models.BooleanField(default=False)
    depot_charging_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)

    # Energy cost
    electricity_cost_per_kwh = models.DecimalField(
        max_digits=8, decimal_places=4, null=True, blank=True, help_text='Cost per kWh for charging'
    )
    preferred_charging_hours = models.JSONField(default=list, blank=True, help_text='Preferred charging time windows')

    ownership_type = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetvehicle'
        app_label = 'fleet_vehicles'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'normalized_registration'], name='uniq_fleet_vehicle_registration'
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'status', 'registration_number']),
            models.Index(fields=['tenant', 'powertrain_type', 'status']),
        ]

    def __str__(self):
        return self.registration_number


class FleetMaintenanceRecord(models.Model):
    class Category(models.TextChoices):
        SERVICE = 'SERVICE', 'Routine service'
        REPAIR = 'REPAIR', 'Repair'
        TYRE = 'TYRE', 'Tyres'
        ENGINE = 'ENGINE', 'Engine'
        BRAKES = 'BRAKES', 'Brakes'
        ELECTRICAL = 'ELECTRICAL', 'Electrical'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_maintenance_records')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_maintenance_records'
    )
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.CASCADE, related_name='maintenance_records')
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.SERVICE)
    failure_code = models.CharField(max_length=64, blank=True)
    breakdown_at = models.DateTimeField(null=True, blank=True)
    returned_to_service_at = models.DateTimeField(null=True, blank=True)
    description = models.CharField(max_length=240)
    service_date = models.DateField()
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    vendor = models.CharField(max_length=180, blank=True)
    next_due_date = models.DateField(null=True, blank=True)
    next_due_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True)
    receipt = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_maintenance_receipts'
    )
    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='fleet_maintenance_records_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetmaintenancerecord'
        app_label = 'fleet_vehicles'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'service_date']),
            models.Index(fields=['tenant', 'next_due_date']),
            models.Index(fields=['tenant', 'branch', 'vehicle']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the maintenance record.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetMaintenanceWorkOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        APPROVED = 'APPROVED', 'Booked'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='maintenance_work_orders')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='maintenance_work_orders'
    )
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name='maintenance_work_orders')
    source_service = models.OneToOneField(
        FleetMaintenanceRecord, on_delete=models.PROTECT, related_name='reminder_work_order'
    )
    completed_service = models.OneToOneField(
        FleetMaintenanceRecord, null=True, blank=True, on_delete=models.PROTECT, related_name='completed_work_order'
    )
    description = models.CharField(max_length=240)
    due_odometer_km = models.DecimalField(max_digits=14, decimal_places=2)
    trigger_odometer_km = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    workshop = models.CharField(max_length=180, blank=True)
    notes = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='approved_maintenance_work_orders'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetmaintenanceworkorder'
        app_label = 'fleet_vehicles'
        indexes = [
            models.Index(
                fields=['tenant', 'vehicle', 'status', 'starts_at', 'ends_at'], name='fleet_work_order_booking_idx'
            ),
            models.Index(fields=['tenant', 'branch', 'vehicle']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(status='APPROVED')
                | (Q(starts_at__isnull=False, ends_at__isnull=False) & Q(ends_at__gt=models.F('starts_at'))),
                name='fleet_work_order_valid_booking',
            ),
            models.CheckConstraint(
                condition=~Q(status='COMPLETED') | Q(completed_service__isnull=False),
                name='fleet_work_order_completed_service',
            ),
        ]


# =============================================================================
# TYRE LIFECYCLE & RETREADING TRACKER
# =============================================================================


class TyreBrand(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tyre_brands')
    name = models.CharField(max_length=100)
    manufacturer = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_tyrebrand'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tenant', 'name'], name='uniq_tyre_brand_tenant')]
        indexes = [models.Index(fields=['tenant', 'is_active'])]

    def __str__(self):
        return self.name


class TyreModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tyre_models')
    brand = models.ForeignKey(TyreBrand, on_delete=models.PROTECT, related_name='models')
    name = models.CharField(max_length=100)
    size = models.CharField(max_length=50)
    ply_rating = models.CharField(max_length=20, blank=True)
    load_index = models.CharField(max_length=10, blank=True)
    speed_symbol = models.CharField(max_length=5, blank=True)
    original_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2)
    max_retreads_allowed = models.PositiveSmallIntegerField(default=3)
    cost_new = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    cost_retread = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_tyremodel'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tenant', 'brand', 'name', 'size'], name='uniq_tyre_model')]
        indexes = [models.Index(fields=['tenant', 'brand', 'is_active'])]

    def __str__(self):
        return f'{self.brand.name} {self.name} {self.size}'


class TyrePosition(models.TextChoices):
    FRONT_LEFT = 'FL', 'Front Left'
    FRONT_RIGHT = 'FR', 'Front Right'
    REAR_LEFT_OUTER = 'RLO', 'Rear Left Outer'
    REAR_LEFT_INNER = 'RLI', 'Rear Left Inner'
    REAR_RIGHT_OUTER = 'RRO', 'Rear Right Outer'
    REAR_RIGHT_INNER = 'RRI', 'Rear Right Inner'
    SPARE = 'SP', 'Spare'


class TyreStatus(models.TextChoices):
    NEW = 'NEW', 'New'
    IN_USE = 'IN_USE', 'In Use'
    RETREADED = 'RETREADED', 'Retreaded'
    DAMAGED = 'DAMAGED', 'Damaged'
    SCRAPPED = 'SCRAPPED', 'Scrapped'
    SPARE = 'SPARE', 'Spare'


class Tyre(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tyres')
    brand = models.ForeignKey(TyreBrand, on_delete=models.PROTECT, related_name='tyres')
    model = models.ForeignKey(TyreModel, on_delete=models.PROTECT, related_name='tyres')
    serial_number = models.CharField(max_length=100)
    manufacture_date = models.DateField()
    original_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2)
    current_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2)
    status = models.CharField(max_length=16, choices=TyreStatus.choices, default=TyreStatus.NEW)
    position = models.CharField(max_length=3, choices=TyrePosition.choices, blank=True)
    vehicle = models.ForeignKey(FleetVehicle, null=True, blank=True, on_delete=models.SET_NULL, related_name='tyres')
    axle_number = models.PositiveSmallIntegerField(null=True, blank=True)
    retread_count = models.PositiveSmallIntegerField(default=0)
    last_retread_date = models.DateField(null=True, blank=True)
    last_retread_tread_depth_mm = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    total_km_run = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    cost_per_km = models.DecimalField(max_digits=10, decimal_places=4, default=Decimal('0.00'))
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_retread_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    scrapped_at = models.DateTimeField(null=True, blank=True)
    scrap_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_tyre'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tenant', 'serial_number'], name='uniq_tyre_serial_tenant')]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'brand', 'model', 'status']),
            models.Index(fields=['tenant', 'status']),
        ]

    def __str__(self):
        return f'{self.serial_number} ({self.brand.name} {self.model.name})'


class TyreRotation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tyre_rotations')
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name='tyre_rotations')
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='tyre_rotations'
    )
    rotation_date = models.DateField()
    odometer_km = models.DecimalField(max_digits=12, decimal_places=2)
    performed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    rotation_pattern = models.JSONField(default=dict)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_tyrerotation'
        app_label = 'fleet_vehicles'
        indexes = [models.Index(fields=['tenant', 'vehicle', '-rotation_date'])]


class TyreRetread(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tyre_retreads')
    tyre = models.ForeignKey(Tyre, on_delete=models.PROTECT, related_name='retreads')
    retread_date = models.DateField()
    retread_number = models.PositiveSmallIntegerField()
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
        db_table = 'fleet_tyreretread'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tyre', 'retread_number'], name='uniq_tyre_retread_number')]
        indexes = [models.Index(fields=['tenant', 'tyre', '-retread_date'])]


class TyreRotationSchedule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tyre_rotation_schedules')
    name = models.CharField(max_length=100)
    vehicle_type = models.CharField(max_length=50)
    rotation_interval_km = models.PositiveIntegerField(default=30000)
    rotation_pattern = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_tyrerotationschedule'
        app_label = 'fleet_vehicles'
        indexes = [models.Index(fields=['tenant', 'vehicle_type', 'is_active'])]

    def __str__(self):
        return f'{self.name} ({self.vehicle_type})'


# =============================================================================
# WORKSHOP, SPARE PARTS & INVENTORY LEDGER
# =============================================================================


class PartCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='part_categories')
    name = models.CharField(max_length=100)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='children')
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_partcategory'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tenant', 'name'], name='uniq_part_category_tenant')]
        indexes = [models.Index(fields=['tenant', 'is_active'])]

    def __str__(self):
        return self.name


class UnitOfMeasure(models.TextChoices):
    PCS = 'PCS', 'Pieces'
    LTR = 'LTR', 'Litres'
    KG = 'KG', 'Kilograms'
    MTR = 'MTR', 'Meters'
    SET = 'SET', 'Set'
    BOX = 'BOX', 'Box'


class SparePart(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='spare_parts')
    category = models.ForeignKey(PartCategory, on_delete=models.PROTECT, related_name='parts')
    part_number = models.CharField(max_length=100)
    oem_part_number = models.CharField(max_length=100, blank=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    uom = models.CharField(max_length=10, choices=UnitOfMeasure.choices, default=UnitOfMeasure.PCS)
    brand = models.CharField(max_length=100, blank=True)
    compatible_vehicles = models.ManyToManyField(FleetVehicle, blank=True, related_name='compatible_parts')
    compatible_vehicle_types = models.JSONField(default=list)
    min_stock_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    max_stock_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    reorder_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    reorder_quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    standard_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    selling_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))
    hsnsac_code = models.CharField(max_length=20, blank=True)
    is_critical = models.BooleanField(default=False)
    is_consumable = models.BooleanField(default=True)
    lead_time_days = models.PositiveSmallIntegerField(default=7)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_sparepart'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tenant', 'part_number'], name='uniq_spare_part_number')]
        indexes = [
            models.Index(fields=['tenant', 'category', 'is_active']),
            models.Index(fields=['tenant', 'is_critical', 'is_active']),
        ]

    def __str__(self):
        return f'{self.part_number} - {self.name}'


class Workshop(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='workshops')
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
        db_table = 'fleet_workshop'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tenant', 'code'], name='uniq_workshop_code')]
        indexes = [models.Index(fields=['tenant', 'is_active'])]

    def __str__(self):
        return f'{self.name} ({self.code})'


class WorkshopStock(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='workshop_stocks')
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name='stocks')
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='workshop_stocks')
    quantity_on_hand = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    quantity_reserved = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    quantity_on_order = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    last_verified_at = models.DateTimeField(null=True, blank=True)
    last_verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_workshopstock'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['workshop', 'part'], name='uniq_workshop_part_stock')]
        indexes = [
            models.Index(fields=['tenant', 'workshop', 'part']),
            models.Index(fields=['tenant', 'quantity_on_hand']),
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
    class MovementType(models.TextChoices):
        RECEIPT = 'RECEIPT', 'Purchase Receipt'
        ISSUE = 'ISSUE', 'Work Order Issue'
        RETURN = 'RETURN', 'Return to Stock'
        ADJUSTMENT_IN = 'ADJUSTMENT_IN', 'Adjustment In'
        ADJUSTMENT_OUT = 'ADJUSTMENT_OUT', 'Adjustment Out'
        TRANSFER_IN = 'TRANSFER_IN', 'Transfer In'
        TRANSFER_OUT = 'TRANSFER_OUT', 'Transfer Out'
        PHYSICAL_COUNT = 'PHYSICAL_COUNT', 'Physical Count'

    class SourceType(models.TextChoices):
        PURCHASE_ORDER = 'PO', 'Purchase Order'
        WORK_ORDER = 'WO', 'Work Order'
        MANUAL = 'MANUAL', 'Manual Entry'
        TRANSFER = 'TRANSFER', 'Inter-Workshop Transfer'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='stock_movements')
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name='stock_movements')
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='stock_movements')
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    source_type = models.CharField(max_length=20, choices=SourceType.choices, default=SourceType.MANUAL)
    source_reference = models.CharField(max_length=100, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    reference_number = models.CharField(max_length=100, blank=True)
    remarks = models.TextField(blank=True)
    performed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_stockmovement'
        app_label = 'fleet_vehicles'
        indexes = [
            models.Index(fields=['tenant', 'workshop', '-created_at']),
            models.Index(fields=['tenant', 'part', '-created_at']),
            models.Index(fields=['tenant', 'movement_type', '-created_at']),
        ]


class StockAlert(models.Model):
    class AlertType(models.TextChoices):
        BELOW_MIN = 'BELOW_MIN', 'Below Minimum'
        BELOW_REORDER = 'BELOW_REORDER', 'Below Reorder Level'
        CRITICAL_PART = 'CRITICAL_PART', 'Critical Part Low'
        OUT_OF_STOCK = 'OUT_OF_STOCK', 'Out of Stock'

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged'
        RESOLVED = 'RESOLVED', 'Resolved'
        AUTO_RESOLVED = 'AUTO_RESOLVED', 'Auto Resolved'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='stock_alerts')
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name='stock_alerts')
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name='stock_alerts')
    alert_type = models.CharField(max_length=20, choices=AlertType.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    current_quantity = models.DecimalField(max_digits=10, decimal_places=2)
    threshold_quantity = models.DecimalField(max_digits=10, decimal_places=2)
    message = models.TextField()
    acknowledged_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='acknowledged_stock_alerts'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_stockalert'
        app_label = 'fleet_vehicles'
        indexes = [
            models.Index(fields=['tenant', 'workshop', 'status']),
            models.Index(fields=['tenant', 'part', 'status']),
        ]


# =============================================================================
# ACCIDENT, BREAKDOWN & SOS INCIDENT MANAGEMENT
# =============================================================================


class IncidentType(models.TextChoices):
    ACCIDENT = 'ACCIDENT', 'Accident'
    BREAKDOWN = 'BREAKDOWN', 'Breakdown'
    FLAT_TYRE = 'FLAT_TYRE', 'Flat Tyre'
    FUEL_EMPTY = 'FUEL_EMPTY', 'Fuel Empty'
    MECHANICAL = 'MECHANICAL', 'Mechanical Failure'
    ELECTRICAL = 'ELECTRICAL', 'Electrical Failure'
    OTHER = 'OTHER', 'Other'


class IncidentSeverity(models.TextChoices):
    LOW = 'LOW', 'Low'
    MEDIUM = 'MEDIUM', 'Medium'
    HIGH = 'HIGH', 'High'
    CRITICAL = 'CRITICAL', 'Critical'


class IncidentStatus(models.TextChoices):
    REPORTED = 'REPORTED', 'Reported'
    ASSIGNED = 'ASSIGNED', 'Assigned'
    EN_ROUTE = 'EN_ROUTE', 'Assistance En Route'
    ON_SITE = 'ON_SITE', 'On Site'
    RESOLVED = 'RESOLVED', 'Resolved'
    CLOSED = 'CLOSED', 'Closed'
    CANCELLED = 'CANCELLED', 'Cancelled'


class Incident(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='incidents')
    incident_number = models.CharField(max_length=50)
    incident_type = models.CharField(max_length=20, choices=IncidentType.choices)
    severity = models.CharField(max_length=10, choices=IncidentSeverity.choices, default=IncidentSeverity.MEDIUM)
    status = models.CharField(max_length=16, choices=IncidentStatus.choices, default=IncidentStatus.REPORTED)
    vehicle = models.ForeignKey(FleetVehicle, on_delete=models.PROTECT, related_name='incidents')
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='incidents'
    )
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver', null=True, blank=True, on_delete=models.SET_NULL, related_name='incidents'
    )
    reported_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='reported_incidents'
    )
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
    assigned_mechanic_vendor = models.ForeignKey(
        'vendors.Vendor', null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_incidents'
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    mechanic_arrived_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='resolved_incidents'
    )
    resolution_notes = models.TextField(blank=True)
    towing_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    repair_cost_estimate = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    repair_cost_actual = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    downtime_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_incident'
        app_label = 'fleet_vehicles'
        constraints = [models.UniqueConstraint(fields=['tenant', 'incident_number'], name='uniq_incident_number')]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', '-occurred_at']),
            models.Index(fields=['tenant', 'status', '-occurred_at']),
            models.Index(fields=['tenant', 'driver', '-occurred_at']),
        ]


class IncidentAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='incident_attachments')
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='incidents/attachments/')
    file_type = models.CharField(max_length=50)
    description = models.CharField(max_length=300, blank=True)
    uploaded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_incidentattachment'
        app_label = 'fleet_vehicles'


class IncidentTimeline(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='incident_timeline')
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name='timeline')
    event_type = models.CharField(max_length=50)
    description = models.TextField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_incidenttimeline'
        app_label = 'fleet_vehicles'
        indexes = [models.Index(fields=['incident', '-created_at'])]


class RoadsideAssistanceVendor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='roadside_vendors')
    vendor = models.ForeignKey('vendors.Vendor', on_delete=models.PROTECT, related_name='roadside_tenants')
    service_radius_km = models.PositiveIntegerField(default=100)
    services_offered = models.JSONField(default=list)
    available_24x7 = models.BooleanField(default=True)
    response_time_sla_minutes = models.PositiveIntegerField(default=60)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_roadsideassistancevendor'
        app_label = 'fleet_vehicles'
        indexes = [models.Index(fields=['tenant', 'is_active'])]


# =============================================================================
# VEHICLE REGISTRATION & PERFORMANCE
# =============================================================================


class FleetVehicleRegistration(models.Model):
    class OwnershipType(models.TextChoices):
        OWNED = 'OWNED', 'Owned'
        LEASED = 'LEASED', 'Leased'
        HIRED = 'HIRED', 'Hired/Contract'
        OWNER_OPERATOR = 'OWNER_OPERATOR', 'Owner Operator'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_vehicle_registrations')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_vehicle_registrations'
    )
    vehicle = models.OneToOneField(FleetVehicle, on_delete=models.CASCADE, related_name='registration_details')

    registration_number = models.CharField(max_length=24)
    registration_date = models.DateField()
    registration_expiry = models.DateField()
    registration_authority = models.CharField(max_length=100, blank=True)
    registration_state = models.CharField(max_length=2, blank=True)

    ownership_type = models.CharField(max_length=20, choices=OwnershipType.choices, default=OwnershipType.OWNED)
    owner_name = models.CharField(max_length=180, blank=True)
    owner_pan = models.CharField(max_length=10, blank=True)
    owner_address = models.TextField(blank=True)

    financier_name = models.CharField(max_length=180, blank=True)
    financier_address = models.TextField(blank=True)
    loan_account_number = models.CharField(max_length=50, blank=True)
    loan_outstanding = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    loan_emi = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    loan_end_date = models.DateField(null=True, blank=True)

    fastag_id = models.CharField(max_length=50, blank=True)
    fastag_provider = models.CharField(max_length=50, blank=True)
    fastag_vehicle_class = models.CharField(max_length=20, blank=True)
    fastag_wallet_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    fastag_linked_bank = models.CharField(max_length=100, blank=True)
    fastag_status = models.CharField(max_length=20, blank=True)
    fastag_kyc_status = models.CharField(max_length=20, blank=True)

    acquisition_date = models.DateField(null=True, blank=True)
    acquisition_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    acquisition_type = models.CharField(max_length=20, blank=True)
    dealer_name = models.CharField(max_length=180, blank=True)
    dealer_address = models.TextField(blank=True)

    total_km_run = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_fuel_consumed_ltr = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_maintenance_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_toll_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    insurance_policy_number = models.CharField(max_length=100, blank=True)
    insurance_provider = models.CharField(max_length=180, blank=True)
    insurance_expiry = models.DateField(null=True, blank=True)
    insurance_premium = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    insurance_type = models.CharField(max_length=20, blank=True)

    national_permit_number = models.CharField(max_length=50, blank=True)
    national_permit_expiry = models.DateField(null=True, blank=True)
    state_permits = models.JSONField(default=dict, blank=True)

    fitness_certificate_number = models.CharField(max_length=100, blank=True)
    fitness_expiry = models.DateField(null=True, blank=True)

    puc_certificate_number = models.CharField(max_length=100, blank=True)
    puc_expiry = models.DateField(null=True, blank=True)

    road_tax_paid_upto = models.DateField(null=True, blank=True)
    road_tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='created_vehicle_registrations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetvehicleregistration'
        app_label = 'fleet_vehicles'
        indexes = [
            models.Index(fields=['tenant', 'branch', 'vehicle']),
            models.Index(fields=['tenant', 'branch', 'registration_expiry']),
            models.Index(fields=['tenant', 'branch', 'fastag_id']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the vehicle registration.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetVehiclePerformance(models.Model):
    """Vehicle performance metrics and tracking."""

    class Period(models.TextChoices):
        DAILY = 'DAILY', 'Daily'
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        YEARLY = 'YEARLY', 'Yearly'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_vehicle_performance')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_vehicle_performance'
    )
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='performance_records'
    )

    period = models.CharField(max_length=12, choices=Period.choices, default=Period.MONTHLY)
    period_start = models.DateField()
    period_end = models.DateField()

    # Utilization
    total_days = models.PositiveIntegerField(default=0)
    active_days = models.PositiveIntegerField(default=0)
    utilization_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # Distance & Time
    total_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_trips = models.PositiveIntegerField(default=0)
    total_hours = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    loaded_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    empty_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    # Fuel
    fuel_consumed_ltr = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    fuel_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    avg_km_per_ltr = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)

    # Revenue & Cost
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    fuel_cost_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    toll_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    maintenance_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    driver_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    other_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    # Profitability
    gross_profit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    tyre_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    profit_margin_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    revenue_per_km = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    cost_per_km = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    # Maintenance
    breakdowns = models.PositiveIntegerField(default=0)
    breakdown_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    maintenance_events = models.PositiveIntegerField(default=0)

    # Compliance
    challans = models.PositiveIntegerField(default=0)
    challan_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    # Status
    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetvehicleperformance'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'branch', 'vehicle', 'period', 'period_start'], name='uniq_vehicle_performance'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'branch', 'vehicle', 'period_start']),
            models.Index(fields=['tenant', 'branch', 'period', 'period_start']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the performance record.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)
