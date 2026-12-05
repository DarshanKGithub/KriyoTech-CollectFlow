import uuid
from decimal import Decimal

from django.db import models
from django.utils import timezone

from accounts.models import User
from tenants.models import Tenant

# =============================================================================
# MARKET TRUCK / OWNER-OPERATOR MANAGEMENT
# =============================================================================


class MarketTruckOwner(models.Model):
    class OwnerType(models.TextChoices):
        INDIVIDUAL = 'INDIVIDUAL', 'Individual Owner'
        COMPANY = 'COMPANY', 'Company / Fleet Owner'
        AGGREGATOR = 'AGGREGATOR', 'Vehicle Aggregator'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'
        BLACKLISTED = 'BLACKLISTED', 'Blacklisted'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='market_truck_owners')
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
    status = models.CharField(
        max_length=16,
        choices=[
            ('ACTIVE', 'Active'),
            ('INACTIVE', 'Inactive'),
            ('BLACKLISTED', 'Blacklisted'),
        ],
        default='ACTIVE',
    )
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_owners_verified'
    )

    # Performance metrics
    total_vehicles = models.PositiveIntegerField(default=0)
    active_vehicles = models.PositiveIntegerField(default=0)
    total_trips = models.PositiveIntegerField(default=0)
    on_time_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal('0.00'))

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_owners_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_markettruckowner'
        app_label = 'fleet_market_truck'
        indexes = [
            models.Index(fields=['tenant', 'status', 'owner_type']),
            models.Index(fields=['tenant', 'phone']),
            models.Index(fields=['tenant', 'is_verified']),
        ]


class MarketTruck(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'
        MAINTENANCE = 'MAINTENANCE', 'Under Maintenance'
        OFF_HIRE = 'OFF_HIRE', 'Off Hire'

    class OwnershipType(models.TextChoices):
        FULL_OWNER = 'FULL_OWNER', 'Fully Owned by Owner'
        LEASED = 'LEASED', 'Leased'
        EMI = 'EMI', 'On EMI/Loan'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='market_trucks')
    owner = models.ForeignKey('MarketTruckOwner', on_delete=models.PROTECT, related_name='trucks')
    vehicle_number = models.CharField(max_length=24)
    normalized_registration = models.CharField(max_length=24)
    make_model = models.CharField(max_length=120, blank=True)
    vehicle_type = models.CharField(max_length=40, blank=True)
    capacity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    capacity_unit = models.CharField(max_length=16, blank=True)

    ownership_type = models.CharField(
        max_length=16,
        choices=[
            ('FULL_OWNER', 'Fully Owned by Owner'),
            ('LEASED', 'Leased'),
            ('EMI', 'On EMI/Loan'),
        ],
        default='FULL_OWNER',
    )
    status = models.CharField(
        max_length=16,
        choices=[
            ('ACTIVE', 'Active'),
            ('INACTIVE', 'Inactive'),
            ('MAINTENANCE', 'Under Maintenance'),
            ('OFF_HIRE', 'Off Hire'),
        ],
        default='ACTIVE',
    )

    # Compliance documents
    rc_expiry = models.DateField(null=True, blank=True)
    fitness_expiry = models.DateField(null=True, blank=True)
    insurance_expiry = models.DateField(null=True, blank=True)
    permit_expiry = models.DateField(null=True, blank=True)
    puc_expiry = models.DateField(null=True, blank=True)

    # Commercial terms
    daily_hire_charge = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    km_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    monthly_minimum_km = models.PositiveIntegerField(default=0)
    fuel_surcharge_per_km = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))

    # Current assignment
    assigned_driver = models.ForeignKey(
        'fleet_drivers.FleetDriver',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assigned_market_trucks',
    )
    current_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    # Performance
    total_trips = models.PositiveIntegerField(default=0)
    total_km = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_earnings = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_trucks_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_markettruck'
        app_label = 'fleet_market_truck'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'normalized_registration'], name='uniq_market_truck_registration')
        ]
        indexes = [
            models.Index(fields=['tenant', 'owner', 'status']),
            models.Index(fields=['tenant', 'vehicle_number']),
            models.Index(fields=['tenant', 'status', 'vehicle_type']),
        ]


class MarketTruckAdvance(models.Model):
    class AdvanceType(models.TextChoices):
        OWNER_ADVANCE = 'OWNER_ADVANCE', 'Owner Advance'
        DRIVER_ADVANCE = 'DRIVER_ADVANCE', 'Driver Advance'
        FUEL_ADVANCE = 'FUEL_ADVANCE', 'Fuel Advance'
        REPAIR_ADVANCE = 'REPAIR_ADVANCE', 'Repair Advance'
        EMERGENCY_ADVANCE = 'EMERGENCY_ADVANCE', 'Emergency Advance'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        DISBURSED = 'DISBURSED', 'Disbursed'
        RECOVERED = 'RECOVERED', 'Fully Recovered'
        PARTIALLY_RECOVERED = 'PARTIALLY_RECOVERED', 'Partially Recovered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='market_truck_advances')
    advance_number = models.CharField(max_length=32)
    owner = models.ForeignKey('MarketTruckOwner', on_delete=models.PROTECT, related_name='advances')
    truck = models.ForeignKey('MarketTruck', null=True, blank=True, on_delete=models.SET_NULL, related_name='advances')
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='market_truck_advances',
    )
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='market_truck_advances'
    )

    advance_type = models.CharField(
        max_length=20,
        choices=[
            ('OWNER_ADVANCE', 'Owner Advance'),
            ('DRIVER_ADVANCE', 'Driver Advance'),
            ('FUEL_ADVANCE', 'Fuel Advance'),
            ('REPAIR_ADVANCE', 'Repair Advance'),
            ('EMERGENCY_ADVANCE', 'Emergency Advance'),
            ('OTHER', 'Other'),
        ],
        default='OWNER_ADVANCE',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    purpose = models.CharField(max_length=240)
    disbursed_at = models.DateTimeField(null=True, blank=True)
    disbursed_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='market_advances_disbursed'
    )

    # Recovery
    recovery_mode = models.CharField(
        max_length=20,
        choices=[
            ('PER_TRIP', 'Per Trip'),
            ('PER_KM', 'Per KM'),
            ('PERCENTAGE', 'Percentage of Trip Value'),
            ('FIXED_MONTHLY', 'Fixed Monthly'),
            ('MANUAL', 'Manual'),
        ],
        default='PER_TRIP',
    )
    recovery_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_recovered = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    recovery_count = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=24,
        choices=[
            ('PENDING', 'Pending Approval'),
            ('APPROVED', 'Approved'),
            ('DISBURSED', 'Disbursed'),
            ('RECOVERED', 'Fully Recovered'),
            ('PARTIALLY_RECOVERED', 'Partially Recovered'),
            ('CANCELLED', 'Cancelled'),
        ],
        default='PENDING',
    )
    approved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_advances_approved'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.TextField(blank=True)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_advances_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_markettruckadvance'
        app_label = 'fleet_market_truck'
        constraints = [models.UniqueConstraint(fields=['tenant', 'advance_number'], name='uniq_market_advance_number')]
        indexes = [
            models.Index(fields=['tenant', 'owner', 'status']),
            models.Index(fields=['tenant', 'truck', 'status']),
            models.Index(fields=['tenant', 'driver', 'status']),
        ]


class MarketTruckTripSettlement(models.Model):
    class SettlementType(models.TextChoices):
        FULL = 'FULL', 'Full Settlement'
        PARTIAL = 'PARTIAL', 'Partial Settlement'
        ADVANCE_RECOVERY = 'ADVANCE_RECOVERY', 'Advance Recovery Only'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        GENERATED = 'GENERATED', 'Generated'
        SENT = 'SENT', 'Sent to Owner'
        ACKNOWLEDGED = 'ACKNOWLEDGED', 'Acknowledged by Owner'
        PAID = 'PAID', 'Paid'
        DISPUTED = 'DISPUTED', 'Disputed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='market_truck_settlements')
    settlement_number = models.CharField(max_length=32)
    owner = models.ForeignKey('MarketTruckOwner', on_delete=models.PROTECT, related_name='trip_settlements')
    truck = models.ForeignKey('MarketTruck', on_delete=models.PROTECT, related_name='trip_settlements')
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='market_trip_settlements',
    )
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.PROTECT, related_name='market_truck_settlement')

    settlement_type = models.CharField(
        max_length=16,
        choices=[
            ('FULL', 'Full Settlement'),
            ('PARTIAL', 'Partial Settlement'),
            ('ADVANCE_RECOVERY', 'Advance Recovery Only'),
        ],
        default='FULL',
    )
    status = models.CharField(
        max_length=16,
        choices=[
            ('DRAFT', 'Draft'),
            ('GENERATED', 'Generated'),
            ('SENT', 'Sent to Owner'),
            ('ACKNOWLEDGED', 'Acknowledged by Owner'),
            ('PAID', 'Paid'),
            ('DISPUTED', 'Disputed'),
            ('CANCELLED', 'Cancelled'),
        ],
        default='DRAFT',
    )

    # Period
    period_start = models.DateField()
    period_end = models.DateField()

    # Revenue
    trip_freight = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    detention_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    other_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    gross_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # Deductions
    hire_charge = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    km_charge = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    fuel_surcharge = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    toll_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    repair_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    damage_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    penalty_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    tds_deduction = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    other_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_deductions = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    # Advance Recovery
    advance_recovery = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    advances_recovered = models.JSONField(default=list, blank=True)

    # Net Payable
    net_payable = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # TDS
    tds_applicable = models.BooleanField(default=True)
    tds_section = models.CharField(max_length=20, default='194C')
    tds_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('1.00'))
    tds_certificate_number = models.CharField(max_length=40, blank=True)

    generated_at = models.DateTimeField(null=True, blank=True)
    generated_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='market_settlements_generated'
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='market_settlements_paid')
    payment_reference = models.CharField(max_length=120, blank=True)

    dispute_notes = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)
    dispute_resolved_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='market_settlements_dispute_resolved'
    )

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_settlements_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_markettrucktripsettlement'
        app_label = 'fleet_market_truck'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'settlement_number'], name='uniq_market_truck_settlement_number')
        ]
        indexes = [
            models.Index(fields=['tenant', 'owner', 'status']),
            models.Index(fields=['tenant', 'truck', 'period_start', 'period_end']),
            models.Index(fields=['tenant', 'trip']),
        ]


class MarketTruckPayment(models.Model):
    class PaymentType(models.TextChoices):
        TRIP_SETTLEMENT = 'TRIP_SETTLEMENT', 'Trip Settlement'
        ADVANCE_RECOVERY = 'ADVANCE_RECOVERY', 'Advance Recovery'
        REIMBURSEMENT = 'REIMBURSEMENT', 'Reimbursement'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PROCESSING = 'PROCESSING', 'Processing'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='market_truck_payments')
    owner = models.ForeignKey('MarketTruckOwner', on_delete=models.PROTECT, related_name='payments')
    settlement = models.ForeignKey(
        'MarketTruckTripSettlement', null=True, blank=True, on_delete=models.SET_NULL, related_name='payments'
    )
    advance = models.ForeignKey(
        'MarketTruckAdvance', null=True, blank=True, on_delete=models.SET_NULL, related_name='recovery_payments'
    )

    payment_type = models.CharField(
        max_length=20,
        choices=[
            ('TRIP_SETTLEMENT', 'Trip Settlement'),
            ('ADVANCE_RECOVERY', 'Advance Recovery'),
            ('REIMBURSEMENT', 'Reimbursement'),
            ('OTHER', 'Other'),
        ],
        default='TRIP_SETTLEMENT',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    tds_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    net_amount = models.DecimalField(max_digits=18, decimal_places=2)

    status = models.CharField(
        max_length=16,
        choices=[
            ('PENDING', 'Pending'),
            ('PROCESSING', 'Processing'),
            ('COMPLETED', 'Completed'),
            ('FAILED', 'Failed'),
            ('REFUNDED', 'Refunded'),
        ],
        default='PENDING',
    )
    payment_mode = models.CharField(
        max_length=20,
        choices=[
            ('BANK', 'Bank Transfer'),
            ('UPI', 'UPI'),
            ('CHEQUE', 'Cheque'),
            ('CASH', 'Cash'),
            ('WALLET', 'Wallet'),
        ],
        default='BANK',
    )
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True, unique=True)

    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='market_payments_made')

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_payments_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_markettruckpayment'
        app_label = 'fleet_market_truck'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=models.Q(idempotency_key__isnull=False),
                name='uniq_market_payment_idempotency',
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'owner', 'status']),
            models.Index(fields=['tenant', 'settlement']),
            models.Index(fields=['tenant', 'paid_at']),
        ]


class MarketTruckDeductionRule(models.Model):
    class DeductionType(models.TextChoices):
        HIRE_CHARGE = 'HIRE_CHARGE', 'Daily Hire Charge'
        KM_CHARGE = 'KM_CHARGE', 'Per KM Charge'
        FUEL_SURCHARGE = 'FUEL_SURCHARGE', 'Fuel Surcharge'
        TOLL = 'TOLL', 'Toll Deduction'
        REPAIR = 'REPAIR', 'Repair Deduction'
        DAMAGE = 'DAMAGE', 'Damage Deduction'
        PENALTY = 'PENALTY', 'Penalty'
        TDS = 'TDS', 'TDS Deduction'
        ADVANCE_RECOVERY = 'ADVANCE_RECOVERY', 'Advance Recovery'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='market_truck_deduction_rules')
    owner = models.ForeignKey(
        'MarketTruckOwner', null=True, blank=True, on_delete=models.SET_NULL, related_name='deduction_rules'
    )
    truck = models.ForeignKey(
        'MarketTruck', null=True, blank=True, on_delete=models.SET_NULL, related_name='deduction_rules'
    )
    deduction_type = models.CharField(
        max_length=20,
        choices=[
            ('HIRE_CHARGE', 'Daily Hire Charge'),
            ('KM_CHARGE', 'Per KM Charge'),
            ('FUEL_SURCHARGE', 'Fuel Surcharge'),
            ('TOLL', 'Toll Deduction'),
            ('REPAIR', 'Repair Deduction'),
            ('DAMAGE', 'Damage Deduction'),
            ('PENALTY', 'Penalty'),
            ('TDS', 'TDS Deduction'),
            ('ADVANCE_RECOVERY', 'Advance Recovery'),
            ('OTHER', 'Other'),
        ],
    )
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)

    # Calculation
    is_percentage = models.BooleanField(default=False)
    rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    unit = models.CharField(max_length=20, blank=True)

    # Conditions
    min_trips = models.PositiveIntegerField(default=0)
    max_amount_per_trip = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    applies_to = models.CharField(
        max_length=20,
        choices=[
            ('ALL', 'All Trips'),
            ('LOCAL', 'Local Only'),
            ('OUTSTATION', 'Outstation Only'),
        ],
        default='ALL',
    )

    is_active = models.BooleanField(default=True)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    priority = models.PositiveIntegerField(default=0)

    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='market_deduction_rules_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_markettruckdeductionrule'
        app_label = 'fleet_market_truck'
        indexes = [
            models.Index(fields=['tenant', 'owner', 'is_active']),
            models.Index(fields=['tenant', 'deduction_type', 'is_active']),
        ]
