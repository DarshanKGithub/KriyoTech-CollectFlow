from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from fleet_trips.models import FleetTrip
from tenants.models import Branch

from .models import (
    FleetGeofence,
    FleetGeofenceDwellEpisode,
    FleetGeofenceEvent,
    FleetGeofenceTripState,
    FleetGeofenceVersion,
    FleetGpsDevice,
    FleetRouteDeviationEpisode,
    FleetRouteProviderAttempt,
    FleetRouteSnapshot,
    FleetStopEpisode,
    FleetTripLocation,
)
from .serializers import (
    FleetGeofenceDwellEpisodeSerializer,
    FleetGeofenceEventSerializer,
    FleetGeofenceSerializer,
    FleetGeofenceTripStateSerializer,
    FleetGeofenceVersionSerializer,
    FleetGpsDeviceSerializer,
    FleetRouteDeviationEpisodeSerializer,
    FleetRouteProviderAttemptSerializer,
    FleetRouteSnapshotSerializer,
    FleetStopEpisodeSerializer,
    FleetTripLocationSampleSerializer,
    FleetTripLocationSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# GPS LOCATIONS
# =============================================================================


class TripLocationView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        """Receive GPS location update for a trip"""
        serializer = FleetTripLocationSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TripLocationSampleView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        """Receive GPS history sample for trip playback"""
        serializer = FleetTripLocationSampleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TripLocationHistoryView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        """Get location history for trip playback"""
        trip = get_object_or_404(
            FleetTrip.objects.select_related('vehicle', 'driver'), tenant=request.tenant, id=trip_id
        )

        samples = trip.location_samples.select_related('reported_by').order_by('captured_at')

        # Optional filters
        start_time = request.query_params.get('start_time')
        end_time = request.query_params.get('end_time')
        if start_time:
            samples = samples.filter(captured_at__gte=start_time)
        if end_time:
            samples = samples.filter(captured_at__lte=end_time)

        return Response(FleetTripLocationSampleSerializer(samples, many=True).data)


class LatestLocationView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        """Get latest known location for a trip"""
        location = get_object_or_404(FleetTripLocation, tenant=request.tenant, trip_id=trip_id)
        return Response(FleetTripLocationSerializer(location).data)


# =============================================================================
# GPS DEVICES
# =============================================================================


class GpsDeviceCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        devices = (
            FleetGpsDevice.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'created_by')
            .order_by('-created_at')
        )

        active_filter = request.query_params.get('active')
        if active_filter is not None:
            devices = devices.filter(active=active_filter == 'true')

        provider = request.query_params.get('provider')
        if provider:
            devices = devices.filter(provider=provider)

        return Response(FleetGpsDeviceSerializer(devices, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetGpsDeviceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class GpsDeviceDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, device_id):
        device = get_object_or_404(
            FleetGpsDevice.objects.select_related('vehicle', 'created_by'), tenant=request.tenant, id=device_id
        )
        return Response(FleetGpsDeviceSerializer(device).data)

    @transaction.atomic
    def patch(self, request, device_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        device = get_object_or_404(FleetGpsDevice.objects.select_for_update(), tenant=request.tenant, id=device_id)
        serializer = FleetGpsDeviceSerializer(
            device, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, device_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        device = get_object_or_404(FleetGpsDevice, tenant=request.tenant, id=device_id)
        device.delete()
        return Response(status=204)


# =============================================================================
# GEOFENCES
# =============================================================================


class GeofenceCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        geofences = FleetGeofence.objects.filter(tenant=request.tenant).prefetch_related('versions').order_by('name')

        active_filter = request.query_params.get('active')
        if active_filter is not None:
            geofences = geofences.filter(active=active_filter == 'true')

        site_type = request.query_params.get('site_type')
        if site_type:
            geofences = geofences.filter(site_type=site_type)

        return Response(FleetGeofenceSerializer(geofences, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetGeofenceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        geofence = serializer.save(tenant=request.tenant, created_by=request.user)

        # Create initial version if geometry provided
        geometry = request.data.get('geometry')
        shape = request.data.get('shape', 'CIRCLE')
        if geometry:
            FleetGeofenceVersion.objects.create(
                tenant=request.tenant,
                geofence=geofence,
                version=1,
                shape=shape,
                geometry=geometry,
                reason='Initial version',
                created_by=request.user,
            )

        return Response(FleetGeofenceSerializer(geofence).data, status=201)


class GeofenceDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, geofence_id):
        geofence = get_object_or_404(
            FleetGeofence.objects.prefetch_related('versions'), tenant=request.tenant, id=geofence_id
        )
        return Response(FleetGeofenceSerializer(geofence).data)

    @transaction.atomic
    def patch(self, request, geofence_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        geofence = get_object_or_404(FleetGeofence.objects.select_for_update(), tenant=request.tenant, id=geofence_id)
        serializer = FleetGeofenceSerializer(
            geofence, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        geofence = serializer.save()

        # Create new version if geometry changed
        geometry = request.data.get('geometry')
        shape = request.data.get('shape')
        if geometry and (shape or geofence.versions.first()):
            FleetGeofenceVersion.objects.create(
                tenant=request.tenant,
                geofence=geofence,
                version=geofence.current_version + 1,
                shape=shape or geofence.versions.first().shape,
                geometry=geometry,
                reason=request.data.get('version_reason', 'Geometry updated'),
                created_by=request.user,
            )
            geofence.current_version += 1
            geofence.save(update_fields=['current_version', 'updated_at'])

        return Response(FleetGeofenceSerializer(geofence).data)

    @transaction.atomic
    def delete(self, request, geofence_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete geofences'}, status=403)

        geofence = get_object_or_404(FleetGeofence, tenant=request.tenant, id=geofence_id)
        geofence.delete()
        return Response(status=204)


class GeofenceVersionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, geofence_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        geofence = get_object_or_404(FleetGeofence, tenant=request.tenant, id=geofence_id)

        serializer = FleetGeofenceVersionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)

        # Set version to next sequential
        version = geofence.current_version + 1
        serializer.save(tenant=request.tenant, geofence=geofence, version=version, created_by=request.user)

        # Update geofence current version
        geofence.current_version = version
        geofence.save(update_fields=['current_version', 'updated_at'])

        return Response(FleetGeofenceSerializer(geofence).data)


class GeofenceTripStateView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        states = FleetGeofenceTripState.objects.filter(tenant=request.tenant).select_related('trip', 'geofence')

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            states = states.filter(trip_id=trip_id)

        geofence_id = request.query_params.get('geofence_id')
        if geofence_id:
            states = states.filter(geofence_id=geofence_id)

        return Response(FleetGeofenceTripStateSerializer(states, many=True).data)


class GeofenceEventView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        events = (
            FleetGeofenceEvent.objects.filter(tenant=request.tenant)
            .select_related('trip', 'geofence', 'source_sample')
            .order_by('-occurred_at')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            events = events.filter(trip_id=trip_id)

        geofence_id = request.query_params.get('geofence_id')
        if geofence_id:
            events = events.filter(geofence_id=geofence_id)

        event_type = request.query_params.get('event_type')
        if event_type:
            events = events.filter(event_type=event_type)

        return Response(FleetGeofenceEventSerializer(events, many=True).data)


# =============================================================================
# STOP & DWELL EPISODES
# =============================================================================


class StopEpisodeView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        episodes = (
            FleetStopEpisode.objects.filter(tenant=request.tenant)
            .select_related('trip', 'inside_geofence', 'exception_case')
            .order_by('-started_at')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            episodes = episodes.filter(trip_id=trip_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            episodes = episodes.filter(status=status_filter)

        return Response(FleetStopEpisodeSerializer(episodes, many=True).data)


class GeofenceDwellEpisodeView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        episodes = (
            FleetGeofenceDwellEpisode.objects.filter(tenant=request.tenant)
            .select_related('trip', 'geofence', 'exception_case')
            .order_by('-started_at')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            episodes = episodes.filter(trip_id=trip_id)

        geofence_id = request.query_params.get('geofence_id')
        if geofence_id:
            episodes = episodes.filter(geofence_id=geofence_id)

        return Response(FleetGeofenceDwellEpisodeSerializer(episodes, many=True).data)


# =============================================================================
# ROUTE TRACKING
# =============================================================================


class RouteProviderAttemptView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        attempts = (
            FleetRouteProviderAttempt.objects.filter(tenant=request.tenant)
            .select_related('trip')
            .order_by('-requested_at')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            attempts = attempts.filter(trip_id=trip_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            attempts = attempts.filter(status=status_filter)

        return Response(FleetRouteProviderAttemptSerializer(attempts, many=True).data)


class RouteSnapshotView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        snapshots = (
            FleetRouteSnapshot.objects.filter(tenant=request.tenant).select_related('trip').order_by('-generated_at')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            snapshots = snapshots.filter(trip_id=trip_id)

        return Response(FleetRouteSnapshotSerializer(snapshots, many=True).data)


class RouteDeviationEpisodeView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        deviations = (
            FleetRouteDeviationEpisode.objects.filter(tenant=request.tenant)
            .select_related('trip', 'route_snapshot', 'exception_case')
            .order_by('-candidate_since')
        )

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            deviations = deviations.filter(trip_id=trip_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            deviations = deviations.filter(status=status_filter)

        return Response(FleetRouteDeviationEpisodeSerializer(deviations, many=True).data)


class RouteDeviationActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, deviation_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        deviation = get_object_or_404(
            FleetRouteDeviationEpisode.objects.select_for_update(), tenant=request.tenant, id=deviation_id
        )

        if action == 'confirm':
            if deviation.status != FleetRouteDeviationEpisode.Status.CANDIDATE:
                return Response({'error': 'Only candidate deviations can be confirmed'}, status=409)
            deviation.status = FleetRouteDeviationEpisode.Status.ACTIVE
            deviation.started_at = timezone.now()
            deviation.save(update_fields=['status', 'started_at', 'updated_at'])

        elif action == 'close':
            if deviation.status not in [
                FleetRouteDeviationEpisode.Status.CANDIDATE,
                FleetRouteDeviationEpisode.Status.ACTIVE,
            ]:
                return Response({'error': 'Deviation cannot be closed in current state'}, status=409)
            deviation.status = FleetRouteDeviationEpisode.Status.CLOSED
            deviation.end_reason = FleetRouteDeviationEpisode.EndReason.REJOINED
            deviation.ended_at = timezone.now()
            deviation.save(update_fields=['status', 'end_reason', 'ended_at', 'updated_at'])

        elif action == 'exempt':
            deviation.status = FleetRouteDeviationEpisode.Status.EXEMPTED
            deviation.end_reason = FleetRouteDeviationEpisode.EndReason.PLANNED_SITE
            deviation.ended_at = timezone.now()
            deviation.save(update_fields=['status', 'end_reason', 'ended_at', 'updated_at'])

        elif action == 'supersede':
            deviation.status = FleetRouteDeviationEpisode.Status.SUPERSEDED
            deviation.end_reason = FleetRouteDeviationEpisode.EndReason.ROUTE_UPDATED
            deviation.ended_at = timezone.now()
            deviation.save(update_fields=['status', 'end_reason', 'ended_at', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FleetRouteDeviationEpisodeSerializer(deviation).data)


class TrackingAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate tracking analytics"""
        from fleet_gps_device import FleetGpsDevice

        from fleet_trips.models import FleetTrip

        total_trips = FleetTrip.objects.filter(tenant=request.tenant).count()
        active_trips = FleetTrip.objects.filter(tenant=request.tenant, status__in=['IN_PROGRESS', 'DRAFT']).count()

        total_devices = FleetGpsDevice.objects.filter(tenant=request.tenant).count()
        active_devices = FleetGpsDevice.objects.filter(tenant=request.tenant, active=True).count()

        total_geofences = FleetGeofence.objects.filter(tenant=request.tenant).count()
        active_geofences = FleetGeofence.objects.filter(tenant=request.tenant, active=True).count()

        # Recent geofence events
        recent_events = FleetGeofenceEvent.objects.filter(
            tenant=request.tenant, occurred_at__gte=timezone.now() - timedelta(hours=24)
        ).count()

        # Open dwell episodes
        open_dwells = FleetGeofenceDwellEpisode.objects.filter(tenant=request.tenant, ended_at__isnull=True).count()

        # Active deviations
        active_deviations = FleetRouteDeviationEpisode.objects.filter(
            tenant=request.tenant,
            status__in=[FleetRouteDeviationEpisode.Status.CANDIDATE, FleetRouteDeviationEpisode.Status.ACTIVE],
        ).count()

        return Response(
            {
                'total_trips': total_trips,
                'active_trips': active_trips,
                'total_gps_devices': total_devices,
                'active_gps_devices': active_devices,
                'total_geofences': total_geofences,
                'active_geofences': active_geofences,
                'geofence_events_24h': recent_events,
                'open_dwell_episodes': open_dwells,
                'active_route_deviations': active_deviations,
            }
        )
