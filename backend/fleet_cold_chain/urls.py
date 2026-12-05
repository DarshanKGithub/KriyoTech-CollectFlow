from django.urls import path

from .views import (
    ColdChainAnalyticsView,
    ColdChainComplianceReportActionView,
    ColdChainComplianceReportView,
    ColdChainDeviceCalibrateView,
    ColdChainDeviceCollection,
    ColdChainDeviceDetail,
    ColdChainExcursionActionView,
    ColdChainExcursionDetail,
    ColdChainExcursionView,
    ColdChainShipmentActionView,
    ColdChainShipmentCollection,
    ColdChainShipmentDetail,
    TemperatureReadingIngestView,
    TemperatureReadingListView,
)

urlpatterns = [
    # Devices
    path('devices', ColdChainDeviceCollection.as_view(), name='cold-chain-devices'),
    path('devices/<uuid:device_id>', ColdChainDeviceDetail.as_view(), name='cold-chain-device-detail'),
    path(
        'devices/<uuid:device_id>/calibrate', ColdChainDeviceCalibrateView.as_view(), name='cold-chain-device-calibrate'
    ),
    # Shipments
    path('shipments', ColdChainShipmentCollection.as_view(), name='cold-chain-shipments'),
    path('shipments/<uuid:shipment_id>', ColdChainShipmentDetail.as_view(), name='cold-chain-shipment-detail'),
    path(
        'shipments/<uuid:shipment_id>/<str:action>',
        ColdChainShipmentActionView.as_view(),
        name='cold-chain-shipment-action',
    ),
    # Temperature Readings
    path(
        'shipments/<uuid:shipment_id>/readings/ingest',
        TemperatureReadingIngestView.as_view(),
        name='cold-chain-readings-ingest',
    ),
    path('shipments/<uuid:shipment_id>/readings', TemperatureReadingListView.as_view(), name='cold-chain-readings'),
    # Excursions
    path('excursions', ColdChainExcursionView.as_view(), name='cold-chain-excursions'),
    path('excursions/<uuid:excursion_id>', ColdChainExcursionDetail.as_view(), name='cold-chain-excursion-detail'),
    path(
        'excursions/<uuid:excursion_id>/<str:action>',
        ColdChainExcursionActionView.as_view(),
        name='cold-chain-excursion-action',
    ),
    # Compliance Reports
    path('reports', ColdChainComplianceReportView.as_view(), name='cold-chain-reports'),
    path(
        'reports/<uuid:report_id>/<str:action>',
        ColdChainComplianceReportActionView.as_view(),
        name='cold-chain-report-action',
    ),
    # Analytics
    path('analytics', ColdChainAnalyticsView.as_view(), name='cold-chain-analytics'),
]
