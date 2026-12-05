import uuid
from decimal import Decimal

from django.db import models

from accounts.models import User
from documents.models import Document
from tenants.models import Tenant


class FleetTollTransaction(models.Model):
    class MatchStatus(models.TextChoices):
        MATCHED = 'MATCHED', 'Matched to Trip'
        UNMATCHED = 'UNMATCHED', 'Unmatched'
        IGNORED = 'IGNORED', 'Ignored'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_toll_transactions')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='toll_transactions'
    )
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='toll_transactions'
    )
    expense_line = models.ForeignKey(
        'fleet_billing.TripExpenseLine',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='toll_transactions',
    )
    toll_plaza = models.CharField(max_length=180)
    transaction_id = models.CharField(max_length=100)
    tag_id = models.CharField(max_length=80, blank=True)
    transaction_time = models.DateTimeField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    lane = models.CharField(max_length=40, blank=True)
    match_status = models.CharField(max_length=16, choices=MatchStatus.choices, default=MatchStatus.UNMATCHED)
    raw_payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleettolltransaction'
        app_label = 'fleet_fuel'
        constraints = [models.UniqueConstraint(fields=['tenant', 'transaction_id'], name='uniq_fleet_toll_tx_id')]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'transaction_time']),
            models.Index(fields=['tenant', 'match_status']),
        ]


class FleetFuelBudget(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_fuel_budgets')
    vehicle = models.OneToOneField('fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, related_name='fuel_budget')
    monthly_budget = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    trip_budget = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    expected_efficiency_km_per_litre = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    updated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetfuelbudget'
        app_label = 'fleet_fuel'
        constraints = [models.UniqueConstraint(fields=['tenant', 'vehicle'], name='uniq_tenant_vehicle_fuel_budget')]


class FuelIndentRequest(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        FULFILLED = 'FULFILLED', 'Fulfilled'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class FuelType(models.TextChoices):
        DIESEL = 'DIESEL', 'Diesel'
        PETROL = 'PETROL', 'Petrol'
        CNG = 'CNG', 'CNG'
        EV_CHARGE = 'EV_CHARGE', 'EV Charging'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fuel_indent_requests')
    indent_number = models.CharField(max_length=32)
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='fuel_indent_requests'
    )
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver', on_delete=models.PROTECT, related_name='fuel_indent_requests'
    )
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='fuel_indent_requests'
    )

    requested_quantity_litres = models.DecimalField(max_digits=10, decimal_places=2)
    fuel_type = models.CharField(max_length=12, choices=FuelType.choices, default=FuelType.DIESEL)
    estimated_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    current_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    expected_efficiency_kmpl = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    preferred_station = models.CharField(max_length=180, blank=True)
    location_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    urgency = models.CharField(
        max_length=12,
        choices=[('LOW', 'Low'), ('NORMAL', 'Normal'), ('HIGH', 'High'), ('EMERGENCY', 'Emergency')],
        default='NORMAL',
    )
    notes = models.TextField(blank=True)

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    requested_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='fuel_indents_requested')
    requested_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='fuel_indents_approved'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    approved_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    rejection_reason = models.TextField(blank=True)

    # Fulfillment
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    fulfilled_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='fuel_indents_fulfilled'
    )
    actual_quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    actual_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    station_name = models.CharField(max_length=180, blank=True)
    station_receipt_number = models.CharField(max_length=80, blank=True)
    receipt_document = models.ForeignKey(
        Document, on_delete=models.SET_NULL, null=True, blank=True, related_name='fuel_indent_receipts'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fuelindentrequest'
        app_label = 'fleet_fuel'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'indent_number'], name='uniq_fuel_indent_number'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'status']),
            models.Index(fields=['tenant', 'driver', 'status']),
            models.Index(fields=['tenant', 'status', 'requested_at']),
        ]


class FuelWallet(models.Model):
    class WalletType(models.TextChoices):
        VEHICLE = 'VEHICLE', 'Vehicle Wallet'
        DRIVER = 'DRIVER', 'Driver Wallet'
        FLEET = 'FLEET', 'Fleet Wallet'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fuel_wallets')
    wallet_type = models.CharField(max_length=12, choices=WalletType.choices, default=WalletType.VEHICLE)
    vehicle = models.OneToOneField(
        'fleet_vehicles.FleetVehicle', on_delete=models.CASCADE, null=True, blank=True, related_name='fuel_wallet'
    )
    driver = models.OneToOneField(
        'fleet_drivers.FleetDriver', on_delete=models.CASCADE, null=True, blank=True, related_name='fuel_wallet'
    )
    wallet_name = models.CharField(max_length=120)
    balance = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    currency = models.CharField(max_length=3, default='INR')
    credit_limit = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    is_active = models.BooleanField(default=True)
    last_transaction_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='fuel_wallets_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fuelwallet'
        app_label = 'fleet_fuel'
        indexes = [
            models.Index(fields=['tenant', 'wallet_type', 'is_active']),
            models.Index(fields=['tenant', 'vehicle']),
            models.Index(fields=['tenant', 'driver']),
        ]


class FuelWalletTransaction(models.Model):
    class TransactionType(models.TextChoices):
        CREDIT = 'CREDIT', 'Credit (Top-up)'
        DEBIT = 'DEBIT', 'Debit (Fuel Purchase)'
        REFUND = 'REFUND', 'Refund'
        ADJUSTMENT = 'ADJUSTMENT', 'Manual Adjustment'
        TRANSFER = 'TRANSFER', 'Transfer between wallets'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'
        REVERSED = 'REVERSED', 'Reversed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fuel_wallet_transactions')
    wallet = models.ForeignKey(FuelWallet, on_delete=models.CASCADE, related_name='transactions')
    transaction_type = models.CharField(max_length=12, choices=TransactionType.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    balance_before = models.DecimalField(max_digits=18, decimal_places=2)
    balance_after = models.DecimalField(max_digits=18, decimal_places=2)
    description = models.CharField(max_length=240)
    reference_type = models.CharField(max_length=40, blank=True)
    reference_id = models.UUIDField(null=True, blank=True)
    fuel_card_transaction = models.ForeignKey(
        'FleetFuelCardTransaction', null=True, blank=True, on_delete=models.SET_NULL, related_name='wallet_transactions'
    )
    processed_by = models.ForeignKey(
        User, null=True, on_delete=models.SET_NULL, related_name='fuel_wallet_transactions_processed'
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.UUIDField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fuelwallettransaction'
        app_label = 'fleet_fuel'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'idempotency_key'],
                condition=models.Q(idempotency_key__isnull=False),
                name='uniq_fuel_wallet_tx_idempotency',
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'wallet', 'created_at']),
            models.Index(fields=['tenant', 'reference_type', 'reference_id']),
        ]


class FleetFuelCardTransaction(models.Model):
    class MatchStatus(models.TextChoices):
        MATCHED = 'MATCHED', 'Matched to Indent'
        UNMATCHED = 'UNMATCHED', 'Unmatched'
        IGNORED = 'IGNORED', 'Ignored'
        DISPUTED = 'DISPUTED', 'Disputed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_fuel_card_transactions')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='fuel_card_transactions'
    )
    driver = models.ForeignKey(
        'fleet_drivers.FleetDriver',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='fuel_card_transactions',
    )
    indent = models.ForeignKey(
        FuelIndentRequest, null=True, blank=True, on_delete=models.SET_NULL, related_name='card_transactions'
    )

    card_number = models.CharField(max_length=20)
    card_provider = models.CharField(max_length=80)
    transaction_id = models.CharField(max_length=100)
    station_name = models.CharField(max_length=180)
    station_code = models.CharField(max_length=40, blank=True)
    station_address = models.TextField(blank=True)
    station_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    station_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    fuel_type = models.CharField(max_length=20, default='DIESEL')
    quantity_litres = models.DecimalField(max_digits=10, decimal_places=2)
    rate_per_litre = models.DecimalField(max_digits=10, decimal_places=2)
    gross_amount = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    net_amount = models.DecimalField(max_digits=14, decimal_places=2)

    transaction_datetime = models.DateTimeField()
    vehicle_odometer_km = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    vehicle_registration = models.CharField(max_length=24, blank=True)

    match_status = models.CharField(max_length=12, choices=MatchStatus.choices, default=MatchStatus.UNMATCHED)
    matched_at = models.DateTimeField(null=True, blank=True)
    matched_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='fuel_card_matches')

    raw_payload = models.JSONField(default=dict, blank=True)
    imported_batch_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fleet_fleetfuelcardtransaction'
        app_label = 'fleet_fuel'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'card_provider', 'transaction_id'], name='uniq_fleet_fuel_card_tx'
            ),
        ]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'transaction_datetime']),
            models.Index(fields=['tenant', 'match_status']),
            models.Index(fields=['tenant', 'card_provider', 'transaction_datetime']),
        ]


class FleetFASTagTransaction(models.Model):
    class MatchStatus(models.TextChoices):
        MATCHED = 'MATCHED', 'Matched to Trip'
        UNMATCHED = 'UNMATCHED', 'Unmatched'
        IGNORED = 'IGNORED', 'Ignored'
        DISPUTED = 'DISPUTED', 'Disputed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='fleet_fastag_transactions')
    vehicle = models.ForeignKey(
        'fleet_vehicles.FleetVehicle', on_delete=models.PROTECT, related_name='fastag_transactions'
    )
    trip = models.ForeignKey(
        'fleet_trips.FleetTrip', null=True, blank=True, on_delete=models.SET_NULL, related_name='fastag_transactions'
    )
    expense_line = models.ForeignKey(
        'fleet_billing.TripExpenseLine',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='fastag_transactions',
    )

    tag_id = models.CharField(max_length=80)
    vehicle_registration = models.CharField(max_length=24)
    toll_plaza = models.CharField(max_length=180)
    plaza_code = models.CharField(max_length=40, blank=True)
    transaction_id = models.CharField(max_length=100)
    transaction_datetime = models.DateTimeField()
    entry_lane = models.CharField(max_length=40, blank=True)
    exit_lane = models.CharField(max_length=40, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    vehicle_class = models.CharField(max_length=20, blank=True)
    match_status = models.CharField(max_length=16, choices=MatchStatus.choices, default=MatchStatus.UNMATCHED)
    raw_payload = models.JSONField(default=dict, blank=True)
    imported_batch_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fleet_fleetfastagtransaction'
        app_label = 'fleet_fuel'
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'transaction_id'], name='uniq_fleet_fastag_tx_id'),
        ]
        indexes = [
            models.Index(fields=['tenant', 'vehicle', 'transaction_datetime']),
            models.Index(fields=['tenant', 'match_status']),
        ]
