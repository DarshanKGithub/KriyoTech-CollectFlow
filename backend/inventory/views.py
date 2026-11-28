"""
Inventory Views
"""
from decimal import Decimal
from datetime import date, datetime, timedelta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import HasTenantMembership
from accounts.models import Membership
from tenants.models import Branch
from .models import StockItem, StockLocation, StockMovement, StockBalance, StockTake, StockTakeLine
from .serializers import (
    StockItemSerializer, StockItemCreateSerializer,
    StockLocationSerializer,
    StockMovementSerializer, StockMovementCreateSerializer,
    StockBalanceSerializer,
    StockTakeSerializer, StockTakeCreateSerializer,
    ReorderAlertSerializer, StockValuationSerializer,
    SlowMovingItemSerializer, ExpiringItemSerializer
)
from .services import (
    get_stock_balance, get_stock_balance_for_period,
    post_stock_movement, reverse_stock_movement,
    create_movement_from_grn, check_reorder_alerts,
    get_stock_valuation, get_slow_moving_items, get_expiring_items
)


class StockItemViewSet(viewsets.ModelViewSet):
    """ViewSet for Stock Items (Master Data)"""
    permission_classes = [HasTenantMembership]
    serializer_class = StockItemSerializer
    queryset = StockItem.objects.all()
    filterset_fields = {
        "category": ["exact", "in"],
        "is_active": ["exact"],
        "is_stocked": ["exact"],
        "preferred_vendor": ["exact", "isnull"],
    }
    ordering_fields = ["code", "name", "category", "created_at"]
    ordering = ["code"]
    
    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return StockItemCreateSerializer
        return StockItemSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tenant"] = self.request.tenant
        context["branch"] = getattr(self.request, "branch", None)
        context["request"] = self.request
        return context
    
    def get_queryset(self):
        queryset = StockItem.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related("branch", "preferred_vendor").prefetch_related("alternate_vendors")
    
    def perform_create(self, serializer):
        branch = getattr(self.request, "branch", None)
        if not branch:
            from tenants.models import default_branch_for
            branch = default_branch_for(self.request.tenant.id)
        serializer.save(tenant=self.request.tenant, branch=branch, created_by=self.request.user)
    
    @action(detail=True, methods=["get"])
    def balance(self, request, pk=None):
        """Get current stock balance for this item"""
        item = self.get_object()
        branch = getattr(request, "branch", None)
        location_id = request.query_params.get("location_id")
        location = None
        if location_id:
            from .models import StockLocation
            location = StockLocation.objects.filter(tenant=request.tenant, id=location_id).first()
        
        balance = get_stock_balance(item, branch, location)
        return Response(balance)
    
    @action(detail=True, methods=["get"])
    def balance_history(self, request, pk=None):
        """Get stock balance history for a period"""
        item = self.get_object()
        period_start = request.query_params.get("period_start")
        period_end = request.query_params.get("period_end")
        
        if not period_start or not period_end:
            raise ValidationError("period_start and period_end are required")
        
        from django.utils.dateparse import parse_date
        period_start = parse_date(period_start)
        period_end = parse_date(period_end)
        
        branch = getattr(request, "branch", None)
        balance = get_stock_balance_for_period(item, branch, None, period_start, period_end)
        return Response(balance)
    
    @action(detail=False, methods=["get"])
    def reorder_alerts(self, request):
        """Get items below reorder level"""
        branch = getattr(request, "branch", None)
        alerts = check_reorder_alerts(request.tenant, branch)
        serializer = ReorderAlertSerializer(alerts, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=["get"])
    def slow_moving(self, request):
        """Get slow moving items"""
        branch = getattr(request, "branch", None)
        days = int(request.query_params.get("days", 90))
        min_stock = Decimal(request.query_params.get("min_stock", "0"))
        
        items = get_slow_moving_items(request.tenant, branch, days, min_stock)
        serializer = SlowMovingItemSerializer(items, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=["get"])
    def expiring(self, request):
        """Get items expiring soon"""
        branch = getattr(request, "branch", None)
        days = int(request.query_params.get("days", 30))
        
        items = get_expiring_items(request.tenant, branch, days)
        serializer = ExpiringItemSerializer(items, many=True)
        return Response(serializer.data)


class StockLocationViewSet(viewsets.ModelViewSet):
    """ViewSet for Stock Locations"""
    permission_classes = [HasTenantMembership]
    serializer_class = StockLocationSerializer
    queryset = StockLocation.objects.all()
    filterset_fields = {
        "location_type": ["exact", "in"],
        "is_active": ["exact"],
        "parent": ["exact", "isnull"],
    }
    ordering_fields = ["code", "name", "location_type", "created_at"]
    ordering = ["code"]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tenant"] = self.request.tenant
        context["branch"] = getattr(self.request, "branch", None)
        return context
    
    def get_queryset(self):
        queryset = StockLocation.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related("branch", "parent", "manager").prefetch_related("children")
    
    def perform_create(self, serializer):
        branch = getattr(self.request, "branch", None)
        if not branch:
            from tenants.models import default_branch_for
            branch = default_branch_for(self.request.tenant.id)
        serializer.save(tenant=self.request.tenant, branch=branch)


class StockMovementViewSet(viewsets.ModelViewSet):
    """ViewSet for Stock Movements"""
    permission_classes = [HasTenantMembership]
    serializer_class = StockMovementSerializer
    queryset = StockMovement.objects.all()
    filterset_fields = {
        "movement_type": ["exact", "in"],
        "status": ["exact", "in"],
        "date": ["exact", "gte", "lte"],
        "stock_item": ["exact"],
        "from_location": ["exact", "isnull"],
        "to_location": ["exact", "isnull"],
        "reference_type": ["exact"],
    }
    ordering_fields = ["date", "movement_number", "created_at"]
    ordering = ["-date", "-movement_number"]
    
    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return StockMovementCreateSerializer
        return StockMovementSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tenant"] = self.request.tenant
        context["branch"] = getattr(self.request, "branch", None)
        return context
    
    def get_queryset(self):
        queryset = StockMovement.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related(
            "branch", "stock_item", "from_location", "to_location",
            "from_branch", "to_branch", "document", "requested_by", "approved_by", "posted_by"
        )
    
    def perform_create(self, serializer):
        branch = getattr(self.request, "branch", None)
        if not branch:
            from tenants.models import default_branch_for
            branch = default_branch_for(self.request.tenant.id)
        serializer.save(tenant=self.request.tenant, branch=branch, created_by=self.request.user)
    
    @action(detail=True, methods=["post"])
    def post(self, request, pk=None):
        """Post a draft stock movement"""
        movement = self.get_object()
        
        # Check permissions
        membership = request.membership
        if membership.role not in [Membership.Role.OWNER, Membership.Role.FINANCE, Membership.Role.PURCHASE, "FLEET", "STORE"]:
            raise PermissionDenied("Insufficient permissions to post stock movements.")
        
        if movement.status != "DRAFT":
            raise ValidationError("Only draft movements can be posted.")
        
        try:
            with transaction.atomic():
                post_stock_movement(movement, request.user)
        except ValidationError as e:
            raise ValidationError(str(e))
        
        serializer = self.get_serializer(movement)
        return Response(serializer.data)
    
    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        """Reverse a posted stock movement"""
        movement = self.get_object()
        
        membership = request.membership
        if membership.role not in [Membership.Role.OWNER, Membership.Role.FINANCE]:
            raise PermissionDenied("Only Owner or Finance can reverse stock movements.")
        
        if movement.status != "POSTED":
            raise ValidationError("Only posted movements can be reversed.")
        
        reason = request.data.get("reason", "")
        if not reason or len(reason) < 5:
            raise ValidationError("Reversal reason must be at least 5 characters.")
        
        try:
            with transaction.atomic():
                reversal = reverse_stock_movement(movement, request.user, reason)
        except ValidationError as e:
            raise ValidationError(str(e))
        
        serializer = self.get_serializer(reversal)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        """Void a draft stock movement"""
        movement = self.get_object()
        
        if movement.status != "DRAFT":
            raise ValidationError("Only draft movements can be voided.")
        
        movement.status = StockMovement.Status.CANCELLED
        movement.save(update_fields=["status", "updated_at"])
        
        serializer = self.get_serializer(movement)
        return Response(serializer.data)
    
    @action(detail=False, methods=["post"])
    def create_from_grn(self, request):
        """Create stock movements from a GRN"""
        grn_id = request.data.get("grn_id")
        if not grn_id:
            raise ValidationError("grn_id is required.")
        
        from procurement.models import GRN
        grn = GRN.objects.filter(tenant=request.tenant, id=grn_id).first()
        if not grn:
            raise ValidationError("GRN not found.")
        
        try:
            with transaction.atomic():
                movements = create_movement_from_grn(grn, request.user)
        except ValidationError as e:
            raise ValidationError(str(e))
        
        serializer = self.get_serializer(movements, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class StockBalanceViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for Stock Balances"""
    permission_classes = [HasTenantMembership]
    serializer_class = StockBalanceSerializer
    queryset = StockBalance.objects.all()
    filterset_fields = {
        "stock_item": ["exact"],
        "location": ["exact", "isnull"],
        "is_finalized": ["exact"],
    }
    ordering = ["-last_movement_date", "stock_item__code"]
    
    def get_queryset(self):
        queryset = StockBalance.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related("stock_item", "branch", "location")
    
    @action(detail=False, methods=["get"])
    def valuation(self, request):
        """Get total stock valuation"""
        branch = getattr(request, "branch", None)
        method = request.query_params.get("method", "average")
        
        if method not in ["average", "standard", "last"]:
            raise ValidationError("Method must be one of: average, standard, last")
        
        data = get_stock_valuation(request.tenant, branch, method)
        serializer = StockValuationSerializer(data)
        return Response(serializer.data)


class StockTakeViewSet(viewsets.ModelViewSet):
    """ViewSet for Stock Takes (Physical Inventory Counts)"""
    permission_classes = [HasTenantMembership]
    serializer_class = StockTakeSerializer
    queryset = StockTake.objects.all()
    filterset_fields = {
        "status": ["exact", "in"],
        "location": ["exact", "isnull"],
        "planned_date": ["exact", "gte", "lte"],
    }
    ordering = ["-planned_date", "-take_number"]
    
    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return StockTakeCreateSerializer
        return StockTakeSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tenant"] = self.request.tenant
        context["branch"] = getattr(self.request, "branch", None)
        return context
    
    def get_queryset(self):
        queryset = StockTake.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(branch=branch)
        return queryset.select_related("branch", "location", "conducted_by", "reviewed_by", "approved_by").prefetch_related("lines__stock_item", "lines__location")
    
    def perform_create(self, serializer):
        branch = getattr(self.request, "branch", None)
        if not branch:
            from tenants.models import default_branch_for
            branch = default_branch_for(self.request.tenant.id)
        serializer.save(tenant=self.request.tenant, branch=branch, created_by=self.request.user)
    
    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        """Start a stock take"""
        take = self.get_object()
        
        if take.status != StockTake.Status.PLANNED:
            raise ValidationError("Only planned stock takes can be started.")
        
        take.status = StockTake.Status.IN_PROGRESS
        take.started_at = timezone.now()
        take.conducted_by = request.user
        take.save(update_fields=["status", "started_at", "conducted_by", "updated_at"])
        
        serializer = self.get_serializer(take)
        return Response(serializer.data)
    
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Complete a stock take"""
        take = self.get_object()
        
        if take.status != StockTake.Status.IN_PROGRESS:
            raise ValidationError("Only in-progress stock takes can be completed.")
        
        take.status = StockTake.Status.COMPLETED
        take.completed_at = timezone.now()
        take.save(update_fields=["status", "completed_at", "updated_at"])
        
        serializer = self.get_serializer(take)
        return Response(serializer.data)
    
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Approve a completed stock take"""
        take = self.get_object()
        
        membership = request.membership
        if membership.role not in [Membership.Role.OWNER, Membership.Role.FINANCE]:
            raise PermissionDenied("Only Owner or Finance can approve stock takes.")
        
        if take.status != StockTake.Status.COMPLETED:
            raise ValidationError("Only completed stock takes can be approved.")
        
        # Calculate variances
        total_variance_items = 0
        total_variance_value = Decimal("0")
        
        for line in take.lines.all():
            if line.variance_quantity != 0:
                total_variance_items += 1
                total_variance_value += line.variance_value
        
        take.status = StockTake.Status.APPROVED
        take.approved_by = request.user
        take.total_variance_items = total_variance_items
        take.total_variance_value = total_variance_value
        take.save(update_fields=["status", "approved_by", "total_variance_items", "total_variance_value", "updated_at"])
        
        # Auto-adjust stock balances
        from .services import apply_stock_take_adjustments
        apply_stock_take_adjustments(take, request.user)
        
        serializer = self.get_serializer(take)
        return Response(serializer.data)


class StockTakeLineViewSet(viewsets.ModelViewSet):
    """ViewSet for Stock Take Lines"""
    permission_classes = [HasTenantMembership]
    serializer_class = StockTakeLineSerializer
    queryset = StockTakeLine.objects.all()
    
    def get_queryset(self):
        queryset = StockTakeLine.objects.filter(tenant=self.request.tenant)
        branch = getattr(self.request, "branch", None)
        if branch:
            queryset = queryset.filter(stock_take__branch=branch)
        return queryset.select_related("stock_take", "stock_item", "location")
    
    def perform_create(self, serializer):
        serializer.save(tenant=self.request.tenant)
    
    def perform_update(self, serializer):
        # Recalculate variance
        serializer.save(tenant=self.request.tenant)