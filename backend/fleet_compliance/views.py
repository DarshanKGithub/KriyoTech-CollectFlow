from datetime import date, timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from tenants.models import Branch

from .models import (
    AIS140Alert,
    AIS140Certificate,
    AIS140ComplianceReport,
    AIS140Device,
    FleetVehicleDocument,
    VehicleDocumentCompliance,
    VehicleDocumentReminder,
    VehicleDocumentRenewal,
)
from .serializers import (
    AIS140AlertSerializer,
    AIS140CertificateSerializer,
    AIS140ComplianceReportSerializer,
    AIS140DeviceSerializer,
    FleetVehicleDocumentSerializer,
    VehicleDocumentComplianceSerializer,
    VehicleDocumentReminderSerializer,
    VehicleDocumentRenewalSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# VEHICLE DOCUMENTS
# =============================================================================


class VehicleDocumentCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        docs = (
            FleetVehicleDocument.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'document', 'branch', 'uploaded_by')
            .order_by('-created_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            docs = docs.filter(vehicle_id=vehicle_id)

        kind = request.query_params.get('kind')
        if kind:
            docs = docs.filter(kind=kind)

        expiring = request.query_params.get('expiring')
        if expiring == 'true':
            docs = docs.filter(expires_on__lte=date.today() + timedelta(days=30), expires_on__gte=date.today())

        expired = request.query_params.get('expired')
        if expired == 'true':
            docs = docs.filter(expires_on__lt=date.today())

        return Response(FleetVehicleDocumentSerializer(docs, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetVehicleDocumentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, uploaded_by=request.user)
        return Response(serializer.data, status=201)


class VehicleDocumentDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, doc_id):
        doc = get_object_or_404(
            FleetVehicleDocument.objects.select_related('vehicle', 'document', 'branch', 'uploaded_by'),
            tenant=request.tenant,
            id=doc_id,
        )
        return Response(FleetVehicleDocumentSerializer(doc).data)

    @transaction.atomic
    def patch(self, request, doc_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        doc = get_object_or_404(FleetVehicleDocument.objects.select_for_update(), tenant=request.tenant, id=doc_id)
        serializer = FleetVehicleDocumentSerializer(
            doc, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, doc_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete documents'}, status=403)

        doc = get_object_or_404(FleetVehicleDocument, tenant=request.tenant, id=doc_id)
        doc.delete()
        return Response(status=204)


class VehicleDocumentDownloadView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, doc_id):
        doc = get_object_or_404(
            FleetVehicleDocument.objects.select_related('document'), tenant=request.tenant, id=doc_id
        )

        if not doc.document or not doc.document.file:
            return Response({'error': 'Document file not found'}, status=404)

        from django.http import FileResponse

        return FileResponse(doc.document.file.open(), as_attachment=True, filename=doc.document.filename)


# =============================================================================
# DOCUMENT REMINDERS
# =============================================================================


class DocumentReminderView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        reminders = (
            VehicleDocumentReminder.objects.filter(tenant=request.tenant)
            .select_related('vehicle_document', 'recipient_user')
            .order_by('-scheduled_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            reminders = reminders.filter(status=status_filter)

        vehicle_document_id = request.query_params.get('vehicle_document_id')
        if vehicle_document_id:
            reminders = reminders.filter(vehicle_document_id=vehicle_document_id)

        return Response(VehicleDocumentReminderSerializer(reminders, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = VehicleDocumentReminderSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class DocumentReminderActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, reminder_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        reminder = get_object_or_404(
            VehicleDocumentReminder.objects.select_for_update(), tenant=request.tenant, id=reminder_id
        )

        if action == 'send':
            if reminder.status not in [VehicleDocumentReminder.Status.PENDING, VehicleDocumentReminder.Status.FAILED]:
                return Response({'error': 'Reminder cannot be sent in current state'}, status=409)

            # Simulate sending (replace with actual notification logic)
            reminder.status = VehicleDocumentReminder.Status.SENT
            reminder.sent_at = timezone.now()
            reminder.save(update_fields=['status', 'sent_at'])

        elif action == 'cancel':
            reminder.status = VehicleDocumentReminder.Status.CANCELLED
            reminder.save(update_fields=['status'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(VehicleDocumentReminderSerializer(reminder).data)


# =============================================================================
# DOCUMENT RENEWALS
# =============================================================================


class DocumentRenewalView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        renewals = (
            VehicleDocumentRenewal.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'old_document', 'new_document', 'initiated_by', 'reviewed_by', 'approved_by')
            .order_by('-initiated_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            renewals = renewals.filter(status=status_filter)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            renewals = renewals.filter(vehicle_id=vehicle_id)

        return Response(VehicleDocumentRenewalSerializer(renewals, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = VehicleDocumentRenewalSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, initiated_by=request.user)
        return Response(serializer.data, status=201)


class DocumentRenewalActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, renewal_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        renewal = get_object_or_404(
            VehicleDocumentRenewal.objects.select_for_update(), tenant=request.tenant, id=renewal_id
        )

        status_map = {
            'submit_docs': VehicleDocumentRenewal.Status.DOCUMENTS_SUBMITTED,
            'review': VehicleDocumentRenewal.Status.UNDER_REVIEW,
            'approve': VehicleDocumentRenewal.Status.APPROVED,
            'reject': VehicleDocumentRenewal.Status.REJECTED,
            'issue': VehicleDocumentRenewal.Status.ISSUED,
            'complete': VehicleDocumentRenewal.Status.COMPLETED,
            'cancel': VehicleDocumentRenewal.Status.CANCELLED,
        }

        if action not in status_map:
            return Response({'error': 'Unknown action'}, status=404)

        if action == 'submit_docs':
            if renewal.status != VehicleDocumentRenewal.Status.INITIATED:
                return Response({'error': 'Only initiated renewals can have documents submitted'}, status=409)
            renewal.status = status_map[action]
            renewal.documents_submitted_at = timezone.now()
            renewal.submitted_documents = request.data.get('document_ids', [])

        elif action == 'review':
            if renewal.status != VehicleDocumentRenewal.Status.DOCUMENTS_SUBMITTED:
                return Response({'error': 'Only submitted renewals can be reviewed'}, status=409)
            renewal.status = status_map[action]
            renewal.reviewed_by = request.user
            renewal.reviewed_at = timezone.now()
            renewal.review_notes = request.data.get('notes', '')

        elif action == 'approve':
            if renewal.status != VehicleDocumentRenewal.Status.UNDER_REVIEW:
                return Response({'error': 'Only reviewed renewals can be approved'}, status=409)
            renewal.status = status_map[action]
            renewal.approved_by = request.user
            renewal.approved_at = timezone.now()

        elif action == 'reject':
            if renewal.status not in [
                VehicleDocumentRenewal.Status.UNDER_REVIEW,
                VehicleDocumentRenewal.Status.DOCUMENTS_SUBMITTED,
            ]:
                return Response({'error': 'Only reviewed renewals can be rejected'}, status=409)
            renewal.status = status_map[action]
            renewal.rejection_reason = request.data.get('reason', '')

        elif action == 'issue':
            if renewal.status != VehicleDocumentRenewal.Status.APPROVED:
                return Response({'error': 'Only approved renewals can be issued'}, status=409)
            renewal.status = status_map[action]
            renewal.issued_at = timezone.now()
            renewal.new_document_id = request.data.get('new_document_id')

        elif action == 'complete':
            if renewal.status != VehicleDocumentRenewal.Status.ISSUED:
                return Response({'error': 'Only issued renewals can be completed'}, status=409)
            renewal.status = status_map[action]
            renewal.completed_at = timezone.now()

        elif action == 'cancel':
            if renewal.status in [VehicleDocumentRenewal.Status.COMPLETED, VehicleDocumentRenewal.Status.CANCELLED]:
                return Response({'error': 'Cannot cancel completed or already cancelled renewal'}, status=409)
            renewal.status = status_map[action]

        renewal.save(
            update_fields=[
                'status',
                'documents_submitted_at',
                'submitted_documents',
                'reviewed_by',
                'reviewed_at',
                'review_notes',
                'rejection_reason',
                'approved_by',
                'approved_at',
                'issued_at',
                'completed_at',
                'updated_at',
            ]
        )

        return Response(VehicleDocumentRenewalSerializer(renewal).data)


# =============================================================================
# VEHICLE DOCUMENT COMPLIANCE
# =============================================================================


class VehicleComplianceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        compliance = (
            VehicleDocumentCompliance.objects.filter(tenant=request.tenant)
            .select_related('vehicle')
            .order_by('-last_calculated_at')
        )

        status_filter = request.query_params.get('compliance_status')
        if status_filter:
            compliance = compliance.filter(compliance_status=status_filter)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            compliance = compliance.filter(vehicle_id=vehicle_id)

        return Response(VehicleDocumentComplianceSerializer(compliance, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = VehicleDocumentComplianceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class VehicleComplianceDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, vehicle_id):
        compliance = get_object_or_404(VehicleDocumentCompliance, tenant=request.tenant, vehicle_id=vehicle_id)
        return Response(VehicleDocumentComplianceSerializer(compliance).data)

    @transaction.atomic
    def post(self, request, vehicle_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        from fleet_vehicles.models import FleetVehicle

        vehicle = get_object_or_404(FleetVehicle, tenant=request.tenant, id=vehicle_id)

        compliance, created = VehicleDocumentCompliance.objects.get_or_create(
            tenant=request.tenant, vehicle=vehicle, defaults={}
        )

        # Calculate compliance
        docs = vehicle.documents.select_related('document')
        total_required = 6  # PUC, Insurance, Registration, Permit, Fitness, Tax
        total_valid = docs.filter(expires_on__gte=date.today()).count()
        total_expiring_30 = docs.filter(
            expires_on__gte=date.today(), expires_on__lte=date.today() + timedelta(days=30)
        ).count()
        total_expired = docs.filter(expires_on__lt=date.today()).count()
        total_missing = total_required - docs.count()

        compliance_status = VehicleDocumentCompliance.ComplianceStatus.COMPLIANT
        if total_missing > 0:
            compliance_status = VehicleDocumentCompliance.ComplianceStatus.MISSING
        elif total_expired > 0:
            compliance_status = VehicleDocumentCompliance.ComplianceStatus.EXPIRED
        elif total_expiring_30 > 0:
            compliance_status = VehicleDocumentCompliance.ComplianceStatus.EXPIRING_SOON

        # Get per-document status
        doc_kinds = ['PERMIT', 'FITNESS', 'INSURANCE', 'PUC', 'REGISTRATION', 'TAX']
        for kind in doc_kinds:
            doc = docs.filter(kind=kind).first()
            if doc:
                setattr(compliance, f'{kind.lower()}_status', 'VALID' if doc.expires_on >= date.today() else 'EXPIRED')
                setattr(compliance, f'{kind.lower()}_expiry', doc.expires_on)
            else:
                setattr(compliance, f'{kind.lower()}_status', 'MISSING')
                setattr(compliance, f'{kind.lower()}_expiry', None)

        compliance.compliance_status = compliance_status
        compliance.total_required = total_required
        compliance.total_valid = total_valid
        compliance.total_expiring_30 = total_expiring_30
        compliance.total_expired = total_expired
        compliance.total_missing = total_missing
        compliance.active_renewals = (
            VehicleDocumentRenewal.objects.filter(tenant=request.tenant, vehicle_id=vehicle_id)
            .exclude(status__in=[VehicleDocumentRenewal.Status.COMPLETED, VehicleDocumentRenewal.Status.CANCELLED])
            .count()
        )
        compliance.save()

        return Response(VehicleDocumentComplianceSerializer(compliance).data)


# =============================================================================
# AIS140 DEVICES
# =============================================================================


class AIS140DeviceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        devices = (
            AIS140Device.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'certificate_document', 'installed_by', 'created_by')
            .order_by('-created_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            devices = devices.filter(vehicle_id=vehicle_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            devices = devices.filter(status=status_filter)

        expiring_cert = request.query_params.get('expiring_cert')
        if expiring_cert == 'true':
            devices = devices.filter(
                certificate_expires_at__lte=date.today() + timedelta(days=30), certificate_expires_at__gte=date.today()
            )

        return Response(AIS140DeviceSerializer(devices, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = AIS140DeviceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class AIS140DeviceDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, device_id):
        device = get_object_or_404(
            AIS140Device.objects.select_related('vehicle', 'certificate_document', 'installed_by', 'created_by'),
            tenant=request.tenant,
            id=device_id,
        )
        return Response(AIS140DeviceSerializer(device).data)

    @transaction.atomic
    def patch(self, request, device_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        device = get_object_or_404(AIS140Device.objects.select_for_update(), tenant=request.tenant, id=device_id)
        serializer = AIS140DeviceSerializer(device, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AIS140DeviceHeartbeat(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, device_id):
        device = get_object_or_404(AIS140Device.objects.select_for_update(), tenant=request.tenant, id=device_id)

        device.last_heartbeat_at = timezone.now()
        lat = request.data.get('latitude')
        lon = request.data.get('longitude')
        if lat and lon:
            device.last_location_at = timezone.now()

        # Update status if offline
        if device.status == AIS140Device.Status.INACTIVE:
            device.status = AIS140Device.Status.ACTIVE

        device.save(update_fields=['last_heartbeat_at', 'last_location_at', 'status', 'updated_at'])

        return Response({'status': 'ok', 'last_heartbeat_at': device.last_heartbeat_at})


# =============================================================================
# AIS140 ALERTS
# =============================================================================


class AIS140AlertView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        alerts = (
            AIS140Alert.objects.filter(tenant=request.tenant)
            .select_related('device', 'vehicle', 'trip', 'acknowledged_by', 'resolved_by', 'escalated_to')
            .order_by('-occurred_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            alerts = alerts.filter(status=status_filter)

        alert_type = request.query_params.get('alert_type')
        if alert_type:
            alerts = alerts.filter(alert_type=alert_type)

        severity = request.query_params.get('severity')
        if severity:
            alerts = alerts.filter(severity=severity)

        device_id = request.query_params.get('device_id')
        if device_id:
            alerts = alerts.filter(device_id=device_id)

        return Response(AIS140AlertSerializer(alerts, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = AIS140AlertSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class AIS140AlertActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, alert_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        alert = get_object_or_404(AIS140Alert.objects.select_for_update(), tenant=request.tenant, id=alert_id)

        status_map = {
            'acknowledge': AIS140Alert.Status.ACKNOWLEDGED,
            'investigate': AIS140Alert.Status.INVESTIGATING,
            'resolve': AIS140Alert.Status.RESOLVED,
            'false_alarm': AIS140Alert.Status.FALSE_ALARM,
        }

        if action not in status_map:
            return Response({'error': 'Unknown action'}, status=404)

        alert.status = status_map[action]
        if action in ['acknowledge', 'investigate']:
            alert.acknowledged_by = request.user
            alert.acknowledged_at = timezone.now()
        if action == 'resolve':
            alert.resolved_by = request.user
            alert.resolved_at = timezone.now()
            alert.resolution_notes = request.data.get('notes', '')
            alert.resolution_action = request.data.get('action', '')
        if action == 'false_alarm':
            alert.resolution_notes = request.data.get('notes', '')

        if action in ['resolve', 'false_alarm']:
            alert.escalated = False

        alert.save(
            update_fields=[
                'status',
                'acknowledged_by',
                'acknowledged_at',
                'resolved_by',
                'resolved_at',
                'resolution_notes',
                'resolution_action',
                'escalated',
                'escalated_at',
                'escalated_to',
                'updated_at',
            ]
        )

        return Response(AIS140AlertSerializer(alert).data)


class AIS140AlertEscalateView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, alert_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        alert = get_object_or_404(AIS140Alert.objects.select_for_update(), tenant=request.tenant, id=alert_id)

        alert.escalated = True
        alert.escalated_at = timezone.now()
        alert.escalated_to = request.user
        alert.save(update_fields=['escalated', 'escalated_at', 'escalated_to', 'updated_at'])

        return Response(AIS140AlertSerializer(alert).data)


# =============================================================================
# AIS140 CERTIFICATES
# =============================================================================


class AIS140CertificateView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        certs = (
            AIS140Certificate.objects.filter(tenant=request.tenant)
            .select_related('device', 'certificate_file', 'issued_by', 'verified_by')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            certs = certs.filter(status=status_filter)

        expiring = request.query_params.get('expiring')
        if expiring == 'true':
            certs = certs.filter(expires_at__lte=date.today() + timedelta(days=30), expires_at__gte=date.today())

        return Response(AIS140CertificateSerializer(certs, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = AIS140CertificateSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, issued_by=request.user)
        return Response(serializer.data, status=201)


class AIS140CertificateActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, cert_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        cert = get_object_or_404(AIS140Certificate.objects.select_for_update(), tenant=request.tenant, id=cert_id)

        if action == 'verify':
            if cert.status != AIS140Certificate.Status.PENDING:
                return Response({'error': 'Only pending certificates can be verified'}, status=409)
            cert.status = AIS140Certificate.Status.ACTIVE
            cert.verified_by = request.user
            cert.verified_at = timezone.now()

        elif action == 'renew':
            cert.renewal_initiated = True
            cert.renewal_initiated_at = timezone.now()
            cert.renewal_notes = request.data.get('notes', '')

        elif action == 'revoke':
            cert.status = AIS140Certificate.Status.REVOKED

        else:
            return Response({'error': 'Unknown action'}, status=404)

        cert.save(
            update_fields=[
                'status',
                'renewal_initiated',
                'renewal_initiated_at',
                'renewal_notes',
                'verified_by',
                'verified_at',
                'updated_at',
            ]
        )

        return Response(AIS140CertificateSerializer(cert).data)


# =============================================================================
# AIS140 COMPLIANCE REPORTS
# =============================================================================


class AIS140ComplianceReportView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        reports = (
            AIS140ComplianceReport.objects.filter(tenant=request.tenant)
            .select_related('generated_by', 'reviewed_by', 'report_file')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            reports = reports.filter(status=status_filter)

        report_type = request.query_params.get('report_type')
        if report_type:
            reports = reports.filter(report_type=report_type)

        return Response(AIS140ComplianceReportSerializer(reports, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = AIS140ComplianceReportSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)

        # Generate report number
        count = AIS140ComplianceReport.objects.filter(tenant=request.tenant).count() + 1
        report_number = f'AIS140-{timezone.now().year}-{count:05d}'

        serializer.save(tenant=request.tenant, report_number=report_number, generated_by=request.user)
        return Response(serializer.data, status=201)


class AIS140ComplianceReportActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, report_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        report = get_object_or_404(
            AIS140ComplianceReport.objects.select_for_update(), tenant=request.tenant, id=report_id
        )

        if action == 'generate':
            if report.status != AIS140ComplianceReport.Status.DRAFT:
                return Response({'error': 'Only draft reports can be generated'}, status=409)
            report.status = AIS140ComplianceReport.Status.GENERATED
            report.report_file_id = request.data.get('report_file_id')

        elif action == 'submit':
            if report.status != AIS140ComplianceReport.Status.GENERATED:
                return Response({'error': 'Only generated reports can be submitted'}, status=409)
            report.status = AIS140ComplianceReport.Status.SUBMITTED
            report.submitted_at = timezone.now()
            report.authority_reference = request.data.get('authority_reference', '')

        elif action == 'accept':
            if report.status != AIS140ComplianceReport.Status.SUBMITTED:
                return Response({'error': 'Only submitted reports can be accepted'}, status=409)
            report.status = AIS140ComplianceReport.Status.ACCEPTED
            report.reviewed_by = request.user
            report.reviewed_at = timezone.now()

        elif action == 'reject':
            if report.status != AIS140ComplianceReport.Status.SUBMITTED:
                return Response({'error': 'Only submitted reports can be rejected'}, status=409)
            report.status = AIS140ComplianceReport.Status.REJECTED
            report.reviewed_by = request.user
            report.reviewed_at = timezone.now()

        else:
            return Response({'error': 'Unknown action'}, status=404)

        report.save(
            update_fields=[
                'status',
                'submitted_at',
                'authority_reference',
                'report_file_id',
                'reviewed_by',
                'reviewed_at',
                'updated_at',
            ]
        )

        return Response(AIS140ComplianceReportSerializer(report).data)


class ComplianceAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate compliance analytics"""
        from fleet_vehicles.models import FleetVehicle

        total_vehicles = FleetVehicle.objects.filter(tenant=request.tenant).count()

        # Document compliance
        compliance_records = VehicleDocumentCompliance.objects.filter(tenant=request.tenant)
        fully_compliant = compliance_records.filter(
            compliance_status=VehicleDocumentCompliance.ComplianceStatus.COMPLIANT
        ).count()
        expiring_soon = compliance_records.filter(
            compliance_status=VehicleDocumentCompliance.ComplianceStatus.EXPIRING_SOON
        ).count()
        expired = compliance_records.filter(
            compliance_status=VehicleDocumentCompliance.ComplianceStatus.EXPIRED
        ).count()
        missing = compliance_records.filter(
            compliance_status=VehicleDocumentCompliance.ComplianceStatus.MISSING
        ).count()
        pending_renewal = compliance_records.filter(
            compliance_status=VehicleDocumentCompliance.ComplianceStatus.PENDING_RENEWAL
        ).count()

        # Expiring documents
        expiring_docs = FleetVehicleDocument.objects.filter(
            tenant=request.tenant, expires_on__lte=date.today() + timedelta(days=30), expires_on__gte=date.today()
        ).count()
        expired_docs = FleetVehicleDocument.objects.filter(tenant=request.tenant, expires_on__lt=date.today()).count()

        # AIS140
        ais140_devices = AIS140Device.objects.filter(tenant=request.tenant)
        active_devices = ais140_devices.filter(status=AIS140Device.Status.ACTIVE).count()
        non_compliant_devices = ais140_devices.filter(status=AIS140Device.Status.NON_COMPLIANT).count()
        expiring_certs = ais140_devices.filter(
            certificate_expires_at__lte=date.today() + timedelta(days=30), certificate_expires_at__gte=date.today()
        ).count()

        # Alerts
        open_alerts = (
            AIS140Alert.objects.filter(tenant=request.tenant)
            .exclude(
                status__in=[AIS140Alert.Status.RESOLVED, AIS140Alert.Status.FALSE_ALARM, AIS140Alert.Status.CLOSED]
            )
            .count()
        )
        critical_alerts = (
            AIS140Alert.objects.filter(tenant=request.tenant, severity=AIS140Alert.Severity.CRITICAL)
            .exclude(status__in=[AIS140Alert.Status.RESOLVED, AIS140Alert.Status.FALSE_ALARM])
            .count()
        )

        # Renewals
        active_renewals = (
            VehicleDocumentRenewal.objects.filter(tenant=request.tenant)
            .exclude(status__in=[VehicleDocumentRenewal.Status.COMPLETED, VehicleDocumentRenewal.Status.CANCELLED])
            .count()
        )

        return Response(
            {
                'total_vehicles': total_vehicles,
                'document_compliance': {
                    'fully_compliant': fully_compliant,
                    'expiring_soon': expiring_soon,
                    'expired': expired,
                    'missing': missing,
                    'pending_renewal': pending_renewal,
                },
                'expiring_documents_30_days': expiring_docs,
                'expired_documents': expired_docs,
                'ais140': {
                    'total_devices': ais140_devices.count(),
                    'active_devices': active_devices,
                    'non_compliant_devices': non_compliant_devices,
                    'expiring_certificates': expiring_certs,
                },
                'open_alerts': open_alerts,
                'critical_alerts': critical_alerts,
                'active_renewals': active_renewals,
            }
        )
