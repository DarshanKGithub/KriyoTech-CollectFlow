from django.apps import apps
from rest_framework import serializers

from .models import (
    FleetFASTagTransaction,
    FleetFuelBudget,
    FleetFuelCardTransaction,
    FleetTollTransaction,
    FuelIndentRequest,
    FuelWallet,
    FuelWalletTransaction,
)

Document = apps.get_model('documents', 'Document')
User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
Branch = apps.get_model('tenants', 'Branch')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetDriver = apps.get_model('fleet_drivers', 'FleetDriver')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')
TripExpenseLine = apps.get_model('fleet_billing', 'TripExpenseLine')
FuelIndentRequest = apps.get_model('fleet_fuel', 'FuelIndentRequest')
FuelWallet = apps.get_model('fleet_fuel', 'FuelWallet')
FleetFuelCardTransaction = apps.get_model('fleet_fuel', 'FleetFuelCardTransaction')


class FleetTollTransactionSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    expense_line_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = FleetTollTransaction
        fields = [
            'id',
            'vehicle_id',
            'trip_id',
            'expense_line_id',
            'vehicle',
            'toll_plaza',
            'transaction_id',
            'tag_id',
            'transaction_time',
            'amount',
            'lane',
            'match_status',
            'raw_payload',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class FleetFuelBudgetSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    updated_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = FleetFuelBudget
        fields = [
            'id',
            'vehicle_id',
            'vehicle',
            'monthly_budget',
            'trip_budget',
            'expected_efficiency_km_per_litre',
            'updated_by_id',
            'updated_at',
        ]
        read_only_fields = ['id', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class FuelIndentRequestSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    driver_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    requested_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    approved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    fulfilled_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    receipt_document_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    driver = serializers.SerializerMethodField()

    class Meta:
        model = FuelIndentRequest
        fields = [
            'id',
            'indent_number',
            'vehicle_id',
            'driver_id',
            'trip_id',
            'requested_quantity_litres',
            'fuel_type',
            'estimated_amount',
            'current_odometer_km',
            'expected_efficiency_kmpl',
            'preferred_station',
            'location_latitude',
            'location_longitude',
            'urgency',
            'notes',
            'status',
            'requested_by_id',
            'requested_at',
            'approved_by_id',
            'approved_at',
            'approved_quantity_litres',
            'approved_amount',
            'rejection_reason',
            'fulfilled_at',
            'fulfilled_by_id',
            'actual_quantity_litres',
            'actual_amount',
            'station_name',
            'station_receipt_number',
            'receipt_document_id',
            'vehicle',
            'driver',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'requested_at', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_driver(self, obj):
        if obj.driver_id:
            return {'id': str(obj.driver_id), 'name': obj.driver.name}
        return None


class FuelWalletSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    driver = serializers.SerializerMethodField()

    class Meta:
        model = FuelWallet
        fields = [
            'id',
            'wallet_type',
            'vehicle_id',
            'driver_id',
            'wallet_name',
            'balance',
            'currency',
            'credit_limit',
            'is_active',
            'last_transaction_at',
            'created_by_id',
            'vehicle',
            'driver',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'balance', 'last_transaction_at', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_driver(self, obj):
        if obj.driver_id:
            return {'id': str(obj.driver_id), 'name': obj.driver.name}
        return None


class FuelWalletTransactionSerializer(serializers.ModelSerializer):
    wallet_id = serializers.UUIDField(write_only=True)
    fuel_card_transaction_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    processed_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = FuelWalletTransaction
        fields = [
            'id',
            'wallet_id',
            'transaction_type',
            'status',
            'amount',
            'balance_before',
            'balance_after',
            'description',
            'reference_type',
            'reference_id',
            'fuel_card_transaction_id',
            'processed_by_id',
            'processed_at',
            'idempotency_key',
            'metadata',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class FleetFuelCardTransactionSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    driver_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    indent_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    matched_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    driver = serializers.SerializerMethodField()
    indent = serializers.SerializerMethodField()

    class Meta:
        model = FleetFuelCardTransaction
        fields = [
            'id',
            'vehicle_id',
            'driver_id',
            'indent_id',
            'card_number',
            'card_provider',
            'transaction_id',
            'station_name',
            'station_code',
            'station_address',
            'station_latitude',
            'station_longitude',
            'fuel_type',
            'quantity_litres',
            'rate_per_litre',
            'gross_amount',
            'discount_amount',
            'tax_amount',
            'net_amount',
            'transaction_datetime',
            'vehicle_odometer_km',
            'vehicle_registration',
            'match_status',
            'matched_at',
            'matched_by_id',
            'raw_payload',
            'imported_batch_id',
            'vehicle',
            'driver',
            'indent',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_driver(self, obj):
        if obj.driver_id:
            return {'id': str(obj.driver_id), 'name': obj.driver.name}
        return None

    def get_indent(self, obj):
        if obj.indent_id:
            return {'id': str(obj.indent_id), 'indent_number': obj.indent.indent_number}
        return None


class FleetFASTagTransactionSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    expense_line_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    trip = serializers.SerializerMethodField()

    class Meta:
        model = FleetFASTagTransaction
        fields = [
            'id',
            'vehicle_id',
            'trip_id',
            'expense_line_id',
            'vehicle',
            'trip',
            'tag_id',
            'vehicle_registration',
            'toll_plaza',
            'plaza_code',
            'transaction_id',
            'transaction_datetime',
            'entry_lane',
            'exit_lane',
            'amount',
            'vehicle_class',
            'match_status',
            'raw_payload',
            'imported_batch_id',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_trip(self, obj):
        if obj.trip_id:
            return {'id': str(obj.trip_id), 'trip_number': obj.trip.trip_number}
        return None
