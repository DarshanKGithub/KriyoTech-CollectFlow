from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from tenants.models import Branch

from .models import (
    MaintenanceAlert,
    MaintenancePrediction,
    MaintenanceRule,
    MaintenanceSensorReading,
    MaintenanceWorkOrderTemplate,
    VehicleHealthScore,
)
from .serializers import (
    MaintenanceAlertSerializer,
    MaintenancePredictionSerializer,
    MaintenanceRuleSerializer,
    MaintenanceSensorReadingSerializer,
    MaintenanceWorkOrderTemplateSerializer,
    VehicleHealthScoreSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# MAINTENANCE PREDICTIONS
# =============================================================================


class MaintenancePredictionCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        predictions = (
            MaintenancePrediction.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'acknowledged_by', 'work_order', 'resolved_by')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            predictions = predictions.filter(status=status_filter)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            predictions = predictions.filter(vehicle_id=vehicle_id)

        severity = request.query_params.get('severity')
        if severity:
            predictions = predictions.filter(severity=severity)

        component = request.query_params.get('component')
        if component:
            predictions = predictions.filter(component=component)

        return Response(MaintenancePredictionSerializer(predictions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MaintenancePredictionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class MaintenancePredictionDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, prediction_id):
        prediction = get_object_or_404(
            MaintenancePrediction.objects.select_related('vehicle', 'acknowledged_by', 'work_order', 'resolved_by'),
            tenant=request.tenant,
            id=prediction_id,
        )
        return Response(MaintenancePredictionSerializer(prediction).data)

    @transaction.atomic
    def patch(self, request, prediction_id):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        prediction = get_object_or_404(
            MaintenancePrediction.objects.select_for_update(), tenant=request.tenant, id=prediction_id
        )
        serializer = MaintenancePredictionSerializer(
            prediction, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class MaintenancePredictionActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, prediction_id, action):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        prediction = get_object_or_404(
            MaintenancePrediction.objects.select_for_update(), tenant=request.tenant, id=prediction_id
        )

        if action == 'acknowledge':
            if prediction.status != MaintenancePrediction.Status.ACTIVE:
                return Response({'error': 'Only active predictions can be acknowledged'}, status=409)
            prediction.status = MaintenancePrediction.Status.ACKNOWLEDGED
            prediction.acknowledged_by = request.user
            prediction.acknowledged_at = timezone.now()
            prediction.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at', 'updated_at'])

        elif action == 'create_work_order':
            if prediction.status not in [
                MaintenancePrediction.Status.ACTIVE,
                MaintenancePrediction.Status.ACKNOWLEDGED,
            ]:
                return Response({'error': 'Prediction cannot create work order in current state'}, status=409)
            prediction.status = MaintenancePrediction.Status.WORK_ORDER_CREATED
            prediction.save(update_fields=['status', 'updated_at'])
            # Work order creation would happen here

        elif action == 'resolve':
            if prediction.status not in [
                MaintenancePrediction.Status.ACTIVE,
                MaintenancePrediction.Status.ACKNOWLEDGED,
                MaintenancePrediction.Status.WORK_ORDER_CREATED,
            ]:
                return Response({'error': 'Prediction cannot be resolved in current state'}, status=409)
            prediction.status = MaintenancePrediction.Status.RESOLVED
            prediction.resolved_by = request.user
            prediction.resolved_at = timezone.now()
            prediction.resolution_notes = request.data.get('notes', '')
            prediction.actual_failure_date = request.data.get('actual_failure_date')
            prediction.save(
                update_fields=[
                    'status',
                    'resolved_by',
                    'resolved_at',
                    'resolution_notes',
                    'actual_failure_date',
                    'updated_at',
                ]
            )

        elif action == 'false_positive':
            prediction.status = MaintenancePrediction.Status.FALSE_POSITIVE
            prediction.resolution_notes = request.data.get('notes', '')
            prediction.save(update_fields=['status', 'resolution_notes', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MaintenancePredictionSerializer(prediction).data)


# =============================================================================
# VEHICLE HEALTH SCORES
# =============================================================================


class VehicleHealthScoreView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        scores = (
            VehicleHealthScore.objects.filter(tenant=request.tenant)
            .select_related('vehicle')
            .order_by('-overall_score')
        )

        risk_level = request.query_params.get('risk_level')
        if risk_level:
            scores = scores.filter(risk_level=risk_level)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            scores = scores.filter(vehicle_id=vehicle_id)

        return Response(VehicleHealthScoreSerializer(scores, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = VehicleHealthScoreSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class VehicleHealthScoreDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, score_id):
        score = get_object_or_404(
            VehicleHealthScore.objects.select_related('vehicle'), tenant=request.tenant, id=score_id
        )
        return Response(VehicleHealthScoreSerializer(score).data)

    @transaction.atomic
    def patch(self, request, score_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        score = get_object_or_404(VehicleHealthScore.objects.select_for_update(), tenant=request.tenant, id=score_id)
        serializer = VehicleHealthScoreSerializer(
            score, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class VehicleHealthScoreBulkComputeView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        from fleet_predictive.models import MaintenancePrediction
        from fleet_vehicles.models import FleetMaintenanceRecord, FleetVehicle

        vehicles = FleetVehicle.objects.filter(tenant=request.tenant, status=FleetVehicle.Status.ACTIVE)

        results = []
        for vehicle in vehicles:
            # Compute component scores based on various factors
            engine_score = Decimal('100.0')
            transmission_score = Decimal('100.0')
            brakes_score = Decimal('100.0')
            tyres_score = Decimal('100.0')
            suspension_score = Decimal('100.0')
            cooling_score = Decimal('100.0')
            electrical_score = Decimal('100.0')
            fuel_system_score = Decimal('100.0')

            # Adjust based on predictions
            active_preds = MaintenancePrediction.objects.filter(
                tenant=request.tenant, vehicle=vehicle, status__in=['ACTIVE', 'ACKNOWLEDGED']
            )
            for pred in active_preds:
                if pred.component == 'ENGINE':
                    engine_score -= (
                        pred.severity == 'CRITICAL'
                        and 30
                        or pred.severity == 'HIGH'
                        and 20
                        or pred.severity == 'MEDIUM'
                        and 10
                        or 5
                    )
                elif pred.component == 'TRANSMISSION':
                    transmission_score -= (
                        pred.severity == 'CRITICAL'
                        and 30
                        or pred.severity == 'HIGH'
                        and 20
                        or pred.severity == 'MEDIUM'
                        and 10
                        or 5
                    )
                elif pred.component == 'BRAKES':
                    brakes_score -= (
                        pred.severity == 'CRITICAL'
                        and 30
                        or pred.severity == 'HIGH'
                        and 20
                        or pred.severity == 'MEDIUM'
                        and 10
                        or 5
                    )
                elif pred.component == 'TYRES':
                    tyres_score -= (
                        pred.severity == 'CRITICAL'
                        and 30
                        or pred.severity == 'HIGH'
                        and 20
                        or pred.severity == 'MEDIUM'
                        and 10
                        or 5
                    )

            # Adjust for overdue maintenance
            overdue = FleetMaintenanceRecord.objects.filter(
                tenant=request.tenant, vehicle=vehicle, next_due_date__lt=timezone.now().date()
            ).count()

            overall_score = (
                engine_score
                + transmission_score
                + brakes_score
                + tyres_score
                + suspension_score
                + cooling_score
                + electrical_score
                + fuel_system_score
            ) / 8

            if overall_score >= 90:
                risk_level = VehicleHealthScore.RiskLevel.EXCELLENT
            elif overall_score >= 75:
                risk_level = VehicleHealthScore.RiskLevel.GOOD
            elif overall_score >= 60:
                risk_level = VehicleHealthScore.RiskLevel.FAIR
            elif overall_score >= 40:
                risk_level = VehicleHealthScore.RiskLevel.POOR
            else:
                risk_level = VehicleHealthScore.RiskLevel.CRITICAL

            score, created = VehicleHealthScore.objects.update_or_create(
                tenant=request.tenant,
                vehicle=vehicle,
                defaults={
                    'engine_score': engine_score.quantize(Decimal('0.1')),
                    'transmission_score': transmission_score.quantize(Decimal('0.1')),
                    'brakes_score': brakes_score.quantize(Decimal('0.1')),
                    'tyres_score': tyres_score.quantize(Decimal('0.1')),
                    'suspension_score': Decimal('100.0'),
                    'cooling_score': cooling_score.quantize(Decimal('0.1')),
                    'electrical_score': electrical_score.quantize(Decimal('0.1')),
                    'fuel_system_score': fuel_system_score.quantize(Decimal('0.1')),
                    'overall_score': overall_score.quantize(Decimal('0.1')),
                    'risk_level': risk_level,
                    'active_predictions': MaintenancePrediction.objects.filter(
                        tenant=request.tenant, vehicle=vehicle, status__in=['ACTIVE', 'ACKNOWLEDGED']
                    ).count(),
                    'overdue_maintenance_count': FleetMaintenanceRecord.objects.filter(
                        tenant=request.tenant, vehicle=vehicle, next_due_date__lt=date.today()
                    ).count(),
                },
            )
            results.append(
                {
                    'vehicle': vehicle.registration_number,
                    'overall_score': str(score.overall_score),
                    'risk_level': score.risk_level,
                }
            )

        return Response({'computed': results, 'count': len(results)}, status=201)


# =============================================================================
# SENSOR READINGS
# =============================================================================


class SensorReadingView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        """Ingest bulk sensor readings from telematics."""
        if not isinstance(request.data, list):
            return Response({'error': 'Expected array of readings'}, status=400)

        readings = []
        for reading_data in request.data:
            serializer = MaintenanceSensorReadingSerializer(data=reading_data, context={'tenant': request.tenant})
            serializer.is_valid(raise_exception=True)
            reading = serializer.save(tenant=request.tenant)
            readings.append(reading)

        return Response({'ingested': len(readings)}, status=201)


class SensorReadingQueryView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        readings = (
            MaintenanceSensorReading.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'trip')
            .order_by('-timestamp')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            readings = readings.filter(vehicle_id=vehicle_id)

        sensor_type = request.query_params.get('sensor_type')
        if sensor_type:
            readings = readings.filter(sensor_type=sensor_type)

        anomaly_only = request.query_params.get('anomaly_only')
        if anomaly_only == 'true':
            readings = readings.filter(is_anomaly=True)

        date_from = request.query_params.get('date_from')
        if date_from:
            readings = readings.filter(timestamp__gte=date_from)

        date_to = request.query_params.get('date_to')
        if date_to:
            readings = readings.filter(timestamp__lte=date_to)

        return Response(MaintenanceSensorReadingSerializer(readings, many=True).data)


# =============================================================================
# MAINTENANCE RULES
# =============================================================================


class MaintenanceRuleView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        rules = (
            MaintenanceRule.objects.filter(tenant=request.tenant)
            .prefetch_related('notify_users')
            .order_by('-created_at')
        )

        is_active = request.query_params.get('is_active')
        if is_active is not None:
            rules = rules.filter(is_active=is_active == 'true')

        trigger_type = request.query_params.get('trigger_type')
        if trigger_type:
            rules = rules.filter(trigger_type=trigger_type)

        return Response(MaintenanceRuleSerializer(rules, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MaintenanceRuleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        rule = serializer.save(tenant=request.tenant, created_by=request.user)

        # Handle notify_users
        notify_user_ids = request.data.get('notify_user_ids', [])
        if notify_user_ids:
            from accounts.models import User

            users = User.objects.filter(id__in=notify_user_ids)
            rule.notify_users.set(users)

        return Response(MaintenanceRuleSerializer(rule).data, status=201)


class MaintenanceRuleDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, rule_id):
        rule = get_object_or_404(
            MaintenanceRule.objects.prefetch_related('notify_users'), tenant=request.tenant, id=rule_id
        )
        return Response(MaintenanceRuleSerializer(rule).data)

    @transaction.atomic
    def patch(self, request, rule_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        rule = get_object_or_404(
            MaintenanceRule.objects.select_for_update().prefetch_related('notify_users'),
            tenant=request.tenant,
            id=rule_id,
        )
        serializer = MaintenanceRuleSerializer(
            rule, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        rule = serializer.save()

        # Handle notify_users update
        if 'notify_user_ids' in request.data:
            from accounts.models import User

            users = User.objects.filter(id__in=request.data['notify_user_ids'])
            rule.notify_users.set(users)

        return Response(MaintenanceRuleSerializer(rule).data)

    @transaction.atomic
    def delete(self, request, rule_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete rules'}, status=403)

        rule = get_object_or_404(MaintenanceRule, tenant=request.tenant, id=rule_id)
        rule.delete()
        return Response(status=204)


# =============================================================================
# MAINTENANCE ALERTS
# =============================================================================


class MaintenanceAlertView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        alerts = (
            MaintenanceAlert.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'rule', 'prediction', 'acknowledged_by', 'resolved_by')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            alerts = alerts.filter(status=status_filter)

        priority = request.query_params.get('priority')
        if priority:
            alerts = alerts.filter(priority=priority)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            alerts = alerts.filter(vehicle_id=vehicle_id)

        return Response(MaintenanceAlertSerializer(alerts, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MaintenanceAlertSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class MaintenanceAlertActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, alert_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        alert = get_object_or_404(MaintenanceAlert.objects.select_for_update(), tenant=request.tenant, id=alert_id)

        if action == 'acknowledge':
            if alert.status != MaintenanceAlert.Status.ACTIVE:
                return Response({'error': 'Only active alerts can be acknowledged'}, status=409)
            alert.status = MaintenanceAlert.Status.ACKNOWLEDGED
            alert.acknowledged_by = request.user
            alert.acknowledged_at = timezone.now()
            alert.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at', 'updated_at'])

        elif action == 'resolve':
            if alert.status not in [MaintenanceAlert.Status.ACTIVE, MaintenanceAlert.Status.ACKNOWLEDGED]:
                return Response({'error': 'Alert cannot be resolved in current state'}, status=409)
            alert.status = MaintenanceAlert.Status.RESOLVED
            alert.resolved_by = request.user
            alert.resolved_at = timezone.now()
            alert.resolution_notes = request.data.get('notes', '')
            alert.save(update_fields=['status', 'resolved_by', 'resolved_at', 'resolution_notes', 'updated_at'])

        elif action == 'dismiss':
            alert.status = MaintenanceAlert.Status.DISMISSED
            alert.resolution_notes = request.data.get('notes', '')
            alert.save(update_fields=['status', 'resolution_notes', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MaintenanceAlertSerializer(alert).data)


# =============================================================================
# WORK ORDER TEMPLATES
# =============================================================================


class WorkOrderTemplateView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        templates = MaintenanceWorkOrderTemplate.objects.filter(tenant=request.tenant, is_active=True).order_by('name')
        return Response(MaintenanceWorkOrderTemplateSerializer(templates, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MaintenanceWorkOrderTemplateSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class WorkOrderTemplateDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, template_id):
        template = get_object_or_404(MaintenanceWorkOrderTemplate, tenant=request.tenant, id=template_id)
        return Response(MaintenanceWorkOrderTemplateSerializer(template).data)

    @transaction.atomic
    def patch(self, request, template_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        template = get_object_or_404(
            MaintenanceWorkOrderTemplate.objects.select_for_update(), tenant=request.tenant, id=template_id
        )
        serializer = MaintenanceWorkOrderTemplateSerializer(
            template, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, template_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete templates'}, status=403)

        template = get_object_or_404(MaintenanceWorkOrderTemplate, tenant=request.tenant, id=template_id)
        template.is_active = False
        template.save(update_fields=['is_active', 'updated_at'])
        return Response(status=204)


# =============================================================================
# PREDICTIVE ANALYTICS
# =============================================================================


class PredictiveAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate predictive maintenance analytics"""
        total_predictions = MaintenancePrediction.objects.filter(tenant=request.tenant).count()
        active_predictions = MaintenancePrediction.objects.filter(
            tenant=request.tenant, status__in=['ACTIVE', 'ACKNOWLEDGED']
        ).count()
        critical_predictions = MaintenancePrediction.objects.filter(
            tenant=request.tenant, severity='CRITICAL', status__in=['ACTIVE', 'ACKNOWLEDGED']
        ).count()

        # By component
        by_component = (
            MaintenancePrediction.objects.filter(tenant=request.tenant, status__in=['ACTIVE', 'ACKNOWLEDGED'])
            .values('component')
            .annotate(count=Count('id'))
        )

        # By severity
        by_severity = (
            MaintenancePrediction.objects.filter(tenant=request.tenant, status__in=['ACTIVE', 'ACKNOWLEDGED'])
            .values('severity')
            .annotate(count=Count('id'))
        )

        # Health scores
        vehicles_at_risk = VehicleHealthScore.objects.filter(
            tenant=request.tenant, risk_level__in=['POOR', 'CRITICAL']
        ).count()
        avg_health_score = VehicleHealthScore.objects.filter(tenant=request.tenant).aggregate(avg=Avg('overall_score'))[
            'avg'
        ] or Decimal('0.00')

        # Alerts
        active_alerts = MaintenanceAlert.objects.filter(
            tenant=request.tenant, status__in=['ACTIVE', 'ACKNOWLEDGED']
        ).count()
        critical_alerts = MaintenanceAlert.objects.filter(
            tenant=request.tenant, priority='CRITICAL', status__in=['ACTIVE', 'ACKNOWLEDGED']
        ).count()

        # Rules
        active_rules = MaintenanceRule.objects.filter(tenant=request.tenant, is_active=True).count()

        return Response(
            {
                'total_predictions': total_predictions,
                'active_predictions': active_predictions,
                'critical_predictions': critical_predictions,
                'by_component': list(by_component),
                'by_severity': list(by_severity),
                'health_scores': {
                    'avg_score': f'{avg_health_score:.1f}',
                    'vehicles_at_risk': vehicles_at_risk,
                },
                'alerts': {
                    'active': active_alerts,
                    'critical': critical_alerts,
                },
                'active_rules': active_rules,
            }
        )
