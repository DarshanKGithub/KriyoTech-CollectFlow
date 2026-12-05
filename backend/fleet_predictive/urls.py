from django.urls import path

from .views import (
    MaintenanceAlertActionView,
    MaintenanceAlertView,
    MaintenancePredictionActionView,
    MaintenancePredictionCollection,
    MaintenancePredictionDetail,
    MaintenanceRuleDetail,
    MaintenanceRuleView,
    PredictiveAnalyticsView,
    SensorReadingQueryView,
    SensorReadingView,
    VehicleHealthScoreBulkComputeView,
    VehicleHealthScoreDetail,
    VehicleHealthScoreView,
    WorkOrderTemplateDetail,
    WorkOrderTemplateView,
)

urlpatterns = [
    # Maintenance Predictions
    path('predictions', MaintenancePredictionCollection.as_view(), name='maintenance-predictions'),
    path(
        'predictions/<uuid:prediction_id>', MaintenancePredictionDetail.as_view(), name='maintenance-prediction-detail'
    ),
    path(
        'predictions/<uuid:prediction_id>/<str:action>',
        MaintenancePredictionActionView.as_view(),
        name='maintenance-prediction-action',
    ),
    # Vehicle Health Scores
    path('health-scores', VehicleHealthScoreView.as_view(), name='vehicle-health-scores'),
    path('health-scores/<uuid:score_id>', VehicleHealthScoreDetail.as_view(), name='vehicle-health-score-detail'),
    path(
        'health-scores/bulk-compute',
        VehicleHealthScoreBulkComputeView.as_view(),
        name='vehicle-health-scores-bulk-compute',
    ),
    # Sensor Readings
    path('sensor-readings', SensorReadingView.as_view(), name='sensor-readings'),
    path('sensor-readings/query', SensorReadingQueryView.as_view(), name='sensor-readings-query'),
    # Maintenance Rules
    path('rules', MaintenanceRuleView.as_view(), name='maintenance-rules'),
    path('rules/<uuid:rule_id>', MaintenanceRuleDetail.as_view(), name='maintenance-rule-detail'),
    # Maintenance Alerts
    path('alerts', MaintenanceAlertView.as_view(), name='maintenance-alerts'),
    path('alerts/<uuid:alert_id>/<str:action>', MaintenanceAlertActionView.as_view(), name='maintenance-alert-action'),
    # Work Order Templates
    path('work-order-templates', WorkOrderTemplateView.as_view(), name='work-order-templates'),
    path(
        'work-order-templates/<uuid:template_id>', WorkOrderTemplateDetail.as_view(), name='work-order-template-detail'
    ),
    # Analytics
    path('analytics', PredictiveAnalyticsView.as_view(), name='predictive-analytics'),
]
