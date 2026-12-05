from django.apps import apps
from rest_framework import serializers

from .models import (
    EVBatteryHealthLog,
    EVChargingCost,
    EVChargingSession,
    EVChargingStation,
    EVRangeEstimate,
    EVRoutePlan,
)

User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')


class EVChargingStationSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = EVChargingStation
        fields = [
            'id',
            'station_id',
            'name',
            'network',
            'latitude',
            'longitude',
            'address',
            'city',
            'state',
            'pincode',
            'connector_types',
            'power_output_kw',
            'number_of_ports',
            'voltage_v',
            'max_current_a',
            'pricing_per_kwh',
            'pricing_per_minute',
            'session_fee',
            'currency',
            'access_type',
            'access_restrictions',
            'status',
            'is_24x7',
            'operating_hours',
            'provider',
            'provider_station_id',
            'api_endpoint',
            'api_credentials',
            'last_status_update',
            'last_availability_check',
            'notes',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class EVChargingSessionSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    charging_station_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    charging_station = serializers.SerializerMethodField()

    class Meta:
        model = EVChargingSession
        fields = [
            'id',
            'vehicle_id',
            'charging_station_id',
            'trip_id',
            'session_id',
            'session_start',
            'session_end',
            'energy_delivered_kwh',
            'energy_start_kwh',
            'energy_end_kwh',
            'initial_soc_pct',
            'final_soc_pct',
            'avg_power_kw',
            'peak_power_kw',
            'avg_charging_rate_kw',
            'charging_duration_minutes',
            'total_duration_minutes',
            'energy_cost',
            'session_fee',
            'total_cost',
            'currency',
            'payment_method',
            'payment_reference',
            'paid_at',
            'status',
            'failure_reason',
            'start_latitude',
            'start_longitude',
            'end_latitude',
            'end_longitude',
            'ambient_temperature_c',
            'battery_temperature_c',
            'raw_data',
            'vehicle',
            'charging_station',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_charging_station(self, obj):
        if obj.charging_station_id:
            return {'id': str(obj.charging_station_id), 'name': obj.charging_station.name}
        return None


class EVBatteryHealthLogSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    measured_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = EVBatteryHealthLog
        fields = [
            'id',
            'vehicle_id',
            'vehicle',
            'measured_at',
            'measurement_type',
            'soh_pct',
            'soh_confidence',
            'cycle_count',
            'equivalent_full_cycles',
            'nominal_capacity_kwh',
            'usable_capacity_kwh',
            'capacity_loss_pct',
            'cell_voltage_min_v',
            'cell_voltage_max_v',
            'cell_voltage_avg_v',
            'cell_impedance_max_mohm',
            'cell_temp_min_c',
            'cell_temp_max_c',
            'cell_temp_avg_c',
            'pack_temp_min_c',
            'pack_temp_max_c',
            'pack_temp_avg_c',
            'internal_resistance_mohm',
            'dc_resistance_mohm',
            'degradation_rate_pct_per_year',
            'projected_eol_date',
            'notes',
            'measured_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class EVChargingCostSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    charging_session_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    charging_station_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = EVChargingCost
        fields = [
            'id',
            'vehicle_id',
            'charging_session_id',
            'charging_station_id',
            'cost_type',
            'cost_date',
            'cost_time',
            'energy_kwh',
            'rate_per_kwh',
            'rate_per_minute',
            'demand_charge_per_kw',
            'energy_cost',
            'demand_cost',
            'fixed_fee',
            'taxes',
            'total_cost',
            'tou_period',
            'invoice_reference',
            'paid',
            'paid_at',
            'payment_reference',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class EVRoutePlanSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = EVRoutePlan
        fields = [
            'id',
            'vehicle_id',
            'trip_id',
            'origin',
            'destination',
            'origin_latitude',
            'origin_longitude',
            'destination_latitude',
            'destination_longitude',
            'waypoints',
            'optimization_goal',
            'min_soc_buffer_pct',
            'max_charging_stops',
            'preferred_networks',
            'start_soc_pct',
            'min_soc_pct',
            'total_distance_km',
            'estimated_energy_kwh',
            'estimated_cost',
            'estimated_duration_minutes',
            'charging_stops',
            'avoid_tolls',
            'avoid_highways',
            'max_detour_km',
            'status',
            'created_by_id',
            'created_at',
            'updated_at',
            'started_at',
            'completed_at',
            'actual_energy_kwh',
            'actual_cost',
            'actual_duration_minutes',
            'deviation_km',
            'deviation_cost',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class EVRangeEstimateSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = EVRangeEstimate
        fields = [
            'id',
            'vehicle_id',
            'vehicle',
            'range_km',
            'confidence_pct',
            'method',
            'current_soc_pct',
            'current_temp_c',
            'payload_weight_kg',
            'elevation_gain_m',
            'avg_speed_kmh',
            'hvac_on',
            'energy_consumption_wh_per_km',
            'usable_battery_kwh',
            'base_consumption',
            'hvac_consumption',
            'elevation_consumption',
            'payload_consumption',
            'auxiliary_consumption',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None
