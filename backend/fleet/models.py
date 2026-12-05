import uuid
from decimal import Decimal

from django.db import models
from django.utils import timezone

from accounts.models import User
from documents.models import Document
from tenants.models import Branch, Tenant, default_branch_for


class FleetCustomer(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_customers')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_customers')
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
        indexes = [models.Index(fields=['tenant', 'status', 'name']), models.Index(fields=['tenant', 'branch', 'name'])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the customer.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class CustomerScoreCard(models.Model):
    """Customer performance scorecard with OTD, POD turnaround, claims, detention, accuracy metrics."""

    class Rating(models.TextChoices):
        AAA = 'AAA', 'Excellent (90-100)'
        AA = 'AA', 'Very Good (80-89)'
        A = 'A', 'Good (70-79)'
        BBB = 'BBB', 'Average (60-69)'
        BB = 'BB', 'Below Average (50-59)'
        B = 'B', 'Poor (40-49)'
        C = 'C', 'Critical (<40)'

    class Period(models.TextChoices):
        DAILY = 'DAILY', 'Daily'
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        YEARLY = 'YEARLY', 'Yearly'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='customer_scorecards')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='customer_scorecards'
    )
    customer = models.ForeignKey(FleetCustomer, on_delete=models.CASCADE, related_name='scorecards')
    period = models.CharField(max_length=12, choices=Period.choices, default=Period.MONTHLY)
    period_start = models.DateField()
    period_end = models.DateField()

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the scorecard.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)

    # On-Time Delivery metrics
    total_orders = models.PositiveIntegerField(default=0)
    on_time_deliveries = models.PositiveIntegerField(default=0)
    late_deliveries = models.PositiveIntegerField(default=0)
    on_time_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # POD Turnaround metrics
    total_deliveries = models.PositiveIntegerField(default=0)
    pod_received_count = models.PositiveIntegerField(default=0)
    pod_turnaround_avg_hours = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    pod_on_time_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # Claims metrics
    total_claims = models.PositiveIntegerField(default=0)
    claims_resolved = models.PositiveIntegerField(default=0)
    claims_pending = models.PositiveIntegerField(default=0)
    claims_rejected = models.PositiveIntegerField(default=0)
    claims_turnaround_avg_days = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    claims_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    claims_resolved_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # Detention metrics
    total_detention_incidents = models.PositiveIntegerField(default=0)
    detention_hours_total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    detention_charges = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    detention_recovered = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    avg_detention_hours = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    # Accuracy metrics
    invoice_accuracy_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    document_accuracy_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    communication_rating = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)  # 1-5 scale

    # Composite scores
    on_time_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    pod_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    claims_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    detention_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    accuracy_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # Rating
    rating = models.CharField(max_length=4, choices=Rating.choices, default=Rating.C)

    # Calculated at
    calculated_at = models.DateTimeField(auto_now_add=True)
    calculated_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='customer_scorecards_calculated'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'customer', 'period', 'period_start'], name='uniq_customer_scorecard'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'customer', 'period_start']),
            models.Index(fields=['tenant', 'period', 'period_start']),
            models.Index(fields=['tenant', 'overall_score']),
        ]


class FleetDock(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_docks')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_docks')
    site_name = models.CharField(max_length=160)
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    parallel_capacity = models.PositiveSmallIntegerField(default=1)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'site_name', 'code'], name='uniq_fleet_dock_code'),
            models.CheckConstraint(condition=models.Q(parallel_capacity__gt=0), name='fleet_dock_capacity_positive'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'active', 'site_name']),
            models.Index(fields=['tenant', 'branch', 'site_name']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the dock.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class DockAppointment(models.Model):
    class AppointmentType(models.TextChoices):
        PICKUP = 'PICKUP', 'Pickup'
        DELIVERY = 'DELIVERY', 'Delivery'

    class Status(models.TextChoices):
        BOOKED = 'BOOKED', 'Booked'
        ARRIVED = 'ARRIVED', 'Arrived'
        LOADING = 'LOADING', 'Loading / unloading'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'
        NO_SHOW = 'NO_SHOW', 'No show'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='dock_appointments')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='dock_appointments'
    )
    dock = models.ForeignKey(FleetDock, on_delete=models.PROTECT, related_name='appointments')
    # Use string reference for TransportOrder (moved to fleet_billing)
    order = models.ForeignKey(
        'fleet_billing.TransportOrder', on_delete=models.PROTECT, related_name='dock_appointments'
    )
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
    # Use string reference for TripRevenueLine (moved to fleet_billing)
    detention_revenue = models.OneToOneField(
        'fleet_billing.TripRevenueLine',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='detention_appointment',
    )
    notes = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='dock_appointments_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F('starts_at')), name='dock_appointment_end_after_start'
            ),
            models.UniqueConstraint(fields=['tenant', 'idempotency_key'], name='uniq_dock_appointment_idempotency'),
            models.UniqueConstraint(
                fields=['tenant', 'order', 'appointment_type'],
                condition=models.Q(status__in=['BOOKED', 'ARRIVED', 'LOADING']),
                name='uniq_active_order_dock_appointment',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'status', 'starts_at']),
            models.Index(fields=['tenant', 'dock', 'starts_at', 'ends_at']),
            models.Index(fields=['tenant', 'branch', 'status']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the dock appointment.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)

    def calculate_detention_hours(self):
        """Calculate detention hours based on loading/unloading completion vs free time."""
        if not self.loading_finished_at or not self.loading_started_at:
            return Decimal('0.00')
        if not self.free_minutes_snapshot:
            return Decimal('0.00')

        total_minutes = (self.loading_finished_at - self.loading_started_at).total_seconds() / 60
        detention_minutes = max(0, total_minutes - self.free_minutes_snapshot)
        return (detention_minutes / 60).quantize(Decimal('0.01'))

    def calculate_detention_amount(self):
        """Calculate detention revenue based on rate and hours."""
        if not self.rate_snapshot:
            return Decimal('0.00')
        hours = self.calculate_detention_hours()
        return (hours * self.rate_snapshot).quantize(Decimal('0.01'))


class DetentionRule(models.Model):
    """Configurable detention rules per customer/vehicle type."""

    class ChargeType(models.TextChoices):
        PER_HOUR = 'PER_HOUR', 'Per Hour'
        PER_DAY = 'PER_DAY', 'Per Day'
        SLAB = 'SLAB', 'Slab-based'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='detention_rules')
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.CASCADE, related_name='detention_rules')
    vehicle_type = models.CharField(max_length=40, blank=True)  # Empty = all types
    charge_type = models.CharField(max_length=12, choices=ChargeType.choices, default=ChargeType.PER_HOUR)
    free_minutes = models.PositiveIntegerField(default=120)  # Default 2 hours free
    rate_per_hour = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    rate_per_day = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    # Slab rates: [{"from_hours": 0, "to_hours": 4, "rate_per_hour": 100}, ...]
    slab_rates = models.JSONField(default=list, blank=True)
    max_daily_cap = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='detention_rules_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'customer', 'vehicle_type', 'is_active']),
            models.Index(fields=['tenant', 'effective_from', 'effective_to']),
        ]


class DetentionClaim(models.Model):
    """Detention claim raised against customer for delayed loading/unloading."""

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        SUBMITTED = 'SUBMITTED', 'Submitted to Customer'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged by Customer'
        DISPUTED = 'DISPUTED', 'Disputed'
        SETTLED = 'SETTLED', 'Settled/Paid'
        REJECTED = 'REJECTED', 'Rejected'
        EXPIRED = 'EXPIRED', 'Expired'

    class ClaimType(models.TextChoices):
        DETENTION = 'DETENTION', 'Detention (Loading/Unloading)'
        DEMURRAGE = 'DEMURRAGE', 'Demurrage (Vehicle held at port/terminal)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='detention_claims')
    claim_number = models.CharField(max_length=32)
    claim_type = models.CharField(max_length=12, choices=ClaimType.choices, default=ClaimType.DETENTION)
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.PROTECT, related_name='detention_claims')
    dock_appointment = models.ForeignKey(
        'fleet.DockAppointment', on_delete=models.PROTECT, related_name='detention_claims'
    )
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.PROTECT, related_name='detention_claims')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='detention_claims'
    )

    # Detention calculation
    detention_hours = models.DecimalField(max_digits=8, decimal_places=2)
    rate_applied = models.DecimalField(max_digits=12, decimal_places=2)
    claim_amount = models.DecimalField(max_digits=18, decimal_places=2)
    free_minutes_applied = models.PositiveIntegerField()
    rule_used = models.ForeignKey(
        'fleet.DetentionRule', null=True, blank=True, on_delete=models.SET_NULL, related_name='claims'
    )

    # Supporting evidence
    evidence_photos = models.JSONField(default=list, blank=True)
    evidence_notes = models.TextField(blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='detention_claims_submitted'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='detention_claims_acknowledged'
    )
    settled_at = models.DateTimeField(null=True, blank=True)
    settled_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    settlement_reference = models.CharField(max_length=120, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='detention_claims_rejected'
    )
    rejection_reason = models.TextField(blank=True)

    # Dispute resolution
    dispute_notes = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)
    dispute_resolved_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='detention_claims_dispute_resolved'
    )

    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='detention_claims_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'claim_number'], name='uniq_detention_claim_number'),
            models.CheckConstraint(condition=models.Q(detention_hours__gte=0), name='detention_hours_nonnegative'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'customer', 'status']),
            models.Index(fields=['tenant', 'trip', 'claim_type']),
            models.Index(fields=['tenant', 'status', 'created_at']),
            models.Index(fields=['tenant', 'claim_number']),
        ]

    def calculate_claim_amount(self):
        """Calculate claim amount based on detention hours and applicable rule/rate."""
        if self.claim_type == self.ClaimType.DEMURRAGE:
            # Demurrage typically charged per day
            days = (self.detention_hours / 24).quantize(Decimal('1'), rounding='ROUND_UP')
            return (days * self.rate_applied).quantize(Decimal('0.01'))
        return (self.detention_hours * self.rate_applied).quantize(Decimal('0.01'))


class DetentionDebitNote(models.Model):
    """Debit note issued to customer for detention charges."""

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ISSUED = 'ISSUED', 'Issued'
        PAID = 'PAID', 'Paid'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='detention_debit_notes')
    debit_note_number = models.CharField(max_length=32)
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.PROTECT, related_name='detention_debit_notes')
    claim = models.OneToOneField('fleet.DetentionClaim', on_delete=models.PROTECT, related_name='debit_note')
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='detention_debit_notes_issued'
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'debit_note_number'], name='uniq_detention_debit_note_number'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'customer', 'status']),
            models.Index(fields=['tenant', 'issued_at']),
        ]


class FreightImportBatch(models.Model):
    class Status(models.TextChoices):
        REVIEW = 'REVIEW', 'Needs review'
        PARTIAL = 'PARTIAL', 'Partially reconciled'
        COMPLETED = 'COMPLETED', 'Reconciled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='freight_import_batches')
    filename = models.CharField(max_length=255)
    checksum_sha256 = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REVIEW)
    uploaded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'checksum_sha256'], name='uniq_freight_import_checksum')
        ]
        indexes = [models.Index(fields=['tenant', 'status', 'created_at'])]


class FreightImportRow(models.Model):
    class Kind(models.TextChoices):
        REVENUE = 'REVENUE', 'Freight revenue'
        EXPENSE = 'EXPENSE', 'Trip expense'

    class Status(models.TextChoices):
        NEEDS_REVIEW = 'NEEDS_REVIEW', 'Needs review'
        RECONCILED = 'RECONCILED', 'Reconciled'
        IGNORED = 'IGNORED', 'Ignored'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='freight_import_rows')
    batch = models.ForeignKey('fleet.FreightImportBatch', on_delete=models.CASCADE, related_name='rows')
    row_number = models.PositiveIntegerField()
    raw_data = models.JSONField(default=dict)
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.PROTECT, related_name='imported_freight_rows'
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, blank=True)
    category = models.CharField(max_length=20, blank=True)
    description = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    is_refund = models.BooleanField(default=False)
    quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    fuel_fill_type = models.CharField(
        max_length=10,
        choices=[('UNKNOWN', 'Fill type not recorded'), ('FULL', 'Full tank'), ('PARTIAL', 'Partial fill')],
        default='UNKNOWN',
    )
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    incurred_at = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEEDS_REVIEW)
    review_note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reconciled_at = models.DateTimeField(null=True, blank=True)
    created_revenue = models.ForeignKey(
        'fleet_billing.TripRevenueLine',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='import_source_rows',
    )
    created_expense = models.ForeignKey(
        'fleet_billing.TripExpenseLine',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='import_source_rows',
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=['tenant', 'batch', 'row_number'], name='uniq_freight_batch_row')]
        indexes = [models.Index(fields=['tenant', 'status', 'batch'])]


class FleetLogisticsDocument(models.Model):
    class Kind(models.TextChoices):
        EWAY_BILL = 'EWAY_BILL', 'E-way bill'
        CONSIGNMENT_NOTE = 'CONSIGNMENT_NOTE', 'Consignment note'
        PROOF_OF_DELIVERY = 'PROOF_OF_DELIVERY', 'Proof of delivery'

    class Status(models.TextChoices):
        EXTRACTING = 'EXTRACTING', 'Extracting'
        NEEDS_REVIEW = 'NEEDS_REVIEW', 'Needs review'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        FAILED = 'FAILED', 'Extraction failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_logistics_documents')
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name='fleet_logistics_records')
    kind = models.CharField(max_length=24, choices=Kind.choices)
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.PROTECT, related_name='logistics_documents'
    )
    transport_order = models.ForeignKey(
        'fleet_billing.TransportOrder',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='logistics_documents',
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.EXTRACTING)
    extracted_fields = models.JSONField(default=dict, blank=True)
    confidence = models.JSONField(default=dict, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    confirmed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='confirmed_fleet_documents'
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['tenant', 'status', 'kind', 'created_at'])]


class FleetExceptionCase(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_exception_cases')
    source_key = models.CharField(max_length=160)
    category = models.CharField(max_length=64)
    evidence = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16,
        default='OPEN',
        choices=[('OPEN', 'Open'), ('CONFIRMED', 'Confirmed'), ('DISMISSED', 'Dismissed'), ('RESOLVED', 'Resolved')],
    )
    owner = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='owned_fleet_exceptions'
    )
    due_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=1000, blank=True)
    public_resolution = models.CharField(max_length=1000, blank=True)
    reviewed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='reviewed_fleet_exceptions'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['tenant', 'source_key'], name='uniq_fleet_exception_source')]
        indexes = [models.Index(fields=['tenant', 'status', 'due_at'])]


class FleetReminderDelivery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_reminder_deliveries')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='fleet_reminder_deliveries')
    reminder_key = models.CharField(max_length=100)
    reminder_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'recipient', 'reminder_key', 'reminder_date'], name='uniq_fleet_reminder_delivery'
            )
        ]


class FleetFollowUp(models.Model):
    """Follow-up items for trips - missing receipts, budget variances, etc."""

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        RESOLVED = 'RESOLVED', 'Resolved'
        WAIVED = 'WAIVED', 'Waived'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_follow_ups')
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.CASCADE, related_name='follow_ups'
    )
    category = models.CharField(max_length=40)
    description = models.CharField(max_length=240)
    due_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolution_note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='fleet_followups_created'
    )
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='fleet_followups_resolved'
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['tenant', 'status', 'due_at'])]


class TDSConfig(models.Model):
    """TDS configuration per tenant."""

    class TDSSection(models.TextChoices):
        SEC_194C = '194C', 'Section 194C - Contractor/Sub-contractor'
        SEC_194J = '194J', 'Section 194J - Professional/Technical Services'
        SEC_194I = '194I', 'Section 194I - Rent'
        SEC_194H = '194H', 'Section 194H - Commission/Brokerage'
        SEC_194IB = '194IB', 'Section 194IB - Rent (Individual/HUF)'
        SEC_194IA = '194IA', 'Section 194IA - Immovable Property'
        SEC_194O = '194O', 'Section 194O - E-commerce'
        SEC_194Q = '194Q', 'Section 194Q - Purchase of Goods'
        SEC_206AA = '206AA', 'Section 206AA - No PAN (Higher Rate)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name='tds_config')

    # Section 194C - Contractor payments (most relevant for transporters)
    sec_194c_enabled = models.BooleanField(default=True)
    sec_194c_threshold = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('30000')
    )  # Single payment
    sec_194c_aggregate_threshold = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('100000')
    )  # Aggregate in FY
    sec_194c_rate_individual = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('1.00')
    )  # 1% for individual/HUF
    sec_194c_rate_company = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('2.00')
    )  # 2% for others
    sec_194c_rate_transporter = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('1.00')
    )  # 1% for transporters (goods carriage)

    # Section 194J - Professional services
    sec_194j_enabled = models.BooleanField(default=True)
    sec_194j_threshold = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('30000'))
    sec_194j_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('10.00'))  # 10%

    # Default PAN for vendor without PAN (Section 206AA)
    default_no_pan_rate_multiplier = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('2.00')
    )  # 2x rate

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
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='tds_configs_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant']),
        ]


class VendorTDSProfile(models.Model):
    """Vendor-specific TDS profile for payment processing."""

    class VendorType(models.TextChoices):
        INDIVIDUAL = 'INDIVIDUAL', 'Individual/Proprietorship'
        HUF = 'HUF', 'Hindu Undivided Family'
        PARTNERSHIP = 'PARTNERSHIP', 'Partnership Firm'
        LLP = 'LLP', 'Limited Liability Partnership'
        COMPANY = 'COMPANY', 'Company (Private/Public)'
        TRUST = 'TRUST', 'Trust/Society'
        GOVERNMENT = 'GOVERNMENT', 'Government Entity'
        OTHER = 'OTHER', 'Other'

    class PANStatus(models.TextChoices):
        VALID = 'VALID', 'Valid PAN'
        INVALID = 'INVALID', 'Invalid PAN'
        NOT_PROVIDED = 'NOT_PROVIDED', 'PAN Not Provided'
        APPLIED_FOR = 'APPLIED_FOR', 'Applied For PAN'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='vendor_tds_profiles')
    vendor = models.ForeignKey('vendors.Vendor', on_delete=models.CASCADE, related_name='tds_profile')

    vendor_type = models.CharField(max_length=16, choices=VendorType.choices, default=VendorType.INDIVIDUAL)
    pan_number = models.CharField(max_length=10, blank=True)
    pan_status = models.CharField(max_length=16, choices=PANStatus.choices, default=PANStatus.NOT_PROVIDED)
    pan_verified_at = models.DateTimeField(null=True, blank=True)

    # TDS Section applicable
    default_tds_section = models.CharField(
        max_length=8, choices=TDSConfig.TDSSection.choices, default=TDSConfig.TDSSection.SEC_194C
    )

    # Custom rates (override defaults)
    custom_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  # Override default rate
    is_lower_deduction = models.BooleanField(default=False)  # Lower deduction certificate
    lower_deduction_cert_number = models.CharField(max_length=64, blank=True)
    lower_deduction_valid_till = models.DateField(null=True, blank=True)

    # Transporter specific
    is_transporter = models.BooleanField(default=False)
    transporter_category = models.CharField(
        max_length=20,
        choices=[
            ('GOODS_CARRIAGE', 'Goods Carriage'),
            ('PASSENGER', 'Passenger Transport'),
        ],
        blank=True,
    )

    # Compliance
    is_blacklisted = models.BooleanField(default=False)
    blacklist_reason = models.TextField(blank=True)

    # TDS Certificate tracking
    last_certificate_issued = models.DateField(null=True, blank=True)
    certificates_issued_fy = models.PositiveIntegerField(default=0)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='vendor_tds_profiles_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['tenant', 'vendor'], name='uniq_vendor_tds_profile')]
        indexes = [
            models.Index(fields=['tenant', 'pan_status']),
            models.Index(fields=['tenant', 'is_transporter']),
        ]


class TDSDeduction(models.Model):
    """TDS deduction record for each payment."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Deduction'
        DEDUCTED = 'DEDUCTED', 'TDS Deducted'
        DEPOSITED = 'DEPOSITED', 'Deposited to Govt'
        FILED = 'FILED', 'Return Filed'
        ERROR = 'ERROR', 'Error in Processing'
        REVERSED = 'REVERSED', 'Reversed/Refunded'

    class PaymentType(models.TextChoices):
        CONTRACTOR = 'CONTRACTOR', 'Contractor Payment (194C)'
        PROFESSIONAL = 'PROFESSIONAL', 'Professional Fees (194J)'
        RENT = 'RENT', 'Rent (194I)'
        COMMISSION = 'COMMISSION', 'Commission (194H)'
        GOODS_PURCHASE = 'GOODS_PURCHASE', 'Goods Purchase (194Q)'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tds_deductions')
    vendor_tds_profile = models.ForeignKey(
        'fleet.VendorTDSProfile', on_delete=models.PROTECT, related_name='tds_deductions'
    )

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
    surcharge_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    health_cess_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_tds = models.DecimalField(max_digits=18, decimal_places=2)  # TDS + Surcharge + Cess
    net_payment = models.DecimalField(max_digits=18, decimal_places=2)  # Payment - Total TDS

    # Threshold checks
    is_threshold_exceeded = models.BooleanField(default=False)
    aggregate_fy_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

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
    form16a_pdf = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='tds_form16a_pdfs'
    )

    # Links to source documents
    source_invoice = models.ForeignKey(
        'fleet_billing.TransportInvoice',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='tds_deductions',
    )
    source_payment = models.ForeignKey(
        'settlements.SettlementRecord', null=True, blank=True, on_delete=models.SET_NULL, related_name='tds_deductions'
    )

    # Error handling
    error_message = models.TextField(blank=True)
    retry_count = models.PositiveIntegerField(default=0)

    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='tds_deductions_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'vendor_tds_profile', 'status']),
            models.Index(fields=['tenant', 'financial_year', 'quarter', 'status']),
            models.Index(fields=['tenant', 'payment_date', 'status']),
            models.Index(fields=['tenant', 'tds_section', 'status']),
        ]


class TDSReturn(models.Model):
    """TDS Return filing (Form 26Q/24Q)."""

    class FormType(models.TextChoices):
        FORM_24Q = '24Q', 'Form 24Q - Salary TDS'
        FORM_26Q = '26Q', 'Form 26Q - Non-Salary TDS'
        FORM_27Q = '27Q', 'Form 27Q - NRI TDS'
        FORM_27EQ = '27EQ', 'Form 27EQ - TCS'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        VALIDATED = 'VALIDATED', 'Validated (FVU)'
        SUBMITTED = 'SUBMITTED', 'Submitted to TIN'
        ACCEPTED = 'ACCEPTED', 'Accepted by TIN'
        REJECTED = 'REJECTED', 'Rejected by TIN'
        CORRECTED = 'CORRECTED', 'Correction Filed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tds_returns')
    form_type = models.CharField(max_length=4, choices=FormType.choices, default=FormType.FORM_26Q)
    financial_year = models.CharField(max_length=7)  # 2024-25
    quarter = models.CharField(max_length=2)  # Q1/Q2/Q3/Q4

    # Filing details
    return_period_start = models.DateField()
    return_period_end = models.DateField()
    due_date = models.DateField()

    # Stats
    total_deductions = models.PositiveIntegerField(default=0)
    total_tds_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_deductees = models.PositiveIntegerField(default=0)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    fvu_file = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='tds_return_fvu'
    )
    fvu_generated_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='tds_returns_submitted'
    )
    ack_number = models.CharField(max_length=64, blank=True)
    ack_date = models.DateTimeField(null=True, blank=True)
    token_number = models.CharField(max_length=32, blank=True)

    # Rejection handling
    rejection_reason = models.TextField(blank=True)
    correction_filed = models.BooleanField(default=False)
    original_return = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='corrections'
    )

    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='tds_returns_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'form_type', 'financial_year', 'quarter'], name='uniq_tds_return')
        ]
        indexes = [
            models.Index(fields=['tenant', 'financial_year', 'quarter', 'status']),
        ]


class TDSReconciliation(models.Model):
    """TDS reconciliation between books and Form 26AS/Traces."""

    class Status(models.TextChoices):
        MATCHED = 'MATCHED', 'Fully Matched'
        PARTIAL = 'PARTIAL', 'Partial Match'
        MISMATCH = 'MISMATCH', 'Mismatch'
        MISSING_IN_BOOKS = 'MISSING_IN_BOOKS', 'Missing in Books'
        MISSING_IN_26AS = 'MISSING_IN_26AS', 'Missing in 26AS'
        PENDING = 'PENDING', 'Pending Review'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tds_reconciliations')
    vendor_tds_profile = models.ForeignKey(
        'fleet.VendorTDSProfile', on_delete=models.PROTECT, related_name='reconciliations'
    )
    financial_year = models.CharField(max_length=7)
    quarter = models.CharField(max_length=2)

    # Book records
    book_tds_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    book_deductions_count = models.PositiveIntegerField(default=0)

    # 26AS/Traces records
    traces_tds_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    traces_deductions_count = models.PositiveIntegerField(default=0)

    # Difference
    difference_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    difference_count = models.IntegerField(default=0)

    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    matched_at = models.DateTimeField(null=True, blank=True)
    matched_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='tds_reconciliations_matched'
    )
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'financial_year', 'quarter', 'status']),
            models.Index(fields=['tenant', 'vendor_tds_profile', 'financial_year']),
        ]


class GSTReconciliationConfig(models.Model):
    """GST reconciliation configuration per tenant."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name='gst_recon_config')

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
    amount_tolerance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('1.00'))  # ₹1 tolerance
    date_tolerance_days = models.PositiveIntegerField(default=3)  # ±3 days
    auto_match_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('95.00'))  # 95% match

    # Scheduling
    fetch_frequency_hours = models.PositiveIntegerField(default=6)
    last_fetch_at = models.DateTimeField(null=True, blank=True)

    # Compliance
    auto_generate_mismatch_report = models.BooleanField(default=True)
    mismatch_alert_threshold = models.PositiveIntegerField(default=10)  # Alert if >10 mismatches

    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_configs_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant']),
        ]


class GSTInvoice(models.Model):
    """GST Invoice from supplier/customer or e-invoice portal."""

    class Source(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual Entry'
        GSTR1 = 'GSTR1', 'GSTR-1 Upload'
        GSTR2A = 'GSTR2A', 'GSTR-2A Auto-fetch'
        GSTR2B = 'GSTR2B', 'GSTR-2B Auto-fetch'
        EINVOICE = 'EINVOICE', 'E-Invoice Portal'
        SUPPLIER_PORTAL = 'SUPPLIER_PORTAL', 'Supplier Portal'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        VALIDATED = 'VALIDATED', 'Validated'
        MATCHED = 'MATCHED', 'Matched with E-way bill/Freight bill'
        MISMATCH = 'MISMATCH', 'Mismatch Detected'
        RECONCILED = 'RECONCILED', 'Fully Reconciled'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='gst_invoices')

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
    supply_type = models.CharField(
        max_length=16,
        choices=[
            ('INTRA', 'Intra-state'),
            ('INTER', 'Inter-state'),
            ('EXPORT', 'Export'),
            ('IMPORT', 'Import'),
        ],
        default='INTRA',
    )

    # Financial
    taxable_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    cess_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    cess_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_tax = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # Items (JSON)
    items = models.JSONField(
        default=list
    )  # [{"description": "", "hsn": "", "qty": "", "unit": "", "rate": "", "taxable": "", "cgst": "", "sgst": "", "igst": "", "cess": ""}]

    # Transport
    transporter_gstin = models.CharField(max_length=15, blank=True)
    transporter_name = models.CharField(max_length=180, blank=True)
    vehicle_number = models.CharField(max_length=24, blank=True)
    eway_bill_number = models.CharField(max_length=80, blank=True)
    eway_bill_date = models.DateField(null=True, blank=True)

    # Document
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.MANUAL)
    source_file = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_invoice_sources'
    )
    pdf_document = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_invoice_pdfs'
    )

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    mismatch_reasons = models.JSONField(default=list)  # List of mismatch descriptions

    # Reconciliation links
    matched_ewaybill = models.ForeignKey(
        'fleet.GSTEwayBill', null=True, blank=True, on_delete=models.SET_NULL, related_name='matched_invoices'
    )
    matched_freight_bill = models.ForeignKey(
        'fleet.FreightImportRow', null=True, blank=True, on_delete=models.SET_NULL, related_name='matched_gst_invoices'
    )
    matched_lorry_receipt = models.ForeignKey(
        'fleet_billing.LorryReceipt',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='matched_gst_invoices',
    )

    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_invoices_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'invoice_number', 'supplier_gstin', 'invoice_date'], name='uniq_gst_invoice'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'supplier_gstin', 'invoice_date']),
            models.Index(fields=['tenant', 'recipient_gstin', 'invoice_date']),
            models.Index(fields=['tenant', 'irn']),
            models.Index(fields=['tenant', 'eway_bill_number']),
            models.Index(fields=['tenant', 'status', 'invoice_date']),
        ]


class GSTEwayBill(models.Model):
    """E-Way Bill from portal or manual entry."""

    class Source(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual Entry'
        PORTAL = 'PORTAL', 'E-Way Bill Portal'
        API = 'API', 'API Integration'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        CANCELLED = 'CANCELLED', 'Cancelled'
        EXPIRED = 'EXPIRED', 'Expired'
        EXTENDED = 'EXTENDED', 'Extended'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='gst_ewaybills')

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
    distance_km = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    vehicle_number = models.CharField(max_length=24)
    transporter_gstin = models.CharField(max_length=15, blank=True)
    transporter_name = models.CharField(max_length=180, blank=True)
    transporter_id = models.CharField(max_length=80, blank=True)

    # Goods
    goods_description = models.CharField(max_length=240)
    hsn_code = models.CharField(max_length=8, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal('0.00'))
    unit = models.CharField(max_length=32, blank=True)
    value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    taxable_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    cgst = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    sgst = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    igst = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    cess = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    # Document
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.MANUAL)
    source_file = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_ewaybill_sources'
    )
    pdf_document = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_ewaybill_pdfs'
    )

    # Reconciliation
    matched_invoice = models.ForeignKey(
        'fleet.GSTInvoice', null=True, blank=True, on_delete=models.SET_NULL, related_name='matched_ewaybills'
    )
    matched_freight_bill = models.ForeignKey(
        'fleet.FreightImportRow', null=True, blank=True, on_delete=models.SET_NULL, related_name='matched_ewaybills'
    )
    matched_lorry_receipt = models.ForeignKey(
        'fleet_billing.LorryReceipt', null=True, blank=True, on_delete=models.SET_NULL, related_name='matched_ewaybills'
    )

    mismatch_reasons = models.JSONField(default=list)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_ewaybills_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'eway_bill_number'], name='uniq_gst_ewaybill_number'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'generator_gstin', 'eway_bill_date']),
            models.Index(fields=['tenant', 'to_gstin', 'eway_bill_date']),
            models.Index(fields=['tenant', 'vehicle_number', 'eway_bill_date']),
            models.Index(fields=['tenant', 'status', 'eway_bill_date']),
        ]


class GSTReconciliation(models.Model):
    """GST reconciliation between invoices, e-way bills, and freight bills."""

    class ReconciliationType(models.TextChoices):
        INVOICE_EWAYBILL = 'INVOICE_EWAYBILL', 'Invoice ↔ E-Way Bill'
        INVOICE_FREIGHT = 'INVOICE_FREIGHT', 'Invoice ↔ Freight Bill'
        INVOICE_LR = 'INVOICE_LR', 'Invoice ↔ Lorry Receipt'
        EWAYBILL_FREIGHT = 'EWAYBILL_FREIGHT', 'E-Way Bill ↔ Freight Bill'
        INVOICE_GSTR2B = 'INVOICE_GSTR2B', 'Invoice ↔ GSTR-2B'
        INVOICE_EINVOICE = 'INVOICE_EINVOICE', 'Invoice ↔ E-Invoice'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        MATCHED = 'MATCHED', 'Fully Matched'
        PARTIAL = 'PARTIAL', 'Partially Matched'
        MISMATCH = 'MISMATCH', 'Mismatch Found'
        MANUAL_REVIEW = 'MANUAL_REVIEW', 'Requires Manual Review'
        RESOLVED = 'RESOLVED', 'Resolved'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='gst_reconciliations')
    reconciliation_type = models.CharField(max_length=20, choices=ReconciliationType.choices)

    # Period
    financial_year = models.CharField(max_length=7)  # 2024-25
    month = models.PositiveSmallIntegerField()  # 1-12

    # Primary records
    invoice = models.ForeignKey(
        'fleet.GSTInvoice', null=True, blank=True, on_delete=models.SET_NULL, related_name='reconciliations'
    )
    ewaybill = models.ForeignKey(
        'fleet.GSTEwayBill', null=True, blank=True, on_delete=models.SET_NULL, related_name='reconciliations'
    )
    freight_bill = models.ForeignKey(
        'fleet.FreightImportRow', null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_reconciliations'
    )
    lorry_receipt = models.ForeignKey(
        'fleet_billing.LorryReceipt',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='gst_reconciliations',
    )

    # Mismatch details
    mismatched_fields = models.JSONField(
        default=list
    )  # [{"field": "taxable_value", "invoice": "1000", "ewaybill": "950", "diff": "50"}]
    amount_difference = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    gst_difference = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    auto_resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_reconciliations_resolved'
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'financial_year', 'month', 'status']),
            models.Index(fields=['tenant', 'reconciliation_type', 'status']),
            models.Index(fields=['tenant', 'invoice', 'ewaybill']),
        ]


class GSTComplianceReport(models.Model):
    """GST compliance report for filing."""

    class ReportType(models.TextChoices):
        GSTR1 = 'GSTR1', 'GSTR-1'
        GSTR2A = 'GSTR2A', 'GSTR-2A Reconciliation'
        GSTR2B = 'GSTR2B', 'GSTR-2B Reconciliation'
        GSTR3B = 'GSTR3B', 'GSTR-3B'
        GSTR9 = 'GSTR9', 'GSTR-9 Annual'
        EWAYBILL = 'EWAYBILL', 'E-Way Bill Compliance'
        EINVOICE = 'EINVOICE', 'E-Invoice Compliance'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        GENERATED = 'GENERATED', 'Generated'
        FILED = 'FILED', 'Filed'
        ERROR = 'ERROR', 'Error'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='gst_compliance_reports')
    report_type = models.CharField(max_length=16, choices=ReportType.choices)
    financial_year = models.CharField(max_length=7)
    period = models.CharField(max_length=20)  # e.g., "2024-01", "2024-Q1"

    # Data summary
    total_invoices = models.PositiveIntegerField(default=0)
    total_b2b_invoices = models.PositiveIntegerField(default=0)
    total_b2c_invoices = models.PositiveIntegerField(default=0)
    total_export_invoices = models.PositiveIntegerField(default=0)
    total_taxable_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_tax = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_cgst = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_sgst = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_igst = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_cess = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # E-way bills
    total_ewaybills = models.PositiveIntegerField(default=0)
    total_ewaybill_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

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
    filed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_compliance_filed'
    )
    acknowledgment_number = models.CharField(max_length=64, blank=True)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='gst_compliance_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'financial_year', 'report_type']),
            models.Index(fields=['tenant', 'status', 'created_at']),
        ]


class GSTVendorScore(models.Model):
    """GST compliance score for vendors."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='gst_vendor_scores')
    vendor = models.ForeignKey('vendors.Vendor', on_delete=models.CASCADE, related_name='gst_scores')

    # Period
    financial_year = models.CharField(max_length=7)
    month = models.PositiveSmallIntegerField()

    # Scores (0-100)
    filing_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))  # Timely filing
    accuracy_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))  # Data accuracy
    compliance_score = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('0.00')
    )  # Overall compliance
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # Metrics
    invoices_received = models.PositiveIntegerField(default=0)
    invoices_matched = models.PositiveIntegerField(default=0)
    invoices_mismatched = models.PositiveIntegerField(default=0)
    invoices_missing_in_gstr2b = models.PositiveIntegerField(default=0)
    ewaybills_received = models.PositiveIntegerField(default=0)
    ewaybills_matched = models.PositiveIntegerField(default=0)
    ewaybills_mismatched = models.PositiveIntegerField(default=0)

    # Penalties
    late_filing_penalties = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    interest_paid = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    # Rating
    class Rating(models.TextChoices):
        AAA = 'AAA', 'Excellent (90-100)'
        AA = 'AA', 'Very Good (80-89)'
        A = 'A', 'Good (70-79)'
        BBB = 'BBB', 'Average (60-69)'
        BB = 'BB', 'Below Average (50-59)'
        B = 'B', 'Poor (40-49)'
        C = 'C', 'Critical (<40)'

    rating = models.CharField(max_length=4, choices=Rating.choices, default=Rating.C)

    calculated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'vendor', 'financial_year', 'month'], name='uniq_gst_vendor_score'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'financial_year', 'month']),
            models.Index(fields=['tenant', 'overall_score']),
        ]


class FleetCustomerCommunication(models.Model):
    """Communication history with fleet customers."""

    class Channel(models.TextChoices):
        EMAIL = 'EMAIL', 'Email'
        PHONE = 'PHONE', 'Phone Call'
        MEETING = 'MEETING', 'Meeting'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        SMS = 'SMS', 'SMS'
        PORTAL = 'PORTAL', 'Customer Portal'
        OTHER = 'OTHER', 'Other'

    class Direction(models.TextChoices):
        INBOUND = 'INBOUND', 'Inbound'
        OUTBOUND = 'OUTBOUND', 'Outbound'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_customer_communications')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_customer_communications'
    )
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.CASCADE, related_name='communications')

    channel = models.CharField(max_length=16, choices=Channel.choices)
    direction = models.CharField(max_length=10, choices=Direction.choices)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField()

    communicated_at = models.DateTimeField()
    communicated_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='communicated_customer_messages'
    )

    # Related objects
    related_order = models.ForeignKey('fleet_billing.TransportOrder', null=True, blank=True, on_delete=models.SET_NULL)
    related_invoice = models.ForeignKey(
        'fleet_billing.TransportInvoice', null=True, blank=True, on_delete=models.SET_NULL
    )
    related_trip = models.ForeignKey('fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'branch', 'customer', 'communicated_at']),
            models.Index(fields=['tenant', 'branch', 'channel', 'direction']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the communication.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetCustomerCredit(models.Model):
    """Credit terms and limits for fleet customers."""

    class CreditStatus(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        ON_HOLD = 'ON_HOLD', 'On Hold'
        SUSPENDED = 'SUSPENDED', 'Suspended'
        EXCEEDED = 'EXCEEDED', 'Limit Exceeded'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_customer_credits')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_customer_credits'
    )
    customer = models.OneToOneField('fleet.FleetCustomer', on_delete=models.CASCADE, related_name='credit_profile')

    # Credit limits
    credit_limit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    available_credit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    used_credit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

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
    alert_at_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('80.00'))
    alert_enabled = models.BooleanField(default=True)

    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='created_customer_credits')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'branch', 'status']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the credit profile.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetCustomerDocument(models.Model):
    """Documents for fleet customers (contracts, KYC, agreements)."""

    class Kind(models.TextChoices):
        CONTRACT = 'CONTRACT', 'Contract Agreement'
        KYC = 'KYC', 'KYC Documents'
        INSURANCE = 'INSURANCE', 'Insurance Certificate'
        GST = 'GST', 'GST Certificate'
        PAN = 'PAN', 'PAN Card'
        ADDRESS_PROOF = 'ADDRESS_PROOF', 'Address Proof'
        BANK = 'BANK', 'Bank Details'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_customer_documents')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_customer_documents'
    )
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.CASCADE, related_name='documents')
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name='fleet_customer_records')

    kind = models.CharField(max_length=20, choices=Kind.choices)
    document_number = models.CharField(max_length=100, blank=True)
    issued_on = models.DateField(null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    uploaded_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='uploaded_customer_documents'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'customer', 'kind']),
            models.Index(fields=['tenant', 'expires_on']),
            models.Index(fields=['tenant', 'branch', 'customer']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the customer document.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetCustomerLocation(models.Model):
    """Multiple locations for a fleet customer (shipping, billing, warehouses)."""

    class LocationType(models.TextChoices):
        BILLING = 'BILLING', 'Billing Address'
        SHIPPING = 'SHIPPING', 'Shipping Address'
        WAREHOUSE = 'WAREHOUSE', 'Warehouse'
        PICKUP = 'PICKUP', 'Pickup Point'
        DELIVERY = 'DELIVERY', 'Delivery Point'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_customer_locations')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_customer_locations'
    )
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.CASCADE, related_name='locations')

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
    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='created_customer_locations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'customer', 'location_type', 'is_primary'],
                condition=models.Q(is_primary=True),
                name='uniq_primary_customer_location',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'branch', 'customer', 'location_type']),
            models.Index(fields=['tenant', 'branch', 'is_active']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the customer location.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetCustomerPricing(models.Model):
    """Customer-specific pricing agreements and rate cards."""

    class PricingType(models.TextChoices):
        PER_KM = 'PER_KM', 'Per Kilometer'
        PER_TRIP = 'PER_TRIP', 'Per Trip'
        PER_TONNE_KM = 'PER_TONNE_KM', 'Per Tonne-Kilometer'
        PER_HOUR = 'PER_HOUR', 'Per Hour'
        FLAT_RATE = 'FLAT_RATE', 'Flat Rate'
        CONTRACT = 'CONTRACT', 'Contract Rate'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_customer_pricing')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_customer_pricing'
    )
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.CASCADE, related_name='pricing_agreements')

    name = models.CharField(max_length=120)
    pricing_type = models.CharField(max_length=16, choices=PricingType.choices)

    # Rate details
    base_rate = models.DecimalField(max_digits=14, decimal_places=2)
    fuel_surcharge_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    toll_inclusive = models.BooleanField(default=False)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.00'))

    # Conditions
    min_chargeable_weight_kg = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal('0.00'))
    min_chargeable_distance_km = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    applicable_vehicle_types = models.JSONField(default=list, blank=True)
    applicable_lanes = models.JSONField(default=list, blank=True)  # [{"origin": "...", "destination": "..."}]

    # Validity
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    # Priority for overlapping agreements
    priority = models.PositiveSmallIntegerField(default=100)

    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='created_customer_pricing')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'branch', 'customer', 'is_active']),
            models.Index(fields=['tenant', 'branch', 'effective_from', 'effective_to']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the pricing agreement.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


# =============================================================================
# COMPATIBILITY LAYER - Re-export models from new apps for backward compatibility
# =============================================================================

# Import all models from new apps to maintain backward compatibility
# These imports make the models available at fleet.models.* for existing code

try:
    # fleet_trips
    from fleet_trips.models import (
        FleetDispatchPlan,
        FleetDispatchRouteAttempt,
        FleetResourceReservation,
        FleetTrip,
        FleetTripManifestItem,
        FleetTripReschedule,
        FleetTripStop,
        ReturnLoadOffer,
        ShipmentAccessLink,
        ShipmentNotice,
    )
except ImportError:
    pass

try:
    # fleet_drivers - FleetDriverSchedule moved here
    from fleet_drivers.models import (
        FleetDriverSchedule,
    )
except ImportError:
    pass

try:
    # fleet_tracking - FleetTripLocation and FleetTripLocationSample moved here
    from fleet_tracking.models import (
        FleetTripLocation,
        FleetTripLocationSample,
    )
except ImportError:
    pass

try:
    # fleet_vehicles
    from fleet_vehicles.models import (
        FleetMaintenanceRecord,
        FleetMaintenanceWorkOrder,
        FleetVehicle,
        FleetVehiclePerformance,
        FleetVehicleRegistration,
        Incident,
        IncidentAttachment,
        IncidentSeverity,
        IncidentStatus,
        IncidentTimeline,
        IncidentType,
        PartCategory,
        RoadsideAssistanceVendor,
        SparePart,
        StockAlert,
        StockMovement,
        Tyre,
        TyreBrand,
        TyreModel,
        TyrePosition,
        TyreRetread,
        TyreRotation,
        TyreRotationSchedule,
        UnitOfMeasure,
        Workshop,
        WorkshopStock,
    )
except ImportError:
    pass

try:
    # fleet_drivers
    from fleet_drivers.models import (
        DriverAdvance,
        DriverAdvanceRecovery,
        DriverBonus,
        DriverExpenseSettlement,
        DriverLeave,
        DriverPayPolicy,
        DriverRestPeriod,
        DriverSafetyEvent,
        DriverSafetyEventType,
        DriverSalaryAdjustment,
        DriverSalaryPayment,
        DriverSalaryRecord,
        DriverScoreCard,
        DriverTripEarning,
        FleetDispatchChecklist,
        FleetDispatchChecklistItem,
        FleetDispatchChecklistTemplate,
        FleetDispatchException,
        FleetDriver,
        FleetDriverAttendance,
        FleetDriverViolation,
        FleetTripReschedule,
    )
except ImportError:
    pass

try:
    # fleet_tracking
    from fleet_tracking.models import (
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
except ImportError:
    pass

try:
    # fleet_compliance
    from fleet_compliance.models import (
        AIS140Alert,
        AIS140Certificate,
        AIS140ComplianceReport,
        AIS140Device,
        FleetVehicleDocument,
        VehicleDocumentCompliance,
        VehicleDocumentReminder,
        VehicleDocumentRenewal,
    )
except ImportError:
    pass

try:
    # fleet_billing
    from fleet_billing.models import (
        CustomerBillingContract,
        CustomerServiceRate,
        LorryReceipt,
        LorryReceiptSequence,
        LorryReceiptTemplate,
        TransportCollection,
        TransportCreditNote,
        TransportInvoice,
        TransportOrder,
        TripBillableService,
        TripCostCenter,
        TripDeliveryProof,
        TripExpenseLine,
        TripProfitabilitySummary,
        TripRevenueLine,
    )
except ImportError:
    pass

try:
    # fleet_fuel
    from fleet_fuel.models import (
        FleetFASTagTransaction,
        FleetFuelBudget,
        FleetFuelCardTransaction,
        FleetTollTransaction,
        FuelIndentRequest,
        FuelWallet,
        FuelWalletTransaction,
    )
except ImportError:
    pass

try:
    # fleet_marketplace
    from fleet_marketplace.models import (
        FreightLoad,
        LoadBid,
        LoadContract,
        LoadPayment,
        LoadReview,
        MarketplaceDispute,
        Shipper,
        Transporter,
    )
except ImportError:
    pass

try:
    # fleet_ev
    from fleet_ev.models import (
        EVBatteryHealthLog,
        EVChargingCost,
        EVChargingSession,
        EVChargingStation,
        EVRangeEstimate,
        EVRoutePlan,
    )
except ImportError:
    pass

try:
    # fleet_cold_chain
    from fleet_cold_chain.models import (
        ColdChainComplianceReport,
        ColdChainDevice,
        ColdChainExcursion,
        ColdChainShipment,
        ColdChainTemperatureReading,
    )
except ImportError:
    pass

try:
    # fleet_insurance
    from fleet_insurance.models import (
        ClaimDocument,
        ClaimSettlement,
        InsuranceBroker,
        InsuranceClaim,
        InsurancePolicy,
        InsurancePremiumPayment,
        InsuranceRenewal,
    )
except ImportError:
    pass

try:
    # fleet_predictive
    from fleet_predictive.models import (
        MaintenanceAlert,
        MaintenancePrediction,
        MaintenanceRule,
        MaintenanceSensorReading,
        MaintenanceWorkOrderTemplate,
        VehicleHealthScore,
    )
except ImportError:
    pass

try:
    # fleet_cold_chain
    from fleet_cold_chain.models import (
        ColdChainComplianceReport,
        ColdChainDevice,
        ColdChainExcursion,
        ColdChainShipment,
        ColdChainTemperatureReading,
    )
except ImportError:
    pass

try:
    # fleet_insurance
    from fleet_insurance.models import (
        ClaimDocument,
        ClaimSettlement,
        InsuranceBroker,
        InsuranceClaim,
        InsurancePolicy,
        InsurancePremiumPayment,
        InsuranceRenewal,
    )
except ImportError:
    pass

try:
    # fleet_predictive
    from fleet_predictive.models import (
        MaintenanceAlert,
        MaintenancePrediction,
        MaintenanceRule,
        MaintenanceSensorReading,
        MaintenanceWorkOrderTemplate,
        VehicleHealthScore,
    )
except ImportError:
    pass

try:
    # fleet_cold_chain
    from fleet_cold_chain.models import (
        ColdChainComplianceReport,
        ColdChainDevice,
        ColdChainExcursion,
        ColdChainShipment,
        ColdChainTemperatureReading,
    )
except ImportError:
    pass

try:
    # fleet_insurance
    from fleet_insurance.models import (
        ClaimDocument,
        ClaimSettlement,
        InsuranceBroker,
        InsuranceClaim,
        InsurancePolicy,
        InsurancePremiumPayment,
        InsuranceRenewal,
    )
except ImportError:
    pass

try:
    # fleet_predictive
    from fleet_predictive.models import (
        MaintenanceAlert,
        MaintenancePrediction,
        MaintenanceRule,
        MaintenanceSensorReading,
        MaintenanceWorkOrderTemplate,
        VehicleHealthScore,
    )
except ImportError:
    pass

try:
    # fleet_marketplace
    from fleet_marketplace.models import (
        FreightLoad,
        LoadBid,
        LoadContract,
        LoadPayment,
        LoadReview,
        MarketplaceDispute,
        Shipper,
        Transporter,
    )
except ImportError:
    pass

try:
    # fleet_market_truck
    from fleet_market_truck.models import (
        MarketTruck,
        MarketTruckAdvance,
        MarketTruckDeductionRule,
        MarketTruckOwner,
        MarketTruckPayment,
        MarketTruckTripSettlement,
    )
except ImportError:
    pass

# Re-export for backward compatibility
__all__ = [
    # Original fleet models (kept)
    'FleetCustomer',
    'CustomerScoreCard',
    'FleetDock',
    'DockAppointment',
    'DetentionRule',
    'DetentionClaim',
    'DetentionDebitNote',
    'FreightImportBatch',
    'FreightImportRow',
    'FleetLogisticsDocument',
    'FleetExceptionCase',
    'FleetReminderDelivery',
    'FleetFollowUp',
    'TDSConfig',
    'VendorTDSProfile',
    'TDSDeduction',
    'TDSReturn',
    'TDSReconciliation',
    'GSTReconciliationConfig',
    'GSTInvoice',
    'GSTEwayBill',
    'GSTReconciliation',
    'GSTComplianceReport',
    'GSTVendorScore',
    'FleetCustomerLocation',
    'FleetCustomerPricing',
    'FleetCustomerCredit',
    'FleetCustomerDocument',
    'FleetCustomerCommunication',
    'FleetCustomer',
    'FleetDock',
    'DockAppointment',
    'DetentionRule',
    'DetentionClaim',
    'DetentionDebitNote',
    'FreightImportBatch',
    'FreightImportRow',
    'FleetLogisticsDocument',
    'FleetExceptionCase',
    'FleetReminderDelivery',
    'FleetFollowUp',
    'TDSConfig',
    'VendorTDSProfile',
    'TDSDeduction',
    'TDSReturn',
    'TDSReconciliation',
    'GSTReconciliationConfig',
    'GSTInvoice',
    'GSTEwayBill',
    'GSTReconciliation',
    'GSTComplianceReport',
    'GSTVendorScore',
    'FleetCustomerLocation',
    'FleetCustomerPricing',
    'FleetCustomerCredit',
    'FleetCustomerDocument',
    'FleetCustomerCommunication',
    'FleetCustomer',
    'FleetDock',
    'DockAppointment',
    'DetentionRule',
    'DetentionClaim',
    'DetentionDebitNote',
    'FreightImportBatch',
    'FreightImportRow',
    'FleetLogisticsDocument',
    'FleetExceptionCase',
    'FleetReminderDelivery',
    'FleetFollowUp',
    'TDSConfig',
    'VendorTDSProfile',
    'TDSDeduction',
    'TDSReturn',
    'TDSReconciliation',
    'GSTReconciliationConfig',
    'GSTInvoice',
    'GSTEwayBill',
    'GSTReconciliation',
    'GSTComplianceReport',
    'GSTVendorScore',
    'FleetCustomerLocation',
    'FleetCustomerPricing',
    'FleetCustomerCredit',
    'FleetCustomerDocument',
    'FleetCustomerCommunication',
    'FleetCustomer',
    'FleetDock',
    'DockAppointment',
    'DetentionRule',
    'DetentionClaim',
    'DetentionDebitNote',
    'FreightImportBatch',
    'FreightImportRow',
    'FleetLogisticsDocument',
    'FleetExceptionCase',
    'FleetReminderDelivery',
    'FleetFollowUp',
    'TDSConfig',
    'VendorTDSProfile',
    'TDSDeduction',
    'TDSReturn',
    'TDSReconciliation',
    'GSTReconciliationConfig',
    'GSTInvoice',
    'GSTEwayBill',
    'GSTReconciliation',
    'GSTComplianceReport',
    'GSTVendorScore',
    'FleetCustomerLocation',
    'FleetCustomerPricing',
    'FleetCustomerCredit',
    'FleetCustomerDocument',
    'FleetCustomerCommunication',
    # Re-exported from new apps
    'FleetTrip',
    'FleetTripManifestItem',
    'FleetTripStop',
    'FleetDriverSchedule',
    'FleetResourceReservation',
    'FleetDispatchPlan',
    'FleetDispatchRouteAttempt',
    'ReturnLoadOffer',
    'ShipmentAccessLink',
    'ShipmentNotice',
    'FleetTripLocation',
    'FleetTripLocationSample',
    'FleetTripReschedule',
    'FleetVehicle',
    'FleetVehicleDocument',
    'FleetMaintenanceRecord',
    'FleetMaintenanceWorkOrder',
    'TyreBrand',
    'TyreModel',
    'Tyre',
    'TyreRotation',
    'TyreRetread',
    'TyreRotationSchedule',
    'PartCategory',
    'SparePart',
    'Workshop',
    'WorkshopStock',
    'StockMovement',
    'StockAlert',
    'Incident',
    'IncidentAttachment',
    'IncidentTimeline',
    'RoadsideAssistanceVendor',
    'FleetVehicleRegistration',
    'FleetVehiclePerformance',
    'FleetDriver',
    'DriverLeave',
    'DriverRestPeriod',
    'DriverSalaryRecord',
    'DriverExpenseSettlement',
    'DriverSalaryPayment',
    'DriverSalaryAdjustment',
    'DriverAdvance',
    'DriverAdvanceRecovery',
    'DriverPayPolicy',
    'DriverTripEarning',
    'DriverSafetyEvent',
    'DriverScoreCard',
    'DriverBonus',
    'FleetDriverViolation',
    'FleetDriverAttendance',
    'FleetDispatchChecklist',
    'FleetDispatchChecklistTemplate',
    'FleetDispatchChecklistItem',
    'FleetTripReschedule',
    'FleetDispatchException',
    'FleetTripLocation',
    'FleetTripLocationSample',
    'FleetGpsDevice',
    'FleetGeofence',
    'FleetGeofenceVersion',
    'FleetGeofenceTripState',
    'FleetGeofenceEvent',
    'FleetStopEpisode',
    'FleetGeofenceDwellEpisode',
    'FleetRouteProviderAttempt',
    'FleetRouteSnapshot',
    'FleetRouteDeviationEpisode',
    'FleetStopEpisode',
    'FleetGeofenceDwellEpisode',
    'FleetRouteProviderAttempt',
    'FleetRouteSnapshot',
    'FleetRouteDeviationEpisode',
    'FleetVehicleDocument',
    'FleetMaintenanceRecord',
    'FleetMaintenanceWorkOrder',
    'VehicleDocumentReminder',
    'VehicleDocumentRenewal',
    'VehicleDocumentCompliance',
    'AIS140Device',
    'AIS140Alert',
    'AIS140Certificate',
    'AIS140ComplianceReport',
    'TransportOrder',
    'LorryReceiptSequence',
    'LorryReceipt',
    'LorryReceiptTemplate',
    'TripRevenueLine',
    'TripExpenseLine',
    'TripProfitabilitySummary',
    'TripCostCenter',
    'CustomerBillingContract',
    'CustomerServiceRate',
    'TripBillableService',
    'TransportInvoice',
    'TransportCollection',
    'TransportCreditNote',
    'TripDeliveryProof',
    'FleetTollTransaction',
    'FleetFuelBudget',
    'FuelIndentRequest',
    'FuelWallet',
    'FuelWalletTransaction',
    'FleetFuelCardTransaction',
    'FleetFASTagTransaction',
    'Shipper',
    'Transporter',
    'FreightLoad',
    'LoadBid',
    'LoadContract',
    'LoadPayment',
    'LoadReview',
    'MarketplaceDispute',
    'EVChargingStation',
    'EVChargingSession',
    'EVBatteryHealthLog',
    'EVChargingCost',
    'EVRoutePlan',
    'EVRangeEstimate',
    'ColdChainDevice',
    'ColdChainShipment',
    'ColdChainTemperatureReading',
    'ColdChainExcursion',
    'ColdChainComplianceReport',
    'InsurancePolicy',
    'InsuranceClaim',
    'ClaimDocument',
    'ClaimSettlement',
    'InsurancePremiumPayment',
    'InsuranceRenewal',
    'InsuranceBroker',
    'MaintenancePrediction',
    'VehicleHealthScore',
    'MaintenanceSensorReading',
    'MaintenanceRule',
    'MaintenanceAlert',
    'MaintenanceWorkOrderTemplate',
    'ColdChainDevice',
    'ColdChainShipment',
    'ColdChainTemperatureReading',
    'ColdChainExcursion',
    'ColdChainComplianceReport',
    'InsurancePolicy',
    'InsuranceClaim',
    'ClaimDocument',
    'ClaimSettlement',
    'InsurancePremiumPayment',
    'InsuranceRenewal',
    'InsuranceBroker',
    'MaintenancePrediction',
    'VehicleHealthScore',
    'MaintenanceSensorReading',
    'MaintenanceRule',
    'MaintenanceAlert',
    'MaintenanceWorkOrderTemplate',
    'MarketTruckOwner',
    'MarketTruck',
    'MarketTruckAdvance',
    'MarketTruckTripSettlement',
    'MarketTruckPayment',
    'MarketTruckDeductionRule',
    'Shipper',
    'Transporter',
    'FreightLoad',
    'LoadBid',
    'LoadContract',
    'LoadPayment',
    'LoadReview',
    'MarketplaceDispute',
]

# Remove duplicates while preserving order
__all__ = list(dict.fromkeys(__all__))
