import uuid
from decimal import Decimal

from django.db import models

from accounts.models import User
from documents.models import Document
from tenants.models import Branch, Tenant, default_branch_for

# =============================================================================
# VEHICLE DOCUMENTS
# =============================================================================


class FleetVehicleDocument(models.Model):
    class Kind(models.TextChoices):
        PUC = 'PUC', 'PUC certificate'
        INSURANCE = 'INSURANCE', 'Insurance'
        REGISTRATION = 'REGISTRATION', 'Registration certificate'
        PERMIT = 'PERMIT', 'Permit'
        FITNESS = 'FITNESS', 'Fitness certificate'
        TAX = 'TAX', 'Road tax'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_vehicle_documents')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_vehicle_documents'
    )
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='documents')
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name='fleet_vehicle_records')
    kind = models.CharField(max_length=20, choices=Kind.choices)
    document_number = models.CharField(max_length=100, blank=True)
    issued_on = models.DateField(null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='uploaded_vehicle_documents'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetvehicledocument'
        app_label = 'fleet_compliance'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'kind']),
            models.Index(fields=['tenant', 'expires_on']),
            models.Index(fields=['tenant', 'branch', 'vehicle']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the vehicle document.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


# =============================================================================
# DOCUMENT LIFECYCLE MANAGEMENT
# =============================================================================


class VehicleDocumentReminder(models.Model):
    class ReminderType(models.TextChoices):
        EXPIRY_90 = 'EXPIRY_90', '90 days before expiry'
        EXPIRY_60 = 'EXPIRY_60', '60 days before expiry'
        EXPIRY_30 = 'EXPIRY_30', '30 days before expiry'
        EXPIRY_15 = 'EXPIRY_15', '15 days before expiry'
        EXPIRY_7 = 'EXPIRY_7', '7 days before expiry'
        EXPIRY_1 = 'EXPIRY_1', '1 day before expiry'
        EXPIRED = 'EXPIRED', 'Already expired'
        RENEWAL_DUE = 'RENEWAL_DUE', 'Renewal due'

    class Channel(models.TextChoices):
        EMAIL = 'EMAIL', 'Email'
        SMS = 'SMS', 'SMS'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        IN_APP = 'IN_APP', 'In-App Notification'
        PUSH = 'PUSH', 'Push Notification'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        SENT = 'SENT', 'Sent'
        DELIVERED = 'DELIVERED', 'Delivered'
        FAILED = 'FAILED', 'Failed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='vehicle_document_reminders')
    vehicle_document = models.ForeignKey('FleetVehicleDocument', on_delete=models.CASCADE, related_name='reminders')
    reminder_type = models.CharField(max_length=16, choices=ReminderType.choices)
    channel = models.CharField(max_length=12, choices=Channel.choices, default=Channel.IN_APP)
    recipient_user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='vehicle_doc_reminders'
    )
    scheduled_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    error_message = models.TextField(blank=True)
    retry_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_vehicledocumentreminder'
        app_label = 'fleet_compliance'
        indexes = [
            models.Index(fields=['tenant', 'status', 'scheduled_at']),
            models.Index(fields=['tenant', 'vehicle_document', 'reminder_type']),
        ]


class VehicleDocumentRenewal(models.Model):
    """Track document renewal workflow."""

    class Status(models.TextChoices):
        INITIATED = 'INITIATED', 'Renewal Initiated'
        DOCUMENTS_SUBMITTED = 'DOCUMENTS_SUBMITTED', 'Documents Submitted'
        UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review by Authority'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        ISSUED = 'ISSUED', 'New Document Issued'
        COMPLETED = 'COMPLETED', 'Renewal Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class DocumentType(models.TextChoices):
        PERMIT = 'PERMIT', 'Permit'
        FITNESS = 'FITNESS', 'Fitness Certificate'
        INSURANCE = 'INSURANCE', 'Insurance'
        PUC = 'PUC', 'PUC Certificate'
        REGISTRATION = 'REGISTRATION', 'Registration Certificate'
        TAX = 'TAX', 'Road Tax'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='vehicle_document_renewals')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='document_renewals'
    )
    document_type = models.CharField(max_length=16, choices=DocumentType.choices)
    old_document = models.ForeignKey(
        'fleet_compliance.FleetVehicleDocument',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='renewals',
    )

    # Renewal workflow
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.INITIATED)
    initiated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='renewals_initiated')
    initiated_at = models.DateTimeField(auto_now_add=True)

    # Document submission
    documents_submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_documents = models.JSONField(default=list)  # List of document IDs

    # Authority review
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='renewals_reviewed'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)

    # Approval
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='renewals_approved'
    )

    # New document
    new_document = models.ForeignKey(
        'fleet_compliance.FleetVehicleDocument',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='renewal_created',
    )
    issued_at = models.DateTimeField(null=True, blank=True)

    # Completion
    completed_at = models.DateTimeField(null=True, blank=True)

    # Cost tracking
    renewal_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    cost_breakdown = models.JSONField(default=dict)

    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_vehicledocumentrenewal'
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'document_type', 'status']),
            models.Index(fields=['tenant', 'initiated_at']),
        ]


class VehicleDocumentCompliance(models.Model):
    class ComplianceStatus(models.TextChoices):
        COMPLIANT = 'COMPLIANT', 'Fully Compliant'
        EXPIRING_SOON = 'EXPIRING_SOON', 'Expiring Soon (30 days)'
        EXPIRED = 'EXPIRED', 'One or More Expired'
        MISSING = 'MISSING', 'Missing Required Documents'
        PENDING_RENEWAL = 'PENDING_RENEWAL', 'Renewal in Progress'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='vehicle_document_compliance')
    vehicle = models.OneToOneField(
        'fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='document_compliance'
    )

    compliance_status = models.CharField(
        max_length=16, choices=ComplianceStatus.choices, default=ComplianceStatus.COMPLIANT
    )

    total_required = models.PositiveIntegerField(default=0)
    total_valid = models.PositiveIntegerField(default=0)
    total_expiring_30 = models.PositiveIntegerField(default=0)
    total_expired = models.PositiveIntegerField(default=0)
    total_missing = models.PositiveIntegerField(default=0)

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

    active_renewals = models.PositiveIntegerField(default=0)

    last_calculated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_vehicledocumentcompliance'
        app_label = 'fleet_compliance'
        indexes = [
            models.Index(fields=['tenant', 'compliance_status']),
        ]


# =============================================================================
# AIS-140 COMPLIANCE
# =============================================================================


class AIS140Device(models.Model):
    class DeviceType(models.TextChoices):
        AIS140 = 'AIS140', 'AIS-140 Compliant Device'
        AIS140_IRNSS = 'AIS140_IRNSS', 'AIS-140 with IRNSS (NavIC)'
        OTHER = 'OTHER', 'Other GPS Device'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'
        MAINTENANCE = 'MAINTENANCE', 'Under Maintenance'
        NON_COMPLIANT = 'NON_COMPLIANT', 'Non-Compliant'
        EXPIRED_CERT = 'EXPIRED_CERT', 'Certificate Expired'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ais140_devices')
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='ais140_devices')

    device_imei = models.CharField(max_length=20, unique=True)
    device_type = models.CharField(max_length=16, choices=DeviceType.choices, default=DeviceType.AIS140_IRNSS)
    manufacturer = models.CharField(max_length=120, blank=True)
    model = models.CharField(max_length=80, blank=True)
    firmware_version = models.CharField(max_length=40, blank=True)

    certificate_number = models.CharField(max_length=64, blank=True)
    certificate_issued_at = models.DateField(null=True, blank=True)
    certificate_expires_at = models.DateField(null=True, blank=True)

    irnss_enabled = models.BooleanField(default=True)
    gps_enabled = models.BooleanField(default=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    last_heartbeat_at = models.DateTimeField(null=True, blank=True)
    last_location_at = models.DateTimeField(null=True, blank=True)

    heartbeat_interval_seconds = models.PositiveIntegerField(default=60)
    panic_button_enabled = models.BooleanField(default=True)
    geo_fencing_enabled = models.BooleanField(default=False)

    installed_at = models.DateTimeField(null=True, blank=True)
    installed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_devices_installed'
    )
    installation_notes = models.TextField(blank=True)

    certificate_document = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_certificates'
    )

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_devices_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_ais140device'
        app_label = 'fleet_compliance'
        constraints = [models.UniqueConstraint(fields=['tenant', 'device_imei'], name='uniq_ais140_device_imei')]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'certificate_expires_at']),
            models.Index(fields=['tenant', 'status', 'last_heartbeat_at']),
        ]


class AIS140Alert(models.Model):
    class AlertType(models.TextChoices):
        EMERGENCY = 'EMERGENCY', 'Emergency/Panic Button'
        SPEED_VIOLATION = 'SPEED_VIOLATION', 'Speed Violation'
        GEOFENCE_BREACH = 'GEOFENCE_BREACH', 'Geofence Breach'
        DEVICE_OFFLINE = 'DEVICE_OFFLINE', 'Device Offline/No Heartbeat'
        CERTIFICATE_EXPIRY = 'CERTIFICATE_EXPIRY', 'Certificate Expiring/Expired'
        ROUTE_DEVIATION = 'ROUTE_DEVIATION', 'Route Deviation'
        IGNITION_TAMPER = 'IGNITION_TAMPER', 'Ignition Tamper'
        POWER_LOSS = 'POWER_LOSS', 'Power Loss/Disconnect'
        GPS_JAMMING = 'GPS_JAMMING', 'GPS Jamming Detected'
        TAMPER = 'TAMPER', 'Device Tamper'
        OTHER = 'OTHER', 'Other'

    class Severity(models.TextChoices):
        LOW = 'LOW', 'Low'
        MEDIUM = 'MEDIUM', 'Medium'
        HIGH = 'HIGH', 'High'
        CRITICAL = 'CRITICAL', 'Critical'

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged'
        INVESTIGATING = 'INVESTIGATING', 'Investigating'
        RESOLVED = 'RESOLVED', 'Resolved'
        FALSE_ALARM = 'FALSE_ALARM', 'False Alarm'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ais140_alerts')
    device = models.ForeignKey('AIS140Device', on_delete=models.CASCADE, related_name='alerts')
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='ais140_alerts')

    alert_type = models.CharField(max_length=24, choices=AlertType.choices)
    severity = models.CharField(max_length=12, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    occurred_at = models.DateTimeField()

    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    speed_kmh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    heading_degrees = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_alerts'
    )
    speed_limit_kmh = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    acknowledged_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_alerts_acknowledged'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_alerts_resolved'
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)
    resolution_action = models.CharField(max_length=50, blank=True)

    escalated = models.BooleanField(default=False)
    escalated_at = models.DateTimeField(null=True, blank=True)
    escalated_to = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_alerts_escalated'
    )

    raw_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_ais140alert'
        app_label = 'fleet_compliance'
        indexes = [
            models.Index(fields=['tenant', 'device', 'status', 'occurred_at']),
            models.Index(fields=['tenant', 'vehicle', 'status', 'occurred_at']),
            models.Index(fields=['tenant', 'alert_type', 'severity', 'status']),
            models.Index(fields=['tenant', 'status', 'occurred_at']),
        ]


class AIS140Certificate(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        EXPIRING = 'EXPIRING', 'Expiring Soon'
        EXPIRED = 'EXPIRED', 'Expired'
        REVOKED = 'REVOKED', 'Revoked'
        PENDING = 'PENDING', 'Pending Issuance'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ais140_certificates')
    device = models.OneToOneField('AIS140Device', on_delete=models.CASCADE, related_name='certificate')

    certificate_number = models.CharField(max_length=64, unique=True)
    issuing_authority = models.CharField(max_length=180)
    issued_at = models.DateField()
    expires_at = models.DateField()

    device_imei = models.CharField(max_length=20)
    device_type = models.CharField(max_length=16)
    firmware_version = models.CharField(max_length=40)

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    certificate_file = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_certificate_files'
    )

    renewal_initiated = models.BooleanField(default=False)
    renewal_initiated_at = models.DateTimeField(null=True, blank=True)
    renewal_notes = models.TextField(blank=True)

    issued_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_certificates_issued'
    )
    verified_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_certificates_verified'
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_ais140certificate'
        app_label = 'fleet_compliance'
        indexes = [
            models.Index(fields=['tenant', 'device', 'status']),
            models.Index(fields=['tenant', 'expires_at', 'status']),
        ]


class AIS140ComplianceReport(models.Model):
    """Periodic AIS-140 compliance report for regulatory submission."""

    class ReportType(models.TextChoices):
        DAILY = 'DAILY', 'Daily'
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        ANNUAL = 'ANNUAL', 'Annual'
        ADHOC = 'ADHOC', 'Ad-hoc'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        GENERATED = 'GENERATED', 'Generated'
        SUBMITTED = 'SUBMITTED', 'Submitted to Authority'
        ACCEPTED = 'ACCEPTED', 'Accepted by Authority'
        REJECTED = 'REJECTED', 'Rejected'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='ais140_compliance_reports')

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
    compliant_devices = models.PositiveIntegerField(default=0)
    total_heartbeats = models.PositiveIntegerField(default=0)
    missed_heartbeats = models.PositiveIntegerField(default=0)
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
    compliance_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    compliance_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    report_file = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_report_files'
    )

    generated_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_reports_generated'
    )
    generated_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_reports_submitted'
    )
    submitted_to = models.CharField(max_length=120, blank=True)  # e.g., "Ministry of Road Transport"
    acknowledgment_number = models.CharField(max_length=64, blank=True)
    authority_reference = models.CharField(max_length=100, blank=True)
    reviewed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ais140_reports_reviewed'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_ais140compliancereport'
        constraints = [models.UniqueConstraint(fields=['tenant', 'report_number'], name='uniq_ais140_report_number')]
        indexes = [
            models.Index(fields=['tenant', 'period_start', 'period_end']),
            models.Index(fields=['tenant', 'status']),
        ]


# =============================================================================
# E-WAY BILL & E-INVOICE (Compliance Views - see compliance_views.py)
# =============================================================================
# These are in compliance_views.py - EWayBillMonitorView, EinvoiceStatusView, GSTR2BMatchView,
# VehicleComplianceView, DriverComplianceView
