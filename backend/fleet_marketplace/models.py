import uuid
from decimal import Decimal

from django.db import models

from accounts.models import User
from tenants.models import Tenant


class Shipper(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'
        VERIFIED = 'VERIFIED', 'Verified'
        SUSPENDED = 'SUSPENDED', 'Suspended'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='shippers')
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

    bank_account_number = models.CharField(max_length=40, blank=True)
    bank_ifsc = models.CharField(max_length=16, blank=True)
    bank_name = models.CharField(max_length=120, blank=True)
    account_holder_name = models.CharField(max_length=160, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='shippers_verified'
    )
    kyc_documents = models.JSONField(default=list, blank=True)

    total_loads_posted = models.PositiveIntegerField(default=0)
    total_loads_matched = models.PositiveIntegerField(default=0)
    total_freight_value = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal('0.00'))
    on_time_payment_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    preferred_payment_terms = models.PositiveIntegerField(default=30)
    auto_accept_bids = models.BooleanField(default=False)
    min_bid_margin = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='shippers_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_shipper'
        app_label = 'fleet_marketplace'
        indexes = [
            models.Index(fields=['tenant', 'status', 'is_verified']),
            models.Index(fields=['tenant', 'city', 'state']),
        ]


class Transporter(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'
        VERIFIED = 'VERIFIED', 'Verified'
        SUSPENDED = 'SUSPENDED', 'Suspended'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='transporters')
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

    owned_vehicles = models.PositiveIntegerField(default=0)
    hired_vehicles = models.PositiveIntegerField(default=0)
    vehicle_types = models.JSONField(default=list, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='transporters_verified'
    )

    total_bids_placed = models.PositiveIntegerField(default=0)
    total_loads_won = models.PositiveIntegerField(default=0)
    total_loads_completed = models.PositiveIntegerField(default=0)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal('0.00'))
    on_time_delivery_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    preferred_routes = models.JSONField(default=list, blank=True)
    preferred_vehicle_types = models.JSONField(default=list, blank=True)
    min_load_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='transporters_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_transporter'
        app_label = 'fleet_marketplace'
        indexes = [
            models.Index(fields=['tenant', 'status', 'is_verified']),
            models.Index(fields=['tenant', 'city', 'state']),
        ]


class FreightLoad(models.Model):
    class LoadType(models.TextChoices):
        FTL = 'FTL', 'Full Truck Load'
        LTL = 'LTL', 'Less Than Truck Load'
        CONTAINER = 'CONTAINER', 'Container'
        REEFER = 'REEFER', 'Reefer/Cold Chain'
        OVERSIZE = 'OVERSIZE', 'Oversize/Overweight'
        HAZARDOUS = 'HAZARDOUS', 'Hazardous Materials'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PUBLISHED = 'PUBLISHED', 'Published - Open for Bids'
        BIDDING = 'BIDDING', 'Bidding in Progress'
        AWARDED = 'AWARDED', 'Awarded to Transporter'
        CONFIRMED = 'CONFIRMED', 'Confirmed by Transporter'
        IN_TRANSIT = 'IN_TRANSIT', 'In Transit'
        DELIVERED = 'DELIVERED', 'Delivered'
        COMPLETED = 'COMPLETED', 'Completed & Paid'
        CANCELLED = 'CANCELLED', 'Cancelled'
        EXPIRED = 'EXPIRED', 'Expired (No bids)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='freight_loads')
    load_number = models.CharField(max_length=32)
    shipper = models.ForeignKey('Shipper', on_delete=models.PROTECT, related_name='posted_loads')

    load_type = models.CharField(max_length=16, choices=LoadType.choices, default=LoadType.FTL)
    commodity = models.CharField(max_length=120)
    commodity_description = models.TextField(blank=True)
    weight_kg = models.DecimalField(max_digits=12, decimal_places=3)
    volume_cbm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    package_count = models.PositiveIntegerField(default=1)
    package_type = models.CharField(max_length=40, blank=True)

    length_cm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    width_cm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    origin = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination = models.CharField(max_length=180)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    distance_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    route_waypoints = models.JSONField(default=list, blank=True)

    pickup_from = models.DateTimeField()
    pickup_to = models.DateTimeField()
    delivery_by = models.DateTimeField()
    estimated_transit_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    required_vehicle_type = models.CharField(max_length=40, blank=True)
    required_capacity_kg = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    requires_reefer = models.BooleanField(default=False)
    reefer_temp_min = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    reefer_temp_max = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    requires_hazardous_permit = models.BooleanField(default=False)
    hazardous_class = models.CharField(max_length=20, blank=True)

    budget_freight = models.DecimalField(max_digits=14, decimal_places=2)
    min_expected_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    payment_terms_days = models.PositiveIntegerField(default=30)
    payment_mode = models.CharField(
        max_length=20,
        choices=[
            ('BANK', 'Bank Transfer'),
            ('UPI', 'UPI'),
            ('CHEQUE', 'Cheque'),
            ('ESCROW', 'Platform Escrow'),
        ],
        default='ESCROW',
    )

    bidding_ends_at = models.DateTimeField()
    min_bid_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    auto_award = models.BooleanField(default=False)
    auto_award_criteria = models.CharField(
        max_length=20,
        choices=[
            ('LOWEST', 'Lowest Bid'),
            ('HIGHEST_RATED', 'Highest Rated Transporter'),
            ('FASTEST', 'Fastest Transit'),
        ],
        default='LOWEST',
    )

    documents = models.JSONField(default=list, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    awarded_transporter = models.ForeignKey(
        'Transporter', null=True, blank=True, on_delete=models.SET_NULL, related_name='awarded_loads'
    )
    awarded_bid = models.ForeignKey(
        'LoadBid', null=True, blank=True, on_delete=models.SET_NULL, related_name='awarded_loads'
    )
    awarded_at = models.DateTimeField(null=True, blank=True)

    linked_trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='marketplace_loads'
    )

    view_count = models.PositiveIntegerField(default=0)
    bid_count = models.PositiveIntegerField(default=0)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='loads_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_freightload'
        app_label = 'fleet_marketplace'
        constraints = [models.UniqueConstraint(fields=['tenant', 'load_number'], name='uniq_freight_load_number')]
        indexes = [
            models.Index(fields=['tenant', 'shipper', 'status']),
            models.Index(fields=['tenant', 'status', 'pickup_from']),
            models.Index(fields=['tenant', 'origin', 'destination', 'status']),
            models.Index(fields=['tenant', 'required_vehicle_type', 'status']),
            models.Index(fields=['tenant', 'bidding_ends_at', 'status']),
        ]


class LoadBid(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = 'SUBMITTED', 'Submitted'
        WITHDRAWN = 'WITHDRAWN', 'Withdrawn'
        REJECTED = 'REJECTED', 'Rejected'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        COUNTERED = 'COUNTERED', 'Counter-offered'
        EXPIRED = 'EXPIRED', 'Expired'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='load_bids')
    load = models.ForeignKey('FreightLoad', on_delete=models.CASCADE, related_name='bids')
    transporter = models.ForeignKey('Transporter', on_delete=models.PROTECT, related_name='bids')

    bid_amount = models.DecimalField(max_digits=14, decimal_places=2)
    rate_per_km = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    includes_toll = models.BooleanField(default=True)
    includes_loading_unloading = models.BooleanField(default=True)
    includes_gst = models.BooleanField(default=True)

    proposed_vehicle_type = models.CharField(max_length=40, blank=True)
    proposed_vehicle_number = models.CharField(max_length=24, blank=True)
    proposed_driver_name = models.CharField(max_length=160, blank=True)
    estimated_transit_hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    payment_terms_days = models.PositiveIntegerField(null=True, blank=True)
    advance_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    advance_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    vehicle_documents = models.JSONField(default=list, blank=True)
    driver_documents = models.JSONField(default=list, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    submitted_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    responded_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='bid_responses'
    )
    response_notes = models.TextField(blank=True)

    counter_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    counter_notes = models.TextField(blank=True)
    counter_at = models.DateTimeField(null=True, blank=True)
    counter_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='bid_counters')

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_loadbid'
        app_label = 'fleet_marketplace'
        constraints = [
            models.UniqueConstraint(fields=['load', 'transporter'], name='uniq_transporter_bid_per_load'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'load', 'status']),
            models.Index(fields=['tenant', 'transporter', 'status']),
            models.Index(fields=['tenant', 'bid_amount']),
        ]


class LoadContract(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ACTIVE = 'ACTIVE', 'Active'
        COMPLETED = 'COMPLETED', 'Completed'
        DISPUTED = 'DISPUTED', 'Disputed'
        TERMINATED = 'TERMINATED', 'Terminated'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='load_contracts')
    contract_number = models.CharField(max_length=32)
    load = models.OneToOneField('FreightLoad', on_delete=models.PROTECT, related_name='contract')
    shipper = models.ForeignKey('Shipper', on_delete=models.PROTECT, related_name='contracts')
    transporter = models.ForeignKey('Transporter', on_delete=models.PROTECT, related_name='contracts')
    bid = models.ForeignKey('LoadBid', on_delete=models.PROTECT, related_name='contracts')

    agreed_freight = models.DecimalField(max_digits=14, decimal_places=2)
    payment_terms_days = models.PositiveIntegerField()
    advance_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    advance_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    penalty_per_day_delay = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    detention_free_hours = models.PositiveIntegerField(default=2)
    detention_rate_per_hour = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    transit_insurance_required = models.BooleanField(default=True)
    insurance_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    insurance_policy_number = models.CharField(max_length=80, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    activated_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    dispute_notes = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='load_contracts_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_loadcontract'
        app_label = 'fleet_marketplace'
        constraints = [models.UniqueConstraint(fields=['tenant', 'contract_number'], name='uniq_load_contract_number')]
        indexes = [
            models.Index(fields=['tenant', 'shipper', 'status']),
            models.Index(fields=['tenant', 'transporter', 'status']),
        ]


class LoadPayment(models.Model):
    class PaymentType(models.TextChoices):
        ADVANCE = 'ADVANCE', 'Advance Payment'
        MILESTONE = 'MILESTONE', 'Milestone Payment'
        FINAL = 'FINAL', 'Final Payment'
        DETENTION = 'DETENTION', 'Detention Payment'
        PENALTY = 'PENALTY', 'Penalty'
        REFUND = 'REFUND', 'Refund'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PROCESSING = 'PROCESSING', 'Processing'
        HELD = 'HELD', 'Held in Escrow'
        RELEASED = 'RELEASED', 'Released to Transporter'
        REFUNDED = 'REFUNDED', 'Refunded to Shipper'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='load_payments')
    contract = models.ForeignKey('LoadContract', on_delete=models.PROTECT, related_name='payments')
    load = models.ForeignKey('FreightLoad', on_delete=models.PROTECT, related_name='payments')

    payment_type = models.CharField(max_length=12, choices=PaymentType.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)

    held_in_escrow = models.BooleanField(default=False)
    escrow_released_at = models.DateTimeField(null=True, blank=True)
    escrow_released_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='load_escrow_releases'
    )

    payment_mode = models.CharField(
        max_length=20,
        choices=[
            ('BANK', 'Bank Transfer'),
            ('UPI', 'UPI'),
            ('CHEQUE', 'Cheque'),
            ('ESCROW', 'Platform Escrow'),
        ],
        default='ESCROW',
    )
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)

    tds_deducted = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    tds_section = models.CharField(max_length=20, default='194C')
    tds_certificate_number = models.CharField(max_length=40, blank=True)

    triggered_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='load_payments_triggered'
    )
    released_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='load_payments_released'
    )
    released_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_loadpayment'
        app_label = 'fleet_marketplace'
        indexes = [
            models.Index(fields=['tenant', 'contract', 'payment_type']),
            models.Index(fields=['tenant', 'load', 'status']),
            models.Index(fields=['tenant', 'status', 'created_at']),
        ]


class LoadReview(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='load_reviews')
    load = models.OneToOneField('FreightLoad', on_delete=models.CASCADE, related_name='review')
    contract = models.ForeignKey('LoadContract', on_delete=models.PROTECT, related_name='reviews')

    transporter_rating = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_punctuality = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_communication = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_vehicle_condition = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_driver_behavior = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    transporter_feedback = models.TextField(blank=True)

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
        db_table = 'fleet_loadreview'
        app_label = 'fleet_marketplace'
        indexes = [
            models.Index(fields=['tenant', 'load']),
        ]


class MarketplaceDispute(models.Model):
    class DisputeType(models.TextChoices):
        PAYMENT = 'PAYMENT', 'Payment Dispute'
        DELIVERY = 'DELIVERY', 'Delivery Issue'
        DAMAGE = 'DAMAGE', 'Cargo Damage/Shortage'
        QUALITY = 'QUALITY', 'Quality/Commodity Dispute'
        DOCUMENTATION = 'DOCUMENTATION', 'Documentation Issue'
        PENALTY = 'PENALTY', 'Penalty/Charge Dispute'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review'
        MEDIATION = 'MEDIATION', 'In Mediation'
        RESOLVED = 'RESOLVED', 'Resolved'
        ESCALATED = 'ESCALATED', 'Escalated to Arbitration'
        CLOSED = 'CLOSED', 'Closed'

    class Resolution(models.TextChoices):
        FAVOR_SHIPPER = 'FAVOR_SHIPPER', 'In Favor of Shipper'
        FAVOR_TRANSPORTER = 'FAVOR_TRANSPORTER', 'In Favor of Transporter'
        SPLIT = 'SPLIT', 'Split Liability'
        DISMISSED = 'DISMISSED', 'Dismissed'
        SETTLED = 'SETTLED', 'Mutually Settled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='marketplace_disputes')
    dispute_number = models.CharField(max_length=32)
    load = models.ForeignKey('FreightLoad', on_delete=models.PROTECT, related_name='disputes')
    contract = models.ForeignKey('LoadContract', on_delete=models.PROTECT, related_name='disputes')

    raised_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='disputes_raised')
    against_party = models.CharField(
        max_length=20,
        choices=[
            ('SHIPPER', 'Shipper'),
            ('TRANSPORTER', 'Transporter'),
        ],
    )

    dispute_type = models.CharField(max_length=16, choices=DisputeType.choices)
    description = models.TextField()
    claimed_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    evidence_documents = models.JSONField(default=list, blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    assigned_mediator = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='disputes_mediated'
    )

    resolution = models.CharField(max_length=20, choices=Resolution.choices, null=True, blank=True)
    resolution_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    resolution_notes = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='disputes_resolved'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_marketplacedispute'
        app_label = 'fleet_marketplace'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'dispute_number'], name='uniq_marketplace_dispute_number')
        ]
        indexes = [
            models.Index(fields=['tenant', 'load', 'status']),
            models.Index(fields=['tenant', 'raised_by', 'status']),
        ]
