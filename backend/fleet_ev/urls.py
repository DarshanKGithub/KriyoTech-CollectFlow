from django.urls import path

from .views import (
    BatteryHealthDetail,
    BatteryHealthView,
    ChargingCostView,
    ChargingSessionActionView,
    ChargingSessionCollection,
    ChargingSessionDetail,
    ChargingStationCollection,
    ChargingStationDetail,
    ChargingStationStatusView,
    EVAnalyticsView,
    RangeEstimateDetail,
    RangeEstimateView,
    RoutePlanActionView,
    RoutePlanDetail,
    RoutePlanView,
)

urlpatterns = [
    # Charging Stations
    path('stations', ChargingStationCollection.as_view(), name='charging-stations'),
    path('stations/<uuid:station_id>', ChargingStationDetail.as_view(), name='charging-station-detail'),
    path(
        'stations/<uuid:station_id>/<str:action>', ChargingStationStatusView.as_view(), name='charging-station-action'
    ),
    # Charging Sessions
    path('sessions', ChargingSessionCollection.as_view(), name='charging-sessions'),
    path('sessions/<uuid:session_id>', ChargingSessionDetail.as_view(), name='charging-session-detail'),
    path(
        'sessions/<uuid:session_id>/<str:action>', ChargingSessionActionView.as_view(), name='charging-session-action'
    ),
    # Battery Health
    path('battery-health', BatteryHealthView.as_view(), name='battery-health'),
    path('battery-health/<uuid:log_id>', BatteryHealthDetail.as_view(), name='battery-health-detail'),
    # Charging Costs
    path('costs', ChargingCostView.as_view(), name='charging-costs'),
    # Route Plans
    path('route-plans', RoutePlanView.as_view(), name='route-plans'),
    path('route-plans/<uuid:plan_id>', RoutePlanDetail.as_view(), name='route-plan-detail'),
    path('route-plans/<uuid:plan_id>/<str:action>', RoutePlanActionView.as_view(), name='route-plan-action'),
    # Range Estimates
    path('range-estimates', RangeEstimateView.as_view(), name='range-estimates'),
    path('range-estimates/<uuid:estimate_id>', RangeEstimateDetail.as_view(), name='range-estimate-detail'),
    # Analytics
    path('analytics', EVAnalyticsView.as_view(), name='ev-analytics'),
]
