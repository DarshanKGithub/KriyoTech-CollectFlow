from django.contrib import admin

from .models import (
    MaintenanceAlert,
    MaintenancePrediction,
    MaintenanceRule,
    MaintenanceSensorReading,
    MaintenanceWorkOrderTemplate,
    VehicleHealthScore,
)


@admin.register(MaintenancePrediction)
class MaintenancePredictionAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'component', 'severity', 'status', 'confidence_score', 'predicted_failure_date']
    list_filter = ['severity', 'status', 'component', 'tenant']
    search_fields = ['vehicle__registration_number', 'component_detail', 'model_name']
    raw_id_fields = ['tenant', 'vehicle', 'acknowledged_by', 'work_order', 'resolved_by']


@admin.register(VehicleHealthScore)
class VehicleHealthScoreAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'overall_score', 'risk_level', 'active_predictions', 'overdue_maintenance_count']
    list_filter = ['risk_level', 'tenant']
    search_fields = ['vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle']


@admin.register(MaintenanceSensorReading)
class MaintenanceSensorReadingAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'sensor_type', 'value', 'unit', 'is_anomaly', 'anomaly_score', 'timestamp']
    list_filter = ['sensor_type', 'is_anomaly', 'tenant']
    search_fields = ['vehicle__registration_number', 'device_id']
    raw_id_fields = ['tenant', 'vehicle', 'trip']


@admin.register(MaintenanceRule)
class MaintenanceRuleAdmin(admin.ModelAdmin):
    list_display = ['name', 'trigger_type', 'action_type', 'is_active', 'effective_from', 'effective_to']
    list_filter = ['trigger_type', 'action_type', 'is_active', 'tenant']
    search_fields = ['name', 'description', 'vehicle_type', 'make_model']
    raw_id_fields = ['tenant', 'created_by']
    filter_horizontal = ['notify_users']


@admin.register(MaintenanceAlert)
class MaintenanceAlertAdmin(admin.ModelAdmin):
    list_display = ['vehicle', 'title', 'priority', 'status', 'created_at']
    list_filter = ['priority', 'status', 'tenant']
    search_fields = ['title', 'message', 'vehicle__registration_number']
    raw_id_fields = ['tenant', 'vehicle', 'rule', 'prediction', 'sensor_reading', 'acknowledged_by', 'resolved_by']


@admin.register(MaintenanceWorkOrderTemplate)
class MaintenanceWorkOrderTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'frequency', 'frequency_value', 'category', 'is_active']
    list_filter = ['frequency', 'is_active', 'tenant']
    search_fields = ['name', 'description', 'vehicle_type', 'make_model']
    raw_id_fields = ['tenant', 'created_by']
