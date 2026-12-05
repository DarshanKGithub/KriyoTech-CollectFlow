from datetime import date, timedelta

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from fleet_compliance.models import FleetVehicleDocument
from tenants.models import Branch

from .models import (
    FleetMaintenanceRecord,
    FleetMaintenanceWorkOrder,
    FleetVehicle,
    FleetVehiclePerformance,
    FleetVehicleRegistration,
    Incident,
    IncidentAttachment,
    IncidentStatus,
    IncidentTimeline,
    PartCategory,
    RoadsideAssistanceVendor,
    SparePart,
    StockAlert,
    StockMovement,
    Tyre,
    TyreBrand,
    TyreModel,
    TyreRetread,
    TyreRotation,
    TyreRotationSchedule,
    Workshop,
    WorkshopStock,
)
from .serializers import (
    FleetMaintenanceRecordSerializer,
    FleetMaintenanceWorkOrderSerializer,
    FleetVehicleDocumentSerializer,
    FleetVehiclePerformanceSerializer,
    FleetVehicleRegistrationSerializer,
    FleetVehicleSerializer,
    IncidentAttachmentSerializer,
    IncidentSerializer,
    PartCategorySerializer,
    RoadsideAssistanceVendorSerializer,
    SparePartSerializer,
    StockAlertSerializer,
    StockMovementSerializer,
    TyreBrandSerializer,
    TyreModelSerializer,
    TyreRetreadSerializer,
    TyreRotationScheduleSerializer,
    TyreRotationSerializer,
    TyreSerializer,
    WorkshopSerializer,
    WorkshopStockSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER}
REVIEW_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    """Audit logging placeholder"""
    pass


def default_branch_for(tenant):
    """Get default branch for tenant"""
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# VEHICLE CRUD
# =============================================================================


class VehicleCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        vehicles = FleetVehicle.objects.filter(tenant=request.tenant).select_related('branch').order_by('-created_at')

        status_filter = request.query_params.get('status')
        if status_filter:
            vehicles = vehicles.filter(status=status_filter)

        powertrain = request.query_params.get('powertrain_type')
        if powertrain:
            vehicles = vehicles.filter(powertrain_type=powertrain)

        branch_id = request.query_params.get('branch_id')
        if branch_id:
            vehicles = vehicles.filter(branch_id=branch_id)

        return Response(FleetVehicleSerializer(vehicles, many=True, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetVehicleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        vehicle = serializer.save(tenant=request.tenant)

        # Create registration record
        FleetVehicleRegistration.objects.create(
            tenant=request.tenant,
            branch=vehicle.branch,
            vehicle=vehicle,
            registration_number=vehicle.registration_number,
            registration_date=date.today(),
            registration_expiry=date.today() + timedelta(days=365 * 15),
            created_by=request.user,
        )

        audit(request, 'FLEET_VEHICLE_CREATED', vehicle)
        return Response(FleetVehicleSerializer(vehicle, context={'tenant': request.tenant}).data, status=201)


class VehicleDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, vehicle_id):
        vehicle = get_object_or_404(
            FleetVehicle.objects.select_related('branch', 'registration_details'), tenant=request.tenant, id=vehicle_id
        )
        return Response(FleetVehicleSerializer(vehicle, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def patch(self, request, vehicle_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        vehicle = get_object_or_404(FleetVehicle.objects.select_for_update(), tenant=request.tenant, id=vehicle_id)
        serializer = FleetVehicleSerializer(
            vehicle, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        vehicle = serializer.save()

        audit(request, 'FLEET_VEHICLE_UPDATED', vehicle)
        return Response(FleetVehicleSerializer(vehicle, context={'tenant': request.tenant}).data)

    @transaction.atomic
    def delete(self, request, vehicle_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete vehicles'}, status=403)

        vehicle = get_object_or_404(FleetVehicle, tenant=request.tenant, id=vehicle_id)

        # Check for active trips
        from fleet_trips.models import FleetTrip

        active_trips = FleetTrip.objects.filter(
            tenant=request.tenant, vehicle=vehicle, status__in=['DRAFT', 'IN_PROGRESS', 'SUBMITTED']
        ).exists()
        if active_trips:
            return Response({'error': 'Vehicle has active trips. Complete or cancel them first.'}, status=409)

        audit(request, 'FLEET_VEHICLE_DELETED', vehicle, {'registration_number': vehicle.registration_number})
        vehicle.delete()
        return Response(status=204)


class VehicleDocumentsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, vehicle_id):
        vehicle = get_object_or_404(FleetVehicle, tenant=request.tenant, id=vehicle_id)
        docs = vehicle.documents.select_related('document', 'uploaded_by').order_by('-created_at')
        return Response(FleetVehicleDocumentSerializer(docs, many=True).data)

    @transaction.atomic
    def post(self, request, vehicle_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        vehicle = get_object_or_404(FleetVehicle, tenant=request.tenant, id=vehicle_id)
        serializer = FleetVehicleDocumentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, vehicle=vehicle, uploaded_by=request.user)
        return Response(serializer.data, status=201)


class VehicleDocumentDetail(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def delete(self, request, vehicle_id, doc_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        doc = get_object_or_404(FleetVehicleDocument, tenant=request.tenant, vehicle_id=vehicle_id, id=doc_id)
        doc.delete()
        return Response(status=204)


# =============================================================================
# MAINTENANCE
# =============================================================================


class MaintenanceRecordCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        records = (
            FleetMaintenanceRecord.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'branch', 'receipt', 'created_by')
            .order_by('-service_date')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            records = records.filter(vehicle_id=vehicle_id)

        category = request.query_params.get('category')
        if category:
            records = records.filter(category=category)

        return Response(FleetMaintenanceRecordSerializer(records, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetMaintenanceRecordSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class MaintenanceWorkOrderCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        orders = (
            FleetMaintenanceWorkOrder.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'branch', 'source_service', 'completed_service', 'approved_by')
            .order_by('-created_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            orders = orders.filter(vehicle_id=vehicle_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            orders = orders.filter(status=status_filter)

        return Response(FleetMaintenanceWorkOrderSerializer(orders, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetMaintenanceWorkOrderSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class MaintenanceWorkOrderAction(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, order_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        order = get_object_or_404(
            FleetMaintenanceWorkOrder.objects.select_for_update(), tenant=request.tenant, id=order_id
        )

        if action == 'approve':
            if order.status != FleetMaintenanceWorkOrder.Status.DRAFT:
                return Response({'error': 'Only draft work orders can be approved'}, status=409)
            order.status = FleetMaintenanceWorkOrder.Status.APPROVED
            order.approved_by = request.user
            order.approved_at = timezone.now()
            order.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

        elif action == 'complete':
            if order.status != FleetMaintenanceWorkOrder.Status.APPROVED:
                return Response({'error': 'Only approved work orders can be completed'}, status=409)
            order.status = FleetMaintenanceWorkOrder.Status.COMPLETED
            order.closed_at = timezone.now()
            order.save(update_fields=['status', 'closed_at', 'updated_at'])

            # Create completed maintenance record
            from .serializers import FleetMaintenanceRecordSerializer

            record_data = {
                'vehicle_id': str(order.vehicle_id),
                'category': 'REPAIR',
                'description': order.description,
                'service_date': date.today(),
                'odometer_km': order.due_odometer_km,
                'vendor': order.workshop,
                'cost': '0.00',
                'notes': f'Completed from work order {order.id}',
            }
            record_serializer = FleetMaintenanceRecordSerializer(data=record_data, context={'tenant': request.tenant})
            record_serializer.is_valid(raise_exception=True)
            record = record_serializer.save(tenant=request.tenant, created_by=request.user)
            order.completed_service = record
            order.save(update_fields=['completed_service', 'updated_at'])

        elif action == 'cancel':
            if order.status in [FleetMaintenanceWorkOrder.Status.COMPLETED, FleetMaintenanceWorkOrder.Status.CANCELLED]:
                return Response({'error': 'Cannot cancel completed or already cancelled work order'}, status=409)
            order.status = FleetMaintenanceWorkOrder.Status.CANCELLED
            order.cancellation_reason = request.data.get('reason', '')
            order.save(update_fields=['status', 'cancellation_reason', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        audit(request, f'FLEET_WORK_ORDER_{action.upper()}', order)
        return Response(FleetMaintenanceWorkOrderSerializer(order).data)


# =============================================================================
# TYRE MANAGEMENT
# =============================================================================


class TyreBrandView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        brands = TyreBrand.objects.filter(tenant=request.tenant, is_active=True).order_by('name')
        return Response(TyreBrandSerializer(brands, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = TyreBrandSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TyreModelView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        models = (
            TyreModel.objects.filter(tenant=request.tenant, is_active=True)
            .select_related('brand')
            .order_by('brand__name', 'name')
        )
        brand_id = request.query_params.get('brand_id')
        if brand_id:
            models = models.filter(brand_id=brand_id)
        return Response(TyreModelSerializer(models, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = TyreModelSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TyreCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        tyres = (
            Tyre.objects.filter(tenant=request.tenant)
            .select_related('brand', 'model', 'vehicle')
            .order_by('-created_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            tyres = tyres.filter(vehicle_id=vehicle_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            tyres = tyres.filter(status=status_filter)

        return Response(TyreSerializer(tyres, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TyreSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TyreDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, tyre_id):
        tyre = get_object_or_404(
            Tyre.objects.select_related('brand', 'model', 'vehicle'), tenant=request.tenant, id=tyre_id
        )
        return Response(TyreSerializer(tyre).data)

    @transaction.atomic
    def patch(self, request, tyre_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        tyre = get_object_or_404(Tyre.objects.select_for_update(), tenant=request.tenant, id=tyre_id)
        serializer = TyreSerializer(tyre, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class TyreRotationView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        rotations = (
            TyreRotation.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'trip', 'performed_by')
            .order_by('-rotation_date')
        )
        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            rotations = rotations.filter(vehicle_id=vehicle_id)
        return Response(TyreRotationSerializer(rotations, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = TyreRotationSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TyreRetreadView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        retreads = (
            TyreRetread.objects.filter(tenant=request.tenant)
            .select_related('tyre', 'tyre__brand', 'tyre__model', 'created_by')
            .order_by('-retread_date')
        )
        tyre_id = request.query_params.get('tyre_id')
        if tyre_id:
            retreads = retreads.filter(tyre_id=tyre_id)
        return Response(TyreRetreadSerializer(retreads, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = TyreRetreadSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TyreRotationScheduleView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        schedules = TyreRotationSchedule.objects.filter(tenant=request.tenant, is_active=True).order_by(
            'vehicle_type', 'name'
        )
        return Response(TyreRotationScheduleSerializer(schedules, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = TyreRotationScheduleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


# =============================================================================
# WORKSHOP & PARTS
# =============================================================================


class PartCategoryView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        categories = (
            PartCategory.objects.filter(tenant=request.tenant, is_active=True)
            .prefetch_related('children')
            .order_by('name')
        )
        return Response(PartCategorySerializer(categories, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = PartCategorySerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class SparePartView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        parts = (
            SparePart.objects.filter(tenant=request.tenant, is_active=True)
            .select_related('category')
            .order_by('part_number')
        )

        category_id = request.query_params.get('category_id')
        if category_id:
            parts = parts.filter(category_id=category_id)

        is_critical = request.query_params.get('is_critical')
        if is_critical == 'true':
            parts = parts.filter(is_critical=True)

        return Response(SparePartSerializer(parts, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = SparePartSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class WorkshopView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        workshops = Workshop.objects.filter(tenant=request.tenant, is_active=True).order_by('name')
        return Response(WorkshopSerializer(workshops, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = WorkshopSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class WorkshopStockView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        stocks = (
            WorkshopStock.objects.filter(tenant=request.tenant)
            .select_related('workshop', 'part')
            .order_by('workshop__name', 'part__part_number')
        )

        workshop_id = request.query_params.get('workshop_id')
        if workshop_id:
            stocks = stocks.filter(workshop_id=workshop_id)

        below_reorder = request.query_params.get('below_reorder')
        if below_reorder == 'true':
            stocks = [s for s in stocks if s.is_below_reorder]

        return Response(WorkshopStockSerializer(stocks, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = WorkshopStockSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class StockMovementView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        movements = (
            StockMovement.objects.filter(tenant=request.tenant)
            .select_related('workshop', 'part', 'performed_by')
            .order_by('-created_at')
        )

        workshop_id = request.query_params.get('workshop_id')
        if workshop_id:
            movements = movements.filter(workshop_id=workshop_id)

        part_id = request.query_params.get('part_id')
        if part_id:
            movements = movements.filter(part_id=part_id)

        movement_type = request.query_params.get('movement_type')
        if movement_type:
            movements = movements.filter(movement_type=movement_type)

        return Response(StockMovementSerializer(movements, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = StockMovementSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, performed_by=request.user)
        return Response(serializer.data, status=201)


class StockAlertView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        alerts = (
            StockAlert.objects.filter(tenant=request.tenant)
            .select_related('workshop', 'part', 'acknowledged_by')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            alerts = alerts.filter(status=status_filter)

        workshop_id = request.query_params.get('workshop_id')
        if workshop_id:
            alerts = alerts.filter(workshop_id=workshop_id)

        return Response(StockAlertSerializer(alerts, many=True).data)

    @transaction.atomic
    def patch(self, request, alert_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        alert = get_object_or_404(StockAlert.objects.select_for_update(), tenant=request.tenant, id=alert_id)

        action = request.data.get('action')
        if action == 'acknowledge':
            alert.status = StockAlert.Status.ACKNOWLEDGED
            alert.acknowledged_by = request.user
            alert.acknowledged_at = timezone.now()
            alert.save(update_fields=['status', 'acknowledged_by', 'acknowledged_at'])
        elif action == 'resolve':
            alert.status = StockAlert.Status.RESOLVED
            alert.resolved_at = timezone.now()
            alert.save(update_fields=['status', 'resolved_at'])
        else:
            return Response({'error': 'Invalid action'}, status=400)

        return Response(StockAlertSerializer(alert).data)


# =============================================================================
# INCIDENTS
# =============================================================================


class IncidentCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        incidents = (
            Incident.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'trip', 'driver', 'reported_by', 'assigned_mechanic_vendor', 'resolved_by')
            .order_by('-occurred_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            incidents = incidents.filter(vehicle_id=vehicle_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            incidents = incidents.filter(status=status_filter)

        incident_type = request.query_params.get('incident_type')
        if incident_type:
            incidents = incidents.filter(incident_type=incident_type)

        return Response(IncidentSerializer(incidents, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = IncidentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)

        # Generate incident number
        count = Incident.objects.filter(tenant=request.tenant).count() + 1
        incident_number = f'INC-{timezone.now().year}-{count:05d}'

        incident = serializer.save(tenant=request.tenant, incident_number=incident_number, reported_by=request.user)

        audit(request, 'FLEET_INCIDENT_CREATED', incident)
        return Response(IncidentSerializer(incident).data, status=201)


class IncidentDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, incident_id):
        incident = get_object_or_404(
            Incident.objects.select_related(
                'vehicle', 'trip', 'driver', 'reported_by', 'assigned_mechanic_vendor', 'resolved_by'
            ).prefetch_related('attachments', 'timeline'),
            tenant=request.tenant,
            id=incident_id,
        )
        return Response(IncidentSerializer(incident).data)

    @transaction.atomic
    def patch(self, request, incident_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        incident = get_object_or_404(Incident.objects.select_for_update(), tenant=request.tenant, id=incident_id)
        serializer = IncidentSerializer(incident, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        incident = serializer.save()

        audit(request, 'FLEET_INCIDENT_UPDATED', incident)
        return Response(IncidentSerializer(incident).data)


class IncidentActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, incident_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        incident = get_object_or_404(Incident.objects.select_for_update(), tenant=request.tenant, id=incident_id)

        status_map = {
            'assign': IncidentStatus.ASSIGNED,
            'en_route': IncidentStatus.EN_ROUTE,
            'on_site': IncidentStatus.ON_SITE,
            'resolve': IncidentStatus.RESOLVED,
            'close': IncidentStatus.CLOSED,
            'cancel': IncidentStatus.CANCELLED,
        }

        if action not in status_map:
            return Response({'error': 'Unknown action'}, status=404)

        incident.status = status_map[action]
        if action in ['assign', 'en_route', 'on_site']:
            incident.assigned_at = timezone.now()
        if action == 'resolve':
            incident.resolved_at = timezone.now()
            incident.resolved_by = request.user
            incident.resolution_notes = request.data.get('notes', '')
        if action == 'close':
            incident.resolved_at = timezone.now()

        incident.save(
            update_fields=['status', 'assigned_at', 'resolved_at', 'resolved_by', 'resolution_notes', 'updated_at']
        )

        # Add timeline entry
        IncidentTimeline.objects.create(
            tenant=request.tenant,
            incident=incident,
            event_type=action.upper(),
            description=f'Status changed to {status_map[action].label}',
            created_by=request.user,
        )

        audit(request, f'FLEET_INCIDENT_{action.upper()}', incident)
        return Response(IncidentSerializer(incident).data)


class IncidentAttachmentView(APIView):
    permission_classes = [HasTenantMembership]
    parser_classes = [MultiPartParser, FormParser]

    @transaction.atomic
    def post(self, request, incident_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        incident = get_object_or_404(Incident, tenant=request.tenant, id=incident_id)

        uploaded_file = request.FILES.get('file')
        if not uploaded_file:
            return Response({'error': 'No file provided'}, status=400)

        attachment = IncidentAttachment.objects.create(
            tenant=request.tenant,
            incident=incident,
            file=uploaded_file,
            file_type=request.data.get('file_type', 'photo'),
            description=request.data.get('description', ''),
            uploaded_by=request.user,
        )

        return Response(IncidentAttachmentSerializer(attachment).data, status=201)


class RoadsideVendorView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        vendors = (
            RoadsideAssistanceVendor.objects.filter(tenant=request.tenant, is_active=True)
            .select_related('vendor')
            .order_by('vendor__name')
        )
        return Response(RoadsideAssistanceVendorSerializer(vendors, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = RoadsideAssistanceVendorSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


# =============================================================================
# VEHICLE REGISTRATION & PERFORMANCE
# =============================================================================


class VehicleRegistrationView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        registrations = (
            FleetVehicleRegistration.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'branch', 'created_by')
            .order_by('-created_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            registrations = registrations.filter(vehicle_id=vehicle_id)

        return Response(FleetVehicleRegistrationSerializer(registrations, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = FleetVehicleRegistrationSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class VehicleRegistrationDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, vehicle_id):
        reg = get_object_or_404(FleetVehicleRegistration, tenant=request.tenant, vehicle_id=vehicle_id)
        return Response(FleetVehicleRegistrationSerializer(reg).data)

    @transaction.atomic
    def patch(self, request, vehicle_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        reg = get_object_or_404(
            FleetVehicleRegistration.objects.select_for_update(), tenant=request.tenant, vehicle_id=vehicle_id
        )
        serializer = FleetVehicleRegistrationSerializer(
            reg, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class VehiclePerformanceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        performances = (
            FleetVehiclePerformance.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'branch')
            .order_by('-period_start')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            performances = performances.filter(vehicle_id=vehicle_id)

        period = request.query_params.get('period')
        if period:
            performances = performances.filter(period=period)

        return Response(FleetVehiclePerformanceSerializer(performances, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)
        serializer = FleetVehiclePerformanceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class VehicleAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate fleet analytics"""
        vehicles = FleetVehicle.objects.filter(tenant=request.tenant)
        total_vehicles = vehicles.count()
        active_vehicles = vehicles.filter(status=FleetVehicle.Status.ACTIVE).count()

        # By powertrain
        powertrain_stats = vehicles.values('powertrain_type').annotate(count=Count('id'))

        # Maintenance due
        from datetime import date

        due_maintenance = (
            FleetMaintenanceRecord.objects.filter(
                tenant=request.tenant, next_due_date__lte=date.today() + timedelta(days=30)
            )
            .exclude(next_due_date__isnull=True)
            .count()
        )

        # Open incidents
        open_incidents = (
            Incident.objects.filter(tenant=request.tenant)
            .exclude(status__in=[IncidentStatus.CLOSED, IncidentStatus.CANCELLED, IncidentStatus.RESOLVED])
            .count()
        )

        # Stock alerts
        stock_alerts = StockAlert.objects.filter(tenant=request.tenant, status=StockAlert.Status.OPEN).count()

        return Response(
            {
                'total_vehicles': total_vehicles,
                'active_vehicles': active_vehicles,
                'inactive_vehicles': total_vehicles - active_vehicles,
                'powertrain_breakdown': list(powertrain_stats),
                'maintenance_due_30_days': due_maintenance,
                'open_incidents': open_incidents,
                'stock_alerts_open': stock_alerts,
            }
        )
