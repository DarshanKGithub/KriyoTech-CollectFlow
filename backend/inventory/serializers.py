"""
Inventory Serializers
"""

from decimal import Decimal

from rest_framework import serializers

from tenants.models import Branch
from vendors.models import Vendor

from .models import (
    StockBalance,
    StockItem,
    StockLocation,
    StockMovement,
    StockMovementType,
    StockTake,
    StockTakeLine,
)


class StockItemSerializer(serializers.ModelSerializer):
    current_stock = serializers.SerializerMethodField()
    preferred_vendor_name = serializers.CharField(source='preferred_vendor.name', read_only=True)
    alternate_vendor_names = serializers.SerializerMethodField()
    location_name = serializers.CharField(source='storage_location', read_only=True)

    class Meta:
        model = StockItem
        fields = [
            'id',
            'code',
            'name',
            'description',
            'category',
            'part_number',
            'oem_number',
            'compatible_vehicles',
            'base_unit',
            'purchase_unit',
            'units_per_purchase',
            'reorder_level',
            'reorder_quantity',
            'max_stock_level',
            'min_stock_level',
            'standard_cost',
            'last_purchase_cost',
            'last_purchase_date',
            'weight_kg',
            'dimensions',
            'storage_location',
            'location_name',
            'gst_rate',
            'hsn_code',
            'preferred_vendor',
            'preferred_vendor_name',
            'alternate_vendors',
            'alternate_vendor_names',
            'is_active',
            'is_stocked',
            'track_serial_numbers',
            'track_batch_numbers',
            'expiry_tracking',
            'current_stock',
            'created_by',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'last_purchase_cost', 'last_purchase_date']

    def get_current_stock(self, obj):
        from .services import get_stock_balance

        branch = self.context.get('branch') or obj.branch
        return get_stock_balance(obj, branch)

    def get_alternate_vendor_names(self, obj):
        return list(obj.alternate_vendors.values_list('name', flat=True))


class StockItemCreateSerializer(StockItemSerializer):
    alternate_vendors = serializers.PrimaryKeyRelatedField(queryset=Vendor.objects.none(), many=True, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tenant = self.context.get('tenant')
        if tenant:
            self.fields['alternate_vendors'].queryset = Vendor.objects.filter(tenant=tenant, approved=True)
            self.fields['preferred_vendor'].queryset = Vendor.objects.filter(tenant=tenant, approved=True)

    def create(self, validated_data):
        alternate_vendors = validated_data.pop('alternate_vendors', [])
        validated_data['tenant'] = self.context['tenant']
        if 'branch' in self.context:
            validated_data['branch'] = self.context['branch']
        validated_data['created_by'] = self.context['request'].user
        item = StockItem.objects.create(**validated_data)
        item.alternate_vendors.set(alternate_vendors)
        return item


class StockLocationSerializer(serializers.ModelSerializer):
    parent_code = serializers.CharField(source='parent.code', read_only=True)
    parent_name = serializers.CharField(source='parent.name', read_only=True)
    manager_name = serializers.CharField(source='manager.get_full_name', read_only=True)
    children = serializers.SerializerMethodField()

    class Meta:
        model = StockLocation
        fields = [
            'id',
            'code',
            'name',
            'location_type',
            'parent',
            'parent_code',
            'parent_name',
            'max_capacity',
            'current_utilization',
            'address',
            'city',
            'state',
            'pincode',
            'manager',
            'manager_name',
            'is_active',
            'children',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_children(self, obj):
        children = obj.children.filter(is_active=True)
        return StockLocationSerializer(children, many=True, context=self.context).data

    def validate(self, attrs):
        parent = attrs.get('parent')
        if parent:
            if 'tenant' in self.context and parent.tenant_id != self.context['tenant'].id:
                raise serializers.ValidationError({'parent': 'Parent location must belong to the same tenant.'})
            if 'branch' in self.context and parent.branch_id != (
                self.context['branch'].id if self.context['branch'] else None
            ):
                raise serializers.ValidationError({'parent': 'Parent location must belong to the same branch.'})
        return attrs


class StockMovementSerializer(serializers.ModelSerializer):
    stock_item_code = serializers.CharField(source='stock_item.code', read_only=True)
    stock_item_name = serializers.CharField(source='stock_item.name', read_only=True)
    from_location_code = serializers.CharField(source='from_location.code', read_only=True)
    to_location_code = serializers.CharField(source='to_location.code', read_only=True)
    from_branch_code = serializers.CharField(source='from_branch.code', read_only=True)
    to_branch_code = serializers.CharField(source='to_branch.code', read_only=True)
    requested_by_name = serializers.CharField(source='requested_by.get_full_name', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True)
    posted_by_name = serializers.CharField(source='posted_by.get_full_name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            'id',
            'movement_number',
            'date',
            'movement_type',
            'status',
            'stock_item',
            'stock_item_code',
            'stock_item_name',
            'from_location',
            'from_location_code',
            'to_location',
            'to_location_code',
            'from_branch',
            'from_branch_code',
            'to_branch',
            'to_branch_code',
            'quantity',
            'unit',
            'unit_cost',
            'total_cost',
            'reference_type',
            'reference_id',
            'reference_number',
            'batch_number',
            'serial_numbers',
            'expiry_date',
            'document',
            'requested_by',
            'requested_by_name',
            'approved_by',
            'approved_by_name',
            'approved_at',
            'posted_by',
            'posted_by_name',
            'posted_at',
            'notes',
            'reason',
            'is_reversed',
            'reversed_by',
            'reversed_at',
            'reversal_reason',
            'original_movement',
            'created_by',
            'created_by_name',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'movement_number',
            'total_cost',
            'created_at',
            'updated_at',
            'created_by',
            'approved_by',
            'approved_at',
            'posted_by',
            'posted_at',
            'is_reversed',
            'reversed_by',
            'reversed_at',
            'reversal_reason',
            'original_movement',
        ]

    def validate(self, attrs):
        # Validate movement type specific requirements
        movement_type = attrs.get('movement_type') or getattr(self.instance, 'movement_type', None)

        if movement_type in [StockMovementType.TRANSFER_IN, StockMovementType.TRANSFER_OUT] and (
            not attrs.get('from_branch')
            and not attrs.get('to_branch')
            and not getattr(self.instance, 'from_branch', None)
            and not getattr(self.instance, 'to_branch', None)
        ):
            raise serializers.ValidationError('Branch transfers require from_branch or to_branch.')

        return attrs


class StockMovementCreateSerializer(StockMovementSerializer):
    stock_item = serializers.PrimaryKeyRelatedField(queryset=StockItem.objects.none())
    from_location = serializers.PrimaryKeyRelatedField(
        queryset=StockLocation.objects.none(), required=False, allow_null=True
    )
    to_location = serializers.PrimaryKeyRelatedField(
        queryset=StockLocation.objects.none(), required=False, allow_null=True
    )
    from_branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.none(), required=False, allow_null=True)
    to_branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.none(), required=False, allow_null=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tenant = self.context.get('tenant')
        branch = self.context.get('branch')
        if tenant:
            self.fields['stock_item'].queryset = StockItem.objects.filter(tenant=tenant, is_active=True)
            self.fields['from_location'].queryset = StockLocation.objects.filter(tenant=tenant, is_active=True)
            self.fields['to_location'].queryset = StockLocation.objects.filter(tenant=tenant, is_active=True)
            self.fields['from_branch'].queryset = Branch.objects.filter(tenant=tenant, active=True)
            self.fields['to_branch'].queryset = Branch.objects.filter(tenant=tenant, active=True)
            if branch:
                self.fields['from_location'].queryset = self.fields['from_location'].queryset.filter(branch=branch)
                self.fields['to_location'].queryset = self.fields['to_location'].queryset.filter(branch=branch)
                self.fields['from_branch'].queryset = self.fields['from_branch'].queryset.filter(id=branch.id)
                self.fields['to_branch'].queryset = self.fields['to_branch'].queryset.filter(id=branch.id)

    def create(self, validated_data):
        validated_data['tenant'] = self.context['tenant']
        if 'branch' in self.context:
            validated_data['branch'] = self.context['branch']
        validated_data['created_by'] = self.context['request'].user

        # Calculate total cost
        quantity = validated_data.get('quantity', 0)
        unit_cost = validated_data.get('unit_cost', 0)
        validated_data['total_cost'] = Decimal(str(quantity)) * Decimal(str(unit_cost))

        return super().create(validated_data)


class StockBalanceSerializer(serializers.ModelSerializer):
    stock_item_code = serializers.CharField(source='stock_item.code', read_only=True)
    stock_item_name = serializers.CharField(source='stock_item.name', read_only=True)
    stock_item_category = serializers.CharField(source='stock_item.category', read_only=True)
    location_code = serializers.CharField(source='location.code', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True)
    stock_value = serializers.SerializerMethodField()

    class Meta:
        model = StockBalance
        fields = [
            'id',
            'stock_item',
            'stock_item_code',
            'stock_item_name',
            'stock_item_category',
            'location',
            'location_code',
            'location_name',
            'quantity_on_hand',
            'quantity_allocated',
            'quantity_available',
            'quantity_on_order',
            'average_cost',
            'standard_cost',
            'last_cost',
            'stock_value',
            'last_movement_date',
            'last_movement_type',
            'last_receipt_date',
            'last_issue_date',
            'is_finalized',
            'finalized_at',
            'finalized_by',
        ]
        read_only_fields = fields

    def get_stock_value(self, obj):
        return str(obj.quantity_on_hand * obj.average_cost)


class StockTakeLineSerializer(serializers.ModelSerializer):
    stock_item_code = serializers.CharField(source='stock_item.code', read_only=True)
    stock_item_name = serializers.CharField(source='stock_item.name', read_only=True)
    location_code = serializers.CharField(source='location.code', read_only=True)

    class Meta:
        model = StockTakeLine
        fields = [
            'id',
            'stock_item',
            'stock_item_code',
            'stock_item_name',
            'location',
            'location_code',
            'system_quantity',
            'counted_quantity',
            'variance_quantity',
            'variance_value',
            'unit_cost',
            'counted_by',
            'counted_at',
            'notes',
        ]
        read_only_fields = ['id', 'variance_quantity', 'variance_value', 'created_at', 'updated_at']


class StockTakeSerializer(serializers.ModelSerializer):
    lines = StockTakeLineSerializer(many=True, read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True)
    conducted_by_name = serializers.CharField(source='conducted_by.get_full_name', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.get_full_name', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)

    class Meta:
        model = StockTake
        fields = [
            'id',
            'name',
            'take_number',
            'status',
            'location',
            'location_name',
            'categories',
            'items',
            'planned_date',
            'started_at',
            'completed_at',
            'conducted_by',
            'conducted_by_name',
            'reviewed_by',
            'reviewed_by_name',
            'approved_by',
            'approved_by_name',
            'total_items_counted',
            'total_variance_items',
            'total_variance_value',
            'notes',
            'created_by',
            'created_by_name',
            'created_at',
            'updated_at',
            'lines',
        ]
        read_only_fields = [
            'id',
            'take_number',
            'total_items_counted',
            'total_variance_items',
            'total_variance_value',
            'created_at',
            'updated_at',
            'created_by',
            'started_at',
            'completed_at',
            'conducted_by',
            'reviewed_by',
            'approved_by',
        ]


class StockTakeCreateSerializer(StockTakeSerializer):
    items = serializers.PrimaryKeyRelatedField(queryset=StockItem.objects.none(), many=True, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tenant = self.context.get('tenant')
        if tenant:
            self.fields['items'].queryset = StockItem.objects.filter(tenant=tenant, is_active=True)

    def create(self, validated_data):
        items = validated_data.pop('items', [])
        validated_data['tenant'] = self.context['tenant']
        if 'branch' in self.context:
            validated_data['branch'] = self.context['branch']
        validated_data['created_by'] = self.context['request'].user
        take = StockTake.objects.create(**validated_data)
        take.items.set(items)
        return take


class ReorderAlertSerializer(serializers.Serializer):
    """Serializer for reorder alerts"""

    stock_item = StockItemSerializer()
    current_stock = serializers.DecimalField(max_digits=18, decimal_places=6)
    reorder_level = serializers.DecimalField(max_digits=12, decimal_places=2)
    reorder_quantity = serializers.DecimalField(max_digits=12, decimal_places=2)
    preferred_vendor = serializers.DictField(required=False)
    shortfall = serializers.DecimalField(max_digits=12, decimal_places=2)


class StockValuationSerializer(serializers.Serializer):
    """Serializer for stock valuation"""

    method = serializers.CharField()
    total_value = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_items_valued = serializers.IntegerField()
    as_of_date = serializers.DateField()


class SlowMovingItemSerializer(serializers.Serializer):
    """Serializer for slow moving items"""

    stock_item = StockItemSerializer()
    current_stock = serializers.DecimalField(max_digits=18, decimal_places=6)
    last_movement_date = serializers.DateField(allow_null=True)
    last_movement_type = serializers.CharField(allow_null=True)
    days_since_movement = serializers.IntegerField()
    stock_value = serializers.DecimalField(max_digits=18, decimal_places=2)


class ExpiringItemSerializer(serializers.Serializer):
    """Serializer for expiring items"""

    stock_item = StockItemSerializer()
    expiry_date = serializers.DateField()
    days_to_expiry = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=6)
    batches = serializers.ListField(child=serializers.DictField())
