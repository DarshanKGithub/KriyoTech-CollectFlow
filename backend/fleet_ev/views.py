from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Avg, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from fleet_vehicles.models import FleetVehicle
from tenants.models import Branch

from .models import (
    EVBatteryHealthLog,
    EVChargingCost,
    EVChargingSession,
    EVChargingStation,
    EVRangeEstimate,
    EVRoutePlan,
)
from .serializers import (
    EVBatteryHealthLogSerializer,
    EVChargingCostSerializer,
    EVChargingSessionSerializer,
    EVChargingStationSerializer,
    EVRangeEstimateSerializer,
    EVRoutePlanSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# CHARGING STATIONS
# =============================================================================


class ChargingStationCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        stations = EVChargingStation.objects.filter(tenant=request.tenant).order_by('name')

        status_filter = request.query_params.get('status')
        if status_filter:
            stations = stations.filter(status=status_filter)

        provider = request.query_params.get('provider')
        if provider:
            stations = stations.filter(provider=provider)

        active_only = request.query_params.get('active_only')
        if active_only == 'true':
            stations = stations.filter(status=EVChargingStation.Status.ACTIVE)

        # Nearby search
        lat = request.query_params.get('latitude')
        lng = request.query_params.get('longitude')
        radius_km = request.query_params.get('radius_km', 50)
        if lat and lng:
            from django.contrib.gis.db.models.functions import Distance
            from django.contrib.gis.geos import Point
            from django.contrib.gis.measure import D

            point = Point(float(lng), float(lat), srid=4326)
            stations = (
                stations.filter(location__distance_lte=(point, D(km=float(radius_km))))
                .annotate(distance=Distance('location', point))
                .order_by('distance')
            )

        return Response(EVChargingStationSerializer(stations, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = EVChargingStationSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class ChargingStationDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, station_id):
        station = get_object_or_404(EVChargingStation, tenant=request.tenant, id=station_id)
        return Response(EVChargingStationSerializer(station).data)

    @transaction.atomic
    def patch(self, request, station_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        station = get_object_or_404(EVChargingStation.objects.select_for_update(), tenant=request.tenant, id=station_id)
        serializer = EVChargingStationSerializer(
            station, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, station_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete charging stations'}, status=403)

        station = get_object_or_404(EVChargingStation, tenant=request.tenant, id=station_id)
        station.delete()
        return Response(status=204)


class ChargingStationStatusView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, station_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        station = get_object_or_404(EVChargingStation.objects.select_for_update(), tenant=request.tenant, id=station_id)

        if action == 'activate':
            station.status = EVChargingStation.Status.ACTIVE
        elif action == 'maintenance':
            station.status = EVChargingStation.Status.MAINTENANCE
        elif action == 'offline':
            station.status = EVChargingStation.Status.OFFLINE
        else:
            return Response({'error': 'Unknown action'}, status=404)

        station.save(update_fields=['status', 'updated_at'])
        return Response(EVChargingStationSerializer(station).data)


# =============================================================================
# CHARGING SESSIONS
# =============================================================================


class ChargingSessionCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        sessions = (
            EVChargingSession.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'charging_station', 'trip')
            .order_by('-session_start')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            sessions = sessions.filter(vehicle_id=vehicle_id)

        station_id = request.query_params.get('station_id')
        if station_id:
            sessions = sessions.filter(charging_station_id=station_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            sessions = sessions.filter(status=status_filter)

        date_from = request.query_params.get('date_from')
        if date_from:
            sessions = sessions.filter(session_start__gte=date_from)

        date_to = request.query_params.get('date_to')
        if date_to:
            sessions = sessions.filter(session_start__lte=date_to)

        return Response(EVChargingSessionSerializer(sessions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = EVChargingSessionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class ChargingSessionDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, session_id):
        session = get_object_or_404(
            EVChargingSession.objects.select_related('vehicle', 'charging_station', 'trip'),
            tenant=request.tenant,
            id=session_id,
        )
        return Response(EVChargingSessionSerializer(session).data)

    @transaction.atomic
    def patch(self, request, session_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        session = get_object_or_404(EVChargingSession.objects.select_for_update(), tenant=request.tenant, id=session_id)
        serializer = EVChargingSessionSerializer(
            session, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChargingSessionActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, session_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        session = get_object_or_404(EVChargingSession.objects.select_for_update(), tenant=request.tenant, id=session_id)

        if action == 'start':
            if session.status != EVChargingSession.Status.INITIATED:
                return Response({'error': 'Only initiated sessions can be started'}, status=409)
            session.status = EVChargingSession.Status.CHARGING
            session.session_start = timezone.now()
            session.save(update_fields=['status', 'session_start', 'updated_at'])

        elif action == 'complete':
            if session.status not in [EVChargingSession.Status.CHARGING, EVChargingSession.Status.AUTHORIZING]:
                return Response({'error': 'Only charging sessions can be completed'}, status=409)
            session.status = EVChargingSession.Status.COMPLETED
            session.session_end = timezone.now()
            session.save(update_fields=['status', 'session_end', 'updated_at'])

        elif action == 'interrupt':
            if session.status != EVChargingSession.Status.CHARGING:
                return Response({'error': 'Only charging sessions can be interrupted'}, status=409)
            session.status = EVChargingSession.Status.INTERRUPTED
            session.session_end = timezone.now()
            session.failure_reason = request.data.get('reason', '')
            session.save(update_fields=['status', 'session_end', 'failure_reason', 'updated_at'])

        elif action == 'fail':
            if session.status in [EVChargingSession.Status.COMPLETED, EVChargingSession.Status.CANCELLED]:
                return Response({'error': 'Cannot fail completed or cancelled session'}, status=409)
            session.status = EVChargingSession.Status.FAILED
            session.session_end = timezone.now()
            session.failure_reason = request.data.get('reason', '')
            session.save(update_fields=['status', 'session_end', 'failure_reason', 'updated_at'])

        elif action == 'cancel':
            if session.status in [EVChargingSession.Status.COMPLETED, EVChargingSession.Status.CANCELLED]:
                return Response({'error': 'Completed or cancelled sessions cannot be cancelled'}, status=409)
            session.status = EVChargingSession.Status.CANCELLED
            session.session_end = timezone.now()
            session.save(update_fields=['status', 'session_end', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        session.save(update_fields=['status', 'updated_at'])
        return Response(EVChargingSessionSerializer(session).data)


# =============================================================================
# BATTERY HEALTH
# =============================================================================


class BatteryHealthView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        logs = (
            EVBatteryHealthLog.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'measured_by')
            .order_by('-measured_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            logs = logs.filter(vehicle_id=vehicle_id)

        soh_below = request.query_params.get('soh_below')
        if soh_below:
            logs = logs.filter(soh_pct__lt=soh_below)

        return Response(EVBatteryHealthLogSerializer(logs, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = EVBatteryHealthLogSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, measured_by=request.user)
        return Response(serializer.data, status=201)


class BatteryHealthDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, log_id):
        log = get_object_or_404(
            EVBatteryHealthLog.objects.select_related('vehicle', 'measured_by'), tenant=request.tenant, id=log_id
        )
        return Response(EVBatteryHealthLogSerializer(log).data)

    @transaction.atomic
    def patch(self, request, log_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        log = get_object_or_404(EVBatteryHealthLog.objects.select_for_update(), tenant=request.tenant, id=log_id)
        serializer = EVBatteryHealthLogSerializer(
            log, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# =============================================================================
# CHARGING COSTS
# =============================================================================


class ChargingCostView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        costs = (
            EVChargingCost.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'charging_session', 'charging_station')
            .order_by('-cost_date')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            costs = costs.filter(vehicle_id=vehicle_id)

        cost_type = request.query_params.get('cost_type')
        if cost_type:
            costs = costs.filter(cost_type=cost_type)

        date_from = request.query_params.get('date_from')
        if date_from:
            costs = costs.filter(cost_date__gte=date_from)

        date_to = request.query_params.get('date_to')
        if date_to:
            costs = costs.filter(cost_date__lte=date_to)

        return Response(EVChargingCostSerializer(costs, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = EVChargingCostSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


# =============================================================================
# ROUTE PLANS
# =============================================================================


class RoutePlanView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        plans = (
            EVRoutePlan.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'trip', 'created_by')
            .order_by('-created_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            plans = plans.filter(vehicle_id=vehicle_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            plans = plans.filter(status=status_filter)

        return Response(EVRoutePlanSerializer(plans, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = EVRoutePlanSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class RoutePlanDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, plan_id):
        plan = get_object_or_404(
            EVRoutePlan.objects.select_related('vehicle', 'trip', 'created_by'), tenant=request.tenant, id=plan_id
        )
        return Response(EVRoutePlanSerializer(plan).data)

    @transaction.atomic
    def patch(self, request, plan_id):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        plan = get_object_or_404(EVRoutePlan.objects.select_for_update(), tenant=request.tenant, id=plan_id)
        serializer = EVRoutePlanSerializer(plan, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class RoutePlanActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, plan_id, action):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        plan = get_object_or_404(EVRoutePlan.objects.select_for_update(), tenant=request.tenant, id=plan_id)

        if action == 'activate':
            if plan.status != EVRoutePlan.Status.PLANNED:
                return Response({'error': 'Only planned routes can be activated'}, status=409)
            plan.status = EVRoutePlan.Status.ACTIVE
            plan.started_at = timezone.now()
            plan.save(update_fields=['status', 'started_at', 'updated_at'])

        elif action == 'start_progress':
            if plan.status != EVRoutePlan.Status.ACTIVE:
                return Response({'error': 'Only active routes can start progress'}, status=409)
            plan.status = EVRoutePlan.Status.IN_PROGRESS
            plan.save(update_fields=['status', 'updated_at'])

        elif action == 'complete':
            if plan.status not in [EVRoutePlan.Status.ACTIVE, EVRoutePlan.Status.IN_PROGRESS]:
                return Response({'error': 'Route cannot be completed in current state'}, status=409)
            plan.status = EVRoutePlan.Status.COMPLETED
            plan.completed_at = timezone.now()
            plan.save(update_fields=['status', 'completed_at', 'updated_at'])

        elif action == 'replan':
            if plan.status not in [EVRoutePlan.Status.ACTIVE, EVRoutePlan.Status.IN_PROGRESS]:
                return Response({'error': 'Route cannot be replanned in current state'}, status=409)
            plan.status = EVRoutePlan.Status.REPLANNED
            plan.save(update_fields=['status', 'updated_at'])

        elif action == 'cancel':
            if plan.status in [EVRoutePlan.Status.COMPLETED, EVRoutePlan.Status.CANCELLED]:
                return Response({'error': 'Completed or cancelled routes cannot be cancelled'}, status=409)
            plan.status = EVRoutePlan.Status.CANCELLED
            plan.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(EVRoutePlanSerializer(plan).data)


# =============================================================================
# RANGE ESTIMATES
# =============================================================================


class RangeEstimateView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        estimates = (
            EVRangeEstimate.objects.filter(tenant=request.tenant).select_related('vehicle').order_by('-estimated_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            estimates = estimates.filter(vehicle_id=vehicle_id)

        method = request.query_params.get('method')
        if method:
            estimates = estimates.filter(method=method)

        return Response(EVRangeEstimateSerializer(estimates, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = EVRangeEstimateSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class RangeEstimateDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, estimate_id):
        estimate = get_object_or_404(
            EVRangeEstimate.objects.select_related('vehicle'), tenant=request.tenant, id=estimate_id
        )
        return Response(EVRangeEstimateSerializer(estimate).data)


# =============================================================================
# EV ANALYTICS
# =============================================================================


class EVAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate EV fleet analytics"""
        total_ev_vehicles = FleetVehicle.objects.filter(
            tenant=request.tenant, powertrain_type=FleetVehicle.PowertrainType.ELECTRIC
        ).count()

        # Charging stations
        total_stations = EVChargingStation.objects.filter(tenant=request.tenant).count()
        active_stations = EVChargingStation.objects.filter(
            tenant=request.tenant, status=EVChargingStation.Status.ACTIVE
        ).count()

        # Charging sessions
        total_sessions = EVChargingSession.objects.filter(tenant=request.tenant).count()
        completed_sessions = EVChargingSession.objects.filter(
            tenant=request.tenant, status=EVChargingSession.Status.COMPLETED
        ).count()

        # Energy & Cost
        total_energy = EVChargingSession.objects.filter(
            tenant=request.tenant, status=EVChargingSession.Status.COMPLETED
        ).aggregate(total=Sum('energy_delivered_kwh'))['total'] or Decimal('0.00')
        total_cost = EVChargingSession.objects.filter(
            tenant=request.tenant, status=EVChargingSession.Status.COMPLETED
        ).aggregate(total=Sum('total_cost'))['total'] or Decimal('0.00')

        # Battery health
        avg_soh = EVBatteryHealthLog.objects.filter(tenant=request.tenant).aggregate(avg=Avg('soh_pct'))[
            'avg'
        ] or Decimal('0.00')
        critical_batteries = EVBatteryHealthLog.objects.filter(tenant=request.tenant, soh_pct__lt=80).count()

        # Costs
        monthly_cost = EVChargingCost.objects.filter(
            tenant=request.tenant, cost_date__gte=date.today().replace(day=1)
        ).aggregate(total=Sum('total_cost'))['total'] or Decimal('0.00')

        # Route plans
        active_routes = EVRoutePlan.objects.filter(
            tenant=request.tenant, status__in=[EVRoutePlan.Status.ACTIVE, EVRoutePlan.Status.IN_PROGRESS]
        ).count()

        return Response(
            {
                'total_ev_vehicles': total_ev_vehicles,
                'charging_stations': {
                    'total': total_stations,
                    'active': active_stations,
                },
                'charging_sessions': {
                    'total': total_sessions,
                    'completed': completed_sessions,
                    'completion_rate': f'{(completed_sessions / total_sessions * 100):.1f}%'
                    if total_sessions > 0
                    else '0%',
                },
                'energy': {
                    'total_kwh': str(total_energy),
                    'total_cost': str(total_cost),
                    'avg_cost_per_kwh': str(total_cost / total_energy) if total_energy > 0 else '0',
                },
                'battery_health': {
                    'average_soh_pct': f'{avg_soh:.2f}%',
                    'critical_batteries': critical_batteries,
                },
                'monthly_charging_cost': str(monthly_cost),
                'active_route_plans': active_routes,
            }
        )
