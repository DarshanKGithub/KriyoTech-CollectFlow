from django.urls import path

from .views import (
    GeofenceCollection,
    GeofenceDetail,
    GeofenceDwellEpisodeView,
    GeofenceEventView,
    GeofenceTripStateView,
    GeofenceVersionView,
    GpsDeviceCollection,
    GpsDeviceDetail,
    LatestLocationView,
    RouteDeviationActionView,
    RouteDeviationEpisodeView,
    RouteProviderAttemptView,
    RouteSnapshotView,
    StopEpisodeView,
    TrackingAnalyticsView,
    TripLocationHistoryView,
    TripLocationSampleView,
    TripLocationView,
)

urlpatterns = [
    # GPS Locations
    path('trips/<uuid:trip_id>/location', TripLocationView.as_view(), name='trip-location'),
    path('trips/<uuid:trip_id>/location-samples', TripLocationSampleView.as_view(), name='trip-location-samples'),
    path('trips/<uuid:trip_id>/location-history', TripLocationHistoryView.as_view(), name='trip-location-history'),
    path('trips/<uuid:trip_id>/latest-location', LatestLocationView.as_view(), name='trip-latest-location'),
    # GPS Devices
    path('gps/devices', GpsDeviceCollection.as_view(), name='gps-devices'),
    path('gps/devices/<uuid:device_id>', GpsDeviceDetail.as_view(), name='gps-device-detail'),
    # Geofences
    path('geofences', GeofenceCollection.as_view(), name='geofences'),
    path('geofences/<uuid:geofence_id>', GeofenceDetail.as_view(), name='geofence-detail'),
    path('geofences/<uuid:geofence_id>/versions', GeofenceVersionView.as_view(), name='geofence-versions'),
    path('geofences/trip-states', GeofenceTripStateView.as_view(), name='geofence-trip-states'),
    path('geofences/events', GeofenceEventView.as_view(), name='geofence-events'),
    # Stop & Dwell Episodes
    path('stop-episodes', StopEpisodeView.as_view(), name='stop-episodes'),
    path('dwell-episodes', GeofenceDwellEpisodeView.as_view(), name='dwell-episodes'),
    # Route Tracking
    path('route/attempts', RouteProviderAttemptView.as_view(), name='route-attempts'),
    path('route/snapshots', RouteSnapshotView.as_view(), name='route-snapshots'),
    path('route/deviations', RouteDeviationEpisodeView.as_view(), name='route-deviations'),
    path(
        'route/deviations/<uuid:deviation_id>/<str:action>',
        RouteDeviationActionView.as_view(),
        name='route-deviation-action',
    ),
    # Analytics
    path('analytics', TrackingAnalyticsView.as_view(), name='tracking-analytics'),
]
