import uuid
from decimal import Decimal

from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone

from accounts.models import User
from documents.models import Document
from fleet_vehicles.models import IncidentSeverity
from tenants.models import Branch, Tenant, default_branch_for

# =============================================================================
# DRIVER CORE
# =============================================================================


class FleetDriver(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'
        ON_LEAVE = 'ON_LEAVE', 'On Leave'
        SUSPENDED = 'SUSPENDED', 'Suspended'

    class LicenceClass(models.TextChoices):
        LMV = 'LMV', 'Light Motor Vehicle'
        HMV = 'HMV', 'Heavy Motor Vehicle'
        HPMV = 'HPMV', 'Heavy Passenger Motor Vehicle'
        HTV = 'HTV', 'Heavy Transport Vehicle'
        TRAILER = 'TRAILER', 'Trailer'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_drivers')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_drivers')
    name = models.CharField(max_length=160)
    contact_phone = models.CharField(max_length=32, blank=True)
    reference_code = models.CharField(max_length=64, blank=True)
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='fleet_driver_profiles'
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)

    # Licence details
    licence_number = models.CharField(max_length=40, blank=True)
    licence_class = models.CharField(max_length=16, choices=LicenceClass.choices, blank=True)
    licence_issued_on = models.DateField(null=True, blank=True)
    licence_expires_on = models.DateField(null=True, blank=True)
    licence_state = models.CharField(max_length=40, blank=True)
    badge_number = models.CharField(max_length=40, blank=True)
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
        'fleet_vehicles.FleetVehicle', null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_driver'
    )
    assigned_branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_drivers'
    )
    shift_preference = models.CharField(max_length=20, blank=True)

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the driver.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)

    # Availability tracking
    last_rest_period_start = models.DateTimeField(null=True, blank=True)
    last_rest_period_end = models.DateTimeField(null=True, blank=True)
    cumulative_driving_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    last_driving_log_at = models.DateTimeField(null=True, blank=True)

    # Compliance
    is_compliant = models.BooleanField(default=True)
    compliance_notes = models.TextField(blank=True)

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetdriver'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'reference_code'], condition=~Q(reference_code=''), name='uniq_fleet_driver_reference'
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'status', 'name']),
            models.Index(fields=['tenant', 'licence_expires_on']),
            models.Index(fields=['tenant', 'medical_expires_on']),
            models.Index(fields=['tenant', 'badge_expires_on']),
            models.Index(fields=['tenant', 'assigned_vehicle']),
            models.Index(fields=['tenant', 'is_compliant']),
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
            issues.append('Licence expired')
        if not self.is_medical_valid:
            issues.append('Medical certificate expired')
        if not self.is_badge_valid:
            issues.append('Badge expired')
        return {
            'is_compliant': len(issues) == 0,
            'issues': issues,
        }


class DriverLeave(models.Model):
    class LeaveType(models.TextChoices):
        ANNUAL = 'ANNUAL', 'Annual Leave'
        SICK = 'SICK', 'Sick Leave'
        CASUAL = 'CASUAL', 'Casual Leave'
        COMPENSATORY = 'COMPENSATORY', 'Compensatory Off'
        MATERNITY = 'MATERNITY', 'Maternity Leave'
        PATERNITY = 'PATERNITY', 'Paternity Leave'
        UNPAID = 'UNPAID', 'Unpaid Leave'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='driver_leaves')
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name='leaves')
    leave_type = models.CharField(max_length=16, choices=LeaveType.choices)
    starts_on = models.DateField()
    ends_on = models.DateField()
    total_days = models.PositiveSmallIntegerField()
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    applied_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='driver_leaves_applied')
    applied_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='driver_leaves_approved'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    replacement_driver = models.ForeignKey(
        FleetDriver, on_delete=models.SET_NULL, null=True, blank=True, related_name='replacement_leaves'
    )
    attachment = models.ForeignKey(
        Document, on_delete=models.SET_NULL, null=True, blank=True, related_name='driver_leave_attachments'
    )

    class Meta:
        db_table = 'fleet_driverleave'
        app_label = 'fleet_drivers'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_on__gte=models.F('starts_on')), name='driver_leave_valid_dates'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'driver', 'starts_on', 'ends_on']),
            models.Index(fields=['tenant', 'status', 'starts_on']),
            models.Index(fields=['tenant', 'applied_by', 'applied_at']),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.starts_on and self.ends_on and self.starts_on > self.ends_on:
            raise ValidationError('End date must be after start date.')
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
    class RestType(models.TextChoices):
        DAILY = 'DAILY', 'Daily Rest (11+ hours)'
        WEEKLY = 'WEEKLY', 'Weekly Rest (24+ hours)'
        SPLIT = 'SPLIT', 'Split Rest'
        EXTENDED = 'EXTENDED', 'Extended Rest'

    class Status(models.TextChoices):
        PLANNED = 'PLANNED', 'Planned'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        COMPLETED = 'COMPLETED', 'Completed'
        MISSED = 'MISSED', 'Missed/Insufficient'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='driver_rest_periods')
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name='rest_periods')
    rest_type = models.CharField(max_length=12, choices=RestType.choices, default=RestType.DAILY)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    required_hours = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('11.00'))
    actual_hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', on_delete=models.SET_NULL, null=True, blank=True, related_name='rest_periods'
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='driver_rest_periods_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_driverrestperiod'
        app_label = 'fleet_drivers'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F('starts_at')), name='driver_rest_valid_dates'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'driver', 'starts_at', 'ends_at']),
            models.Index(fields=['tenant', 'status', 'starts_at']),
            models.Index(fields=['tenant', 'trip']),
        ]

    @property
    def duration_hours(self):
        if self.ends_at and self.starts_at:
            delta = self.ends_at - self.starts_at
            return Decimal(str(delta.total_seconds() / 3600)).quantize(Decimal('0.01'))
        return None


# =============================================================================
# DRIVER SCHEDULE (shared with trips)
# =============================================================================


class FleetDriverSchedule(models.Model):
    class Kind(models.TextChoices):
        SHIFT = 'SHIFT', 'Available shift'
        LEAVE = 'LEAVE', 'Leave'
        UNAVAILABLE = 'UNAVAILABLE', 'Unavailable'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_schedules')
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name='schedule_entries')
    kind = models.CharField(max_length=12, choices=Kind.choices)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    note = models.CharField(max_length=240, blank=True)
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='fleet_driver_schedules_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetdriverschedule'
        app_label = 'fleet_drivers'
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F('starts_at')), name='driver_schedule_end_after_start'
            )
        ]
        indexes = [models.Index(fields=['tenant', 'driver', 'kind', 'starts_at', 'ends_at'])]


# =============================================================================
# DRIVER PAYROLL
# =============================================================================


class DriverSalaryRecord(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        SUBMITTED = 'SUBMITTED', 'Awaiting approval'
        APPROVED = 'APPROVED', 'Approved'
        PARTIALLY_PAID = 'PARTIALLY_PAID', 'Partially paid'
        PAID = 'PAID', 'Paid'
        SETTLED = 'SETTLED', 'Settled by advance recovery'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_salaries')
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name='salary_records')
    period_start = models.DateField(help_text='First day of the salary month')
    settlement_number = models.PositiveSmallIntegerField(default=1)
    salary_amount = models.DecimalField(max_digits=18, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    submitted_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='driver_salaries_submitted'
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='driver_salaries_approved'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=240, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_driversalaryrecord'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'driver', 'period_start', 'settlement_number'],
                name='uniq_fleet_driver_salary_settlement',
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'period_start']),
            models.Index(fields=['tenant', 'status', 'period_start']),
        ]

    @property
    def trip_earnings_amount(self):
        return self.trip_earnings.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    @property
    def gross_earnings_amount(self):
        return self.salary_amount + self.trip_earnings_amount + self.driver_expense_reimbursement_amount

    @property
    def driver_expense_reimbursement_amount(self):
        return self.expense_settlements.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')


class DriverExpenseSettlement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_expense_settlements')
    salary_record = models.ForeignKey(DriverSalaryRecord, on_delete=models.PROTECT, related_name='expense_settlements')
    expense = models.OneToOneField(
        'fleet_billing.TripExpenseLine', on_delete=models.PROTECT, related_name='driver_settlement'
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_driverexpensesettlement'
        app_label = 'fleet_drivers'
        indexes = [models.Index(fields=['tenant', 'salary_record'])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError('Driver expense settlement snapshots are immutable.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError('Driver expense settlement snapshots are immutable.')


class DriverSalaryPayment(models.Model):
    source_account = models.ForeignKey('settlements.SourceAccount', null=True, blank=True, on_delete=models.PROTECT)
    currency = models.CharField(max_length=3, blank=True, default='')
    provenance_note = models.CharField(max_length=500, blank=True)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_salary_payments')
    salary_record = models.ForeignKey(
        'fleet_drivers.DriverSalaryRecord', on_delete=models.CASCADE, related_name='payments'
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    payment_date = models.DateField(default=timezone.localdate)
    payment_reference = models.CharField(max_length=120, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_driversalarypayment'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=models.Q(idempotency_key__isnull=False),
                name='uniq_fleet_salary_payment_idempotency',
            )
        ]
        indexes = [models.Index(fields=['tenant', 'payment_date'])]


class DriverSalaryAdjustment(models.Model):
    class Kind(models.TextChoices):
        DEDUCTION = 'DEDUCTION', 'Deduction'
        PAYMENT_REVERSAL = 'PAYMENT_REVERSAL', 'Payment reversal'

    class Status(models.TextChoices):
        SUBMITTED = 'SUBMITTED', 'Awaiting approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_salary_adjustments')
    salary_record = models.ForeignKey(DriverSalaryRecord, on_delete=models.PROTECT, related_name='adjustments')
    kind = models.CharField(max_length=24, choices=Kind.choices)
    category = models.CharField(max_length=60, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    reason = models.CharField(max_length=240)
    evidence = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.SET_NULL, related_name='driver_salary_adjustments'
    )
    original_payment = models.ForeignKey(
        DriverSalaryPayment, null=True, blank=True, on_delete=models.PROTECT, related_name='reversals'
    )
    adjustment_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    submitted_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='driver_salary_adjustments_submitted'
    )
    approved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='driver_salary_adjustments_approved'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=240, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_driversalaryadjustment'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=Q(idempotency_key__isnull=False),
                name='uniq_fleet_salary_adjustment_idempotency',
            )
        ]
        indexes = [models.Index(fields=['tenant', 'status', 'adjustment_date'])]


class DriverAdvance(models.Model):
    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        PARTIALLY_RECOVERED = 'PARTIALLY_RECOVERED', 'Partially recovered'
        RECOVERED = 'RECOVERED', 'Recovered'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_advances')
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name='advances')
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    given_date = models.DateField(default=timezone.localdate)
    reference = models.CharField(max_length=120, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_driveradvance'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=Q(idempotency_key__isnull=False),
                name='uniq_fleet_driver_advance_idempotency',
            )
        ]
        indexes = [models.Index(fields=['tenant', 'driver', 'given_date'])]


class DriverAdvanceRecovery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_advance_recoveries')
    advance = models.ForeignKey(DriverAdvance, on_delete=models.PROTECT, related_name='recoveries')
    salary_record = models.ForeignKey(DriverSalaryRecord, on_delete=models.PROTECT, related_name='advance_recoveries')
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    idempotency_key = models.UUIDField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_driveradvancerecovery'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=Q(idempotency_key__isnull=False),
                name='uniq_fleet_advance_recovery_idempotency',
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'salary_record', 'created_at']),
            models.Index(fields=['tenant', 'advance', 'created_at']),
        ]


class DriverPayPolicy(models.Model):
    class Basis(models.TextChoices):
        MONTHLY = 'MONTHLY', 'Monthly salary'
        PER_TRIP = 'PER_TRIP', 'Per trip'
        PER_KILOMETRE = 'PER_KILOMETRE', 'Per kilometre'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_pay_policies')
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name='pay_policies')
    basis = models.CharField(max_length=20, choices=Basis.choices)
    rate = models.DecimalField(max_digits=18, decimal_places=2)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_driverpaypolicy'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'driver', 'effective_from'], name='uniq_driver_pay_policy_effective_start'
            )
        ]
        indexes = [models.Index(fields=['tenant', 'driver', 'effective_from'])]


class DriverTripEarning(models.Model):
    class Basis(models.TextChoices):
        PER_TRIP = 'PER_TRIP', 'Per trip'
        PER_KILOMETRE = 'PER_KILOMETRE', 'Per kilometre'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_trip_earnings')
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name='trip_earnings')
    trip = models.OneToOneField('fleet_trips.FleetTrip', on_delete=models.PROTECT, related_name='driver_earning')
    policy = models.ForeignKey('DriverPayPolicy', on_delete=models.PROTECT, related_name='earnings')
    salary_record = models.ForeignKey(
        'DriverSalaryRecord', null=True, blank=True, on_delete=models.PROTECT, related_name='trip_earnings'
    )
    basis = models.CharField(max_length=20, choices=Basis.choices)
    trip_date = models.DateField()
    units = models.DecimalField(max_digits=12, decimal_places=2)
    rate_snapshot = models.DecimalField(max_digits=18, decimal_places=2)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_drivertripearning'
        app_label = 'fleet_drivers'
        indexes = [models.Index(fields=['tenant', 'driver', 'trip_date'])]


# =============================================================================
# DRIVER SAFETY & SCORECARDS
# =============================================================================


class DriverSafetyEventType(models.TextChoices):
    HARSH_BRAKING = 'HARSH_BRAKING', 'Harsh Braking'
    HARSH_ACCELERATION = 'HARSH_ACCELERATION', 'Harsh Acceleration'
    OVER_SPEEDING = 'OVER_SPEEDING', 'Over Speeding'
    SHARP_TURN = 'SHARP_TURN', 'Sharp Turn'
    LANE_DEVIATION = 'LANE_DEVIATION', 'Lane Deviation'
    DISTRACTED_DRIVING = 'DISTRACTED_DRIVING', 'Distracted Driving'
    FATIGUE_ALERT = 'FATIGUE_ALERT', 'Fatigue Alert'
    SEATBELT_VIOLATION = 'SEATBELT_VIOLATION', 'Seatbelt Violation'
    PHONE_USAGE = 'PHONE_USAGE', 'Phone Usage'


class DriverSafetyEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='driver_safety_events')
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name='safety_events')
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='safety_events'
    )
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='safety_events')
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
    source = models.CharField(max_length=50, default='TELEMATICS')
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_driversafetyevent'
        app_label = 'fleet_drivers'
        indexes = [
            models.Index(fields=['tenant', 'driver', '-occurred_at']),
            models.Index(fields=['tenant', 'vehicle', '-occurred_at']),
            models.Index(fields=['tenant', 'event_type', '-occurred_at']),
        ]


class DriverScoreCard(models.Model):
    class Period(models.TextChoices):
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        YEARLY = 'YEARLY', 'Yearly'

    class Rating(models.TextChoices):
        EXCELLENT = 'EXCELLENT', 'Excellent (5★)'
        GOOD = 'GOOD', 'Good (4★)'
        AVERAGE = 'AVERAGE', 'Average (3★)'
        BELOW_AVERAGE = 'BELOW_AVERAGE', 'Below Average (2★)'
        POOR = 'POOR', 'Poor (1★)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='driver_scorecards')
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name='scorecards')
    period = models.CharField(max_length=10, choices=Period.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    total_trips = models.PositiveIntegerField(default=0)
    total_km = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_hours = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))

    # Safety metrics
    harsh_braking_count = models.PositiveIntegerField(default=0)
    harsh_acceleration_count = models.PositiveIntegerField(default=0)
    over_speeding_count = models.PositiveIntegerField(default=0)
    sharp_turn_count = models.PositiveIntegerField(default=0)
    total_safety_events = models.PositiveIntegerField(default=0)
    safety_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('100.00'))

    # Operational metrics
    on_time_delivery_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    fuel_efficiency_kmpl = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('0.00'))
    fuel_efficiency_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    idle_time_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    # Composite scores
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    rating = models.CharField(max_length=20, choices=Rating.choices, default=Rating.AVERAGE)

    # Bonuses/penalties
    bonus_eligible = models.BooleanField(default=False)
    bonus_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    penalty_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    calculated_at = models.DateTimeField(auto_now_add=True)
    calculated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        db_table = 'fleet_driverscorecard'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'driver', 'period', 'period_start'], name='uniq_driver_scorecard')
        ]
        indexes = [
            models.Index(fields=['tenant', 'driver', '-period_start']),
            models.Index(fields=['tenant', 'period', '-period_start']),
            models.Index(fields=['tenant', 'rating', '-period_start']),
        ]


class DriverBonus(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        PAID = 'PAID', 'Paid'
        REJECTED = 'REJECTED', 'Rejected'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='driver_bonuses')
    driver = models.ForeignKey(FleetDriver, on_delete=models.PROTECT, related_name='bonuses')
    scorecard = models.ForeignKey('DriverScoreCard', on_delete=models.PROTECT, related_name='bonuses')
    bonus_type = models.CharField(max_length=50)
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
        db_table = 'fleet_driverbonus'
        app_label = 'fleet_drivers'
        indexes = [
            models.Index(fields=['tenant', 'driver', '-created_at']),
            models.Index(fields=['tenant', 'status', '-created_at']),
        ]


# =============================================================================
# DRIVER VIOLATIONS & ATTENDANCE
# =============================================================================


class FleetDriverViolation(models.Model):
    class ViolationType(models.TextChoices):
        SPEEDING = 'SPEEDING', 'Speeding'
        RED_LIGHT = 'RED_LIGHT', 'Red Light Violation'
        WRONG_LANE = 'WRONG_LANE', 'Wrong Lane'
        OVERLOADING = 'OVERLOADING', 'Overloading'
        FATIGUE = 'FATIGUE', 'Fatigue/Driver Hours Violation'
        ACCIDENT = 'ACCIDENT', 'Accident'
        NEAR_MISS = 'NEAR_MISS', 'Near Miss'
        DOCUMENT = 'DOCUMENT', 'Document Violation'
        OTHER = 'OTHER', 'Other'

    class Severity(models.TextChoices):
        MINOR = 'MINOR', 'Minor'
        MAJOR = 'MAJOR', 'Major'
        CRITICAL = 'CRITICAL', 'Critical'
        FATAL = 'FATAL', 'Fatal'

    class Status(models.TextChoices):
        REPORTED = 'REPORTED', 'Reported'
        UNDER_INVESTIGATION = 'UNDER_INVESTIGATION', 'Under Investigation'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        DISPUTED = 'DISPUTED', 'Disputed'
        CLOSED = 'CLOSED', 'Closed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_violations')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_driver_violations'
    )
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name='violations')

    violation_type = models.CharField(max_length=16, choices=ViolationType.choices)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.MINOR)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.REPORTED)

    occurred_at = models.DateTimeField()
    location = models.CharField(max_length=200, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    description = models.TextField()
    police_report_number = models.CharField(max_length=50, blank=True)
    fine_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    # Vehicle context
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', null=True, blank=True, on_delete=models.SET_NULL)
    trip = models.ForeignKey('fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL)

    # Evidence
    photos = models.JSONField(default=list, blank=True)
    documents = models.JSONField(default=list, blank=True)

    # Resolution
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='resolved_driver_violations'
    )
    resolution_notes = models.TextField(blank=True)
    corrective_action = models.TextField(blank=True)

    reported_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='reported_driver_violations'
    )
    reported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetdriverviolation'
        app_label = 'fleet_drivers'
        indexes = [
            models.Index(fields=['tenant', 'branch', 'driver', 'occurred_at']),
            models.Index(fields=['tenant', 'branch', 'status', 'occurred_at']),
            models.Index(fields=['tenant', 'branch', 'violation_type']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the violation.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetDriverAttendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = 'PRESENT', 'Present'
        ABSENT = 'ABSENT', 'Absent'
        LATE = 'LATE', 'Late'
        HALF_DAY = 'HALF_DAY', 'Half Day'
        ON_LEAVE = 'ON_LEAVE', 'On Leave'
        HOLIDAY = 'HOLIDAY', 'Holiday'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_driver_attendance')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_driver_attendance'
    )
    driver = models.ForeignKey(FleetDriver, on_delete=models.CASCADE, related_name='attendance_records')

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
    leave = models.ForeignKey('DriverLeave', null=True, blank=True, on_delete=models.SET_NULL)

    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='recorded_driver_attendance'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetdriverattendance'
        app_label = 'fleet_drivers'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'driver', 'date'], name='uniq_driver_attendance_date'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'branch', 'driver', 'date']),
            models.Index(fields=['tenant', 'branch', 'status', 'date']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the attendance record.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


# =============================================================================
# DISPATCH CHECKLISTS (shared with operations)
# =============================================================================


class FleetDispatchChecklist(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'
        WAIVED = 'WAIVED', 'Waived'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_dispatch_checklists')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_dispatch_checklists'
    )
    dispatch_plan = models.ForeignKey(
        'fleet_trips.FleetDispatchPlan', on_delete=models.CASCADE, related_name='checklists'
    )
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='dispatch_checklists')

    template = models.ForeignKey('FleetDispatchChecklistTemplate', null=True, blank=True, on_delete=models.SET_NULL)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)

    verified_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='verified_dispatch_checklists'
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    loading_started_at = models.DateTimeField(null=True, blank=True)
    loading_completed_at = models.DateTimeField(null=True, blank=True)
    loaded_weight_kg = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    seal_number = models.CharField(max_length=50, blank=True)
    seal_verified = models.BooleanField(default=False)

    notes = models.TextField(blank=True)
    failure_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetdispatchchecklist'
        app_label = 'fleet_drivers'
        indexes = [
            models.Index(fields=['tenant', 'branch', 'trip', 'status']),
            models.Index(fields=['tenant', 'branch', 'dispatch_plan']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the dispatch checklist.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetDispatchChecklistTemplate(models.Model):
    """Templates for dispatch checklists."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_dispatch_checklist_templates')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_dispatch_checklist_templates'
    )

    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    # Checklist items as JSON
    items = models.JSONField(default=list)  # [{"id": "...", "text": "...", "required": true, "category": "..."}]

    vehicle_types = models.JSONField(default=list, blank=True)  # Applicable vehicle types
    cargo_types = models.JSONField(default=list, blank=True)  # Applicable cargo types

    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)

    created_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='created_dispatch_templates'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetdispatchchecklisttemplate'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'branch'], condition=models.Q(is_default=True), name='uniq_default_dispatch_template'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'branch', 'is_active']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the template.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class FleetDispatchChecklistItem(models.Model):
    """Individual items in a dispatch checklist."""

    class Category(models.TextChoices):
        VEHICLE = 'VEHICLE', 'Vehicle Checks'
        DRIVER = 'DRIVER', 'Driver Checks'
        LOADING = 'LOADING', 'Loading Checks'
        DOCUMENTS = 'DOCUMENTS', 'Document Checks'
        SAFETY = 'SAFETY', 'Safety Checks'
        CUSTOMER = 'CUSTOMER', 'Customer Checks'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_dispatch_checklist_items')
    checklist = models.ForeignKey(
        'fleet_drivers.FleetDispatchChecklist', on_delete=models.CASCADE, related_name='items'
    )

    sequence = models.PositiveIntegerField()
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.VEHICLE)
    description = models.CharField(max_length=200)
    template_item_id = models.CharField(max_length=50, blank=True)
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
        db_table = 'fleet_fleetdispatchchecklistitem'
        constraints = [
            models.UniqueConstraint(fields=['checklist', 'sequence'], name='uniq_checklist_item_sequence'),
        ]
        ordering = ['checklist', 'sequence']

    def save(self, *args, **kwargs):
        if not self.tenant_id and self.checklist_id:
            self.tenant_id = self.checklist.tenant_id
        if not self.branch_id and self.checklist_id:
            self.branch_id = self.checklist.branch_id
        super().save(*args, **kwargs)


# =============================================================================
# TRIP RESCHEDULE & DISPATCH EXCEPTIONS
# =============================================================================


class FleetDispatchException(models.Model):
    """Dispatch exceptions and incident management."""

    class ExceptionType(models.TextChoices):
        VEHICLE_BREAKDOWN = 'VEHICLE_BREAKDOWN', 'Vehicle Breakdown'
        DRIVER_ISSUE = 'DRIVER_ISSUE', 'Driver Issue'
        LOADING_ISSUE = 'LOADING_ISSUE', 'Loading Issue'
        CUSTOMER_ISSUE = 'CUSTOMER_ISSUE', 'Customer Issue'
        ROUTE_DEVIATION = 'ROUTE_DEVIATION', 'Route Deviation'
        ACCIDENT = 'ACCIDENT', 'Accident'
        DELAY = 'DELAY', 'Delay'
        DOCUMENT_MISSING = 'DOCUMENT_MISSING', 'Missing Document'
        OTHER = 'OTHER', 'Other'

    class Severity(models.TextChoices):
        LOW = 'LOW', 'Low'
        MEDIUM = 'MEDIUM', 'Medium'
        HIGH = 'HIGH', 'High'
        CRITICAL = 'CRITICAL', 'Critical'

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        RESOLVED = 'RESOLVED', 'Resolved'
        ESCALATED = 'ESCALATED', 'Escalated'
        CLOSED = 'CLOSED', 'Closed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_dispatch_exceptions')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='fleet_dispatch_exceptions'
    )

    # Context
    dispatch_plan = models.ForeignKey('fleet_trips.FleetDispatchPlan', null=True, blank=True, on_delete=models.SET_NULL)
    trip = models.ForeignKey('fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL)
    vehicle = models.ForeignKey('fleet_vehicles.FleetVehicle', null=True, blank=True, on_delete=models.SET_NULL)
    driver = models.ForeignKey('fleet_drivers.FleetDriver', null=True, blank=True, on_delete=models.SET_NULL)
    customer = models.ForeignKey('fleet.FleetCustomer', null=True, blank=True, on_delete=models.SET_NULL)
    order = models.ForeignKey('fleet_billing.TransportOrder', null=True, blank=True, on_delete=models.SET_NULL)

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
    assigned_to = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_dispatch_exceptions'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='acknowledged_dispatch_exceptions'
    )

    # Resolution
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='resolved_dispatch_exceptions'
    )
    resolution_notes = models.TextField(blank=True)
    root_cause = models.TextField(blank=True)
    corrective_action = models.TextField(blank=True)

    # Impact
    delay_minutes = models.PositiveIntegerField(default=0)
    cost_impact = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    customer_impact = models.BooleanField(default=False)

    # Escalation
    escalated = models.BooleanField(default=False)
    escalated_at = models.DateTimeField(null=True, blank=True)
    escalated_to = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='escalated_dispatch_exceptions'
    )

    # Evidence
    photos = models.JSONField(default=list, blank=True)
    documents = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetdispatchexception'
        indexes = [
            models.Index(fields=['tenant', 'branch', 'status', 'occurred_at']),
            models.Index(fields=['tenant', 'branch', 'trip', 'status']),
            models.Index(fields=['tenant', 'branch', 'exception_type', 'severity']),
            models.Index(fields=['tenant', 'branch', 'assigned_to', 'status']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the dispatch exception.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)
