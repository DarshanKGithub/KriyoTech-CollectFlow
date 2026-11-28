"""
Inventory Services

Core inventory logic for:
- Stock balance calculations
- Stock movement posting and reversal
- Stock take processing
- Reorder alerts
- Stock valuation
"""

import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, datetime
from django.db import transaction, models
from django.db.models import Sum, Q, F, Case, When, DecimalField
from django.utils import timezone

from .models import (
    StockItem, StockLocation, StockMovement, 
    StockBalance, StockTake, StockTakeLine
)
from tenants.models import Tenant, Branch
from accounts.models import User
from procurement.models import GRN, GRNLine


def get_stock_balance(stock_item, branch=None, location=None, as_of_date=None):
    """
    Get current stock balance for an item.
    
    Args:
        stock_item: StockItem instance
        branch: Branch instance (defaults to item's branch)
        location: StockLocation instance (optional)
        as_of_date: Date to calculate balance as of (default: today)
    
    Returns:
        dict with balance details
    """
    if as_of_date is None:
        as_of_date = timezone.localdate()
    
    if branch is None:
        branch = stock_item.branch
    
    # Get posted movements up to date
    movements = StockMovement.objects.filter(
        tenant=stock_item.tenant,
        branch=branch,
        stock_item=stock_item,
        status=StockMovement.Status.POSTED,
        date__lte=as_of_date
    )
    
    if location:
        movements = movements.filter(
            Q(to_location=location) | Q(from_location=location)
        )
    
    # Calculate inbound/outbound using string values
    inbound_types = [
        "GRN_RECEIPT", "PURCHASE_RECEIPT",
        "TRANSFER_IN", "RETURN_IN",
        "PRODUCTION_IN", "ADJUSTMENT_IN",
        "OPENING_STOCK",
    ]
    outbound_types = [
        "ISSUE", "TRANSFER_OUT",
        "RETURN_OUT", "SALE",
        "PRODUCTION_OUT", "ADJUSTMENT_OUT",
        "WRITE_OFF", "EXPIRY",
        "THEFT_LOSS",
    ]
    
    inbound = movements.filter(
        movement_type__in=inbound_types
    ).aggregate(total=Sum("quantity"))["total"] or Decimal("0")
    
    outbound = movements.filter(
        movement_type__in=outbound_types
    ).aggregate(total=Sum("quantity"))["total"] or Decimal("0")
    
    # Add opening stock if item has it
    opening_stock = Decimal("0")
    if hasattr(stock_item, 'opening_stock') and stock_item.opening_stock and stock_item.opening_stock_date <= as_of_date:
        opening_stock = stock_item.opening_stock
    
    quantity_on_hand = opening_stock + inbound - outbound
    quantity_on_hand = max(quantity_on_hand, Decimal("0"))  # Prevent negative
    
    # Get allocated quantity (from sales orders, work orders, etc.)
    allocated = Decimal("0")
    # This would be calculated from sales orders, work orders, etc.
    
    return {
        "quantity_on_hand": quantity_on_hand,
        "quantity_allocated": allocated,
        "quantity_available": quantity_on_hand - allocated,
        "quantity_on_order": Decimal("0"),  # Would come from PO system
        "inbound_total": inbound,
        "outbound_total": outbound,
        "opening_stock": opening_stock,
    }


def get_stock_balance_for_period(stock_item, branch=None, location=None, period_start=None, period_end=None):
    """
    Get stock movement summary for a specific period.
    """
    if period_start is None or period_end is None:
        raise ValueError("period_start and period_end are required")
    
    movements = StockMovement.objects.filter(
        tenant=stock_item.tenant,
        branch=branch or stock_item.branch,
        stock_item=stock_item,
        status=StockMovement.Status.POSTED,
        date__gte=period_start,
        date__lte=period_end
    )
    
    if location:
        movements = movements.filter(
            Q(to_location=location) | Q(from_location=location)
        )
    
    # Group by movement type using string values
    inbound_types = [
        "GRN_RECEIPT", "PURCHASE_RECEIPT",
        "TRANSFER_IN", "RETURN_IN",
        "PRODUCTION_IN", "ADJUSTMENT_IN",
    ]
    outbound_types = [
        "ISSUE", "TRANSFER_OUT",
        "RETURN_OUT", "SALE",
        "PRODUCTION_OUT", "ADJUSTMENT_OUT",
        "WRITE_OFF", "EXPIRY",
        "THEFT_LOSS",
    ]
    
    inbound = movements.filter(movement_type__in=inbound_types).aggregate(
        total_qty=Sum("quantity"), total_cost=Sum("total_cost")
    )
    outbound = movements.filter(movement_type__in=outbound_types).aggregate(
        total_qty=Sum("quantity"), total_cost=Sum("total_cost")
    )
    
    return {
        "period_start": period_start,
        "period_end": period_end,
        "inbound_qty": inbound["total_qty"] or Decimal("0"),
        "inbound_cost": inbound["total_cost"] or Decimal("0"),
        "outbound_qty": outbound["total_qty"] or Decimal("0"),
        "outbound_cost": outbound["total_cost"] or Decimal("0"),
        "net_movement": (inbound["total_qty"] or Decimal("0")) - (outbound["total_qty"] or Decimal("0")),
    }


def post_stock_movement(movement, user):
    """
    Post a stock movement - updates stock balances and creates audit trail.
    """
    if movement.status != StockMovement.Status.DRAFT:
        raise ValueError("Only draft movements can be posted.")
    
    with transaction.atomic():
        # Update stock balance
        balance, created = StockBalance.objects.get_or_create(
            tenant=movement.tenant,
            branch=movement.branch,
            stock_item=movement.stock_item,
            location=movement.to_location or movement.from_location,
            defaults={
                "quantity_on_hand": Decimal("0"),
                "quantity_allocated": Decimal("0"),
                "quantity_available": Decimal("0"),
                "quantity_on_order": Decimal("0"),
                "average_cost": movement.unit_cost,
                "standard_cost": movement.stock_item.standard_cost,
                "last_cost": movement.unit_cost,
            }
        )
        
        # Calculate quantity change
        inbound_types = [
            "GRN_RECEIPT", "PURCHASE_RECEIPT",
            "TRANSFER_IN", "RETURN_IN",
            "PRODUCTION_IN", "ADJUSTMENT_IN",
            "OPENING_STOCK",
        ]
        
        is_inbound = movement.movement_type in inbound_types
        qty_change = movement.quantity if is_inbound else -movement.quantity
        
        # Update balance
        balance.quantity_on_hand += qty_change
        balance.quantity_available = balance.quantity_on_hand - balance.quantity_allocated
        
        # Update costs
        if is_inbound and balance.quantity_on_hand > 0:
            # Weighted average cost
            total_value = (balance.average_cost * (balance.quantity_on_hand - movement.quantity)) + movement.total_cost
            balance.average_cost = (total_value / balance.quantity_on_hand).quantize(Decimal("0.01"))
            balance.last_cost = movement.unit_cost
        
        balance.last_movement_date = movement.date
        balance.last_movement_type = movement.movement_type
        if is_inbound:
            balance.last_receipt_date = movement.date
        else:
            balance.last_issue_date = movement.date
        
        balance.save()
        
        # Update movement status
        movement.status = StockMovement.Status.POSTED
        movement.posted_by = user
        movement.posted_at = timezone.now()
        movement.save(update_fields=["status", "posted_by", "posted_at", "updated_at"])
        
        # Create audit trail
        from audit.models import AuditLog
        AuditLog.objects.create(
            tenant=movement.tenant,
            branch=movement.branch,
            actor=user,
            action="STOCK_MOVEMENT_POSTED",
            object_type="StockMovement",
            object_id=str(movement.id),
            metadata={
                "movement_number": movement.movement_number,
                "movement_type": movement.movement_type,
                "stock_item": movement.stock_item.code,
                "quantity": str(movement.quantity),
                "from_location": str(movement.from_location_id) if movement.from_location_id else None,
                "to_location": str(movement.to_location_id) if movement.to_location_id else None,
            }
        )


def reverse_stock_movement(movement, user, reason):
    """
    Create a reversing stock movement for an existing posted movement.
    """
    if movement.status != StockMovement.Status.POSTED:
        raise ValueError("Only posted movements can be reversed.")
    
    with transaction.atomic():
        # Determine reverse movement type using string mapping
        reverse_type_map = {
            "GRN_RECEIPT": "ADJUSTMENT_OUT",
            "PURCHASE_RECEIPT": "ADJUSTMENT_OUT",
            "TRANSFER_IN": "TRANSFER_OUT",
            "RETURN_IN": "RETURN_OUT",
            "PRODUCTION_IN": "PRODUCTION_OUT",
            "ADJUSTMENT_IN": "ADJUSTMENT_OUT",
            "OPENING_STOCK": "ADJUSTMENT_OUT",
            "ISSUE": "ADJUSTMENT_IN",
            "TRANSFER_OUT": "TRANSFER_IN",
            "RETURN_OUT": "RETURN_IN",
            "SALE": "ADJUSTMENT_IN",
            "PRODUCTION_OUT": "PRODUCTION_IN",
            "ADJUSTMENT_OUT": "ADJUSTMENT_IN",
            "WRITE_OFF": "ADJUSTMENT_IN",
            "EXPIRY": "ADJUSTMENT_IN",
            "THEFT_LOSS": "ADJUSTMENT_IN",
        }
        
        reverse_type = reverse_type_map.get(movement.movement_type, "ADJUSTMENT_IN")
        
        # Create reverse movement
        reverse_movement = StockMovement.objects.create(
            tenant=movement.tenant,
            branch=movement.branch,
            movement_number=f"REV-{movement.movement_number}",
            date=timezone.localdate(),
            movement_type=reverse_type,
            status=StockMovement.Status.DRAFT,
            stock_item=movement.stock_item,
            from_location=movement.to_location,
            to_location=movement.from_location,
            from_branch=movement.to_branch,
            to_branch=movement.from_branch,
            quantity=movement.quantity,
            unit=movement.unit,
            unit_cost=movement.unit_cost,
            total_cost=movement.total_cost,
            reference_type=movement.reference_type,
            reference_id=movement.reference_id,
            reference_number=f"Reversal of {movement.movement_number}",
            batch_number=movement.batch_number,
            serial_numbers=movement.serial_numbers,
            expiry_date=movement.expiry_date,
            document=movement.document,
            requested_by=user,
            notes=f"Reversal of {movement.movement_number}: {reason}",
            reason=f"Reversal: {reason}",
            original_movement=movement,
            created_by=user,
        )
        
        # Post the reversal
        post_stock_movement(reverse_movement, user)
        
        # Mark original as reversed
        movement.is_reversed = True
        movement.reversed_by = user
        movement.reversed_at = timezone.now()
        movement.reversal_reason = reason
        movement.save(update_fields=["is_reversed", "reversed_by", "reversed_at", "reversal_reason", "updated_at"])
        
        return reverse_movement


def create_movement_from_grn(grn, user):
    """
    Create stock movements from a GRN (Goods Received Note).
    """
    if grn.status != "APPROVED":
        raise ValueError("Only approved GRNs can create stock movements.")
    
    movements_created = []
    
    with transaction.atomic():
        for line in grn.lines.select_related("purchase_order_line__purchase_order").all():
            # Get or create stock item
            stock_item, _ = StockItem.objects.get_or_create(
                tenant=grn.tenant,
                branch=grn.branch,
                code=line.item_code or f"ITEM-{line.purchase_order_line.item_code}",
                defaults={
                    "name": line.description,
                    "description": line.description,
                    "category": StockItem.Category.SPARE_PART,
                    "base_unit": line.uom or "PCS",
                    "purchase_unit": line.uom or "PCS",
                    "hsn_code": line.item_code or "",
                    "gst_rate": line.gst_rate or Decimal("0"),
                    "created_by": user,
                }
            )
            
            # Create movement
            movement = StockMovement.objects.create(
                tenant=grn.tenant,
                branch=grn.branch,
                movement_number=f"GRN-{grn.number}-{line.line_no}",
                date=grn.received_at or timezone.localdate(),
                movement_type="GRN_RECEIPT",
                status=StockMovement.Status.DRAFT,
                stock_item=stock_item,
                to_location=stock_item.storage_location and StockLocation.objects.filter(tenant=grn.tenant, branch=grn.branch, code=stock_item.storage_location).first(),
                quantity=line.quantity_received,
                unit=line.uom or "PCS",
                unit_cost=line.rate if hasattr(line, 'rate') else stock_item.standard_cost,
                total_cost=line.quantity_received * (line.rate if hasattr(line, 'rate') else stock_item.standard_cost),
                reference_type="GRN",
                reference_id=grn.id,
                reference_number=grn.number,
                document=grn.document,
                requested_by=grn.created_by,
                approved_by=user,
                approved_at=timezone.now(),
                notes=f"Auto-created from GRN {grn.number}",
                created_by=user,
            )
            
            # Post the movement
            post_stock_movement(movement, user)
            movements_created.append(movement)
    
    return movements_created


def check_reorder_alerts(tenant, branch=None):
    """
    Check for items that have fallen below reorder level.
    Returns list of items needing reorder.
    """
    items = StockItem.objects.filter(
        tenant=tenant,
        is_active=True,
        is_stocked=True,
        reorder_level__gt=0
    )
    
    if branch:
        items = items.filter(branch=branch)
    
    alerts = []
    
    for item in items:
        balance = get_stock_balance(item, branch)
        if balance["quantity_available"] <= item.reorder_level:
            alerts.append({
                "stock_item": item,
                "current_stock": balance["quantity_available"],
                "reorder_level": item.reorder_level,
                "reorder_quantity": item.reorder_quantity,
                "preferred_vendor": item.preferred_vendor,
                "shortfall": item.reorder_level - balance["quantity_available"],
            })
    
    return alerts


def get_stock_valuation(tenant, branch=None, method="average"):
    """
    Get total stock valuation.
    
    Args:
        method: "average", "standard", "fifo", "lifo"
    """
    balances = StockBalance.objects.filter(tenant=tenant)
    
    if branch:
        balances = balances.filter(branch=branch)
    
    total_value = Decimal("0")
    total_items = 0
    
    for balance in balances:
        if method == "average":
            value = balance.quantity_on_hand * balance.average_cost
        elif method == "standard":
            value = balance.quantity_on_hand * balance.standard_cost
        elif method == "last":
            value = balance.quantity_on_hand * balance.last_cost
        else:
            value = balance.quantity_on_hand * balance.average_cost
        
        total_value += value
        total_items += 1
    
    return {
        "method": method,
        "total_value": total_value,
        "total_items_valued": total_items,
        "as_of_date": timezone.localdate(),
    }


def get_slow_moving_items(tenant, branch=None, days_no_movement=90, min_stock=Decimal("0")):
    """
    Get items with no movement for specified days but still have stock.
    """
    cutoff_date = timezone.localdate() - datetime.timedelta(days=days_no_movement)
    
    items = StockItem.objects.filter(
        tenant=tenant,
        is_active=True,
        is_stocked=True
    )
    
    if branch:
        items = items.filter(branch=branch)
    
    slow_items = []
    
    for item in items:
        balance = get_stock_balance(item, branch)
        if balance["quantity_on_hand"] <= min_stock:
            continue
        
        # Check last movement
        last_movement = StockMovement.objects.filter(
            tenant=tenant,
            branch=branch or item.branch,
            stock_item=item,
            status=StockMovement.Status.POSTED
        ).order_by("-date").first()
        
        if last_movement and last_movement.date < cutoff_date:
            days_since = (timezone.localdate() - last_movement.date).days
            slow_items.append({
                "stock_item": item,
                "current_stock": balance["quantity_on_hand"],
                "last_movement_date": last_movement.date,
                "last_movement_type": last_movement.movement_type,
                "days_since_movement": days_since,
                "stock_value": balance["quantity_on_hand"] * balance.average_cost,
            })
        elif not last_movement and item.created_at.date() < cutoff_date:
            days_since = (timezone.localdate() - item.created_at.date()).days
            slow_items.append({
                "stock_item": item,
                "current_stock": balance["quantity_on_hand"],
                "last_movement_date": None,
                "last_movement_type": None,
                "days_since_movement": days_since,
                "stock_value": balance["quantity_on_hand"] * balance.average_cost,
            })
    
    return slow_items


def get_expiring_items(tenant, branch=None, days_ahead=30):
    """
    Get items with batch expiry within specified days.
    """
    expiry_date = timezone.localdate() + datetime.timedelta(days=days_ahead)
    
    movements = StockMovement.objects.filter(
        tenant=tenant,
        status=StockMovement.Status.POSTED,
        expiry_date__lte=expiry_date,
        expiry_date__gte=timezone.localdate()
    )
    
    if branch:
        movements = movements.filter(branch=branch)
    
    # Group by item and expiry date
    from collections import defaultdict
    expiring = defaultdict(lambda: {"quantity": Decimal("0"), "expiry_date": None, "batches": []})
    
    inbound_types = [
        "GRN_RECEIPT", "PURCHASE_RECEIPT",
        "TRANSFER_IN", "RETURN_IN",
        "PRODUCTION_IN", "ADJUSTMENT_IN",
    ]
    
    for movement in movements:
        if movement.expiry_date and movement.stock_item:
            key = (movement.stock_item_id, movement.expiry_date)
            expiring[key]["quantity"] += movement.quantity if movement.movement_type in inbound_types else -movement.quantity
            expiring[key]["expiry_date"] = movement.expiry_date
            expiring[key]["stock_item"] = movement.stock_item
            expiring[key]["batches"].append({
                "batch_number": movement.batch_number,
                "quantity": movement.quantity if movement.movement_type in inbound_types else -movement.quantity,
                "location": movement.to_location,
            })
    
    result = []
    for key, data in expiring.items():
        if data["quantity"] > 0:
            result.append({
                "stock_item": data["stock_item"],
                "expiry_date": data["expiry_date"],
                "days_to_expiry": (data["expiry_date"] - timezone.localdate()).days,
                "quantity": data["quantity"],
                "batches": data["batches"],
            })
    
    return sorted(result, key=lambda x: x["expiry_date"])