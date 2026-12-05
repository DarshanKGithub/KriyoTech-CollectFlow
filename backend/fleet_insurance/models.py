import uuid
from decimal import Decimal

from django.db import models
from django.utils import timezone

from accounts.models import User
from tenants.models import Tenant

# =============================================================================
# INSURANCE & CLAIMS WORKSPACE
# =============================================================================


class InsurancePolicy(models.Model):
    class PolicyType(models.TextChoices):
        VEHICLE_COMPREHENSIVE = 'VEHICLE_COMPREHENSIVE', 'Vehicle Comprehensive'
        VEHICLE_THIRD_PARTY = 'VEHICLE_THIRD_PARTY', 'Vehicle Third Party Liability'
        CARGO_TRANSIT = 'CARGO_TRANSIT', 'Cargo/Transit Insurance'
        CARRIER_LIABILITY = 'CARRIER_LIABILITY', 'Carrier Legal Liability'
        PUBLIC_LIABILITY = 'PUBLIC_LIABILITY', 'Public Liability'
        EMPLOYER_LIABILITY = 'EMPLOYER_LIABILITY', "Employer Liability (Workmen's Comp)"
        CONSEQUENTIAL_LOSS = 'CONSEQUENTIAL_LOSS', 'Consequential Loss / Business Interruption'
        TYRE = 'TYRE', 'Tyre Insurance'
        ENGINE_PROTECTOR = 'ENGINE_PROTECTOR', 'Engine Protector'
        ZERO_DEP = 'ZERO_DEP', 'Zero Depreciation'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        EXPIRED = 'EXPIRED', 'Expired'
        CANCELLED = 'CANCELLED', 'Cancelled'
        PENDING_RENEWAL = 'PENDING_RENEWAL', 'Pending Renewal'
        LAPSED = 'LAPSED', 'Lapsed'

    class PaymentFrequency(models.TextChoices):
        ANNUAL = 'ANNUAL', 'Annual'
        SEMI_ANNUAL = 'SEMI_ANNUAL', 'Semi-Annual'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        MONTHLY = 'MONTHLY', 'Monthly'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='insurance_policies')
    policy_number = models.CharField(max_length=64)
    policy_type = models.CharField(max_length=24, choices=PolicyType.choices)

    insurer_name = models.CharField(max_length=180)
    insurer_branch = models.CharField(max_length=180, blank=True)
    insurer_contact_person = models.CharField(max_length=160, blank=True)
    insurer_phone = models.CharField(max_length=32, blank=True)
    insurer_email = models.EmailField(blank=True)

    sum_insured = models.DecimalField(max_digits=18, decimal_places=2)
    premium_amount = models.DecimalField(max_digits=14, decimal_places=2)
    gst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_premium = models.DecimalField(max_digits=14, decimal_places=2)

    start_date = models.DateField()
    end_date = models.DateField()
    payment_frequency = models.CharField(
        max_length=16,
        choices=[
            ('ANNUAL', 'Annual'),
            ('SEMI_ANNUAL', 'Semi-Annual'),
            ('QUARTERLY', 'Quarterly'),
            ('MONTHLY', 'Monthly'),
        ],
        default='ANNUAL',
    )

    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='insurance_policies',
    )
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver', null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_policies'
    )

    deductible_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    coverage_details = models.JSONField(default=dict, blank=True)
    addon_covers = models.JSONField(default=list, blank=True)

    policy_document = models.ForeignKey(
        'documents.Document',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='insurance_policy_documents',
    )
    endorsement_documents = models.JSONField(default=list, blank=True)

    auto_renew = models.BooleanField(default=False)
    renewal_notice_days = models.PositiveIntegerField(default=30)
    last_renewal_date = models.DateField(null=True, blank=True)
    next_renewal_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=[
            ('ACTIVE', 'Active'),
            ('EXPIRED', 'Expired'),
            ('CANCELLED', 'Cancelled'),
            ('PENDING_RENEWAL', 'Pending Renewal'),
            ('LAPSED', 'Lapsed'),
        ],
        default='ACTIVE',
    )
    cancellation_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_policies_cancelled'
    )

    paid_premium = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    outstanding_premium = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    last_premium_paid_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_policies_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_insurancepolicy'
        app_label = 'fleet_insurance'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'policy_number'], name='uniq_insurance_policy_number'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'status', 'end_date']),
            models.Index(fields=['tenant', 'policy_type', 'status']),
        ]

    def is_renewal_due(self, days_ahead=30):
        if self.end_date:
            return self.end_date <= timezone.localdate() + timezone.timedelta(days=days_ahead)
        return False


class InsuranceClaim(models.Model):
    """Insurance claim for accidents, damage, theft, cargo loss, etc."""

    class ClaimType(models.TextChoices):
        ACCIDENT = 'ACCIDENT', 'Vehicle Accident'
        THEFT = 'THEFT', 'Vehicle Theft'
        CARGO_DAMAGE = 'CARGO_DAMAGE', 'Cargo Damage'
        CARGO_LOSS = 'CARGO_LOSS', 'Cargo Loss/Theft'
        FIRE = 'FIRE', 'Fire Damage'
        NATURAL_CALAMITY = 'NATURAL_CALAMITY', 'Natural Calamity (Flood, Storm, etc.)'
        THIRD_PARTY = 'THIRD_PARTY', 'Third Party Liability'
        PERSONAL_INJURY = 'PERSONAL_INJURY', 'Personal Injury / Driver Injury'
        TYRE_BURST = 'TYRE_BURST', 'Tyre Burst'
        WINDSHIELD = 'WINDSHIELD', 'Windshield/Glass Breakage'
        ENGINE_DAMAGE = 'ENGINE_DAMAGE', 'Engine Damage (Hydrostatic Lock, etc.)'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        INTIMATED = 'INTIMATED', 'Intimated to Insurer'
        REGISTERED = 'REGISTERED', 'Claim Registered (Claim Number Generated)'
        DOCUMENTS_PENDING = 'DOCUMENTS_PENDING', 'Documents Pending'
        UNDER_SURVEY = 'UNDER_SURVEY', 'Under Survey/Assessment'
        SURVEY_COMPLETED = 'SURVEY_COMPLETED', 'Survey Completed'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        SETTLED = 'SETTLED', 'Settled/Paid'
        CLOSED = 'CLOSED', 'Closed'
        REOPENED = 'REOPENED', 'Reopened'

    class Priority(models.TextChoices):
        LOW = 'LOW', 'Low'
        MEDIUM = 'MEDIUM', 'Medium'
        HIGH = 'HIGH', 'High'
        CRITICAL = 'CRITICAL', 'Critical (Injury/Fatality)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='insurance_claims')
    claim_number = models.CharField(max_length=32)
    insurer_claim_number = models.CharField(max_length=64, blank=True)  # Number given by insurer

    # Policy linkage
    policy = models.ForeignKey('fleet_insurance.InsurancePolicy', on_delete=models.PROTECT, related_name='claims')

    # Incident details
    claim_type = models.CharField(max_length=20, choices=ClaimType.choices)
    incident_date = models.DateTimeField()
    incident_location = models.CharField(max_length=240)
    incident_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    incident_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # Vehicle/Trip context
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='insurance_claims'
    )
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver', null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_claims'
    )
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_claims'
    )

    # Description
    description = models.TextField()
    cause_of_loss = models.TextField(blank=True)

    # Damage/Loss assessment
    estimated_loss = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    assessed_loss = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    salvage_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    deductible_applied = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    claim_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=Decimal('0.00')
    )  # Net claim = assessed - deductible - salvage
    approved_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    settled_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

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
    survey_report = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='claim_survey_reports'
    )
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
    settlement_mode = models.CharField(
        max_length=24,
        choices=[
            ('CASHLESS', 'Cashless (Network Garage)'),
            ('REIMBURSEMENT', 'Reimbursement'),
            ('TOTAL_LOSS', 'Total Loss Settlement'),
            ('CONSTRUCTIVE_TOTAL_LOSS', 'Constructive Total Loss'),
        ],
        blank=True,
    )
    garage_name = models.CharField(max_length=180, blank=True)
    garage_contact = models.CharField(max_length=32, blank=True)  # CharField for phone
    repair_started_at = models.DateTimeField(null=True, blank=True)
    repair_completed_at = models.DateTimeField(null=True, blank=True)

    # Dispute
    is_disputed = models.BooleanField(default=False)
    dispute_reason = models.TextField(blank=True)
    dispute_resolved_at = models.DateTimeField(null=True, blank=True)
    dispute_resolved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='claim_disputes_resolved'
    )

    # Subrogation
    subrogation_potential = models.BooleanField(default=False)
    subrogation_notes = models.TextField(blank=True)

    # TPA (Third Party Administrator)
    tpa_name = models.CharField(max_length=180, blank=True)
    tpa_claim_number = models.CharField(max_length=64, blank=True)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_claims_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_insuranceclaim'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'claim_number'], name='uniq_insurance_claim_number'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'policy', 'status']),
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'claim_type', 'status']),
            models.Index(fields=['tenant', 'incident_date']),
            models.Index(fields=['tenant', 'status', 'created_at']),
        ]


class ClaimDocument(models.Model):
    class DocumentType(models.TextChoices):
        CLAIM_FORM = 'CLAIM_FORM', 'Claim Form'
        FIR = 'FIR', 'FIR / Police Report'
        DRIVING_LICENSE = 'DRIVING_LICENSE', 'Driving License'
        RC = 'RC', 'Registration Certificate'
        POLICY_DOC = 'POLICY_DOC', 'Policy Document'
        ESTIMATE = 'ESTIMATE', 'Repair Estimate'
        INVOICE = 'INVOICE', 'Repair Invoice / Bills'
        SURVEY_REPORT = 'SURVEY_REPORT', 'Survey Report'
        PHOTOS = 'PHOTOS', 'Damage Photos'
        MEDICAL = 'MEDICAL', 'Medical Reports / Bills'
        DEATH_CERT = 'DEATH_CERT', 'Death Certificate'
        POSTMORTEM = 'POSTMORTEM', 'Post-mortem Report'
        DISCHARGE = 'DISCHARGE', 'Discharge Summary'
        OTHER = 'OTHER', 'Other'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='claim_documents')
    claim = models.ForeignKey('InsuranceClaim', on_delete=models.CASCADE, related_name='claim_documents')
    document_type = models.CharField(
        max_length=20,
        choices=[
            ('CLAIM_FORM', 'Claim Form'),
            ('FIR', 'FIR / Police Report'),
            ('DRIVING_LICENSE', 'Driving License'),
            ('RC', 'Registration Certificate'),
            ('POLICY_DOC', 'Policy Document'),
            ('ESTIMATE', 'Repair Estimate'),
            ('INVOICE', 'Repair Invoice / Bills'),
            ('SURVEY_REPORT', 'Survey Report'),
            ('PHOTOS', 'Damage Photos'),
            ('MEDICAL', 'Medical Reports / Bills'),
            ('DEATH_CERT', 'Death Certificate'),
            ('POSTMORTEM', 'Post-mortem Report'),
            ('DISCHARGE', 'Discharge Summary'),
            ('OTHER', 'Other'),
        ],
    )
    document = models.ForeignKey('documents.Document', on_delete=models.PROTECT, related_name='claim_document_links')
    description = models.CharField(max_length=240, blank=True)
    is_mandatory = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='claim_documents_uploaded')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_claimdocument'
        app_label = 'fleet_insurance'
        indexes = [
            models.Index(fields=['tenant', 'claim', 'document_type']),
        ]


class ClaimSettlement(models.Model):
    class SettlementType(models.TextChoices):
        INTERIM = 'INTERIM', 'Interim Payment'
        FINAL = 'FINAL', 'Final Settlement'
        SALVAGE = 'SALVAGE', 'Salvage Sale Proceeds'
        THIRD_PARTY = 'THIRD_PARTY', 'Third Party Payment'
        LEGAL = 'LEGAL', 'Legal/Court Award'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        PROCESSING = 'PROCESSING', 'Processing Payment'
        PAID = 'PAID', 'Paid'
        FAILED = 'FAILED', 'Payment Failed'
        REVERSED = 'REVERSED', 'Reversed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='claim_settlements')
    claim = models.ForeignKey('InsuranceClaim', on_delete=models.PROTECT, related_name='settlements')

    settlement_number = models.CharField(max_length=32)
    settlement_type = models.CharField(
        max_length=12,
        choices=[
            ('INTERIM', 'Interim Payment'),
            ('FINAL', 'Final Settlement'),
            ('SALVAGE', 'Salvage Sale Proceeds'),
            ('THIRD_PARTY', 'Third Party Payment'),
            ('LEGAL', 'Legal/Court Award'),
        ],
        default='FINAL',
    )
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    tds_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    net_amount = models.DecimalField(max_digits=18, decimal_places=2)

    status = models.CharField(
        max_length=12,
        choices=[
            ('PENDING', 'Pending Approval'),
            ('APPROVED', 'Approved'),
            ('PROCESSING', 'Processing Payment'),
            ('PAID', 'Paid'),
            ('FAILED', 'Payment Failed'),
            ('REVERSED', 'Reversed'),
        ],
        default='PENDING',
    )
    approved_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='claim_settlements_approved'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='claim_settlements_paid')
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)
    bank_account = models.CharField(max_length=180, blank=True)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='claim_settlements_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_claimsettlement'
        app_label = 'fleet_insurance'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'settlement_number'], name='uniq_claim_settlement_number'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'claim', 'status']),
            models.Index(fields=['tenant', 'paid_at']),
        ]


class InsurancePremiumPayment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'
        OVERDUE = 'OVERDUE', 'Overdue'
        PARTIAL = 'PARTIAL', 'Partially Paid'
        WAIVED = 'WAIVED', 'Waived'
        REFUNDED = 'REFUNDED', 'Refunded'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='insurance_premium_payments')
    policy = models.ForeignKey('InsurancePolicy', on_delete=models.PROTECT, related_name='premium_payments')

    installment_number = models.PositiveIntegerField()
    due_date = models.DateField()
    amount_due = models.DecimalField(max_digits=14, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))

    status = models.CharField(
        max_length=12,
        choices=[
            ('PENDING', 'Pending'),
            ('PAID', 'Paid'),
            ('OVERDUE', 'Overdue'),
            ('PARTIAL', 'Partially Paid'),
            ('WAIVED', 'Waived'),
            ('REFUNDED', 'Refunded'),
        ],
        default='PENDING',
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='premium_payments_paid')
    payment_reference = models.CharField(max_length=120, blank=True)
    utr_number = models.CharField(max_length=64, blank=True)
    payment_mode = models.CharField(
        max_length=20,
        choices=[
            ('BANK', 'Bank Transfer'),
            ('UPI', 'UPI'),
            ('CHEQUE', 'Cheque'),
            ('CASH', 'Cash'),
            ('CARD', 'Card'),
        ],
        blank=True,
    )

    late_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    penalty_interest = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    receipt_document = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='premium_payment_receipts'
    )

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='premium_payments_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_insurancepremiumpayment'
        app_label = 'fleet_insurance'
        indexes = [
            models.Index(fields=['tenant', 'policy', 'due_date']),
            models.Index(fields=['tenant', 'status', 'due_date']),
        ]


class InsuranceRenewal(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        QUOTED = 'QUOTED', 'Quoted'
        NEGOTIATING = 'NEGOTIATING', 'Negotiating'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        DECLINED = 'DECLINED', 'Declined'
        RENEWED = 'RENEWED', 'Renewed'
        LAPSED = 'LAPSED', 'Lapsed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='insurance_renewals')
    policy = models.ForeignKey('InsurancePolicy', on_delete=models.PROTECT, related_name='renewals')

    renewal_number = models.CharField(max_length=32)
    renewal_due_date = models.DateField()

    quoted_premium = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    quoted_sum_insured = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    premium_change_percentage = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    insurer_quotation_ref = models.CharField(max_length=64, blank=True)
    quotation_date = models.DateField(null=True, blank=True)
    quotation_valid_till = models.DateField(null=True, blank=True)
    quotation_document = models.ForeignKey(
        'documents.Document', null=True, blank=True, on_delete=models.SET_NULL, related_name='renewal_quotations'
    )

    negotiated_premium = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    negotiation_notes = models.TextField(blank=True)

    status = models.CharField(
        max_length=16,
        choices=[
            ('PENDING', 'Pending'),
            ('QUOTED', 'Quoted'),
            ('NEGOTIATING', 'Negotiating'),
            ('ACCEPTED', 'Accepted'),
            ('DECLINED', 'Declined'),
            ('RENEWED', 'Renewed'),
            ('LAPSED', 'Lapsed'),
        ],
        default='PENDING',
    )
    decision_date = models.DateField(null=True, blank=True)
    decided_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='renewal_decisions'
    )
    decline_reason = models.TextField(blank=True)

    renewed_policy = models.ForeignKey(
        'InsurancePolicy', null=True, blank=True, on_delete=models.SET_NULL, related_name='renewed_from'
    )
    renewed_at = models.DateTimeField(null=True, blank=True)
    new_policy_number = models.CharField(max_length=64, blank=True)

    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_renewals_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_insurancerenewal'
        app_label = 'fleet_insurance'
        indexes = [
            models.Index(fields=['tenant', 'policy', 'status']),
            models.Index(fields=['tenant', 'renewal_due_date', 'status']),
        ]


class InsuranceBroker(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='insurance_brokers')
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    license_number = models.CharField(max_length=64, blank=True)
    license_expiry = models.DateField(null=True, blank=True)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    is_active = models.BooleanField(default=True)
    preferred_insurers = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='insurance_brokers_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_insurancebroker'
        app_label = 'fleet_insurance'
        indexes = [
            models.Index(fields=['tenant', 'is_active']),
        ]
