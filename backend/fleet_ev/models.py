import uuid
from decimal import Decimal

from django.db import models

from accounts.models import User
from tenants.models import Tenant

# =============================================================================
# EV FLEET MODULE
# =============================================================================


class EVChargingStation(models.Model):
    class ConnectorType(models.TextChoices):
        CCS2 = 'CCS2', 'CCS2 (Combo 2)'
        CHADEMO = 'CHADEMO', 'CHAdeMO'
        GBT = 'GBT', 'GB/T'
        TYPE2 = 'TYPE2', 'Type 2 (Mennekes)'
        TYPE1 = 'TYPE1', 'Type 1 (J1772)'
        TESLA = 'TESLA', 'Tesla Supercharger (NACS)'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        MAINTENANCE = 'MAINTENANCE', 'Under Maintenance'
        OFFLINE = 'OFFLINE', 'Offline'
        PLANNED = 'PLANNED', 'Planned'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ev_charging_stations')
    station_id = models.CharField(max_length=64, help_text='External station ID from provider')
    name = models.CharField(max_length=180)
    network = models.CharField(
        max_length=120, blank=True, help_text='Charging network name (e.g., ChargeZone, Statiq, Zeon)'
    )

    # Location
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=50, blank=True)
    pincode = models.CharField(max_length=10, blank=True)

    # Technical specs
    connector_types = models.JSONField(default=list, help_text='List of connector types available')
    power_output_kw = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))
    number_of_ports = models.PositiveIntegerField(default=1)
    voltage_v = models.PositiveIntegerField(null=True, blank=True)
    max_current_a = models.PositiveIntegerField(null=True, blank=True)

    # Pricing
    pricing_per_kwh = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    pricing_per_minute = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    session_fee = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default='INR')

    # Access
    access_type = models.CharField(
        max_length=20,
        choices=[
            ('PUBLIC', 'Public'),
            ('PRIVATE', 'Private/Depot'),
            ('SEMI_PUBLIC', 'Semi-Public (App/Card Required)'),
        ],
        default='PUBLIC',
    )
    access_restrictions = models.TextField(blank=True)

    # Availability
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_24x7 = models.BooleanField(default=True)
    operating_hours = models.JSONField(default=dict, blank=True)

    # Network integration
    provider = models.CharField(max_length=64, blank=True)
    provider_station_id = models.CharField(max_length=64, blank=True)
    api_endpoint = models.CharField(max_length=256, blank=True)
    api_credentials = models.JSONField(default=dict, blank=True)

    # Real-time
    last_status_update = models.DateTimeField(null=True, blank=True)
    last_availability_check = models.DateTimeField(null=True, blank=True)

    # Metadata
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ev_stations_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_evchargingstation'
        app_label = 'fleet_ev'
        constraints = [models.UniqueConstraint(fields=['tenant', 'station_id'], name='uniq_ev_station')]
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['tenant', 'latitude', 'longitude']),
        ]


class EVChargingSession(models.Model):
    class Status(models.TextChoices):
        INITIATED = 'INITIATED', 'Initiated'
        AUTHORIZING = 'AUTHORIZING', 'Authorizing'
        CHARGING = 'CHARGING', 'Charging'
        COMPLETED = 'COMPLETED', 'Completed'
        INTERRUPTED = 'INTERRUPTED', 'Interrupted'
        FAILED = 'FAILED', 'Failed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class PaymentMethod(models.TextChoices):
        WALLET = 'WALLET', 'Wallet Balance'
        CARD = 'CARD', 'Credit/Debit Card'
        UPI = 'UPI', 'UPI'
        RFID = 'RFID', 'RFID Card/Tag'
        APP = 'APP', 'Mobile App'
        POSTPAID = 'POSTPAID', 'Postpaid/Invoice'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ev_charging_sessions')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='charging_sessions'
    )
    charging_station = models.ForeignKey(
        'EVChargingStation', on_delete=models.PROTECT, related_name='charging_sessions'
    )
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='charging_sessions'
    )

    session_id = models.CharField(max_length=64, help_text='External session ID from charging network')
    session_start = models.DateTimeField()
    session_end = models.DateTimeField(null=True, blank=True)

    energy_delivered_kwh = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('0.000'))
    energy_start_kwh = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    energy_end_kwh = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    initial_soc_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    final_soc_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    avg_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    peak_power_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    avg_charging_rate_kw = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)

    charging_duration_minutes = models.PositiveIntegerField(default=0)
    total_duration_minutes = models.PositiveIntegerField(default=0)

    energy_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    session_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    currency = models.CharField(max_length=3, default='INR')

    payment_method = models.CharField(max_length=16, choices=PaymentMethod.choices, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INITIATED)
    failure_reason = models.TextField(blank=True)

    start_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    start_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    end_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    end_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    ambient_temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    battery_temperature_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    raw_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_evchargingsession'
        app_label = 'fleet_ev'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'session_start']),
            models.Index(fields=['tenant', 'charging_station', 'session_start']),
            models.Index(fields=['tenant', 'status', 'session_start']),
        ]


class EVBatteryHealthLog(models.Model):
    class MeasurementType(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual Inspection'
        BMS_REPORT = 'BMS_REPORT', 'BMS Report'
        DIAGNOSTIC_TOOL = 'DIAGNOSTIC_TOOL', 'Diagnostic Tool'
        OBD = 'OBD', 'OBD Scanner'
        FLEET_ANALYTICS = 'FLEET_ANALYTICS', 'Fleet Analytics Estimate'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ev_battery_health_logs')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='battery_health_logs'
    )

    measured_at = models.DateTimeField()
    measurement_type = models.CharField(
        max_length=16, choices=MeasurementType.choices, default=MeasurementType.BMS_REPORT
    )

    soh_pct = models.DecimalField(max_digits=5, decimal_places=2, help_text='State of Health %')
    soh_confidence = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, help_text='Confidence in SOH measurement'
    )
    cycle_count = models.PositiveIntegerField(null=True, blank=True)
    equivalent_full_cycles = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    nominal_capacity_kwh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    usable_capacity_kwh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    capacity_loss_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    cell_voltage_min_v = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    cell_voltage_max_v = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    cell_voltage_avg_v = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    cell_impedance_max_mohm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    cell_temp_min_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cell_temp_max_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cell_temp_avg_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    pack_temp_min_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pack_temp_max_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pack_temp_avg_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    internal_resistance_mohm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    dc_resistance_mohm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    measurement_type = models.CharField(
        max_length=16,
        choices=[
            ('MANUAL', 'Manual Inspection'),
            ('BMS_REPORT', 'BMS Report'),
            ('DIAGNOSTIC_TOOL', 'Diagnostic Tool'),
            ('OBD', 'OBD Scanner'),
            ('FLEET_ANALYTICS', 'Fleet Analytics Estimate'),
        ],
        default='BMS_REPORT',
    )
    source_device = models.CharField(max_length=120, blank=True)
    source_reference = models.CharField(max_length=120, blank=True)

    degradation_rate_pct_per_year = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    projected_eol_date = models.DateField(null=True, blank=True, help_text='Projected End of Life date')

    notes = models.TextField(blank=True)
    measured_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='battery_health_measured'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_evbatteryhealthlog'
        app_label = 'fleet_ev'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'measured_at']),
            models.Index(fields=['tenant', 'vehicle', 'soh_pct']),
        ]


class EVChargingCost(models.Model):
    class CostType(models.TextChoices):
        CHARGING = 'CHARGING', 'Charging Session'
        SUBSCRIPTION = 'SUBSCRIPTION', 'Subscription Fee'
        DEMAND_CHARGE = 'DEMAND_CHARGE', 'Demand Charge'
        TIME_OF_USE = 'TIME_OF_USE', 'Time-of-Use Rate'
        NETWORK_FEE = 'NETWORK_FEE', 'Network Fee'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ev_charging_costs')
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='charging_costs')
    charging_session = models.ForeignKey(
        'EVChargingSession', null=True, blank=True, on_delete=models.SET_NULL, related_name='cost_records'
    )

    cost_type = models.CharField(max_length=16, choices=CostType.choices)
    cost_date = models.DateField()
    cost_time = models.TimeField(null=True, blank=True)

    energy_kwh = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('0.000'))

    rate_per_kwh = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    rate_per_minute = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    demand_charge_per_kw = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    energy_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    demand_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    fixed_fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    taxes = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    tou_period = models.CharField(max_length=20, blank=True)

    charging_session = models.ForeignKey(
        'EVChargingSession', null=True, blank=True, on_delete=models.SET_NULL, related_name='cost_records'
    )
    charging_station = models.ForeignKey(
        'EVChargingStation', null=True, blank=True, on_delete=models.SET_NULL, related_name='cost_records'
    )
    invoice_reference = models.CharField(max_length=120, blank=True)

    paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_evchargingcost'
        app_label = 'fleet_ev'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'cost_date']),
            models.Index(fields=['tenant', 'cost_type', 'cost_date']),
        ]


class EVRoutePlan(models.Model):
    class Status(models.TextChoices):
        PLANNED = 'PLANNED', 'Planned'
        ACTIVE = 'ACTIVE', 'Active'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        COMPLETED = 'COMPLETED', 'Completed'
        REPLANNED = 'REPLANNED', 'Replanned'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class OptimizationGoal(models.TextChoices):
        MIN_TIME = 'MIN_TIME', 'Minimum Time'
        MIN_ENERGY = 'MIN_ENERGY', 'Minimum Energy Consumption'
        MIN_COST = 'MIN_COST', 'Minimum Cost'
        BALANCED = 'BALANCED', 'Balanced (Time/Energy/Cost)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ev_route_plans')
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='ev_route_plans')
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='ev_route_plans'
    )

    origin = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6)

    waypoints = models.JSONField(default=list, blank=True)

    optimization_goal = models.CharField(
        max_length=16,
        choices=[
            ('MIN_TIME', 'Minimum Time'),
            ('MIN_ENERGY', 'Minimum Energy Consumption'),
            ('MIN_COST', 'Minimum Cost'),
            ('BALANCED', 'Balanced (Time/Energy/Cost)'),
        ],
        default='BALANCED',
    )
    min_soc_buffer_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('15.00'))
    max_charging_stops = models.PositiveIntegerField(default=3)
    preferred_networks = models.JSONField(default=list, blank=True)

    start_soc_pct = models.DecimalField(max_digits=5, decimal_places=2)
    min_soc_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('10.00'))

    total_distance_km = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    estimated_energy_kwh = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('0.000'))
    estimated_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    estimated_duration_minutes = models.PositiveIntegerField(default=0)
    charging_stops = models.JSONField(default=list, blank=True)

    avoid_tolls = models.BooleanField(default=False)
    avoid_highways = models.BooleanField(default=False)
    max_detour_km = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=16,
        choices=[
            ('PLANNED', 'Planned'),
            ('ACTIVE', 'Active'),
            ('IN_PROGRESS', 'In Progress'),
            ('COMPLETED', 'Completed'),
            ('REPLANNED', 'Replanned'),
            ('CANCELLED', 'Cancelled'),
        ],
        default='PLANNED',
    )
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='ev_routes_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    actual_energy_kwh = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    actual_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    actual_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    deviation_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    deviation_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    class Meta:
        db_table = 'fleet_evrouteplan'
        app_label = 'fleet_ev'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'status', 'created_at']),
        ]


class EVRangeEstimate(models.Model):
    class EstimationMethod(models.TextChoices):
        WLTP = 'WLTP', 'WLTP Rated'
        REAL_WORLD = 'REAL_WORLD', 'Real World Average'
        ML_PREDICTION = 'ML_PREDICTION', 'ML Prediction'
        DRIVER_BEHAVIOR = 'DRIVER_BEHAVIOR', 'Driver Behavior Based'
        COMBINED = 'COMBINED', 'Combined Model'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ev_range_estimates')
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='range_estimates')

    estimated_at = models.DateTimeField(auto_now_add=True)

    range_km = models.DecimalField(max_digits=8, decimal_places=2)
    confidence_pct = models.DecimalField(max_digits=5, decimal_places=2)
    method = models.CharField(
        max_length=16,
        choices=[
            ('WLTP', 'WLTP Rated'),
            ('REAL_WORLD', 'Real World Average'),
            ('ML_PREDICTION', 'ML Prediction'),
            ('DRIVER_BEHAVIOR', 'Driver Behavior Based'),
            ('COMBINED', 'Combined Model'),
        ],
    )

    current_soc_pct = models.DecimalField(max_digits=5, decimal_places=2)
    current_temp_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    payload_weight_kg = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    elevation_gain_m = models.PositiveIntegerField(default=0)
    avg_speed_kmh = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    hvac_on = models.BooleanField(default=False)

    energy_consumption_wh_per_km = models.DecimalField(max_digits=7, decimal_places=2)
    usable_battery_kwh = models.DecimalField(max_digits=8, decimal_places=2)

    base_consumption = models.DecimalField(max_digits=7, decimal_places=2)
    hvac_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))
    elevation_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))
    payload_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))
    auxiliary_consumption = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_evrangeestimate'
        app_label = 'fleet_ev'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'estimated_at']),
        ]
