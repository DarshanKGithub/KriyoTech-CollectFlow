"""
Inventory & Stock Movement Module

Provides immutable stock movement tracking connected to:
- Procurement (GRN receipts)
- Maintenance (spare parts consumption)
- Fleet operations (tyre lifecycle, fuel)
- Workshop operations
"""

import uuid
from decimal import Decimal
from django.db import models
from django.db.models import Sum, Q
from django.utils import timezone
from django.core.exceptions import ValidationError

from tenants.models import Tenant, Branch
from accounts.models import User
from documents.models import Document
from vendors.models import Vendor
from procurement.models import GRN, GRNLine
from fleet.models import FleetVehicle, FleetMaintenanceRecord


class StockItem(models.Model):
    """Master stock item - represents a trackable inventory item"""
    
    class Category(models.TextChoices):
        SPARE_PART = "SPARE_PART", "Spare Part"
        TYRE = "TYRE", "Tyre"
        TUBE = "TUBE", "Tube"
        FLAP = "FLAP", "Flap"
        LUBRICANT = "LUBRICANT", "Lubricant/Oil"
        FILTER = "FILTER", "Filter"
        BELT_HOSE = "BELT_HOSE", "Belt/Hose"
        ELECTRICAL = "ELECTRICAL", "Electrical Component"
        BRAKE = "BRAKE", "Brake Component"
        SUSPENSION = "SUSPENSION", "Suspension Component"
        ENGINE = "ENGINE", "Engine Component"
        TRANSMISSION = "TRANSMISSION", "Transmission Component"
        COOLING = "COOLING", "Cooling System"
        FUEL_SYSTEM = "FUEL_SYSTEM", "Fuel System"
        CHASSIS = "CHASSIS", "Chassis/Body"
        CONSUMABLE = "CONSUMABLE", "Consumable"
        TOOL = "TOOL", "Tool/Equipment"
        SAFETY = "SAFETY", "Safety Equipment"
        OTHER = "OTHER", "Other"
    
    class Unit(models.TextChoices):
        PCS = "PCS", "Pieces"
        LTR = "LTR", "Litres"
        KG = "KG", "Kilograms"
        MTR = "MTR", "Meters"
        SET = "SET", "Set"
        BOX = "BOX", "Box"
        ROLL = "ROLL", "Roll"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="stock_items")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="stock_items")
    
    # Identification
    code = models.CharField(max_length=50)  # e.g., "SP-001", "TYRE-1000"
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.SPARE_PART)
    
    # Specifications
    part_number = models.CharField(max_length=100, blank=True)  # Manufacturer part number
    oem_number = models.CharField(max_length=100, blank=True)   # OEM cross-reference
    compatible_vehicles = models.JSONField(default=list, blank=True)  # Vehicle models/registrations
    
    # Unit & Packaging
    base_unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.PCS)
    purchase_unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.PCS)
    units_per_purchase = models.DecimalField(max_digits=10, decimal_places=2, default=1)  # e.g., 1 box = 10 pcs
    
    # Stock Control
    reorder_level = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    reorder_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    max_stock_level = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    min_stock_level = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Cost
    standard_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)  # Standard/average cost
    last_purchase_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    last_purchase_date = models.DateField(null=True, blank=True)
    
    # Physical
    weight_kg = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    dimensions = models.JSONField(default=dict, blank=True)  # length, width, height
    storage_location = models.CharField(max_length=100, blank=True)  # Bin/rack location
    
    # GST
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=18)
    hsn_code = models.CharField(max_length=8, blank=True)
    
    # Vendor
    preferred_vendor = models.ForeignKey(Vendor, null=True, blank=True, on_delete=models.SET_NULL, related_name="preferred_stock_items")
    alternate_vendors = models.ManyToManyField(Vendor, blank=True, related_name="alternate_stock_items")
    
    # Status
    is_active = models.BooleanField(default=True)
    is_stocked = models.BooleanField(default=True)  # False for direct expense items
    track_serial_numbers = models.BooleanField(default=False)
    track_batch_numbers = models.BooleanField(default=False)
    expiry_tracking = models.BooleanField(default=False)
    
    # Metadata
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_stock_items")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "code"], name="uniq_tenant_branch_stock_code"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "category", "is_active"]),
            models.Index(fields=["tenant", "branch", "code"]),
            models.Index(fields=["tenant", "branch", "preferred_vendor"]),
        ]
        ordering = ["tenant", "branch", "code"]
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def get_current_stock(self, branch=None):
        """Get current stock level for this item"""
        from .services import get_stock_balance
        return get_stock_balance(self, branch or self.branch)


class StockLocation(models.Model):
    """Warehouse/bin locations for stock items"""
    
    class LocationType(models.TextChoices):
        WAREHOUSE = "WAREHOUSE", "Main Warehouse"
        SUB_STORE = "SUB_STORE", "Sub Store"
        BIN = "BIN", "Bin/Rack"
        VEHICLE = "VEHICLE", "Vehicle Mounted"
        WORKSHOP = "WORKSHOP", "Workshop"
        CONSIGNMENT = "CONSIGNMENT", "Consignment Stock"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="stock_locations")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="stock_locations")
    
    code = models.CharField(max_length=30)  # e.g., "WH-A-01", "WS-BIN-05"
    name = models.CharField(max_length=100)
    location_type = models.CharField(max_length=20, choices=LocationType.choices, default=LocationType.BIN)
    
    # Hierarchy
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    
    # Capacity
    max_capacity = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    current_utilization = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Address details (for warehouses)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=2, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    
    # Management
    manager = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_stock_locations")
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "code"], name="uniq_tenant_branch_location_code"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "location_type"]),
        ]
        ordering = ["tenant", "branch", "code"]
    
    def __str__(self):
        return f"{self.code} - {self.name}"


class StockMovement(models.Model):
    """Immutable stock movement - the core of inventory tracking"""
    
    class MovementType(models.TextChoices):
        # Inbound
        GRN_RECEIPT = "GRN_RECEIPT", "GRN Receipt"
        PURCHASE_RECEIPT = "PURCHASE_RECEIPT", "Direct Purchase Receipt"
        TRANSFER_IN = "TRANSFER_IN", "Transfer In"
        RETURN_IN = "RETURN_IN", "Customer/Supplier Return In"
        PRODUCTION_IN = "PRODUCTION_IN", "Production/Assembly In"
        ADJUSTMENT_IN = "ADJUSTMENT_IN", "Positive Adjustment"
        OPENING_STOCK = "OPENING_STOCK", "Opening Stock"
        
        # Outbound
        ISSUE = "ISSUE", "Issue/Consumption"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfer Out"
        RETURN_OUT = "RETURN_OUT", "Return to Supplier"
        SALE = "SALE", "Sale/Delivery"
        PRODUCTION_OUT = "PRODUCTION_OUT", "Production Consumption"
        ADJUSTMENT_OUT = "ADJUSTMENT_OUT", "Negative Adjustment"
        WRITE_OFF = "WRITE_OFF", "Write-off/Scrap"
        EXPIRY = "EXPIRY", "Expiry/Damage"
        THEFT_LOSS = "THEFT_LOSS", "Theft/Loss"
        
        # Internal
        TRANSFER = "TRANSFER", "Branch Transfer"
        CONVERSION = "CONVERSION", "Unit Conversion"
        RECLASSIFICATION = "RECLASSIFICATION", "Reclassification"
    
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        POSTED = "POSTED", "Posted"
        CANCELLED = "CANCELLED", "Cancelled"
        REVERSED = "REVERSED", "Reversed"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="inventory_stock_movements")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="inventory_stock_movements")
    
    # Movement identification
    movement_number = models.CharField(max_length=50)  # e.g., "SM-2026-001"
    date = models.DateField()
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    
    # Source/Destination
    stock_item = models.ForeignKey(StockItem, on_delete=models.PROTECT, related_name="inventory_movements")
    from_location = models.ForeignKey(StockLocation, null=True, blank=True, on_delete=models.PROTECT, related_name="inventory_movements_out")
    to_location = models.ForeignKey(StockLocation, null=True, blank=True, on_delete=models.PROTECT, related_name="inventory_movements_in")
    from_branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="inventory_stock_movements_out")
    to_branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="inventory_stock_movements_in")
    
    # Quantity & Unit
    quantity = models.DecimalField(max_digits=18, decimal_places=6)
    unit = models.CharField(max_length=10, choices=StockItem.Unit.choices)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)  # Cost per unit
    total_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)  # quantity * unit_cost
    
    # Reference tracking
    reference_type = models.CharField(max_length=30, blank=True)  # GRN, Maintenance, etc.
    reference_id = models.UUIDField(null=True, blank=True)
    reference_number = models.CharField(max_length=100, blank=True)
    
    # Batch/Serial tracking
    batch_number = models.CharField(max_length=100, blank=True)
    serial_numbers = models.JSONField(default=list, blank=True)  # For serialized items
    expiry_date = models.DateField(null=True, blank=True)
    
    # Document
    document = models.ForeignKey(Document, null=True, blank=True, on_delete=models.SET_NULL, related_name="inventory_stock_movements")
    
    # Approval
    requested_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="requested_inventory_stock_movements")
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_inventory_stock_movements")
    approved_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="posted_inventory_stock_movements")
    posted_at = models.DateTimeField(null=True, blank=True)
    
    # Notes
    notes = models.TextField(blank=True)
    reason = models.TextField(blank=True)  # For adjustments/write-offs
    
    # Reversal
    is_reversed = models.BooleanField(default=False)
    reversed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="reversed_inventory_stock_movements")
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversal_reason = models.TextField(blank=True)
    original_movement = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="reversal_inventory_movements")
    
    # Metadata
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_inventory_stock_movements")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "movement_number"], name="uniq_tenant_branch_stock_movement_number"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="stock_movement_quantity_positive"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "date", "status"]),
            models.Index(fields=["tenant", "branch", "stock_item", "date"]),
            models.Index(fields=["tenant", "branch", "movement_type", "status"]),
            models.Index(fields=["tenant", "branch", "reference_type", "reference_id"]),
            models.Index(fields=["tenant", "branch", "from_location"]),
            models.Index(fields=["tenant", "branch", "to_location"]),
        ]
        ordering = ["-date", "-movement_number"]
    
    def __str__(self):
        return f"{self.movement_number} - {self.stock_item.code} ({self.movement_type})"
    
    def clean(self):
        if self.movement_type in [self.MovementType.TRANSFER_IN, self.MovementType.TRANSFER_OUT]:
            if not self.to_branch and not self.from_branch:
                raise ValidationError("Branch transfers require from_branch or to_branch.")
        if self.movement_type in [self.MovementType.TRANSFER_IN, self.MovementType.TRANSFER_OUT]:
            if not self.to_location and not self.from_location:
                raise ValidationError("Branch transfers require from_location or to_location.")
    
    def post(self, user):
        """Post the stock movement - updates stock balances"""
        if self.status != self.Status.DRAFT:
            raise ValidationError("Only draft movements can be posted.")
        
        from .services import post_stock_movement
        post_stock_movement(self, user)
    
    def reverse(self, user, reason):
        """Create a reversing stock movement"""
        if self.status != self.Status.POSTED:
            raise ValidationError("Only posted movements can be reversed.")
        
        from .services import reverse_stock_movement
        return reverse_stock_movement(self, user, reason)


class StockBalance(models.Model):
    """Current stock balance per item per location per branch"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="stock_balances")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="stock_balances")
    
    stock_item = models.ForeignKey(StockItem, on_delete=models.CASCADE, related_name="balances")
    location = models.ForeignKey(StockLocation, null=True, blank=True, on_delete=models.PROTECT, related_name="stock_balances")
    
    # Quantities
    quantity_on_hand = models.DecimalField(max_digits=18, decimal_places=6, default=0)
    quantity_allocated = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Reserved for orders
    quantity_available = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # on_hand - allocated
    quantity_on_order = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # PO placed but not received
    
    # Valuation
    average_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    standard_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    last_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    
    # Last movement
    last_movement_date = models.DateField(null=True, blank=True)
    last_movement_type = models.CharField(max_length=20, blank=True)
    last_receipt_date = models.DateField(null=True, blank=True)
    last_issue_date = models.DateField(null=True, blank=True)
    
    # Metadata
    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "stock_item", "location"], name="uniq_tenant_branch_item_location_balance"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "stock_item", "location"]),
            models.Index(fields=["tenant", "branch", "location"]),
        ]
    
    def __str__(self):
        return f"{self.stock_item.code} @ {self.location}: {self.quantity_on_hand}"
    
    def save(self, *args, **kwargs):
        self.quantity_available = self.quantity_on_hand - self.quantity_allocated
        super().save(*args, **kwargs)


class StockTake(models.Model):
    """Physical stock count / inventory audit"""
    
    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        VARIANCE_REVIEW = "VARIANCE_REVIEW", "Variance Review"
        APPROVED = "APPROVED", "Approved"
        CANCELLED = "CANCELLED", "Cancelled"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="stock_takes")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name="stock_takes")
    
    name = models.CharField(max_length=100)
    take_number = models.CharField(max_length=50)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED, db_index=True)
    
    # Scope
    location = models.ForeignKey(StockLocation, null=True, blank=True, on_delete=models.PROTECT, related_name="stock_takes")
    categories = models.JSONField(default=list, blank=True)  # Filter by category
    items = models.ManyToManyField(StockItem, blank=True, related_name="stock_takes")  # Specific items
    
    # Dates
    planned_date = models.DateField()
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Approval
    conducted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="conducted_stock_takes")
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_stock_takes")
    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_stock_takes")
    
    # Results
    total_items_counted = models.PositiveIntegerField(default=0)
    total_variance_items = models.PositiveIntegerField(default=0)
    total_variance_value = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    
    notes = models.TextField(blank=True)
    
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="created_stock_takes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "take_number"], name="uniq_tenant_branch_stock_take_number"),
        ]
        indexes = [
            models.Index(fields=["tenant", "branch", "status", "planned_date"]),
        ]
    
    def __str__(self):
        return f"{self.take_number} - {self.name}"


class StockTakeLine(models.Model):
    """Individual item count in a stock take"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="stock_take_lines")
    stock_take = models.ForeignKey(StockTake, related_name="lines", on_delete=models.CASCADE)
    
    stock_item = models.ForeignKey(StockItem, on_delete=models.PROTECT, related_name="stock_take_lines")
    location = models.ForeignKey(StockLocation, null=True, blank=True, on_delete=models.PROTECT, related_name="stock_take_lines")
    
    system_quantity = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # System balance
    counted_quantity = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Physical count
    variance_quantity = models.DecimalField(max_digits=18, decimal_places=6, default=0)  # Difference
    variance_value = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    
    unit_cost = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    
    counted_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="counted_stock_take_lines")
    counted_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["stock_take", "stock_item", "location"], name="uniq_stock_take_item_location"),
        ]
        indexes = [
            models.Index(fields=["tenant", "stock_take", "stock_item"]),
        ]
    
    def save(self, *args, **kwargs):
        self.variance_quantity = self.counted_quantity - self.system_quantity
        self.variance_value = self.variance_quantity * self.unit_cost
        super().save(*args, **kwargs)