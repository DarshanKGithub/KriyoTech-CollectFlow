import uuid
from decimal import Decimal

from django.db import models
from django.utils import timezone

from accounts.models import User
from tenants.models import Tenant

# =============================================================================
# PREDICTIVE MAINTENANCE
# =============================================================================


class MaintenancePrediction(models.Model):
    class Component(models.TextChoices):
        ENGINE = 'ENGINE', 'Engine'
        TRANSMISSION = 'TRANSMISSION', 'Transmission'
        BRAKES = 'BRAKES', 'Brakes'
        TYRES = 'TYRES', 'Tyres'
        SUSPENSION = 'SUSPENSION', 'Suspension'
        COOLING = 'COOLING', 'Cooling System'
        ELECTRICAL = 'ELECTRICAL', 'Electrical System'
        FUEL_SYSTEM = 'FUEL_SYSTEM', 'Fuel System'
        EXHAUST = 'EXHAUST', 'Exhaust System'
        CLUTCH = 'CLUTCH', 'Clutch'
        STEERING = 'STEERING', 'Steering'
        OTHER = 'OTHER', 'Other'

    class Severity(models.TextChoices):
        LOW = 'LOW', 'Low - Monitor'
        MEDIUM = 'MEDIUM', 'Medium - Schedule Soon'
        HIGH = 'HIGH', 'High - Immediate Attention'
        CRITICAL = 'CRITICAL', 'Critical - Safety Risk'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active Prediction'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged by Fleet Manager'
        WORK_ORDER_CREATED = 'WORK_ORDER_CREATED', 'Work Order Created'
        RESOLVED = 'RESOLVED', 'Resolved - Maintenance Done'
        FALSE_POSITIVE = 'FALSE_POSITIVE', 'False Positive'
        EXPIRED = 'EXPIRED', 'Expired (Time Window Passed)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='maintenance_predictions')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='maintenance_predictions'
    )

    component = models.CharField(max_length=16, choices=Component.choices)
    component_detail = models.CharField(max_length=120, blank=True)
    severity = models.CharField(max_length=12, choices=Severity.choices)
    status = models.CharField(
        max_length=24,
        choices=[
            ('ACTIVE', 'Active Prediction'),
            ('ACKNOWLEDGED', 'Acknowledged by Fleet Manager'),
            ('WORK_ORDER_CREATED', 'Work Order Created'),
            ('RESOLVED', 'Resolved - Maintenance Done'),
            ('FALSE_POSITIVE', 'False Positive'),
            ('EXPIRED', 'Expired (Time Window Passed)'),
        ],
        default='ACTIVE',
    )

    model_name = models.CharField(max_length=80)
    model_version = models.CharField(max_length=20)
    confidence_score = models.DecimalField(max_digits=5, decimal_places=2)
    prediction_horizon_days = models.PositiveIntegerField()
    predicted_failure_date = models.DateField()

    top_features = models.JSONField(default=list)
    sensor_readings = models.JSONField(default=dict)

    similar_past_failures = models.PositiveIntegerField(default=0)
    avg_days_to_failure = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)

    recommended_action = models.TextField()
    recommended_workshop = models.CharField(max_length=180, blank=True)
    estimated_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    estimated_downtime_hours = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)

    acknowledged_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='maintenance_predictions_acknowledged'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    work_order = models.ForeignKey(
        'fleet_vehicles.FleetMaintenanceWorkOrder',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='predictions',
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='maintenance_predictions_resolved'
    )
    resolution_notes = models.TextField(blank=True)
    actual_failure_date = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_maintenanceprediction'
        app_label = 'fleet_predictive'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'component', 'severity', 'status']),
            models.Index(fields=['tenant', 'predicted_failure_date', 'status']),
            models.Index(fields=['tenant', 'status', 'created_at']),
        ]


class VehicleHealthScore(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='vehicle_health_scores')
    vehicle = models.OneToOneField('fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='health_score')

    engine_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    transmission_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    brakes_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    tyres_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    suspension_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    cooling_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    electrical_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    fuel_system_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)

    overall_score = models.DecimalField(max_digits=5, decimal_places=1)

    class RiskLevel(models.TextChoices):
        EXCELLENT = 'EXCELLENT', 'Excellent (90-100)'
        GOOD = 'GOOD', 'Good (75-89)'
        FAIR = 'FAIR', 'Fair (60-74)'
        POOR = 'POOR', 'Poor (40-59)'
        CRITICAL = 'CRITICAL', 'Critical (0-39)'

    risk_level = models.CharField(
        max_length=12,
        choices=[
            ('EXCELLENT', 'Excellent (90-100)'),
            ('GOOD', 'Good (75-89)'),
            ('FAIR', 'Fair (60-74)'),
            ('POOR', 'Poor (40-59)'),
            ('CRITICAL', 'Critical (0-39)'),
        ],
    )

    active_predictions = models.PositiveIntegerField(default=0)
    overdue_maintenance_count = models.PositiveIntegerField(default=0)
    days_since_last_service = models.PositiveIntegerField(null=True, blank=True)
    km_since_last_service = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)

    score_trend_7d = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    score_trend_30d = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)

    last_computed_at = models.DateTimeField(auto_now=True)
    computed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_vehiclehealthscore'
        app_label = 'fleet_predictive'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'overall_score']),
            models.Index(fields=['tenant', 'risk_level']),
        ]


class MaintenanceSensorReading(models.Model):
    class SensorType(models.TextChoices):
        OIL_PRESSURE = 'OIL_PRESSURE', 'Oil Pressure (bar)'
        OIL_TEMPERATURE = 'OIL_TEMPERATURE', 'Oil Temperature (°C)'
        COOLANT_TEMPERATURE = 'COOLANT_TEMPERATURE', 'Coolant Temperature (°C)'
        COOLANT_LEVEL = 'COOLANT_LEVEL', 'Coolant Level (%)'
        FUEL_PRESSURE = 'FUEL_PRESSURE', 'Fuel Pressure (bar)'
        FUEL_TEMPERATURE = 'FUEL_TEMPERATURE', 'Fuel Temperature (°C)'
        BOOST_PRESSURE = 'BOOST_PRESSURE', 'Boost Pressure (bar)'
        EXHAUST_TEMPERATURE = 'EXHAUST_TEMPERATURE', 'Exhaust Temperature (°C)'
        RPM = 'RPM', 'Engine RPM'
        SPEED = 'SPEED', 'Vehicle Speed (km/h)'
        VIBRATION = 'VIBRATION', 'Engine Vibration (g)'
        BATTERY_VOLTAGE = 'BATTERY_VOLTAGE', 'Battery Voltage (V)'
        ALTERNATOR_OUTPUT = 'ALTERNATOR_OUTPUT', 'Alternator Output (A)'
        BRAKE_PRESSURE = 'BRAKE_PRESSURE', 'Brake Pressure (bar)'
        TYRE_PRESSURE = 'TYRE_PRESSURE', 'Tyre Pressure (bar)'
        TYRE_TEMPERATURE = 'TYRE_TEMPERATURE', 'Tyre Temperature (°C)'
        LOAD_WEIGHT = 'LOAD_WEIGHT', 'Load Weight (kg)'
        GPS_LATITUDE = 'GPS_LATITUDE', 'GPS Latitude'
        GPS_LONGITUDE = 'GPS_LONGITUDE', 'GPS Longitude'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='maintenance_sensor_readings')
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='sensor_readings')
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='sensor_readings'
    )

    sensor_type = models.CharField(
        max_length=24,
        choices=[
            ('OIL_PRESSURE', 'Oil Pressure (bar)'),
            ('OIL_TEMPERATURE', 'Oil Temperature (°C)'),
            ('COOLANT_TEMPERATURE', 'Coolant Temperature (°C)'),
            ('COOLANT_LEVEL', 'Coolant Level (%)'),
            ('FUEL_PRESSURE', 'Fuel Pressure (bar)'),
            ('FUEL_TEMPERATURE', 'Fuel Temperature (°C)'),
            ('BOOST_PRESSURE', 'Boost Pressure (bar)'),
            ('EXHAUST_TEMPERATURE', 'Exhaust Temperature (°C)'),
            ('RPM', 'Engine RPM'),
            ('SPEED', 'Vehicle Speed (km/h)'),
            ('VIBRATION', 'Engine Vibration (g)'),
            ('BATTERY_VOLTAGE', 'Battery Voltage (V)'),
            ('ALTERNATOR_OUTPUT', 'Alternator Output (A)'),
            ('BRAKE_PRESSURE', 'Brake Pressure (bar)'),
            ('TYRE_PRESSURE', 'Tyre Pressure (bar)'),
            ('TYRE_TEMPERATURE', 'Tyre Temperature (°C)'),
            ('LOAD_WEIGHT', 'Load Weight (kg)'),
            ('GPS_LATITUDE', 'GPS Latitude'),
            ('GPS_LONGITUDE', 'GPS Longitude'),
        ],
    )
    value = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=16)

    timestamp = models.DateTimeField()
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    is_anomaly = models.BooleanField(default=False)
    anomaly_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    source = models.CharField(max_length=40, default='TELEMATICS')
    device_id = models.CharField(max_length=80, blank=True)

    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_maintenancesensorreading'
        app_label = 'fleet_predictive'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'sensor_type', 'timestamp']),
            models.Index(fields=['tenant', 'vehicle', 'timestamp']),
            models.Index(fields=['tenant', 'sensor_type', 'is_anomaly']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'vehicle', 'sensor_type', 'timestamp', 'device_id'], name='uniq_sensor_reading'
            ),
        ]


class MaintenanceRule(models.Model):
    class TriggerType(models.TextChoices):
        ODOMETER = 'ODOMETER', 'Odometer Threshold'
        TIME = 'TIME', 'Time Interval'
        SENSOR_THRESHOLD = 'SENSOR_THRESHOLD', 'Sensor Threshold Breach'
        PREDICTION = 'PREDICTION', 'ML Prediction Trigger'
        COMBINED = 'COMBINED', 'Combined Conditions'

    class ActionType(models.TextChoices):
        CREATE_WORK_ORDER = 'CREATE_WORK_ORDER', 'Create Work Order'
        SEND_ALERT = 'SEND_ALERT', 'Send Alert'
        BOTH = 'BOTH', 'Create Work Order & Send Alert'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='maintenance_rules')
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    vehicle_type = models.CharField(max_length=40, blank=True)
    make_model = models.CharField(max_length=120, blank=True)

    trigger_type = models.CharField(
        max_length=20,
        choices=[
            ('ODOMETER', 'Odometer Threshold'),
            ('TIME', 'Time Interval'),
            ('SENSOR_THRESHOLD', 'Sensor Threshold Breach'),
            ('PREDICTION', 'ML Prediction Trigger'),
            ('COMBINED', 'Combined Conditions'),
        ],
    )

    odometer_interval_km = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)
    odometer_offset_km = models.DecimalField(max_digits=10, decimal_places=1, default=Decimal('0.00'))

    time_interval_days = models.PositiveIntegerField(null=True, blank=True)
    time_interval_months = models.PositiveIntegerField(null=True, blank=True)

    sensor_type = models.CharField(max_length=24, blank=True)
    threshold_operator = models.CharField(
        max_length=10,
        choices=[('GT', '>'), ('LT', '<'), ('GTE', '>='), ('LTE', '<='), ('EQ', '=='), ('NE', '!=')],
        blank=True,
    )
    threshold_value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    consecutive_breaches = models.PositiveIntegerField(default=1)

    min_severity = models.CharField(
        max_length=12,
        choices=[
            ('LOW', 'Low - Monitor'),
            ('MEDIUM', 'Medium - Schedule Soon'),
            ('HIGH', 'High - Immediate Attention'),
            ('CRITICAL', 'Critical - Safety Risk'),
        ],
        blank=True,
    )
    min_confidence = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    action_type = models.CharField(
        max_length=20,
        choices=[
            ('CREATE_WORK_ORDER', 'Create Work Order'),
            ('SEND_ALERT', 'Send Alert'),
            ('BOTH', 'Create Work Order & Send Alert'),
        ],
        default='CREATE_WORK_ORDER',
    )
    work_order_category = models.CharField(
        max_length=16,
        choices=[
            ('SERVICE', 'Routine service'),
            ('REPAIR', 'Repair'),
            ('TYRE', 'Tyres'),
            ('ENGINE', 'Engine'),
            ('BRAKES', 'Brakes'),
            ('ELECTRICAL', 'Electrical'),
            ('OTHER', 'Other'),
        ],
        default='SERVICE',
    )
    work_order_description_template = models.TextField(blank=True)
    assigned_workshop = models.CharField(max_length=180, blank=True)

    notify_users = models.ManyToManyField(User, blank=True, related_name='maintenance_rule_notifications')
    notify_roles = models.JSONField(default=list)

    is_active = models.BooleanField(default=True)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    max_work_orders_per_vehicle_per_month = models.PositiveIntegerField(default=5)

    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='maintenance_rules_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_maintenancerule'
        app_label = 'fleet_predictive'
        indexes = [
            models.Index(fields=['tenant', 'vehicle_type', 'is_active']),
            models.Index(fields=['tenant', 'trigger_type', 'is_active']),
        ]


class MaintenanceAlert(models.Model):
    class Priority(models.TextChoices):
        INFO = 'INFO', 'Info'
        WARNING = 'WARNING', 'Warning'
        CRITICAL = 'CRITICAL', 'Critical'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged'
        RESOLVED = 'RESOLVED', 'Resolved'
        DISMISSED = 'DISMISSED', 'Dismissed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='maintenance_alerts')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='maintenance_alerts'
    )

    rule = models.ForeignKey('MaintenanceRule', null=True, blank=True, on_delete=models.SET_NULL, related_name='alerts')
    prediction = models.ForeignKey(
        'MaintenancePrediction', null=True, blank=True, on_delete=models.SET_NULL, related_name='alerts'
    )

    title = models.CharField(max_length=200)
    message = models.TextField()
    priority = models.CharField(
        max_length=12,
        choices=[
            ('INFO', 'Info'),
            ('WARNING', 'Warning'),
            ('CRITICAL', 'Critical'),
        ],
        default='WARNING',
    )
    status = models.CharField(
        max_length=16,
        choices=[
            ('ACTIVE', 'Active'),
            ('ACKNOWLEDGED', 'Acknowledged'),
            ('RESOLVED', 'Resolved'),
            ('DISMISSED', 'Dismissed'),
        ],
        default='ACTIVE',
    )

    sensor_reading = models.ForeignKey('MaintenanceSensorReading', null=True, blank=True, on_delete=models.SET_NULL)
    odometer_at_alert = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    acknowledged_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='maintenance_alerts_acknowledged'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='maintenance_alerts_resolved'
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_maintenancealert'
        app_label = 'fleet_predictive'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'status', 'priority', 'created_at']),
        ]


class MaintenanceWorkOrderTemplate(models.Model):
    class Frequency(models.TextChoices):
        DAILY = 'DAILY', 'Daily'
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        SEMI_ANNUAL = 'SEMI_ANNUAL', 'Semi-Annual'
        ANNUAL = 'ANNUAL', 'Annual'
        ODOMETER_BASED = 'ODOMETER_BASED', 'Odometer-Based'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='maintenance_work_order_templates')
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    vehicle_type = models.CharField(max_length=40, blank=True)
    make_model = models.CharField(max_length=120, blank=True)

    frequency = models.CharField(
        max_length=16,
        choices=[
            ('DAILY', 'Daily'),
            ('WEEKLY', 'Weekly'),
            ('MONTHLY', 'Monthly'),
            ('QUARTERLY', 'Quarterly'),
            ('SEMI_ANNUAL', 'Semi-Annual'),
            ('ANNUAL', 'Annual'),
            ('ODOMETER_BASED', 'Odometer-Based'),
        ],
    )
    frequency_value = models.PositiveIntegerField(default=1)
    odometer_interval_km = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)

    category = models.CharField(
        max_length=16,
        choices=[
            ('SERVICE', 'Routine service'),
            ('REPAIR', 'Repair'),
            ('TYRE', 'Tyres'),
            ('ENGINE', 'Engine'),
            ('BRAKES', 'Brakes'),
            ('ELECTRICAL', 'Electrical'),
            ('OTHER', 'Other'),
        ],
        default='SERVICE',
    )
    description_template = models.TextField()
    checklist = models.JSONField(default=list)
    estimated_duration_hours = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal('1.0'))
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    default_workshop = models.CharField(max_length=180, blank=True)

    parts = models.JSONField(default=list)

    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='work_order_templates_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_maintenanceworkordertemplate'
        app_label = 'fleet_predictive'
        indexes = [
            models.Index(fields=['tenant', 'vehicle_type', 'is_active']),
            models.Index(fields=['tenant', 'frequency', 'is_active']),
        ]
