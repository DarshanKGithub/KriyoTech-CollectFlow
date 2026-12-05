from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    FleetMaintenanceRecord,
    FleetMaintenanceWorkOrder,
    FleetVehicle,
    MaintenanceAlert,
    MaintenancePrediction,
    MaintenanceRule,
    MaintenanceSensorReading,
    MaintenanceWorkOrderTemplate,
    VehicleHealthScore,
)

# =============================================================================
# MAINTENANCE PREDICTION APIs
# =============================================================================


class MaintenancePredictionListCreate(APIView):
    """GET/POST /api/v1/fleet/maintenance/predictions — List and create predictions."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        predictions = MaintenancePrediction.objects.filter(tenant=request.tenant).select_related(
            'vehicle', 'acknowledged_by', 'work_order', 'resolved_by'
        )

        vehicle_id = request.query_params.get('vehicle_id')
        component = request.query_params.get('component')
        severity = request.query_params.get('severity')
        status = request.query_params.get('status')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vehicle_id:
            predictions = predictions.filter(vehicle_id=vehicle_id)
        if component:
            predictions = predictions.filter(component=component)
        if severity:
            predictions = predictions.filter(severity=severity)
        if status:
            predictions = predictions.filter(status=status)
        if date_from:
            predictions = predictions.filter(predicted_failure_date__gte=date_from)
        if date_to:
            predictions = predictions.filter(predicted_failure_date__lte=date_to)

        predictions = predictions.order_by('predicted_failure_date', '-severity')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = predictions.count()
        items = predictions[start:end]

        results = []
        for pred in items:
            results.append(
                {
                    'id': str(pred.id),
                    'vehicle_id': str(pred.vehicle_id),
                    'vehicle_reg': pred.vehicle.registration_number,
                    'component': pred.component,
                    'component_detail': pred.component_detail,
                    'severity': pred.severity,
                    'status': pred.status,
                    'model_name': pred.model_name,
                    'model_version': pred.model_version,
                    'confidence_score': str(pred.confidence_score),
                    'prediction_horizon_days': pred.prediction_horizon_days,
                    'predicted_failure_date': str(pred.predicted_failure_date),
                    'top_features': pred.top_features,
                    'sensor_readings': pred.sensor_readings,
                    'recommended_action': pred.recommended_action,
                    'recommended_workshop': pred.recommended_workshop,
                    'estimated_cost': str(pred.estimated_cost) if pred.estimated_cost else None,
                    'estimated_downtime_hours': str(pred.estimated_downtime_hours)
                    if pred.estimated_downtime_hours
                    else None,
                    'acknowledged_by': pred.acknowledged_by.email if pred.acknowledged_by else None,
                    'acknowledged_at': pred.acknowledged_at.isoformat() if pred.acknowledged_at else None,
                    'work_order_id': str(pred.work_order_id) if pred.work_order_id else None,
                    'created_at': pred.created_at.isoformat(),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create predictions manually.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        prediction = MaintenancePrediction.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            component=request.data.get('component', 'OTHER'),
            component_detail=request.data.get('component_detail', '').strip(),
            severity=request.data.get('severity', 'MEDIUM'),
            model_name=request.data.get('model_name', 'MANUAL'),
            model_version=request.data.get('model_version', '1.0'),
            confidence_score=Decimal(str(request.data.get('confidence_score', '50'))),
            prediction_horizon_days=int(request.data.get('prediction_horizon_days', 7)),
            predicted_failure_date=request.data.get('predicted_failure_date'),
            top_features=request.data.get('top_features', []),
            sensor_readings=request.data.get('sensor_readings', {}),
            recommended_action=request.data.get('recommended_action', '').strip(),
            recommended_workshop=request.data.get('recommended_workshop', '').strip(),
            estimated_cost=Decimal(str(request.data['estimated_cost'])) if request.data.get('estimated_cost') else None,
            estimated_downtime_hours=Decimal(str(request.data['estimated_downtime_hours']))
            if request.data.get('estimated_downtime_hours')
            else None,
        )

        # Create alert
        from .models import MaintenanceAlert

        MaintenanceAlert.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            prediction=prediction,
            title=f'Predictive Maintenance: {prediction.component}',
            message=f'ML model predicts {prediction.component} failure within {prediction.prediction_horizon_days} days (confidence: {prediction.confidence_score}%)',
            priority='CRITICAL' if prediction.severity in ['HIGH', 'CRITICAL'] else 'WARNING',
        )

        return Response({'id': str(prediction.id), 'message': 'Prediction created successfully'}, status=201)


class MaintenancePredictionDetail(APIView):
    """GET/PUT /api/v1/fleet/maintenance/predictions/<prediction_id> — Manage prediction."""

    permission_classes = [HasTenantMembership]

    def get(self, request, prediction_id):
        prediction = get_object_or_404(
            MaintenancePrediction.objects.select_related(
                'vehicle', 'acknowledged_by', 'work_order', 'resolved_by'
            ).filter(tenant=request.tenant),
            id=prediction_id,
        )
        return Response(
            {
                'id': str(prediction.id),
                'vehicle_id': str(prediction.vehicle_id),
                'vehicle_reg': prediction.vehicle.registration_number,
                'component': prediction.component,
                'component_detail': prediction.component_detail,
                'severity': prediction.severity,
                'status': prediction.status,
                'model_name': prediction.model_name,
                'model_version': prediction.model_version,
                'confidence_score': str(prediction.confidence_score),
                'prediction_horizon_days': prediction.prediction_horizon_days,
                'predicted_failure_date': str(prediction.predicted_failure_date),
                'top_features': prediction.top_features,
                'sensor_readings': prediction.sensor_readings,
                'similar_past_failures': prediction.similar_past_failures,
                'avg_days_to_failure': str(prediction.avg_days_to_failure) if prediction.avg_days_to_failure else None,
                'recommended_action': prediction.recommended_action,
                'recommended_workshop': prediction.recommended_workshop,
                'estimated_cost': str(prediction.estimated_cost) if prediction.estimated_cost else None,
                'estimated_downtime_hours': str(prediction.estimated_downtime_hours)
                if prediction.estimated_downtime_hours
                else None,
                'acknowledged_by': prediction.acknowledged_by.email if prediction.acknowledged_by else None,
                'acknowledged_at': prediction.acknowledged_at.isoformat() if prediction.acknowledged_at else None,
                'work_order_id': str(prediction.work_order_id) if prediction.work_order_id else None,
                'resolved_at': prediction.resolved_at.isoformat() if prediction.resolved_at else None,
                'resolution_notes': prediction.resolution_notes,
                'actual_failure_date': str(prediction.actual_failure_date) if prediction.actual_failure_date else None,
            }
        )

    def put(self, request, prediction_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update predictions.')

        prediction = get_object_or_404(MaintenancePrediction.objects.filter(tenant=request.tenant), id=prediction_id)

        action = request.data.get('action')
        if action == 'acknowledge':
            if prediction.status != MaintenancePrediction.Status.ACTIVE:
                raise ValidationError({'error': 'Only active predictions can be acknowledged.'})
            prediction.status = MaintenancePrediction.Status.ACKNOWLEDGED
            prediction.acknowledged_by = request.user
            prediction.acknowledged_at = timezone.now()
            prediction.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at', 'updated_at'])

        elif action == 'create_work_order':
            if prediction.status not in [
                MaintenancePrediction.Status.ACTIVE,
                MaintenancePrediction.Status.ACKNOWLEDGED,
            ]:
                raise ValidationError({'error': 'Prediction must be acknowledged first.'})

            work_order = FleetMaintenanceWorkOrder.objects.create(
                tenant=request.tenant,
                vehicle=prediction.vehicle,
                description=f'Predictive: {prediction.component} - {prediction.component_detail or prediction.recommended_action}',
                due_odometer_km=prediction.vehicle.current_odometer_km
                if hasattr(prediction.vehicle, 'current_odometer_km')
                else Decimal('0'),
                trigger_odometer_km=prediction.vehicle.current_odometer_km
                if hasattr(prediction.vehicle, 'current_odometer_km')
                else Decimal('0'),
                status=FleetMaintenanceWorkOrder.Status.DRAFT,
                workshop=prediction.recommended_workshop or '',
                notes=f'Created from prediction {prediction.id}. {prediction.recommended_action}',
            )

            prediction.status = MaintenancePrediction.Status.WORK_ORDER_CREATED
            prediction.work_order = work_order
            prediction.save(update_fields=['status', 'work_order', 'updated_at'])

        elif action == 'resolve':
            if prediction.status not in [
                MaintenancePrediction.Status.ACKNOWLEDGED,
                MaintenancePrediction.Status.WORK_ORDER_CREATED,
            ]:
                raise ValidationError({'error': 'Prediction must be acknowledged or have work order.'})
            prediction.status = MaintenancePrediction.Status.RESOLVED
            prediction.resolved_by = request.user
            prediction.resolved_at = timezone.now()
            prediction.resolution_notes = request.data.get('resolution_notes', '').strip()
            prediction.actual_failure_date = request.data.get('actual_failure_date') or timezone.localdate()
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

        elif action == 'mark_false_positive':
            prediction.status = MaintenancePrediction.Status.FALSE_POSITIVE
            prediction.resolution_notes = request.data.get('resolution_notes', '').strip()
            prediction.save(update_fields=['status', 'resolution_notes', 'updated_at'])

        return Response({'message': f'Prediction {action} successful', 'status': prediction.status})


# =============================================================================
# VEHICLE HEALTH SCORE APIs
# =============================================================================


class VehicleHealthScoreList(APIView):
    """GET /api/v1/fleet/maintenance/health-scores — List vehicle health scores."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        scores = VehicleHealthScore.objects.filter(tenant=request.tenant).select_related('vehicle')

        risk_level = request.query_params.get('risk_level')
        min_score = request.query_params.get('min_score')
        max_score = request.query_params.get('max_score')

        if risk_level:
            scores = scores.filter(risk_level=risk_level)
        if min_score:
            scores = scores.filter(overall_score__gte=Decimal(min_score))
        if max_score:
            scores = scores.filter(overall_score__lte=Decimal(max_score))

        scores = scores.order_by('overall_score')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = scores.count()
        items = scores[start:end]

        results = []
        for score in items:
            results.append(
                {
                    'id': str(score.id),
                    'vehicle_id': str(score.vehicle_id),
                    'vehicle_reg': score.vehicle.registration_number,
                    'overall_score': str(score.overall_score),
                    'risk_level': score.risk_level,
                    'engine_score': str(score.engine_score) if score.engine_score else None,
                    'transmission_score': str(score.transmission_score) if score.transmission_score else None,
                    'brakes_score': str(score.brakes_score) if score.brakes_score else None,
                    'tyres_score': str(score.tyres_score) if score.tyres_score else None,
                    'suspension_score': str(score.suspension_score) if score.suspension_score else None,
                    'cooling_score': str(score.cooling_score) if score.cooling_score else None,
                    'electrical_score': str(score.electrical_score) if score.electrical_score else None,
                    'fuel_system_score': str(score.fuel_system_score) if score.fuel_system_score else None,
                    'active_predictions': score.active_predictions,
                    'overdue_maintenance_count': score.overdue_maintenance_count,
                    'days_since_last_service': score.days_since_last_service,
                    'km_since_last_service': str(score.km_since_last_service) if score.km_since_last_service else None,
                    'score_trend_7d': str(score.score_trend_7d) if score.score_trend_7d else None,
                    'score_trend_30d': str(score.score_trend_30d) if score.score_trend_30d else None,
                    'last_computed_at': score.last_computed_at.isoformat(),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )


class VehicleHealthScoreDetail(APIView):
    """GET /api/v1/fleet/maintenance/health-scores/<vehicle_id> — Get vehicle health score."""

    permission_classes = [HasTenantMembership]

    def get(self, request, vehicle_id):
        score = get_object_or_404(
            VehicleHealthScore.objects.select_related('vehicle').filter(tenant=request.tenant),
            vehicle_id=vehicle_id,
        )
        return Response(
            {
                'id': str(score.id),
                'vehicle_id': str(score.vehicle_id),
                'vehicle_reg': score.vehicle.registration_number,
                'overall_score': str(score.overall_score),
                'risk_level': score.risk_level,
                'component_scores': {
                    'engine': str(score.engine_score) if score.engine_score else None,
                    'transmission': str(score.transmission_score) if score.transmission_score else None,
                    'brakes': str(score.brakes_score) if score.brakes_score else None,
                    'tyres': str(score.tyres_score) if score.tyres_score else None,
                    'suspension': str(score.suspension_score) if score.suspension_score else None,
                    'cooling': str(score.cooling_score) if score.cooling_score else None,
                    'electrical': str(score.electrical_score) if score.electrical_score else None,
                    'fuel_system': str(score.fuel_system_score) if score.fuel_system_score else None,
                },
                'active_predictions': score.active_predictions,
                'overdue_maintenance_count': score.overdue_maintenance_count,
                'days_since_last_service': score.days_since_last_service,
                'km_since_last_service': str(score.km_since_last_service) if score.km_since_last_service else None,
                'score_trend_7d': str(score.score_trend_7d) if score.score_trend_7d else None,
                'score_trend_30d': str(score.score_trend_30d) if score.score_trend_30d else None,
                'last_computed_at': score.last_computed_at.isoformat(),
            }
        )


# =============================================================================
# MAINTENANCE SENSOR READING APIs
# =============================================================================


class MaintenanceSensorReadingListCreate(APIView):
    """GET/POST /api/v1/fleet/maintenance/sensor-readings — List and create sensor readings."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        readings = MaintenanceSensorReading.objects.filter(tenant=request.tenant).select_related('vehicle', 'trip')

        vehicle_id = request.query_params.get('vehicle_id')
        sensor_type = request.query_params.get('sensor_type')
        is_anomaly = request.query_params.get('is_anomaly')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vehicle_id:
            readings = readings.filter(vehicle_id=vehicle_id)
        if sensor_type:
            readings = readings.filter(sensor_type=sensor_type)
        if is_anomaly is not None:
            readings = readings.filter(is_anomaly=is_anomaly.lower() == 'true')
        if date_from:
            readings = readings.filter(timestamp__date__gte=date_from)
        if date_to:
            readings = readings.filter(timestamp__date__lte=date_to)

        readings = readings.order_by('-timestamp')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 100)), 500)
        start = (page - 1) * page_size
        end = start + page_size

        total = readings.count()
        items = readings[start:end]

        results = []
        for reading in items:
            results.append(
                {
                    'id': str(reading.id),
                    'vehicle_id': str(reading.vehicle_id),
                    'vehicle_reg': reading.vehicle.registration_number,
                    'sensor_type': reading.sensor_type,
                    'value': str(reading.value),
                    'unit': reading.unit,
                    'timestamp': reading.timestamp.isoformat(),
                    'odometer_km': str(reading.odometer_km) if reading.odometer_km else None,
                    'is_anomaly': reading.is_anomaly,
                    'anomaly_score': str(reading.anomaly_score) if reading.anomaly_score else None,
                    'source': reading.source,
                    'device_id': reading.device_id,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        """Batch create sensor readings (for IoT device ingestion)."""
        readings_data = request.data.get('readings', [])
        if not readings_data:
            raise ValidationError({'readings': 'At least one reading is required.'})

        created = 0
        errors = []

        for idx, reading_data in enumerate(readings_data):
            try:
                vehicle_id = reading_data.get('vehicle_id')
                if not vehicle_id:
                    errors.append(f'Reading {idx}: vehicle_id required')
                    continue

                vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

                MaintenanceSensorReading.objects.create(
                    tenant=request.tenant,
                    vehicle=vehicle,
                    trip_id=reading_data.get('trip_id') or None,
                    sensor_type=reading_data.get('sensor_type'),
                    value=Decimal(str(reading_data.get('value', '0'))),
                    unit=reading_data.get('unit', ''),
                    timestamp=reading_data.get('timestamp'),
                    odometer_km=Decimal(str(reading_data['odometer_km'])) if reading_data.get('odometer_km') else None,
                    latitude=Decimal(str(reading_data['latitude'])) if reading_data.get('latitude') else None,
                    longitude=Decimal(str(reading_data['longitude'])) if reading_data.get('longitude') else None,
                    is_anomaly=reading_data.get('is_anomaly', False),
                    anomaly_score=Decimal(str(reading_data['anomaly_score']))
                    if reading_data.get('anomaly_score')
                    else None,
                    source=reading_data.get('source', 'TELEMATICS'),
                    device_id=reading_data.get('device_id', ''),
                )
                created += 1
            except Exception as e:
                errors.append(f'Reading {idx}: {str(e)}')

        return Response(
            {
                'created': created,
                'errors': errors,
            },
            status=201 if created > 0 else 400,
        )


# =============================================================================
# MAINTENANCE RULE APIs
# =============================================================================


class MaintenanceRuleListCreate(APIView):
    """GET/POST /api/v1/fleet/maintenance/rules — List and create maintenance rules."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        rules = MaintenanceRule.objects.filter(tenant=request.tenant)

        trigger_type = request.query_params.get('trigger_type')
        is_active = request.query_params.get('is_active')

        if trigger_type:
            rules = rules.filter(trigger_type=trigger_type)
        if is_active is not None:
            rules = rules.filter(is_active=is_active.lower() == 'true')

        rules = rules.order_by('-created_at')

        results = []
        for rule in rules:
            results.append(
                {
                    'id': str(rule.id),
                    'name': rule.name,
                    'trigger_type': rule.trigger_type,
                    'action_type': rule.action_type,
                    'vehicle_type': rule.vehicle_type,
                    'is_active': rule.is_active,
                    'odometer_interval_km': str(rule.odometer_interval_km) if rule.odometer_interval_km else None,
                    'time_interval_days': rule.time_interval_days,
                    'sensor_type': rule.sensor_type,
                    'threshold_operator': rule.threshold_operator,
                    'threshold_value': str(rule.threshold_value) if rule.threshold_value else None,
                    'min_severity': rule.min_severity,
                    'min_confidence': str(rule.min_confidence) if rule.min_confidence else None,
                    'work_order_category': rule.work_order_category,
                    'assigned_workshop': rule.assigned_workshop,
                }
            )

        return Response({'results': results})

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create maintenance rules.')

        rule = MaintenanceRule.objects.create(
            tenant=request.tenant,
            name=request.data.get('name', '').strip(),
            description=request.data.get('description', '').strip(),
            vehicle_type=request.data.get('vehicle_type', '').strip(),
            make_model=request.data.get('make_model', '').strip(),
            trigger_type=request.data.get('trigger_type', 'ODOMETER'),
            odometer_interval_km=Decimal(str(request.data['odometer_interval_km']))
            if request.data.get('odometer_interval_km')
            else None,
            odometer_offset_km=Decimal(str(request.data.get('odometer_offset_km', '0'))),
            time_interval_days=request.data.get('time_interval_days') or None,
            time_interval_months=request.data.get('time_interval_months') or None,
            sensor_type=request.data.get('sensor_type', '').strip(),
            threshold_operator=request.data.get('threshold_operator', '').strip(),
            threshold_value=Decimal(str(request.data['threshold_value']))
            if request.data.get('threshold_value')
            else None,
            consecutive_breaches=int(request.data.get('consecutive_breaches', 1)),
            min_severity=request.data.get('min_severity', '').strip(),
            min_confidence=Decimal(str(request.data['min_confidence'])) if request.data.get('min_confidence') else None,
            action_type=request.data.get('action_type', 'CREATE_WORK_ORDER'),
            work_order_category=request.data.get('work_order_category', 'SERVICE'),
            work_order_description_template=request.data.get('work_order_description_template', '').strip(),
            assigned_workshop=request.data.get('assigned_workshop', '').strip(),
            notify_roles=request.data.get('notify_roles', []),
            is_active=request.data.get('is_active', True),
            effective_from=request.data.get('effective_from', timezone.localdate()),
            effective_to=request.data.get('effective_to') or None,
            max_work_orders_per_vehicle_per_month=int(request.data.get('max_work_orders_per_vehicle_per_month', 5)),
            created_by=request.user,
        )

        # Add notify_users if provided
        user_ids = request.data.get('notify_users', [])
        if user_ids:
            from accounts.models import User

            users = User.objects.filter(id__in=user_ids)
            rule.notify_users.set(users)

        return Response({'id': str(rule.id), 'message': 'Maintenance rule created successfully'}, status=201)


class MaintenanceRuleDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/maintenance/rules/<rule_id> — Manage maintenance rule."""

    permission_classes = [HasTenantMembership]

    def get(self, request, rule_id):
        rule = get_object_or_404(MaintenanceRule.objects.filter(tenant=request.tenant), id=rule_id)
        return Response(
            {
                'id': str(rule.id),
                'name': rule.name,
                'description': rule.description,
                'vehicle_type': rule.vehicle_type,
                'make_model': rule.make_model,
                'trigger_type': rule.trigger_type,
                'odometer_interval_km': str(rule.odometer_interval_km) if rule.odometer_interval_km else None,
                'odometer_offset_km': str(rule.odometer_offset_km),
                'time_interval_days': rule.time_interval_days,
                'time_interval_months': rule.time_interval_months,
                'sensor_type': rule.sensor_type,
                'threshold_operator': rule.threshold_operator,
                'threshold_value': str(rule.threshold_value) if rule.threshold_value else None,
                'consecutive_breaches': rule.consecutive_breaches,
                'min_severity': rule.min_severity,
                'min_confidence': str(rule.min_confidence) if rule.min_confidence else None,
                'action_type': rule.action_type,
                'work_order_category': rule.work_order_category,
                'work_order_description_template': rule.work_order_description_template,
                'assigned_workshop': rule.assigned_workshop,
                'notify_users': [str(u.id) for u in rule.notify_users.all()],
                'notify_roles': rule.notify_roles,
                'is_active': rule.is_active,
                'effective_from': str(rule.effective_from),
                'effective_to': str(rule.effective_to) if rule.effective_to else None,
                'max_work_orders_per_vehicle_per_month': rule.max_work_orders_per_vehicle_per_month,
            }
        )

    def put(self, request, rule_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update maintenance rules.')

        rule = get_object_or_404(MaintenanceRule.objects.filter(tenant=request.tenant), id=rule_id)

        rule.name = request.data.get('name', rule.name).strip()
        rule.description = request.data.get('description', rule.description).strip()
        rule.vehicle_type = request.data.get('vehicle_type', rule.vehicle_type).strip()
        rule.make_model = request.data.get('make_model', rule.make_model).strip()
        rule.trigger_type = request.data.get('trigger_type', rule.trigger_type)
        rule.odometer_interval_km = (
            Decimal(str(request.data['odometer_interval_km']))
            if request.data.get('odometer_interval_km')
            else rule.odometer_interval_km
        )
        rule.odometer_offset_km = Decimal(str(request.data.get('odometer_offset_km', rule.odometer_offset_km)))
        rule.time_interval_days = request.data.get('time_interval_days') or rule.time_interval_days
        rule.time_interval_months = request.data.get('time_interval_months') or rule.time_interval_months
        rule.sensor_type = request.data.get('sensor_type', rule.sensor_type).strip()
        rule.threshold_operator = request.data.get('threshold_operator', rule.threshold_operator).strip()
        rule.threshold_value = (
            Decimal(str(request.data['threshold_value']))
            if request.data.get('threshold_value')
            else rule.threshold_value
        )
        rule.consecutive_breaches = int(request.data.get('consecutive_breaches', rule.consecutive_breaches))
        rule.min_severity = request.data.get('min_severity', rule.min_severity).strip()
        rule.min_confidence = (
            Decimal(str(request.data['min_confidence'])) if request.data.get('min_confidence') else rule.min_confidence
        )
        rule.action_type = request.data.get('action_type', rule.action_type)
        rule.work_order_category = request.data.get('work_order_category', rule.work_order_category)
        rule.work_order_description_template = request.data.get(
            'work_order_description_template', rule.work_order_description_template
        ).strip()
        rule.assigned_workshop = request.data.get('assigned_workshop', rule.assigned_workshop).strip()
        rule.notify_roles = request.data.get('notify_roles', rule.notify_roles)
        rule.is_active = request.data.get('is_active', rule.is_active)
        rule.effective_from = request.data.get('effective_from', rule.effective_from)
        rule.effective_to = request.data.get('effective_to') or rule.effective_to
        rule.max_work_orders_per_vehicle_per_month = int(
            request.data.get('max_work_orders_per_vehicle_per_month', rule.max_work_orders_per_vehicle_per_month)
        )
        rule.save()

        # Update notify_users
        user_ids = request.data.get('notify_users')
        if user_ids is not None:
            from accounts.models import User

            users = User.objects.filter(id__in=user_ids)
            rule.notify_users.set(users)

        return Response({'message': 'Maintenance rule updated successfully'})

    def delete(self, request, rule_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete maintenance rules.')

        rule = get_object_or_404(MaintenanceRule.objects.filter(tenant=request.tenant), id=rule_id)
        rule.delete()
        return Response({'message': 'Maintenance rule deleted successfully'})


# =============================================================================
# MAINTENANCE ALERT APIs
# =============================================================================


class MaintenanceAlertListCreate(APIView):
    """GET/POST /api/v1/fleet/maintenance/alerts — List and create maintenance alerts."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        alerts = MaintenanceAlert.objects.filter(tenant=request.tenant).select_related(
            'vehicle', 'rule', 'prediction', 'acknowledged_by', 'resolved_by'
        )

        vehicle_id = request.query_params.get('vehicle_id')
        status = request.query_params.get('status')
        priority = request.query_params.get('priority')

        if vehicle_id:
            alerts = alerts.filter(vehicle_id=vehicle_id)
        if status:
            alerts = alerts.filter(status=status)
        if priority:
            alerts = alerts.filter(priority=priority)

        alerts = alerts.order_by('-priority', '-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = alerts.count()
        items = alerts[start:end]

        results = []
        for alert in items:
            results.append(
                {
                    'id': str(alert.id),
                    'vehicle_id': str(alert.vehicle_id),
                    'vehicle_reg': alert.vehicle.registration_number,
                    'title': alert.title,
                    'message': alert.message,
                    'priority': alert.priority,
                    'status': alert.status,
                    'rule_id': str(alert.rule_id) if alert.rule_id else None,
                    'prediction_id': str(alert.prediction_id) if alert.prediction_id else None,
                    'odometer_at_alert': str(alert.odometer_at_alert) if alert.odometer_at_alert else None,
                    'acknowledged_by': alert.acknowledged_by.email if alert.acknowledged_by else None,
                    'acknowledged_at': alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
                    'resolved_by': alert.resolved_by.email if alert.resolved_by else None,
                    'resolved_at': alert.resolved_at.isoformat() if alert.resolved_at else None,
                    'created_at': alert.created_at.isoformat(),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )


class MaintenanceAlertDetail(APIView):
    """GET/PUT /api/v1/fleet/maintenance/alerts/<alert_id> — Manage maintenance alert."""

    permission_classes = [HasTenantMembership]

    def get(self, request, alert_id):
        alert = get_object_or_404(
            MaintenanceAlert.objects.select_related(
                'vehicle', 'rule', 'prediction', 'acknowledged_by', 'resolved_by'
            ).filter(tenant=request.tenant),
            id=alert_id,
        )
        return Response(
            {
                'id': str(alert.id),
                'vehicle_id': str(alert.vehicle_id),
                'vehicle_reg': alert.vehicle.registration_number,
                'title': alert.title,
                'message': alert.message,
                'priority': alert.priority,
                'status': alert.status,
                'rule_id': str(alert.rule_id) if alert.rule_id else None,
                'prediction_id': str(alert.prediction_id) if alert.prediction_id else None,
                'odometer_at_alert': str(alert.odometer_at_alert) if alert.odometer_at_alert else None,
                'acknowledged_by': alert.acknowledged_by.email if alert.acknowledged_by else None,
                'acknowledged_at': alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
                'resolved_by': alert.resolved_by.email if alert.resolved_by else None,
                'resolved_at': alert.resolved_at.isoformat() if alert.resolved_at else None,
                'resolution_notes': alert.resolution_notes,
            }
        )

    def put(self, request, alert_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update alerts.')

        alert = get_object_or_404(MaintenanceAlert.objects.filter(tenant=request.tenant), id=alert_id)

        action = request.data.get('action')
        if action == 'acknowledge':
            if alert.status != MaintenanceAlert.Status.ACTIVE:
                raise ValidationError({'error': 'Only active alerts can be acknowledged.'})
            alert.status = MaintenanceAlert.Status.ACKNOWLEDGED
            alert.acknowledged_by = request.user
            alert.acknowledged_at = timezone.now()
            alert.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at', 'updated_at'])

        elif action == 'resolve':
            if alert.status not in [MaintenanceAlert.Status.ACTIVE, MaintenanceAlert.Status.ACKNOWLEDGED]:
                raise ValidationError({'error': 'Only active or acknowledged alerts can be resolved.'})
            alert.status = MaintenanceAlert.Status.RESOLVED
            alert.resolved_by = request.user
            alert.resolved_at = timezone.now()
            alert.resolution_notes = request.data.get('resolution_notes', '').strip()
            alert.save(update_fields=['status', 'resolved_by', 'resolved_at', 'resolution_notes', 'updated_at'])

        elif action == 'dismiss':
            alert.status = MaintenanceAlert.Status.DISMISSED
            alert.resolved_by = request.user
            alert.resolved_at = timezone.now()
            alert.resolution_notes = request.data.get('resolution_notes', 'Dismissed by user')
            alert.save(update_fields=['status', 'resolved_by', 'resolved_at', 'resolution_notes', 'updated_at'])

        return Response({'message': f'Alert {action} successful', 'status': alert.status})


# =============================================================================
# MAINTENANCE WORK ORDER TEMPLATE APIs
# =============================================================================


class MaintenanceWorkOrderTemplateListCreate(APIView):
    """GET/POST /api/v1/fleet/maintenance/work-order-templates — List and create templates."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        templates = MaintenanceWorkOrderTemplate.objects.filter(tenant=request.tenant)

        frequency = request.query_params.get('frequency')
        is_active = request.query_params.get('is_active')

        if frequency:
            templates = templates.filter(frequency=frequency)
        if is_active is not None:
            templates = templates.filter(is_active=is_active.lower() == 'true')

        templates = templates.order_by('-created_at')

        results = []
        for t in templates:
            results.append(
                {
                    'id': str(t.id),
                    'name': t.name,
                    'frequency': t.frequency,
                    'frequency_value': t.frequency_value,
                    'odometer_interval_km': str(t.odometer_interval_km) if t.odometer_interval_km else None,
                    'category': t.category,
                    'estimated_duration_hours': str(t.estimated_duration_hours),
                    'estimated_cost': str(t.estimated_cost) if t.estimated_cost else None,
                    'default_workshop': t.default_workshop,
                    'is_active': t.is_active,
                }
            )

        return Response({'results': results})

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create templates.')

        template = MaintenanceWorkOrderTemplate.objects.create(
            tenant=request.tenant,
            name=request.data.get('name', '').strip(),
            description=request.data.get('description', '').strip(),
            vehicle_type=request.data.get('vehicle_type', '').strip(),
            make_model=request.data.get('make_model', '').strip(),
            frequency=request.data.get('frequency', 'MONTHLY'),
            frequency_value=int(request.data.get('frequency_value', 1)),
            odometer_interval_km=Decimal(str(request.data['odometer_interval_km']))
            if request.data.get('odometer_interval_km')
            else None,
            category=request.data.get('category', 'SERVICE'),
            description_template=request.data.get('description_template', '').strip(),
            checklist=request.data.get('checklist', []),
            estimated_duration_hours=Decimal(str(request.data.get('estimated_duration_hours', '1'))),
            estimated_cost=Decimal(str(request.data['estimated_cost'])) if request.data.get('estimated_cost') else None,
            default_workshop=request.data.get('default_workshop', '').strip(),
            parts=request.data.get('parts', []),
            is_active=request.data.get('is_active', True),
            created_by=request.user,
        )

        return Response({'id': str(template.id), 'message': 'Work order template created successfully'}, status=201)


class MaintenanceWorkOrderTemplateDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/maintenance/work-order-templates/<template_id> — Manage template."""

    permission_classes = [HasTenantMembership]

    def get(self, request, template_id):
        template = get_object_or_404(MaintenanceWorkOrderTemplate.objects.filter(tenant=request.tenant), id=template_id)
        return Response(
            {
                'id': str(template.id),
                'name': template.name,
                'description': template.description,
                'vehicle_type': template.vehicle_type,
                'make_model': template.make_model,
                'frequency': template.frequency,
                'frequency_value': template.frequency_value,
                'odometer_interval_km': str(template.odometer_interval_km) if template.odometer_interval_km else None,
                'category': template.category,
                'description_template': template.description_template,
                'checklist': template.checklist,
                'estimated_duration_hours': str(template.estimated_duration_hours),
                'estimated_cost': str(template.estimated_cost) if template.estimated_cost else None,
                'default_workshop': template.default_workshop,
                'parts': template.parts,
                'is_active': template.is_active,
            }
        )

    def put(self, request, template_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update templates.')

        template = get_object_or_404(MaintenanceWorkOrderTemplate.objects.filter(tenant=request.tenant), id=template_id)

        template.name = request.data.get('name', template.name).strip()
        template.description = request.data.get('description', template.description).strip()
        template.vehicle_type = request.data.get('vehicle_type', template.vehicle_type).strip()
        template.make_model = request.data.get('make_model', template.make_model).strip()
        template.frequency = request.data.get('frequency', template.frequency)
        template.frequency_value = int(request.data.get('frequency_value', template.frequency_value))
        template.odometer_interval_km = (
            Decimal(str(request.data['odometer_interval_km']))
            if request.data.get('odometer_interval_km')
            else template.odometer_interval_km
        )
        template.category = request.data.get('category', template.category)
        template.description_template = request.data.get('description_template', template.description_template).strip()
        template.checklist = request.data.get('checklist', template.checklist)
        template.estimated_duration_hours = Decimal(
            str(request.data.get('estimated_duration_hours', template.estimated_duration_hours))
        )
        template.estimated_cost = (
            Decimal(str(request.data['estimated_cost']))
            if request.data.get('estimated_cost')
            else template.estimated_cost
        )
        template.default_workshop = request.data.get('default_workshop', template.default_workshop).strip()
        template.parts = request.data.get('parts', template.parts)
        template.is_active = request.data.get('is_active', template.is_active)
        template.save()

        return Response({'message': 'Work order template updated successfully'})

    def delete(self, request, template_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete templates.')

        template = get_object_or_404(MaintenanceWorkOrderTemplate.objects.filter(tenant=request.tenant), id=template_id)
        template.delete()
        return Response({'message': 'Work order template deleted successfully'})


# =============================================================================
# PREDICTIVE MAINTENANCE DASHBOARD
# =============================================================================


class PredictiveMaintenanceDashboard(APIView):
    """GET /api/v1/fleet/maintenance/dashboard — Predictive maintenance dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Prediction stats
        predictions = MaintenancePrediction.objects.filter(tenant=request.tenant)
        active_predictions = predictions.filter(status=MaintenancePrediction.Status.ACTIVE)
        acknowledged_predictions = predictions.filter(status=MaintenancePrediction.Status.ACKNOWLEDGED)
        work_order_predictions = predictions.filter(status=MaintenancePrediction.Status.WORK_ORDER_CREATED)
        resolved_predictions = predictions.filter(status=MaintenancePrediction.Status.RESOLVED)
        false_positive_predictions = predictions.filter(status=MaintenancePrediction.Status.FALSE_POSITIVE)

        # By severity
        critical_predictions = active_predictions.filter(severity=MaintenancePrediction.Severity.CRITICAL).count()
        high_predictions = active_predictions.filter(severity=MaintenancePrediction.Severity.HIGH).count()
        medium_predictions = active_predictions.filter(severity=MaintenancePrediction.Severity.MEDIUM).count()
        low_predictions = active_predictions.filter(severity=MaintenancePrediction.Severity.LOW).count()

        # Due soon (within 7 days)
        due_soon = active_predictions.filter(
            predicted_failure_date__lte=timezone.localdate() + timezone.timedelta(days=7)
        ).count()

        # Health scores
        health_scores = VehicleHealthScore.objects.filter(tenant=request.tenant)
        critical_health = health_scores.filter(risk_level=VehicleHealthScore.RiskLevel.CRITICAL).count()
        poor_health = health_scores.filter(risk_level=VehicleHealthScore.RiskLevel.POOR).count()
        fair_health = health_scores.filter(risk_level=VehicleHealthScore.RiskLevel.FAIR).count()
        good_health = health_scores.filter(risk_level=VehicleHealthScore.RiskLevel.GOOD).count()
        excellent_health = health_scores.filter(risk_level=VehicleHealthScore.RiskLevel.EXCELLENT).count()

        # Alerts
        alerts = MaintenanceAlert.objects.filter(tenant=request.tenant)
        active_alerts = alerts.filter(status=MaintenanceAlert.Status.ACTIVE)
        critical_alerts = active_alerts.filter(priority=MaintenanceAlert.Priority.CRITICAL).count()
        warning_alerts = active_alerts.filter(priority=MaintenanceAlert.Priority.WARNING).count()

        # Overdue maintenance
        overdue_maintenance = FleetMaintenanceRecord.objects.filter(
            tenant=request.tenant, next_due_date__lt=timezone.localdate(), vehicle__status=FleetVehicle.Status.ACTIVE
        ).count()

        # Work orders
        work_orders = FleetMaintenanceWorkOrder.objects.filter(tenant=request.tenant)
        open_work_orders = work_orders.filter(
            status__in=[
                FleetMaintenanceWorkOrder.Status.DRAFT,
                FleetMaintenanceWorkOrder.Status.APPROVED,
            ]
        ).count()

        # Sensor anomalies (last 24h)
        recent_anomalies = MaintenanceSensorReading.objects.filter(
            tenant=request.tenant, is_anomaly=True, timestamp__gte=timezone.now() - timezone.timedelta(hours=24)
        ).count()

        return Response(
            {
                'predictions': {
                    'total': MaintenancePrediction.objects.filter(tenant=request.tenant).count(),
                    'active': active_predictions.count(),
                    'acknowledged': acknowledged_predictions.count(),
                    'work_order_created': work_order_predictions.count(),
                    'resolved': resolved_predictions.count(),
                    'false_positive': false_positive_predictions.count(),
                    'by_severity': {
                        'critical': critical_predictions,
                        'high': high_predictions,
                        'medium': medium_predictions,
                        'low': low_predictions,
                    },
                    'due_within_7_days': due_soon,
                },
                'health_scores': {
                    'critical': critical_health,
                    'poor': poor_health,
                    'fair': fair_health,
                    'good': good_health,
                    'excellent': excellent_health,
                },
                'alerts': {
                    'active': active_alerts.count(),
                    'critical': critical_alerts,
                    'warning': warning_alerts,
                },
                'maintenance': {
                    'overdue_count': overdue_maintenance,
                    'open_work_orders': open_work_orders,
                },
                'sensor_anomalies_24h': recent_anomalies,
            }
        )
