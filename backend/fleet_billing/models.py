import uuid
from decimal import Decimal

from django.db import models
from django.db.models import Q
from django.utils import timezone

from accounts.models import User
from documents.models import Document
from tenants.models import Branch, Tenant, default_branch_for

# =============================================================================
# TRANSPORT ORDERS
# =============================================================================


class TransportOrder(models.Model):
    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        ASSIGNED = 'ASSIGNED', 'Assigned'
        PARTIALLY_ASSIGNED = 'PARTIALLY_ASSIGNED', 'Partially assigned'
        LOADING = 'LOADING', 'At pickup'
        IN_TRANSIT = 'IN_TRANSIT', 'In transit'
        PARTIALLY_DELIVERED = 'PARTIALLY_DELIVERED', 'Partially delivered'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='transport_orders')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='transport_orders')
    order_number = models.CharField(max_length=64)
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.PROTECT, related_name='transport_orders')
    quotation = models.OneToOneField(
        'commercial.Quotation', null=True, blank=True, on_delete=models.PROTECT, related_name='transport_order'
    )
    origin = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    origin_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    origin_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    pickup_due_at = models.DateTimeField(null=True, blank=True)
    delivery_due_at = models.DateTimeField(null=True, blank=True)
    cargo_description = models.CharField(max_length=240, blank=True)
    required_vehicle_type = models.CharField(max_length=40, blank=True)
    load_quantity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    load_unit = models.CharField(max_length=32, blank=True)
    agreed_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    customer_reference = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.OPEN)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='transport_orders_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_transportorder'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'order_number'], name='uniq_transport_order_number'),
            models.CheckConstraint(
                condition=Q(origin_latitude__isnull=True, origin_longitude__isnull=True)
                | Q(origin_latitude__isnull=False, origin_longitude__isnull=False),
                name='order_origin_coordinates_pair',
            ),
            models.CheckConstraint(
                condition=Q(destination_latitude__isnull=True, destination_longitude__isnull=True)
                | Q(destination_latitude__isnull=False, destination_longitude__isnull=False),
                name='order_destination_coordinates_pair',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'status', 'created_at']),
            models.Index(fields=['tenant', 'customer', 'created_at']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the order.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class LorryReceiptSequence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='lorry_receipt_sequences')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='lorry_receipt_sequences'
    )
    year = models.PositiveSmallIntegerField()
    next_number = models.PositiveIntegerField(default=1)
    prefix = models.CharField(max_length=8, default='LR')

    class Meta:
        db_table = 'fleet_lorryreceiptsequence'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'branch', 'year'], name='uniq_lr_sequence_tenant_branch_year'),
            models.UniqueConstraint(
                fields=['tenant', 'branch'],
                condition=models.Q(year__isnull=True),
                name='uniq_lr_sequence_tenant_branch_default',
            ),
        ]
        indexes = [models.Index(fields=['tenant', 'branch', 'year'])]


class LorryReceipt(models.Model):
    class PaymentType(models.TextChoices):
        TO_PAY = 'TO_PAY', 'To Pay'
        PAID = 'PAID', 'Paid'
        TO_BE_BILLED = 'TO_BE_BILLED', 'To Be Billed'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ISSUED = 'ISSUED', 'Issued'
        CANCELLED = 'CANCELLED', 'Cancelled'
        AMENDED = 'AMENDED', 'Amended'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='lorry_receipts')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='lorry_receipts')
    lr_number = models.CharField(max_length=32)
    lr_number_prefix = models.CharField(max_length=8, default='LR')
    lr_date = models.DateField()
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT, related_name='lorry_receipts')
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.PROTECT, related_name='lorry_receipts'
    )
    customer_name = models.CharField(max_length=180)
    origin = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    trip_number = models.CharField(max_length=64, blank=True)
    vehicle_registration = models.CharField(max_length=24, blank=True)
    driver_name = models.CharField(max_length=180, blank=True)
    driver_license = models.CharField(max_length=40, blank=True)
    driver_phone = models.CharField(max_length=32, blank=True)

    # Consignor (Shipper/Sender)
    consignor_name = models.CharField(max_length=180)
    consignor_gstin = models.CharField(max_length=15, blank=True)
    consignor_pan = models.CharField(max_length=10, blank=True)
    consignor_address = models.TextField(blank=True)
    consignor_city = models.CharField(max_length=100, blank=True)
    consignor_state = models.CharField(max_length=2, blank=True)
    consignor_pincode = models.CharField(max_length=10, blank=True)
    consignor_contact_name = models.CharField(max_length=160, blank=True)
    consignor_phone = models.CharField(max_length=32, blank=True)
    consignor_email = models.EmailField(blank=True)

    # Consignee (Receiver)
    consignee_name = models.CharField(max_length=180)
    consignee_gstin = models.CharField(max_length=15, blank=True)
    consignee_pan = models.CharField(max_length=10, blank=True)
    consignee_address = models.TextField(blank=True)
    consignee_city = models.CharField(max_length=100, blank=True)
    consignee_state = models.CharField(max_length=2, blank=True)
    consignee_pincode = models.CharField(max_length=10, blank=True)
    consignee_contact_name = models.CharField(max_length=160, blank=True)
    consignee_phone = models.CharField(max_length=32, blank=True)
    consignee_email = models.EmailField(blank=True)

    # Goods
    goods_description = models.CharField(max_length=500)
    goods_hsn_code = models.CharField(max_length=8, blank=True)
    package_count = models.PositiveIntegerField(default=1)
    package_type = models.CharField(max_length=40, blank=True)
    weight_kg = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    volume_cbm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    declared_value = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)

    # Freight
    freight_amount = models.DecimalField(max_digits=18, decimal_places=2)
    freight_currency = models.CharField(max_length=3, default='INR')
    payment_type = models.CharField(max_length=16, choices=PaymentType.choices, default=PaymentType.TO_BE_BILLED)
    freight_charges = models.JSONField(default=dict)
    additional_charges = models.JSONField(default=dict)
    total_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # Tax
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    cess_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_tax = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # References
    eway_bill_number = models.CharField(max_length=80, blank=True)
    eway_bill_date = models.DateField(null=True, blank=True)
    invoice_reference = models.CharField(max_length=80, blank=True)
    purchase_order_reference = models.CharField(max_length=80, blank=True)
    delivery_instructions = models.TextField(blank=True)

    # Status & Versioning
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    version = models.PositiveIntegerField(default=1)
    parent_lr = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='amendments')
    amendment_number = models.PositiveIntegerField(default=0)
    amendment_reason = models.TextField(blank=True)

    # Cancellation
    cancellation_reason = models.CharField(max_length=300, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='lorry_receipts_cancelled'
    )

    # Digital Signature & QR
    qr_code_data = models.TextField(blank=True)
    digital_signature = models.JSONField(default=dict)
    qr_code_image = models.BinaryField(null=True, blank=True)

    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='lorry_receipts_created'
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    class Meta:
        db_table = 'fleet_lorryreceipt'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'lr_number'], name='uniq_lorry_receipt_number'),
            models.CheckConstraint(condition=models.Q(package_count__gt=0), name='lr_package_count_positive'),
            models.CheckConstraint(condition=models.Q(freight_amount__gte=0), name='lr_freight_nonnegative'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'status', 'lr_date']),
            models.Index(fields=['tenant', 'order', 'lr_date']),
            models.Index(fields=['tenant', 'lr_number_prefix', 'lr_number']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the LR.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class LorryReceiptTemplate(models.Model):
    """Templates for quick LR creation with pre-filled defaults."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='lr_templates')
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    # Default values for quick LR creation
    default_consignor_name = models.CharField(max_length=180, blank=True)
    default_consignor_gstin = models.CharField(max_length=15, blank=True)
    default_consignor_address = models.TextField(blank=True)
    default_consignor_city = models.CharField(max_length=100, blank=True)
    default_consignor_state = models.CharField(max_length=2, blank=True)
    default_consignor_pincode = models.CharField(max_length=10, blank=True)
    default_consignor_contact_name = models.CharField(max_length=160, blank=True)
    default_consignor_phone = models.CharField(max_length=32, blank=True)
    default_consignor_email = models.EmailField(blank=True)

    default_consignee_name = models.CharField(max_length=180, blank=True)
    default_consignee_gstin = models.CharField(max_length=15, blank=True)
    default_consignee_address = models.TextField(blank=True)
    default_consignee_city = models.CharField(max_length=100, blank=True)
    default_consignee_state = models.CharField(max_length=2, blank=True)
    default_consignee_pincode = models.CharField(max_length=10, blank=True)
    default_consignee_contact_name = models.CharField(max_length=160, blank=True)
    default_consignee_phone = models.CharField(max_length=32, blank=True)
    default_consignee_email = models.EmailField(blank=True)

    default_goods_description = models.CharField(max_length=500, blank=True)
    default_goods_hsn_code = models.CharField(max_length=8, blank=True)
    default_package_type = models.CharField(max_length=40, blank=True)
    default_freight_charges = models.JSONField(default=dict)  # base, fuel_surcharge, toll, etc.
    default_additional_charges = models.JSONField(default=dict)
    default_payment_type = models.CharField(
        max_length=16,
        choices=[
            ('TO_PAY', 'To Pay'),
            ('PAID', 'Paid'),
            ('TO_BE_BILLED', 'To Be Billed'),
        ],
        default='TO_BE_BILLED',
    )
    default_delivery_instructions = models.TextField(blank=True)
    default_package_count = models.PositiveIntegerField(default=1)
    default_freight_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    default_freight_currency = models.CharField(max_length=3, default='INR')
    default_gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))

    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='lr_templates_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_lorryreceipttemplate'
        indexes = [models.Index(fields=['tenant', 'is_active'])]


# =============================================================================
# TRIP REVENUE & EXPENSE LINES
# =============================================================================


class TripRevenueLine(models.Model):
    class ReviewStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        SUBMITTED = 'SUBMITTED', 'Submitted'
        APPROVED = 'APPROVED', 'Approved'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_trip_revenue')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='revenue_lines')
    description = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    is_estimated = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_triprevenueline'
        app_label = 'fleet_billing'
        indexes = [models.Index(fields=['tenant', 'trip', 'status'])]


class TripExpenseLine(models.Model):
    class Category(models.TextChoices):
        FUEL = 'FUEL', 'Fuel'
        TOLL = 'TOLL', 'Toll / FASTag'
        LOADING = 'LOADING', 'Loading / unloading'
        ALLOWANCE = 'ALLOWANCE', 'Food / allowance'
        PERMIT = 'PERMIT', 'Permit'
        REPAIR = 'REPAIR', 'Repair / maintenance'
        PARKING = 'PARKING', 'Parking'
        COMMISSION = 'COMMISSION', 'Commission'
        OTHER = 'OTHER', 'Other'

    class ReviewStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        SUBMITTED = 'SUBMITTED', 'Submitted'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    class FuelFillType(models.TextChoices):
        UNKNOWN = 'UNKNOWN', 'Fill type not recorded'
        FULL = 'FULL', 'Full tank'
        PARTIAL = 'PARTIAL', 'Partial fill'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_trip_expenses')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='expense_lines')
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    is_refund = models.BooleanField(
        default=False, help_text='Fuel card or station credit; reduces net fuel spend and is not a new fill.'
    )
    budgeted_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    fuel_fill_type = models.CharField(max_length=10, choices=FuelFillType.choices, default=FuelFillType.UNKNOWN)
    odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    incurred_at = models.DateField(null=True, blank=True)
    payee = models.CharField(max_length=160, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    paid_by_driver = models.BooleanField(
        default=False,
        help_text='Mark expenses paid personally by the driver; approved lines are reimbursable through salary.',
    )
    idempotency_key = models.UUIDField(null=True, blank=True)
    receipt = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.SET_NULL, related_name='fleet_expenses'
    )
    is_estimated = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.DRAFT)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_tripexpenseline'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=models.Q(idempotency_key__isnull=False),
                name='uniq_fleet_expense_idempotency',
            )
        ]
        indexes = [
            models.Index(fields=['tenant', 'status', 'category']),
            models.Index(fields=['tenant', 'trip', 'incurred_at']),
        ]


# =============================================================================
# TRIP PROFITABILITY & COST CENTERS
# =============================================================================


class TripProfitabilitySummary(models.Model):
    class Period(models.TextChoices):
        TRIP = 'TRIP', 'Per Trip'
        DAILY = 'DAILY', 'Daily'
        WEEKLY = 'WEEKLY', 'Weekly'
        MONTHLY = 'MONTHLY', 'Monthly'
        QUARTERLY = 'QUARTERLY', 'Quarterly'
        YEARLY = 'YEARLY', 'Yearly'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='trip_profitability_summaries')
    trip = models.OneToOneField('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='profitability_summary')
    period = models.CharField(max_length=12, choices=Period.choices, default=Period.TRIP)
    period_start = models.DateField()
    period_end = models.DateField()

    # Revenue breakdown
    freight_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    detention_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    additional_service_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # Expense breakdown
    fuel_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    toll_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    loading_unloading_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    allowance_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    permit_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    repair_maintenance_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    parking_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    commission_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    other_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    driver_salary_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    detention_cost = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    # Calculated metrics
    gross_margin = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    margin_percentage = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))
    revenue_per_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    expense_per_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    margin_per_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    fuel_efficiency_kmpl = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)

    # Cost center dimensions
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='profitability_summaries'
    )
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver', on_delete=models.PROTECT, related_name='profitability_summaries'
    )
    customer = models.ForeignKey(
        'fleet.FleetCustomer', on_delete=models.PROTECT, related_name='profitability_summaries'
    )
    origin = models.CharField(max_length=180, blank=True)
    destination = models.CharField(max_length=180, blank=True)
    lane_key = models.CharField(max_length=360, blank=True)

    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='finalized_profitability'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_tripprofitabilitysummary'
        app_label = 'fleet_billing'
        indexes = [
            models.Index(fields=['tenant', 'period', 'period_start', 'period_end']),
            models.Index(fields=['tenant', 'vehicle', 'period_start']),
            models.Index(fields=['tenant', 'driver', 'period_start']),
            models.Index(fields=['tenant', 'customer', 'period_start']),
            models.Index(fields=['tenant', 'lane_key', 'period_start']),
            models.Index(fields=['tenant', 'is_finalized']),
        ]
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'trip'], name='uniq_trip_profitability'),
        ]


class TripCostCenter(models.Model):
    class CostCenterType(models.TextChoices):
        VEHICLE = 'VEHICLE', 'Vehicle'
        DRIVER = 'DRIVER', 'Driver'
        CUSTOMER = 'CUSTOMER', 'Customer'
        LANE = 'LANE', 'Lane (Route)'
        BRANCH = 'BRANCH', 'Branch'
        PROJECT = 'PROJECT', 'Project'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='trip_cost_centers')
    cost_center_type = models.CharField(max_length=16, choices=CostCenterType.choices)
    cost_center_id = models.UUIDField()
    cost_center_name = models.CharField(max_length=180)
    cost_center_code = models.CharField(max_length=64, blank=True)

    period_start = models.DateField()
    period_end = models.DateField()

    trip_count = models.PositiveIntegerField(default=0)
    total_distance_km = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    total_revenue = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total_expense = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    gross_margin = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    margin_percentage = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'))

    revenue_breakdown = models.JSONField(default=dict, blank=True)
    expense_breakdown = models.JSONField(default=dict, blank=True)

    top_profitable_trips = models.JSONField(default=list, blank=True)
    top_loss_trips = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_tripcostcenter'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'cost_center_type', 'cost_center_id', 'period_start', 'period_end'],
                name='uniq_trip_cost_center',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'cost_center_type', 'period_start', 'period_end']),
            models.Index(fields=['tenant', 'cost_center_type', 'cost_center_id']),
        ]


# =============================================================================
# CUSTOMER BILLING CONTRACTS & SERVICES
# =============================================================================


class CustomerBillingContract(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.PROTECT, related_name='billing_contracts')
    reference = models.CharField(max_length=80)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    freight_rate = models.DecimalField(max_digits=12, decimal_places=2)
    payment_days = models.PositiveSmallIntegerField(default=30)
    terms = models.TextField(blank=True)

    class Meta:
        db_table = 'fleet_customerbillingcontract'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(fields=['customer', 'reference'], name='fleet_unique_customer_contract_ref')
        ]


class CustomerServiceRate(models.Model):
    contract = models.ForeignKey(CustomerBillingContract, on_delete=models.CASCADE, related_name='rates')
    code = models.SlugField(max_length=40)
    name = models.CharField(max_length=120)
    unit = models.CharField(max_length=32)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = 'fleet_customerservicerate'
        app_label = 'fleet_billing'
        constraints = [models.UniqueConstraint(fields=['contract', 'code'], name='fleet_unique_contract_service_code')]


class TripBillableService(models.Model):
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='billable_services')
    order = models.ForeignKey(TransportOrder, on_delete=models.PROTECT)
    rate = models.ForeignKey(CustomerServiceRate, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=9, decimal_places=3)
    note = models.CharField(max_length=240, blank=True)
    recorded_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_tripbillableservice'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(fields=['trip', 'order', 'rate'], name='fleet_unique_trip_order_service')
        ]


# =============================================================================
# TRANSPORT INVOICES, COLLECTIONS & CREDIT NOTES
# =============================================================================


class TransportInvoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ISSUED = 'ISSUED', 'Issued'
        PARTIALLY_PAID = 'PARTIALLY_PAID', 'Partially paid'
        PAID = 'PAID', 'Paid'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='transport_invoices')
    customer = models.ForeignKey('fleet.FleetCustomer', on_delete=models.PROTECT, related_name='transport_invoices')
    order = models.OneToOneField(TransportOrder, on_delete=models.PROTECT, related_name='customer_invoice')
    trip = models.ForeignKey('fleet_trips.FleetTrip', on_delete=models.PROTECT, related_name='customer_invoices')
    invoice_number = models.CharField(max_length=64)
    invoice_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('5.00'))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    is_rcm = models.BooleanField(default=False)
    irn = models.CharField(max_length=80, blank=True)
    ack_number = models.CharField(max_length=64, blank=True)
    billing_snapshot = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    notes = models.CharField(max_length=240, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='transport_invoices_issued'
    )
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='transport_invoices_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_transportinvoice'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'invoice_number'], name='uniq_transport_invoice_number')
        ]
        indexes = [models.Index(fields=['tenant', 'status', 'due_date'])]


class TransportCollection(models.Model):
    class Method(models.TextChoices):
        BANK = 'BANK', 'Bank transfer'
        CASH = 'CASH', 'Cash'
        UPI = 'UPI', 'UPI'
        CHEQUE = 'CHEQUE', 'Cheque'
        OTHER = 'OTHER', 'Other'

    source_account = models.ForeignKey('settlements.SourceAccount', null=True, blank=True, on_delete=models.PROTECT)
    currency = models.CharField(max_length=3, blank=True, default='')
    provenance_note = models.CharField(max_length=500, blank=True)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='transport_collections')
    invoice = models.ForeignKey(TransportInvoice, on_delete=models.PROTECT, related_name='collections')
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    received_date = models.DateField(default=timezone.localdate)
    method = models.CharField(max_length=12, choices=Method.choices, default=Method.BANK)
    reference = models.CharField(max_length=120, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_transportcollection'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=Q(idempotency_key__isnull=False),
                name='uniq_transport_collection_idempotency',
            )
        ]
        indexes = [models.Index(fields=['tenant', 'received_date'])]


class TransportCreditNote(models.Model):
    class Status(models.TextChoices):
        ISSUED = 'ISSUED', 'Issued'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='transport_credit_notes')
    invoice = models.ForeignKey(TransportInvoice, on_delete=models.PROTECT, related_name='credit_notes')
    credit_note_number = models.CharField(max_length=64)
    credit_note_date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    taxable_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    cgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    sgst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    igst_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ISSUED)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_transportcreditnote'
        app_label = 'fleet_billing'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'credit_note_number'], name='uniq_transport_credit_note_number')
        ]
        indexes = [models.Index(fields=['tenant', 'invoice', 'credit_note_date'])]


# =============================================================================
# TRIP DELIVERY PROOF
# =============================================================================


class TripDeliveryProof(models.Model):
    class VerificationStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Verification'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    class DeliveryMethod(models.TextChoices):
        DRIVER_APP = 'DRIVER_APP', 'Driver Mobile App'
        DRIVER_LINK = 'DRIVER_LINK', 'Secure Driver Link'
        CUSTOMER_PORTAL = 'CUSTOMER_PORTAL', 'Customer Portal'
        MANUAL = 'MANUAL', 'Manual Entry'

    class OTPStatus(models.TextChoices):
        PENDING = 'PENDING', 'OTP Pending'
        VERIFIED = 'VERIFIED', 'OTP Verified'
        EXPIRED = 'EXPIRED', 'OTP Expired'
        FAILED = 'FAILED', 'OTP Failed'

    trip = models.OneToOneField('fleet_trips.FleetTrip', on_delete=models.CASCADE, related_name='epod')
    document = models.ForeignKey(
        Document, null=True, blank=True, on_delete=models.PROTECT, related_name='delivery_proofs'
    )
    receiver_name = models.CharField(max_length=160)
    receiver_phone = models.CharField(max_length=32, blank=True)
    shortage = models.CharField(max_length=500, blank=True)
    damage = models.CharField(max_length=500, blank=True)
    signed_at = models.DateTimeField(null=True, blank=True)
    shortage_qty = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal('0.000'))
    damage_qty = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal('0.000'))
    shortage_notes = models.TextField(blank=True)
    damage_notes = models.TextField(blank=True)
    photo_count = models.PositiveSmallIntegerField(default=0)
    pdf = models.BinaryField()
    captured_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    captured_at = models.DateTimeField(auto_now_add=True)
    delivery_method = models.CharField(max_length=20, choices=DeliveryMethod.choices, default=DeliveryMethod.DRIVER_APP)

    # GPS Geo-stamp
    delivery_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_accuracy_m = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    delivery_altitude_m = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    gps_captured_at = models.DateTimeField(null=True, blank=True)
    gps_source = models.CharField(max_length=20, blank=True)  # 'device', 'photo_exif', 'manual'

    # Customer Signature
    signature_image = models.BinaryField(null=True, blank=True)
    signature_captured_at = models.DateTimeField(null=True, blank=True)
    signature_device_info = models.JSONField(default=dict, blank=True)

    # OTP Verification
    otp_status = models.CharField(max_length=16, choices=OTPStatus.choices, default=OTPStatus.PENDING)
    otp_code = models.CharField(max_length=6, blank=True)
    otp_sent_at = models.DateTimeField(null=True, blank=True)
    otp_verified_at = models.DateTimeField(null=True, blank=True)
    otp_attempts = models.PositiveSmallIntegerField(default=0)
    max_otp_attempts = models.PositiveSmallIntegerField(default=3)

    # Verification
    verification_status = models.CharField(
        max_length=24, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )
    verified_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='pod_verifications'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_notes = models.TextField(blank=True)
    shortage_claim_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    damage_claim_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    # Auto-invoice trigger
    invoice_generated = models.BooleanField(default=False)
    invoice_generated_at = models.DateTimeField(null=True, blank=True)
    generated_invoice = models.ForeignKey(
        'fleet_billing.TransportInvoice', null=True, blank=True, on_delete=models.SET_NULL, related_name='source_pod'
    )

    # Metadata
    device_info = models.JSONField(default=dict, blank=True)
    photo_metadata = models.JSONField(default=list, blank=True)  # EXIF data from photos

    class Meta:
        db_table = 'fleet_tripdeliveryproof'
        indexes = [
            models.Index(fields=['trip', 'verification_status']),
            models.Index(fields=['trip', 'otp_status']),
            models.Index(fields=['captured_at']),
            models.Index(fields=['invoice_generated']),
        ]

    def is_delivery_location_verified(self, geofence_radius_m=100):
        """Check if delivery location matches expected destination within radius."""
        if not self.delivery_latitude or not self.delivery_longitude:
            return False
        if not self.trip.destination_latitude or not self.trip.destination_longitude:
            return False
        from math import atan2, cos, radians, sin, sqrt

        R = 6371000  # Earth radius in meters
        lat1, lon1 = radians(float(self.delivery_latitude)), radians(float(self.delivery_longitude))
        lat2, lon2 = radians(float(self.trip.destination_latitude)), radians(float(self.trip.destination_longitude))
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        distance = R * c
        return distance <= geofence_radius_m
