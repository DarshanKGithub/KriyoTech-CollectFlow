from django.apps import apps
from rest_framework import serializers

from .models import (
    MaintenanceAlert,
    MaintenancePrediction,
    MaintenanceRule,
    MaintenanceSensorReading,
    MaintenanceWorkOrderTemplate,
    VehicleHealthScore,
)

User = apps.get_model('accounts', 'User')
Tenant = apps.get_model('tenants', 'Tenant')
FleetVehicle = apps.get_model('fleet_vehicles', 'FleetVehicle')
FleetTrip = apps.get_model('fleet_trips', 'FleetTrip')
FleetMaintenanceWorkOrder = apps.get_model('fleet_vehicles', 'FleetMaintenanceWorkOrder')
MaintenancePrediction = apps.get_model('fleet_predictive', 'MaintenancePrediction')
MaintenanceRule = apps.get_model('fleet_predictive', 'MaintenanceRule')
MaintenanceSensorReading = apps.get_model('fleet_predictive', 'MaintenanceSensorReading')


class MaintenancePredictionSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    vehicle = serializers.SerializerMethodField()
    acknowledged_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    work_order_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = MaintenancePrediction
        fields = [
            'id',
            'vehicle_id',
            'vehicle',
            'component',
            'component_detail',
            'severity',
            'status',
            'model_name',
            'model_version',
            'confidence_score',
            'prediction_horizon_days',
            'predicted_failure_date',
            'top_features',
            'sensor_readings',
            'similar_past_failures',
            'avg_days_to_failure',
            'recommended_action',
            'recommended_workshop',
            'estimated_cost',
            'estimated_downtime_hours',
            'acknowledged_by_id',
            'acknowledged_at',
            'work_order_id',
            'resolved_at',
            'resolved_by_id',
            'resolution_notes',
            'actual_failure_date',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class VehicleHealthScoreSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = VehicleHealthScore
        fields = [
            'id',
            'vehicle_id',
            'vehicle',
            'engine_score',
            'transmission_score',
            'brakes_score',
            'tyres_score',
            'suspension_score',
            'cooling_score',
            'electrical_score',
            'fuel_system_score',
            'overall_score',
            'risk_level',
            'active_predictions',
            'overdue_maintenance_count',
            'days_since_last_service',
            'km_since_last_service',
            'score_trend_7d',
            'score_trend_30d',
            'last_computed_at',
            'computed_at',
        ]
        read_only_fields = ['id', 'computed_at', 'last_computed_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class MaintenanceSensorReadingSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    trip_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceSensorReading
        fields = [
            'id',
            'vehicle_id',
            'vehicle',
            'trip_id',
            'sensor_type',
            'value',
            'unit',
            'timestamp',
            'odometer_km',
            'latitude',
            'longitude',
            'is_anomaly',
            'anomaly_score',
            'source',
            'device_id',
            'received_at',
        ]
        read_only_fields = ['id', 'received_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None


class MaintenanceRuleSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    notify_user_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False)
    notify_users = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceRule
        fields = [
            'id',
            'name',
            'description',
            'vehicle_type',
            'make_model',
            'trigger_type',
            'odometer_interval_km',
            'odometer_offset_km',
            'time_interval_days',
            'time_interval_months',
            'sensor_type',
            'threshold_operator',
            'threshold_value',
            'consecutive_breaches',
            'min_severity',
            'min_confidence',
            'action_type',
            'work_order_category',
            'work_order_description_template',
            'assigned_workshop',
            'notify_user_ids',
            'notify_users',
            'notify_roles',
            'is_active',
            'effective_from',
            'effective_to',
            'max_work_orders_per_vehicle_per_month',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_notify_users(self, obj):
        return [{'id': str(u.id), 'name': u.get_full_name() or u.username} for u in obj.notify_users.all()]


class MaintenanceAlertSerializer(serializers.ModelSerializer):
    vehicle_id = serializers.UUIDField(write_only=True)
    rule_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    prediction_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    sensor_reading_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    acknowledged_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    resolved_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    vehicle = serializers.SerializerMethodField()
    rule = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceAlert
        fields = [
            'id',
            'vehicle_id',
            'vehicle',
            'rule_id',
            'rule',
            'prediction_id',
            'title',
            'message',
            'priority',
            'status',
            'sensor_reading_id',
            'odometer_at_alert',
            'acknowledged_by_id',
            'acknowledged_at',
            'resolved_by_id',
            'resolved_at',
            'resolution_notes',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_vehicle(self, obj):
        if obj.vehicle_id:
            return {'id': str(obj.vehicle_id), 'registration_number': obj.vehicle.registration_number}
        return None

    def get_rule(self, obj):
        if obj.rule_id:
            return {'id': str(obj.rule_id), 'name': obj.rule.name}
        return None


class MaintenanceWorkOrderTemplateSerializer(serializers.ModelSerializer):
    created_by_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = MaintenanceWorkOrderTemplate
        fields = [
            'id',
            'name',
            'description',
            'vehicle_type',
            'make_model',
            'frequency',
            'frequency_value',
            'odometer_interval_km',
            'category',
            'description_template',
            'checklist',
            'estimated_duration_hours',
            'estimated_cost',
            'default_workshop',
            'parts',
            'is_active',
            'created_by_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
