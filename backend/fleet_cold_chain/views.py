from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from tenants.models import Branch

from .models import (
    ColdChainComplianceReport,
    ColdChainDevice,
    ColdChainExcursion,
    ColdChainShipment,
)
from .serializers import (
    ColdChainComplianceReportSerializer,
    ColdChainDeviceSerializer,
    ColdChainExcursionSerializer,
    ColdChainShipmentSerializer,
    ColdChainTemperatureReadingSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# COLD CHAIN DEVICES
# =============================================================================


class ColdChainDeviceCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        devices = (
            ColdChainDevice.objects.filter(tenant=request.tenant).select_related('vehicle').order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            devices = devices.filter(status=status_filter)

        device_type = request.query_params.get('device_type')
        if device_type:
            devices = devices.filter(device_type=device_type)

        calibration_due = request.query_params.get('calibration_due')
        if calibration_due == 'true':
            devices = devices.filter(calibration_due_at__lte=timezone.now() + timedelta(days=30))

        return Response(ColdChainDeviceSerializer(devices, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ColdChainDeviceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class ColdChainDeviceDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, device_id):
        device = get_object_or_404(
            ColdChainDevice.objects.select_related('vehicle', 'calibration_certificate'),
            tenant=request.tenant,
            id=device_id,
        )
        return Response(ColdChainDeviceSerializer(device).data)

    @transaction.atomic
    def patch(self, request, device_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        device = get_object_or_404(ColdChainDevice.objects.select_for_update(), tenant=request.tenant, id=device_id)
        serializer = ColdChainDeviceSerializer(
            device, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ColdChainDeviceCalibrateView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, device_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        device = get_object_or_404(ColdChainDevice.objects.select_for_update(), tenant=request.tenant, id=device_id)

        device.last_calibrated_at = timezone.now()
        device.calibration_due_at = request.data.get('calibration_due_at')
        if 'calibration_certificate_id' in request.data:
            device.calibration_certificate_id = request.data['calibration_certificate_id']
        device.status = ColdChainDevice.Status.ACTIVE
        device.battery_level = request.data.get('battery_level', device.battery_level)
        device.firmware_version = request.data.get('firmware_version', device.firmware_version)
        device.save(
            update_fields=[
                'last_calibrated_at',
                'calibration_due_at',
                'calibration_certificate_id',
                'status',
                'battery_level',
                'firmware_version',
                'updated_at',
            ]
        )

        return Response({'status': 'calibrated', 'device': ColdChainDeviceSerializer(device).data})


# =============================================================================
# COLD CHAIN SHIPMENTS
# =============================================================================


class ColdChainShipmentCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        shipments = (
            ColdChainShipment.objects.filter(tenant=request.tenant)
            .select_related('trip', 'device', 'compliance_report')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            shipments = shipments.filter(status=status_filter)

        commodity_category = request.query_params.get('commodity_category')
        if commodity_category:
            shipments = shipments.filter(commodity_category=commodity_category)

        device_id = request.query_params.get('device_id')
        if device_id:
            shipments = shipments.filter(device_id=device_id)

        return Response(ColdChainShipmentSerializer(shipments, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ColdChainShipmentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class ColdChainShipmentDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, shipment_id):
        shipment = get_object_or_404(
            ColdChainShipment.objects.select_related('trip', 'device', 'compliance_report'),
            tenant=request.tenant,
            id=shipment_id,
        )
        return Response(ColdChainShipmentSerializer(shipment).data)

    @transaction.atomic
    def patch(self, request, shipment_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        shipment = get_object_or_404(
            ColdChainShipment.objects.select_for_update(), tenant=request.tenant, id=shipment_id
        )
        serializer = ColdChainShipmentSerializer(
            shipment, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ColdChainShipmentActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, shipment_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        shipment = get_object_or_404(
            ColdChainShipment.objects.select_for_update(), tenant=request.tenant, id=shipment_id
        )

        if action == 'load':
            if shipment.status != ColdChainShipment.Status.PLANNED:
                return Response({'error': 'Only planned shipments can be loaded'}, status=409)
            shipment.status = ColdChainShipment.Status.LOADED
            shipment.loaded_at = timezone.now()
            shipment.save(update_fields=['status', 'loaded_at', 'updated_at'])

        elif action == 'depart':
            if shipment.status != ColdChainShipment.Status.LOADED:
                return Response({'error': 'Only loaded shipments can depart'}, status=409)
            shipment.status = ColdChainShipment.Status.IN_TRANSIT
            shipment.departed_at = timezone.now()
            shipment.save(update_fields=['status', 'departed_at', 'updated_at'])

        elif action == 'arrive':
            if shipment.status != ColdChainShipment.Status.IN_TRANSIT:
                return Response({'error': 'Only in-transit shipments can arrive'}, status=409)
            shipment.status = ColdChainShipment.Status.ARRIVED
            shipment.save(update_fields=['status', 'updated_at'])

        elif action == 'deliver':
            if shipment.status not in [ColdChainShipment.Status.IN_TRANSIT, ColdChainShipment.Status.ARRIVED]:
                return Response({'error': 'Only in-transit or arrived shipments can be delivered'}, status=409)
            shipment.status = ColdChainShipment.Status.DELIVERED
            shipment.delivered_at = timezone.now()
            shipment.save(update_fields=['status', 'delivered_at', 'updated_at'])

        elif action == 'complete':
            if shipment.status != ColdChainShipment.Status.DELIVERED:
                return Response({'error': 'Only delivered shipments can be completed'}, status=409)
            if not shipment.is_compliant:
                return Response({'error': 'Shipment has compliance issues'}, status=409)
            shipment.status = ColdChainShipment.Status.COMPLETED
            shipment.save(update_fields=['status', 'updated_at'])

        elif action == 'reject':
            if shipment.status != ColdChainShipment.Status.EXCURSION:
                return Response({'error': 'Only excursion shipments can be rejected'}, status=409)
            shipment.status = ColdChainShipment.Status.REJECTED
            shipment.save(update_fields=['status', 'updated_at'])

        elif action == 'cancel':
            if shipment.status in [
                ColdChainShipment.Status.COMPLETED,
                ColdChainShipment.Status.REJECTED,
                ColdChainShipment.Status.CANCELLED,
            ]:
                return Response(
                    {'error': 'Cannot cancel completed, rejected, or already cancelled shipment'}, status=409
                )
            shipment.status = ColdChainShipment.Status.CANCELLED
            shipment.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(ColdChainShipmentSerializer(shipment).data)


# =============================================================================
# TEMPERATURE READINGS
# =============================================================================


class TemperatureReadingIngestView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        """Ingest bulk temperature readings from IoT device."""
        if not isinstance(request.data, list):
            return Response({'error': 'Expected array of readings'}, status=400)

        readings = []
        for reading_data in request.data:
            serializer = ColdChainTemperatureReadingSerializer(data=reading_data, context={'tenant': request.tenant})
            serializer.is_valid(raise_exception=True)
            reading = serializer.save(tenant=request.tenant)
            readings.append(reading)

        return Response({'ingested': len(readings)}, status=201)


class TemperatureReadingListView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, shipment_id):
        shipment = get_object_or_404(ColdChainShipment, tenant=request.tenant, id=shipment_id)
        readings = shipment.temperature_readings.select_related('device').order_by('recorded_at')

        start_time = request.query_params.get('start_time')
        if start_time:
            readings = readings.filter(recorded_at__gte=start_time)

        end_time = request.query_params.get('end_time')
        if end_time:
            readings = readings.filter(recorded_at__lte=end_time)

        excursions_only = request.query_params.get('excursions_only')
        if excursions_only == 'true':
            readings = readings.filter(is_excursion=True)

        return Response(ColdChainTemperatureReadingSerializer(readings, many=True).data)


# =============================================================================
# EXCURSIONS
# =============================================================================


class ColdChainExcursionView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        excursions = (
            ColdChainExcursion.objects.filter(tenant=request.tenant)
            .select_related('shipment', 'device', 'resolved_by')
            .order_by('-started_at')
        )

        shipment_id = request.query_params.get('shipment_id')
        if shipment_id:
            excursions = excursions.filter(shipment_id=shipment_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            excursions = excursions.filter(status=status_filter)

        severity = request.query_params.get('severity')
        if severity:
            excursions = excursions.filter(severity=severity)

        return Response(ColdChainExcursionSerializer(excursions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ColdChainExcursionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class ColdChainExcursionDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, excursion_id):
        excursion = get_object_or_404(
            ColdChainExcursion.objects.select_related('shipment', 'device', 'resolved_by'),
            tenant=request.tenant,
            id=excursion_id,
        )
        return Response(ColdChainExcursionSerializer(excursion).data)


class ColdChainExcursionActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, excursion_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        excursion = get_object_or_404(
            ColdChainExcursion.objects.select_for_update(), tenant=request.tenant, id=excursion_id
        )

        if action == 'acknowledge':
            if excursion.status != ColdChainExcursion.Status.OPEN:
                return Response({'error': 'Only open excursions can be acknowledged'}, status=409)
            excursion.status = ColdChainExcursion.Status.ACKNOWLEDGED
            excursion.save(update_fields=['status', 'updated_at'])

        elif action == 'investigate':
            if excursion.status not in [ColdChainExcursion.Status.OPEN, ColdChainExcursion.Status.ACKNOWLEDGED]:
                return Response({'error': 'Excursion cannot be investigated in current state'}, status=409)
            excursion.status = ColdChainExcursion.Status.INVESTIGATING
            excursion.save(update_fields=['status', 'updated_at'])

        elif action == 'resolve':
            if excursion.status not in [
                ColdChainExcursion.Status.OPEN,
                ColdChainExcursion.Status.ACKNOWLEDGED,
                ColdChainExcursion.Status.INVESTIGATING,
            ]:
                return Response({'error': 'Excursion cannot be resolved in current state'}, status=409)

            excursion.status = ColdChainExcursion.Status.RESOLVED
            excursion.ended_at = timezone.now()
            excursion.duration_minutes = int((timezone.now() - excursion.started_at).total_seconds() / 60)
            excursion.resolved_by = request.user
            excursion.resolved_at = timezone.now()
            excursion.corrective_action = request.data.get('corrective_action', '')
            excursion.preventive_action = request.data.get('preventive_action', '')
            excursion.product_disposition = request.data.get(
                'product_disposition', ColdChainExcursion.ProductDisposition.PENDING
            )
            excursion.root_cause = request.data.get('root_cause', '')
            excursion.root_cause_category = request.data.get('root_cause_category', '')
            excursion.save(
                update_fields=[
                    'status',
                    'ended_at',
                    'duration_minutes',
                    'resolved_by',
                    'resolved_at',
                    'corrective_action',
                    'preventive_action',
                    'product_disposition',
                    'updated_at',
                ]
            )

        elif action == 'quarantine':
            excursion.product_disposition = ColdChainExcursion.ProductDisposition.QUARANTINE
            excursion.save(update_fields=['product_disposition', 'updated_at'])

        elif action == 'reject':
            excursion.product_disposition = ColdChainExcursion.ProductDisposition.REJECT
            excursion.save(update_fields=['product_disposition', 'updated_at'])

        elif action == 'close':
            if excursion.status not in [
                ColdChainExcursion.Status.RESOLVED,
                ColdChainExcursion.Status.PRODUCT_QUARANTINED,
                ColdChainExcursion.Status.PRODUCT_REJECTED,
            ]:
                return Response({'error': 'Excursion cannot be closed in current state'}, status=409)
            excursion.status = ColdChainExcursion.Status.CLOSED
            excursion.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(ColdChainExcursionSerializer(excursion).data)


# =============================================================================
# COMPLIANCE REPORTS
# =============================================================================


class ColdChainComplianceReportView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        reports = (
            ColdChainComplianceReport.objects.filter(tenant=request.tenant)
            .select_related('shipment', 'generated_by', 'signed_by', 'pdf_document')
            .order_by('-generated_at')
        )

        report_type = request.query_params.get('report_type')
        if report_type:
            reports = reports.filter(report_type=report_type)

        standard = request.query_params.get('standard')
        if standard:
            reports = reports.filter(standard=standard)

        is_compliant = request.query_params.get('is_compliant')
        if is_compliant is not None:
            reports = reports.filter(is_compliant=is_compliant == 'true')

        return Response(ColdChainComplianceReportSerializer(reports, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ColdChainComplianceReportSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)

        # Generate report number
        count = ColdChainComplianceReport.objects.filter(tenant=request.tenant).count() + 1
        report_number = f'CCR-{timezone.now().year}-{count:05d}'

        serializer.save(tenant=request.tenant, report_number=report_number, generated_by=request.user)
        return Response(serializer.data, status=201)


class ColdChainComplianceReportActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, report_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        report = get_object_or_404(
            ColdChainComplianceReport.objects.select_for_update(), tenant=request.tenant, id=report_id
        )

        if action == 'generate':
            if report.status != ColdChainComplianceReport.Status.DRAFT:
                return Response({'error': 'Only draft reports can be generated'}, status=409)
            report.pdf_document_id = request.data.get('pdf_document_id')
            report.save(update_fields=['pdf_document_id', 'updated_at'])

        elif action == 'sign':
            if not report.pdf_document_id:
                return Response({'error': 'PDF document must be attached before signing'}, status=409)
            report.signed_by = request.user
            report.signed_at = timezone.now()
            report.signature_hash = request.data.get('signature_hash', '')
            report.save(update_fields=['signed_by', 'signed_at', 'signature_hash', 'updated_at'])

        elif action == 'submit':
            if report.status not in (
                ColdChainComplianceReport.Status.DRAFT,
                ColdChainComplianceReport.Status.GENERATED,
            ):
                return Response({'error': 'Only draft or generated reports can be submitted'}, status=409)
            report.status = ColdChainComplianceReport.Status.SUBMITTED
            report.save(update_fields=['status', 'updated_at'])

        elif action == 'accept':
            if report.status != ColdChainComplianceReport.Status.SUBMITTED:
                return Response({'error': 'Only submitted reports can be accepted'}, status=409)
            report.status = ColdChainComplianceReport.Status.ACCEPTED
            report.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(ColdChainComplianceReportSerializer(report).data)


class ColdChainAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate cold-chain analytics"""
        total_shipments = ColdChainShipment.objects.filter(tenant=request.tenant).count()

        # By status
        by_status = ColdChainShipment.objects.filter(tenant=request.tenant).values('status').annotate(count=Count('id'))

        # By commodity
        by_commodity = (
            ColdChainShipment.objects.filter(tenant=request.tenant)
            .values('commodity_category')
            .annotate(count=Count('id'))
        )

        # Devices
        total_devices = ColdChainDevice.objects.filter(tenant=request.tenant).count()
        active_devices = ColdChainDevice.objects.filter(
            tenant=request.tenant, status=ColdChainDevice.Status.ACTIVE
        ).count()
        calibration_due = ColdChainDevice.objects.filter(
            tenant=request.tenant, calibration_due_at__lte=timezone.now() + timedelta(days=30)
        ).count()

        # Excursions
        open_excursions = ColdChainExcursion.objects.filter(
            tenant=request.tenant, status=ColdChainExcursion.Status.OPEN
        ).count()
        critical_excursions = ColdChainExcursion.objects.filter(
            tenant=request.tenant,
            severity=ColdChainExcursion.Severity.CRITICAL,
            status__in=[
                ColdChainExcursion.Status.OPEN,
                ColdChainExcursion.Status.ACKNOWLEDGED,
                ColdChainExcursion.Status.INVESTIGATING,
            ],
        ).count()

        # Compliance
        compliant_shipments = ColdChainShipment.objects.filter(tenant=request.tenant, is_compliant=True).count()
        non_compliant_shipments = ColdChainShipment.objects.filter(tenant=request.tenant, is_compliant=False).count()

        # Reports
        pending_reports = ColdChainComplianceReport.objects.filter(
            tenant=request.tenant, status=ColdChainComplianceReport.Status.DRAFT
        ).count()
        submitted_reports = ColdChainComplianceReport.objects.filter(
            tenant=request.tenant, status=ColdChainComplianceReport.Status.SUBMITTED
        ).count()

        return Response(
            {
                'total_shipments': total_shipments,
                'shipments_by_status': list(by_status),
                'shipments_by_commodity': list(by_commodity),
                'devices': {
                    'total': total_devices,
                    'active': active_devices,
                    'calibration_due_30_days': calibration_due,
                },
                'excursions': {
                    'open': open_excursions,
                    'critical': critical_excursions,
                },
                'compliance': {
                    'compliant_shipments': compliant_shipments,
                    'non_compliant_shipments': non_compliant_shipments,
                    'compliance_rate': f'{(compliant_shipments / total_shipments * 100):.1f}%'
                    if total_shipments > 0
                    else '0%',
                },
                'reports': {
                    'pending': pending_reports,
                    'submitted': submitted_reports,
                },
            }
        )
