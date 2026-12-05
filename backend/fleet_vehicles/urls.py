from django.urls import path

from .views import (
    IncidentActionView,
    IncidentAttachmentView,
    IncidentCollection,
    IncidentDetail,
    MaintenanceRecordCollection,
    MaintenanceWorkOrderAction,
    MaintenanceWorkOrderCollection,
    PartCategoryView,
    RoadsideVendorView,
    SparePartView,
    StockAlertView,
    StockMovementView,
    TyreBrandView,
    TyreCollection,
    TyreDetail,
    TyreModelView,
    TyreRetreadView,
    TyreRotationScheduleView,
    TyreRotationView,
    VehicleAnalyticsView,
    VehicleCollection,
    VehicleDetail,
    VehicleDocumentDetail,
    VehicleDocumentsView,
    VehiclePerformanceView,
    VehicleRegistrationDetail,
    VehicleRegistrationView,
    WorkshopStockView,
    WorkshopView,
)

urlpatterns = [
    # Vehicle CRUD
    path('vehicles', VehicleCollection.as_view(), name='vehicle-list'),
    path('vehicles/<uuid:vehicle_id>', VehicleDetail.as_view(), name='vehicle-detail'),
    path('vehicles/<uuid:vehicle_id>/documents', VehicleDocumentsView.as_view(), name='vehicle-documents'),
    path(
        'vehicles/<uuid:vehicle_id>/documents/<uuid:doc_id>',
        VehicleDocumentDetail.as_view(),
        name='vehicle-document-detail',
    ),
    # Vehicle registration
    path(
        'vehicles/<uuid:vehicle_id>/registration',
        VehicleRegistrationDetail.as_view(),
        name='vehicle-registration-detail',
    ),
    path('registrations', VehicleRegistrationView.as_view(), name='vehicle-registration-list'),
    # Vehicle performance
    path('vehicles/<uuid:vehicle_id>/performance', VehiclePerformanceView.as_view(), name='vehicle-performance'),
    path('performance', VehiclePerformanceView.as_view(), name='performance-list'),
    path('analytics', VehicleAnalyticsView.as_view(), name='vehicle-analytics'),
    # Maintenance
    path('maintenance/records', MaintenanceRecordCollection.as_view(), name='maintenance-records'),
    path('maintenance/work-orders', MaintenanceWorkOrderCollection.as_view(), name='maintenance-work-orders'),
    path(
        'maintenance/work-orders/<uuid:order_id>/<str:action>',
        MaintenanceWorkOrderAction.as_view(),
        name='maintenance-work-order-action',
    ),
    # Tyres
    path('tyres/brands', TyreBrandView.as_view(), name='tyre-brands'),
    path('tyres/models', TyreModelView.as_view(), name='tyre-models'),
    path('tyres', TyreCollection.as_view(), name='tyre-list'),
    path('tyres/<uuid:tyre_id>', TyreDetail.as_view(), name='tyre-detail'),
    path('tyres/rotations', TyreRotationView.as_view(), name='tyre-rotations'),
    path('tyres/retreads', TyreRetreadView.as_view(), name='tyre-retreads'),
    path('tyres/rotation-schedules', TyreRotationScheduleView.as_view(), name='tyre-rotation-schedules'),
    # Workshop & Parts
    path('parts/categories', PartCategoryView.as_view(), name='part-categories'),
    path('parts', SparePartView.as_view(), name='spare-parts'),
    path('workshops', WorkshopView.as_view(), name='workshops'),
    path('workshops/stock', WorkshopStockView.as_view(), name='workshop-stock'),
    path('workshops/stock/movements', StockMovementView.as_view(), name='stock-movements'),
    path('workshops/stock/alerts', StockAlertView.as_view(), name='stock-alerts'),
    path('workshops/stock/alerts/<uuid:alert_id>', StockAlertView.as_view(), name='stock-alert-action'),
    # Incidents
    path('incidents', IncidentCollection.as_view(), name='incidents'),
    path('incidents/<uuid:incident_id>', IncidentDetail.as_view(), name='incident-detail'),
    path('incidents/<uuid:incident_id>/<str:action>', IncidentActionView.as_view(), name='incident-action'),
    path('incidents/<uuid:incident_id>/attachments', IncidentAttachmentView.as_view(), name='incident-attachments'),
    path('roadside-vendors', RoadsideVendorView.as_view(), name='roadside-vendors'),
]
