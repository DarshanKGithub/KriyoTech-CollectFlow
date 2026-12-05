import uuid
from decimal import Decimal

from django.db import models

from accounts.models import User
from documents.models import Document
from tenants.models import Tenant

# =============================================================================
# COLD-CHAIN MONITORING
# =============================================================================


class ColdChainDevice(models.Model):
    class DeviceType(models.TextChoices):
        DATA_LOGGER = 'DATA_LOGGER', 'Data Logger (USB/Bluetooth)'
        GSM_GPS = 'GSM_GPS', 'GSM + GPS Real-time Tracker'
        LORA = 'LORA', 'LoRaWAN Long-range Sensor'
        NB_IOT = 'NB_IOT', 'NB-IoT Cellular Sensor'
        RFID = 'RFID', 'RFID Temperature Tag'
        WIRED = 'WIRED', 'Wired Probe'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active & Reporting'
        INACTIVE = 'INACTIVE', 'Inactive'
        LOW_BATTERY = 'LOW_BATTERY', 'Low Battery'
        NO_SIGNAL = 'NO_SIGNAL', 'No Signal'
        MAINTENANCE = 'MAINTENANCE', 'Under Maintenance'
        CALIBRATION_DUE = 'CALIBRATION_DUE', 'Calibration Due'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='cold_chain_devices')
    device_id = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    device_type = models.CharField(max_length=16, choices=DeviceType.choices)

    temperature_min = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('-40.00'))
    temperature_max = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('85.00'))
    humidity_min = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    humidity_max = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('100.00'))
    accuracy_temperature = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('0.50'))
    accuracy_humidity = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('3.00'))

    last_calibrated_at = models.DateTimeField(null=True, blank=True)
    calibration_due_at = models.DateTimeField(null=True, blank=True)
    calibration_certificate = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.SET_NULL, related_name='cold_chain_calibrations'
    )

    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='cold_chain_devices',
    )
    container = models.CharField(max_length=80, blank=True)

    status = models.CharField(
        max_length=16,
        choices=[
            ('ACTIVE', 'Active & Reporting'),
            ('INACTIVE', 'Inactive'),
            ('LOW_BATTERY', 'Low Battery'),
            ('NO_SIGNAL', 'No Signal'),
            ('MAINTENANCE', 'Under Maintenance'),
            ('CALIBRATION_DUE', 'Calibration Due'),
        ],
        default='ACTIVE',
    )
    battery_level = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    firmware_version = models.CharField(max_length=40, blank=True)

    sampling_interval_seconds = models.PositiveIntegerField(default=300)
    upload_interval_seconds = models.PositiveIntegerField(default=900)
    alert_recipients = models.JSONField(default=list)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cold_chain_devices_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_coldchaindevice'
        app_label = 'fleet_cold_chain'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'status', 'last_seen_at']),
        ]


class ColdChainShipment(models.Model):
    class CommodityCategory(models.TextChoices):
        PHARMACEUTICAL = 'PHARMACEUTICAL', 'Pharmaceuticals/Vaccines'
        FROZEN_FOOD = 'FROZEN_FOOD', 'Frozen Food (-18°C or below)'
        CHILLED_FOOD = 'CHILLED_FOOD', 'Chilled Food (0-4°C)'
        DAIRY = 'DAIRY', 'Dairy Products'
        MEAT_POULTRY = 'MEAT_POULTRY', 'Meat & Poultry'
        SEAFOOD = 'SEAFOOD', 'Seafood'
        FRUITS_VEGETABLES = 'FRUITS_VEGETABLES', 'Fruits & Vegetables'
        FLOWERS = 'FLOWERS', 'Flowers/Plants'
        CHEMICALS = 'CHEMICALS', 'Temperature-sensitive Chemicals'
        BIOTECH = 'BIOTECH', 'Biotech/Lab Samples'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        PLANNED = 'PLANNED', 'Planned'
        LOADED = 'LOADED', 'Loaded & Monitoring'
        IN_TRANSIT = 'IN_TRANSIT', 'In Transit'
        ARRIVED = 'ARRIVED', 'Arrived at Destination'
        DELIVERED = 'DELIVERED', 'Delivered & Verified'
        EXCURSION = 'EXCURSION', 'Temperature Excursion Detected'
        COMPLETED = 'COMPLETED', 'Completed Successfully'
        REJECTED = 'REJECTED', 'Rejected due to Excursion'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='cold_chain_shipments')
    shipment_number = models.CharField(max_length=32)

    trip = models.OneToOneField(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.PROTECT, related_name='cold_chain_shipment'
    )

    commodity_category = models.CharField(max_length=20, choices=CommodityCategory.choices)
    commodity_name = models.CharField(max_length=180)
    commodity_description = models.TextField(blank=True)
    batch_number = models.CharField(max_length=80, blank=True)
    lot_number = models.CharField(max_length=80, blank=True)

    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=32)
    packaging_type = models.CharField(max_length=80, blank=True)

    temp_min_required = models.DecimalField(max_digits=6, decimal_places=2)
    temp_max_required = models.DecimalField(max_digits=6, decimal_places=2)
    humidity_min_required = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    humidity_max_required = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    max_excursion_duration_minutes = models.PositiveIntegerField(default=30)
    max_excursion_temp_deviation = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('2.00'))

    origin = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination = models.CharField(max_length=180)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    loaded_at = models.DateTimeField(null=True, blank=True)
    departed_at = models.DateTimeField(null=True, blank=True)
    eta_at_destination = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    device = models.ForeignKey(
        'ColdChainDevice', null=True, blank=True, on_delete=models.SET_NULL, related_name='shipments'
    )

    status = models.CharField(
        max_length=16,
        choices=[
            ('PLANNED', 'Planned'),
            ('LOADED', 'Loaded & Monitoring'),
            ('IN_TRANSIT', 'In Transit'),
            ('ARRIVED', 'Arrived at Destination'),
            ('DELIVERED', 'Delivered & Verified'),
            ('EXCURSION', 'Temperature Excursion Detected'),
            ('COMPLETED', 'Completed Successfully'),
            ('REJECTED', 'Rejected due to Excursion'),
            ('CANCELLED', 'Cancelled'),
        ],
        default='PLANNED',
    )

    has_excursion = models.BooleanField(default=False)
    excursion_count = models.PositiveIntegerField(default=0)
    total_excursion_duration_minutes = models.PositiveIntegerField(default=0)
    max_temp_recorded = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    min_temp_recorded = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    is_compliant = models.BooleanField(default=True)
    compliance_report = models.ForeignKey(
        'documents.Document',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='cold_chain_compliance_reports',
    )
    compliance_generated_at = models.DateTimeField(null=True, blank=True)

    documents = models.JSONField(default=list)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cold_chain_shipments_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_coldchainshipment'
        app_label = 'fleet_cold_chain'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'shipment_number'], name='uniq_cold_chain_shipment_number')
        ]
        indexes = [
            models.Index(fields=['tenant', 'status', 'departed_at']),
            models.Index(fields=['tenant', 'trip']),
            models.Index(fields=['tenant', 'device', 'status']),
            models.Index(fields=['tenant', 'commodity_category']),
        ]


class ColdChainTemperatureReading(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='cold_chain_temperature_readings')
    shipment = models.ForeignKey('ColdChainShipment', on_delete=models.CASCADE, related_name='temperature_readings')
    device = models.ForeignKey('ColdChainDevice', on_delete=models.CASCADE, related_name='temperature_readings')

    temperature_celsius = models.DecimalField(max_digits=6, decimal_places=2)
    humidity_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    altitude_meters = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    is_excursion = models.BooleanField(default=False)
    excursion_type = models.CharField(
        max_length=20,
        choices=[
            ('TEMP_HIGH', 'Temperature Above Max'),
            ('TEMP_LOW', 'Temperature Below Min'),
            ('HUMIDITY_HIGH', 'Humidity Above Max'),
            ('HUMIDITY_LOW', 'Humidity Below Min'),
        ],
        blank=True,
    )
    excursion_duration_minutes = models.PositiveIntegerField(default=0)

    battery_level = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    signal_strength = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    recorded_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_coldchaintemperaturereading'
        app_label = 'fleet_cold_chain'
        indexes = [
            models.Index(fields=['tenant', 'shipment', 'recorded_at']),
            models.Index(fields=['tenant', 'device', 'recorded_at']),
            models.Index(fields=['tenant', 'is_excursion', 'recorded_at']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'shipment', 'device', 'recorded_at'], name='uniq_cold_chain_reading'
            ),
        ]


class ColdChainExcursion(models.Model):
    class Severity(models.TextChoices):
        MINOR = 'MINOR', 'Minor (Brief, Small Deviation)'
        MAJOR = 'MAJOR', 'Major (Extended or Large Deviation)'
        CRITICAL = 'CRITICAL', 'Critical (Product Safety Risk)'

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open - Under Investigation'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged'
        INVESTIGATING = 'INVESTIGATING', 'Investigating Root Cause'
        RESOLVED = 'RESOLVED', 'Resolved - Corrective Action Taken'
        PRODUCT_QUARANTINED = 'PRODUCT_QUARANTINED', 'Product Quarantined'
        PRODUCT_REJECTED = 'PRODUCT_REJECTED', 'Product Rejected/Destroyed'
        CLOSED = 'CLOSED', 'Closed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='cold_chain_excursions')
    shipment = models.ForeignKey('ColdChainShipment', on_delete=models.CASCADE, related_name='excursions')
    device = models.ForeignKey('ColdChainDevice', on_delete=models.CASCADE, related_name='excursions')

    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(default=0)

    temp_at_start = models.DecimalField(max_digits=6, decimal_places=2)
    temp_at_end = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    max_temp_during = models.DecimalField(max_digits=6, decimal_places=2)
    min_temp_during = models.DecimalField(max_digits=6, decimal_places=2)
    temp_deviation_max = models.DecimalField(max_digits=5, decimal_places=2)

    humidity_at_start = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    humidity_at_end = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    max_humidity_during = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    min_humidity_during = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    severity = models.CharField(
        max_length=12,
        choices=[
            ('MINOR', 'Minor (Brief, Small Deviation)'),
            ('MAJOR', 'Major (Extended or Large Deviation)'),
            ('CRITICAL', 'Critical (Product Safety Risk)'),
        ],
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('OPEN', 'Open - Under Investigation'),
            ('ACKNOWLEDGED', 'Acknowledged'),
            ('INVESTIGATING', 'Investigating Root Cause'),
            ('RESOLVED', 'Resolved - Corrective Action Taken'),
            ('PRODUCT_QUARANTINED', 'Product Quarantined'),
            ('PRODUCT_REJECTED', 'Product Rejected/Destroyed'),
            ('CLOSED', 'Closed'),
        ],
        default='OPEN',
    )

    affected_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal('0.00'))
    estimated_loss_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    product_disposition = models.CharField(
        max_length=40,
        choices=[
            ('RELEASE', 'Release - No Impact'),
            ('QUARANTINE', 'Quarantine for Testing'),
            ('REWORK', 'Rework/Reprocess'),
            ('REJECT', 'Reject/Destroy'),
            ('RETURN', 'Return to Sender'),
            ('PENDING', 'Pending Assessment'),
        ],
        default='PENDING',
    )

    root_cause = models.TextField(blank=True)
    root_cause_category = models.CharField(
        max_length=40,
        choices=[
            ('DEVICE_FAILURE', 'Device/Sensor Failure'),
            ('POWER_LOSS', 'Power Loss / Battery Dead'),
            ('DOOR_OPEN', 'Door Left Open / Seal Failure'),
            ('REFRIGERATION_FAILURE', 'Refrigeration Unit Failure'),
            ('LOADING_ERROR', 'Incorrect Loading / Pre-cooling'),
            ('AMBIENT_EXTREME', 'Extreme Ambient Conditions'),
            ('HANDLING_ERROR', 'Improper Handling'),
            ('UNKNOWN', 'Unknown'),
        ],
        blank=True,
    )

    corrective_action = models.TextField(blank=True)
    preventive_action = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cold_chain_excursions_resolved'
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    photos = models.JSONField(default=list)
    documents = models.JSONField(default=list)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_coldchainexcursion'
        app_label = 'fleet_cold_chain'
        indexes = [
            models.Index(fields=['tenant', 'shipment', 'status']),
            models.Index(fields=['tenant', 'device', 'started_at']),
            models.Index(fields=['tenant', 'severity', 'status']),
        ]


class ColdChainComplianceReport(models.Model):
    class ReportType(models.TextChoices):
        TRANSIT = 'TRANSIT', 'Transit Temperature Report'
        DELIVERY = 'DELIVERY', 'Delivery Compliance Certificate'
        EXCURSION = 'EXCURSION', 'Excursion Investigation Report'
        PERIODIC = 'PERIODIC', 'Periodic Compliance Summary'
        REGULATORY = 'REGULATORY', 'Regulatory Submission (CDSCO/FDA/EMA)'

    class Standard(models.TextChoices):
        GDP = 'GDP', 'Good Distribution Practice (EU GDP)'
        GMP = 'GMP', 'Good Manufacturing Practice'
        WHO = 'WHO', 'WHO TRS 961 / Annex 9'
        FDA = 'FDA', 'FDA 21 CFR Part 11'
        CDSCO = 'CDSCO', 'CDSCO (India)'
        CUSTOM = 'CUSTOM', 'Custom Standard'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='cold_chain_compliance_reports')
    report_number = models.CharField(max_length=32)
    report_type = models.CharField(
        max_length=16,
        choices=[
            ('TRANSIT', 'Transit Temperature Report'),
            ('DELIVERY', 'Delivery Compliance Certificate'),
            ('EXCURSION', 'Excursion Investigation Report'),
            ('PERIODIC', 'Periodic Compliance Summary'),
            ('REGULATORY', 'Regulatory Submission (CDSCO/FDA/EMA)'),
        ],
    )
    standard = models.CharField(
        max_length=16,
        choices=[
            ('GDP', 'Good Distribution Practice (EU GDP)'),
            ('GMP', 'Good Manufacturing Practice'),
            ('WHO', 'WHO TRS 961 / Annex 9'),
            ('FDA', 'FDA 21 CFR Part 11'),
            ('CDSCO', 'CDSCO (India)'),
            ('CUSTOM', 'Custom Standard'),
        ],
        default='GDP',
    )

    shipment = models.ForeignKey('ColdChainShipment', on_delete=models.CASCADE, related_name='compliance_reports')

    period_start = models.DateTimeField()
    period_end = models.DateTimeField()

    total_readings = models.PositiveIntegerField(default=0)
    compliant_readings = models.PositiveIntegerField(default=0)
    excursion_readings = models.PositiveIntegerField(default=0)
    compliance_percentage = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('100.00'))

    avg_temperature = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    min_temperature = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    max_temperature = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    avg_humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    min_humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    max_humidity = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    total_excursions = models.PositiveIntegerField(default=0)
    total_excursion_duration_minutes = models.PositiveIntegerField(default=0)
    max_excursion_deviation = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    is_compliant = models.BooleanField(default=True)
    non_compliance_reasons = models.JSONField(default=list)

    signed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cold_chain_reports_signed'
    )
    signed_at = models.DateTimeField(null=True, blank=True)
    signature_hash = models.CharField(max_length=128, blank=True)

    pdf_document = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='cold_chain_report_pdfs'
    )

    generated_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cold_chain_reports_generated'
    )
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_coldchaincompliancereport'
        app_label = 'fleet_cold_chain'
        indexes = [
            models.Index(fields=['tenant', 'shipment', 'report_type']),
            models.Index(fields=['tenant', 'is_compliant']),
        ]
