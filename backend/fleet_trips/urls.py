from django.urls import path

from .views import (
    DispatchPlanView,
    DriverScheduleView,
    ReturnLoadOfferView,
    ShipmentLinkView,
    TripAction,
    TripCollection,
    TripDetail,
    TripLines,
    TripLocationSampleView,
    TripLocationView,
    TripReport,
    TripRescheduleActionView,
    TripRescheduleView,
    TripStopsView,
)

urlpatterns = [
    # Trip CRUD
    path('trips', TripCollection.as_view(), name='trip-list'),
    path('trips/<uuid:trip_id>', TripDetail.as_view(), name='trip-detail'),
    path('trips/<uuid:trip_id>/<str:action>', TripAction.as_view(), name='trip-action'),
    # Trip lines (revenue/expenses)
    path('trips/<uuid:trip_id>/<str:kind>', TripLines.as_view(), name='trip-lines'),
    path('trips/<uuid:trip_id>/<str:kind>/<uuid:line_id>', TripLines.as_view(), name='trip-line-detail'),
    # Trip stops
    path('trips/<uuid:trip_id>/stops', TripStopsView.as_view(), name='trip-stops'),
    # Trip reports
    path('trips/report', TripReport.as_view(), name='trip-report'),
    # Driver schedules
    path('driver-schedules', DriverScheduleView.as_view(), name='driver-schedules'),
    # Dispatch plans
    path('dispatch-plans', DispatchPlanView.as_view(), name='dispatch-plans'),
    # Return load offers
    path('return-loads', ReturnLoadOfferView.as_view(), name='return-loads'),
    # Shipment tracking links
    path('shipment-links', ShipmentLinkView.as_view(), name='shipment-links'),
    # Trip locations (GPS)
    path('trips/<uuid:trip_id>/location', TripLocationView.as_view(), name='trip-location'),
    path('trips/<uuid:trip_id>/location-samples', TripLocationSampleView.as_view(), name='trip-location-samples'),
    # Trip reschedules
    path('trip-reschedules', TripRescheduleView.as_view(), name='trip-reschedules'),
    path(
        'trip-reschedules/<uuid:reschedule_id>/<str:action>',
        TripRescheduleActionView.as_view(),
        name='trip-reschedule-action',
    ),
]
