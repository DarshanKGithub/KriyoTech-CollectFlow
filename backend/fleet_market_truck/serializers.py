from django.apps import apps
from rest_framework import serializers

from .models import (
    MarketTruck,
    MarketTruckAdvance,
    MarketTruckDeductionRule,
    MarketTruckOwner,
    MarketTruckPayment,
    MarketTruckTripSettlement,
)

User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetDriver = apps.get_model('fleet_drivers', 'FleetDriver')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')


class MarketTruckOwnerSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    verified_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by = serializers.SerializerMethodField()
    verified_by = serializers.SerializerMethodField()

    class Meta:
        model = MarketTruckOwner
        fields = [
            'id',
            'owner_type',
            'name',
            'contact_person',
            'phone',
            'alt_phone',
            'email',
            'gstin',
            'pan_number',
            'aadhaar_number',
            'address',
            'city',
            'state',
            'pincode',
            'bank_account_number',
            'bank_ifsc',
            'bank_name',
            'account_holder_name',
            'status',
            'is_verified',
            'verified_at',
            'verified_by_id',
            'verified_by',
            'total_vehicles',
            'active_vehicles',
            'total_trips',
            'on_time_rate',
            'average_rating',
            'notes',
            'created_by_id',
            'created_by',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_created_by(self, obj):
        if obj.created_by_id:
            return {'id': str(obj.created_by_id), 'name': obj.created_by.get_full_name() or obj.created_by.username}
        return None

    def get_verified_by(self, obj):
        if obj.verified_by_id:
            return {'id': str(obj.verified_by_id), 'name': obj.verified_by.get_full_name() or obj.verified_by.username}
        return None


class MarketTruckSerializer(serializers.ModelSerializer):
    owner_id = serializers.UUIDField(write_only=True)
    assigned_driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    owner = serializers.SerializerMethodField()
    assigned_driver = serializers.SerializerMethodField()

    class Meta:
        model = MarketTruck
        fields = [
            'id',
            'vehicle_number',
            'normalized_registration',
            'make_model',
            'vehicle_type',
            'capacity',
            'capacity_unit',
            'ownership_type',
            'status',
            'rc_expiry',
            'fitness_expiry',
            'insurance_expiry',
            'permit_expiry',
            'puc_expiry',
            'daily_hire_charge',
            'km_rate',
            'monthly_minimum_km',
            'fuel_surcharge_per_km',
            'owner_id',
            'owner',
            'assigned_driver_id',
            'assigned_driver',
            'current_odometer_km',
            'total_trips',
            'total_km',
            'total_earnings',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'normalized_registration', 'created_at', 'updated_at']

    def get_owner(self, obj):
        if obj.owner_id:
            return {'id': str(obj.owner_id), 'name': obj.owner.name}
        return None

    def get_assigned_driver(self, obj):
        if obj.assigned_driver_id:
            return {'id': str(obj.assigned_driver_id), 'name': obj.assigned_driver.name}
        return None


class MarketTruckAdvanceSerializer(serializers.ModelSerializer):
    owner_id = serializers.UUIDField(write_only=True)
    truck_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    disbursed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    owner = serializers.SerializerMethodField()
    truck = serializers.SerializerMethodField()

    class Meta:
        model = MarketTruckAdvance
        fields = [
            'id',
            'advance_number',
            'owner_id',
            'owner',
            'truck_id',
            'truck',
            'driver_id',
            'trip_id',
            'advance_type',
            'amount',
            'purpose',
            'disbursed_at',
            'disbursed_by_id',
            'recovery_mode',
            'recovery_rate',
            'total_recovered',
            'recovery_count',
            'status',
            'approved_by_id',
            'approved_at',
            'cancelled_reason',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_owner(self, obj):
        if obj.owner_id:
            return {'id': str(obj.owner_id), 'name': obj.owner.name}
        return None

    def get_truck(self, obj):
        if obj.truck_id:
            return {'id': str(obj.truck_id), 'vehicle_number': obj.truck.vehicle_number}
        return None


class MarketTruckTripSettlementSerializer(serializers.ModelSerializer):
    owner_id = serializers.UUIDField(write_only=True)
    truck_id = serializers.UUIDField(write_only=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    trip_id = serializers.UUIDField(write_only=True)
    generated_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    paid_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    dispute_resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    owner = serializers.SerializerMethodField()
    truck = serializers.SerializerMethodField()

    class Meta:
        model = MarketTruckTripSettlement
        fields = [
            'id',
            'settlement_number',
            'owner_id',
            'owner',
            'truck_id',
            'truck',
            'driver_id',
            'trip_id',
            'settlement_type',
            'status',
            'period_start',
            'period_end',
            'trip_freight',
            'detention_revenue',
            'other_revenue',
            'gross_revenue',
            'hire_charge',
            'km_charge',
            'fuel_surcharge',
            'toll_deduction',
            'repair_deduction',
            'damage_deduction',
            'penalty_deduction',
            'tds_deduction',
            'other_deductions',
            'total_deductions',
            'advance_recovery',
            'advances_recovered',
            'net_payable',
            'tds_applicable',
            'tds_section',
            'tds_rate',
            'tds_certificate_number',
            'generated_at',
            'generated_by_id',
            'acknowledged_at',
            'paid_at',
            'paid_by_id',
            'payment_reference',
            'dispute_notes',
            'dispute_resolved_at',
            'dispute_resolved_by_id',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_owner(self, obj):
        if obj.owner_id:
            return {'id': str(obj.owner_id), 'name': obj.owner.name}
        return None

    def get_truck(self, obj):
        if obj.truck_id:
            return {'id': str(obj.truck_id), 'vehicle_number': obj.truck.vehicle_number}
        return None


class MarketTruckPaymentSerializer(serializers.ModelSerializer):
    owner_id = serializers.UUIDField(write_only=True)
    settlement_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    advance_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    paid_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    idempotency_key = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    owner = serializers.SerializerMethodField()
    settlement = serializers.SerializerMethodField()
    advance = serializers.SerializerMethodField()

    class Meta:
        model = MarketTruckPayment
        fields = [
            'id',
            'owner_id',
            'owner',
            'settlement_id',
            'settlement',
            'advance_id',
            'advance',
            'payment_type',
            'amount',
            'tds_amount',
            'net_amount',
            'status',
            'payment_mode',
            'payment_reference',
            'utr_number',
            'paid_at',
            'paid_by_id',
            'notes',
            'idempotency_key',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_owner(self, obj):
        if obj.owner_id:
            return {'id': str(obj.owner_id), 'name': obj.owner.name}
        return None

    def get_settlement(self, obj):
        if obj.settlement_id:
            return {'id': str(obj.settlement_id), 'settlement_number': obj.settlement.settlement_number}
        return None

    def get_advance(self, obj):
        if obj.advance_id:
            return {'id': str(obj.advance_id), 'advance_number': obj.advance.advance_number}
        return None


class MarketTruckDeductionRuleSerializer(serializers.ModelSerializer):
    owner_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    truck_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    owner = serializers.SerializerMethodField()
    truck = serializers.SerializerMethodField()

    class Meta:
        model = MarketTruckDeductionRule
        fields = [
            'id',
            'owner_id',
            'owner',
            'truck_id',
            'truck',
            'deduction_type',
            'name',
            'description',
            'is_percentage',
            'rate',
            'unit',
            'min_trips',
            'max_amount_per_trip',
            'applies_to',
            'is_active',
            'effective_from',
            'effective_to',
            'priority',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_owner(self, obj):
        if obj.owner_id:
            return {'id': str(obj.owner_id), 'name': obj.owner.name}
        return None

    def get_truck(self, obj):
        if obj.truck_id:
            return {'id': str(obj.truck_id), 'vehicle_number': obj.truck.vehicle_number}
        return None
