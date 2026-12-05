from django.urls import path

from .views import (
    AIS140AlertActionView,
    AIS140AlertEscalateView,
    AIS140AlertView,
    AIS140CertificateActionView,
    AIS140CertificateView,
    AIS140ComplianceReportActionView,
    AIS140ComplianceReportView,
    AIS140DeviceDetail,
    AIS140DeviceHeartbeat,
    AIS140DeviceView,
    ComplianceAnalyticsView,
    DocumentReminderActionView,
    DocumentReminderView,
    DocumentRenewalActionView,
    DocumentRenewalView,
    VehicleComplianceDetail,
    VehicleComplianceView,
    VehicleDocumentCollection,
    VehicleDocumentDetail,
    VehicleDocumentDownloadView,
)

urlpatterns = [
    # Vehicle Documents
    path('vehicle-documents', VehicleDocumentCollection.as_view(), name='vehicle-documents'),
    path('vehicle-documents/<uuid:doc_id>', VehicleDocumentDetail.as_view(), name='vehicle-document-detail'),
    path(
        'vehicle-documents/<uuid:doc_id>/download',
        VehicleDocumentDownloadView.as_view(),
        name='vehicle-document-download',
    ),
    # Document Reminders
    path('document-reminders', DocumentReminderView.as_view(), name='document-reminders'),
    path(
        'document-reminders/<uuid:reminder_id>/<str:action>',
        DocumentReminderActionView.as_view(),
        name='document-reminder-action',
    ),
    # Document Renewals
    path('document-renewals', DocumentRenewalView.as_view(), name='document-renewals'),
    path(
        'document-renewals/<uuid:renewal_id>/<str:action>',
        DocumentRenewalActionView.as_view(),
        name='document-renewal-action',
    ),
    # Vehicle Compliance
    path('vehicles/compliance', VehicleComplianceView.as_view(), name='vehicle-compliance-list'),
    path('vehicles/<uuid:vehicle_id>/compliance', VehicleComplianceDetail.as_view(), name='vehicle-compliance-detail'),
    # AIS140 Devices
    path('ais140/devices', AIS140DeviceView.as_view(), name='ais140-devices'),
    path('ais140/devices/<uuid:device_id>', AIS140DeviceDetail.as_view(), name='ais140-device-detail'),
    path('ais140/devices/<uuid:device_id>/heartbeat', AIS140DeviceHeartbeat.as_view(), name='ais140-device-heartbeat'),
    # AIS140 Alerts
    path('ais140/alerts', AIS140AlertView.as_view(), name='ais140-alerts'),
    path('ais140/alerts/<uuid:alert_id>/<str:action>', AIS140AlertActionView.as_view(), name='ais140-alert-action'),
    path('ais140/alerts/<uuid:alert_id>/escalate', AIS140AlertEscalateView.as_view(), name='ais140-alert-escalate'),
    # AIS140 Certificates
    path('ais140/certificates', AIS140CertificateView.as_view(), name='ais140-certificates'),
    path(
        'ais140/certificates/<uuid:cert_id>/<str:action>',
        AIS140CertificateActionView.as_view(),
        name='ais140-certificate-action',
    ),
    # AIS140 Compliance Reports
    path('ais140/reports', AIS140ComplianceReportView.as_view(), name='ais140-reports'),
    path(
        'ais140/reports/<uuid:report_id>/<str:action>',
        AIS140ComplianceReportActionView.as_view(),
        name='ais140-report-action',
    ),
    # Analytics
    path('analytics', ComplianceAnalyticsView.as_view(), name='compliance-analytics'),
]
