from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    FleetVehicle,
    FleetVehicleDocument,
    VehicleDocumentCompliance,
    VehicleDocumentReminder,
    VehicleDocumentRenewal,
)

# =============================================================================
# DOCUMENT LIFECYCLE APIs
# =============================================================================


class VehicleDocumentReminderListCreate(APIView):
    """GET/POST /api/v1/fleet/document-reminders — List and create document reminders."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        reminders = VehicleDocumentReminder.objects.filter(tenant=request.tenant).select_related(
            'vehicle_document__vehicle', 'recipient_user'
        )

        status = request.query_params.get('status')
        reminder_type = request.query_params.get('reminder_type')
        vehicle_id = request.query_params.get('vehicle_id')

        if status:
            reminders = reminders.filter(status=status)
        if reminder_type:
            reminders = reminders.filter(reminder_type=reminder_type)
        if vehicle_id:
            reminders = reminders.filter(vehicle_document__vehicle_id=vehicle_id)

        reminders = reminders.order_by('scheduled_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = reminders.count()
        items = reminders[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'vehicle_document_id': str(r.vehicle_document_id),
                    'vehicle_reg': r.vehicle_document.vehicle.registration_number
                    if r.vehicle_document and r.vehicle_document.vehicle
                    else None,
                    'document_kind': r.vehicle_document.kind if r.vehicle_document else None,
                    'reminder_type': r.reminder_type,
                    'channel': r.channel,
                    'recipient_user': r.recipient_user.email if r.recipient_user else None,
                    'scheduled_at': r.scheduled_at.isoformat() if r.scheduled_at else None,
                    'status': r.status,
                    'sent_at': r.sent_at.isoformat() if r.sent_at else None,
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
            raise PermissionDenied('Only fleet managers or finance can create reminders.')

        document_id = request.data.get('vehicle_document_id')
        if not document_id:
            raise ValidationError({'vehicle_document_id': 'Vehicle document is required.'})

        document = get_object_or_404(FleetVehicleDocument.objects.filter(tenant=request.tenant), id=document_id)

        reminder = VehicleDocumentReminder.objects.create(
            tenant=request.tenant,
            vehicle_document=document,
            reminder_type=request.data.get('reminder_type', 'EXPIRY_30'),
            channel=request.data.get('channel', 'IN_APP'),
            recipient_user_id=request.data.get('recipient_user_id') or None,
            scheduled_at=request.data.get('scheduled_at', timezone.now() + timezone.timedelta(days=30)),
        )

        return Response({'id': str(reminder.id), 'message': 'Reminder created successfully'}, status=201)


class VehicleDocumentReminderDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/document-reminders/<reminder_id> — Manage document reminder."""

    permission_classes = [HasTenantMembership]

    def get(self, request, reminder_id):
        reminder = get_object_or_404(
            VehicleDocumentReminder.objects.select_related('vehicle_document__vehicle', 'recipient_user').filter(
                tenant=request.tenant
            ),
            id=reminder_id,
        )
        return Response(
            {
                'id': str(reminder.id),
                'vehicle_document_id': str(reminder.vehicle_document_id),
                'vehicle_reg': reminder.vehicle_document.vehicle.registration_number
                if reminder.vehicle_document and reminder.vehicle_document.vehicle
                else None,
                'document_kind': reminder.vehicle_document.kind if reminder.vehicle_document else None,
                'reminder_type': reminder.reminder_type,
                'channel': reminder.channel,
                'recipient_user': reminder.recipient_user.email if reminder.recipient_user else None,
                'scheduled_at': reminder.scheduled_at.isoformat() if reminder.scheduled_at else None,
                'status': reminder.status,
                'sent_at': reminder.sent_at.isoformat() if reminder.sent_at else None,
            }
        )

    def put(self, request, reminder_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update reminders.')

        reminder = get_object_or_404(VehicleDocumentReminder.objects.filter(tenant=request.tenant), id=reminder_id)

        action = request.data.get('action')
        if action == 'send':
            # In production, send via email/SMS/WhatsApp
            reminder.status = VehicleDocumentReminder.Status.SENT
            reminder.sent_at = timezone.now()
            reminder.save(update_fields=['status', 'sent_at', 'updated_at'])

        elif action == 'cancel':
            reminder.status = VehicleDocumentReminder.Status.CANCELLED
            reminder.save(update_fields=['status', 'updated_at'])

        else:
            reminder.reminder_type = request.data.get('reminder_type', reminder.reminder_type)
            reminder.channel = request.data.get('channel', reminder.channel)
            reminder.scheduled_at = request.data.get('scheduled_at', reminder.scheduled_at)
            reminder.recipient_user_id = request.data.get('recipient_user_id') or reminder.recipient_user_id
            reminder.save()

        return Response({'message': 'Reminder updated successfully'})

    def delete(self, request, reminder_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete reminders.')

        reminder = get_object_or_404(VehicleDocumentReminder.objects.filter(tenant=request.tenant), id=reminder_id)
        reminder.delete()
        return Response({'message': 'Reminder deleted successfully'})


class VehicleDocumentRenewalListCreate(APIView):
    """GET/POST /api/v1/fleet/document-renewals — List and create document renewals."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        renewals = VehicleDocumentRenewal.objects.filter(tenant=request.tenant).select_related(
            'vehicle', 'old_document', 'new_document', 'initiated_by', 'approved_by'
        )

        vehicle_id = request.query_params.get('vehicle_id')
        document_type = request.query_params.get('document_type')
        status = request.query_params.get('status')

        if vehicle_id:
            renewals = renewals.filter(vehicle_id=vehicle_id)
        if document_type:
            renewals = renewals.filter(document_type=document_type)
        if status:
            renewals = renewals.filter(status=status)

        renewals = renewals.order_by('-initiated_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = renewals.count()
        items = renewals[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'vehicle_id': str(r.vehicle_id),
                    'vehicle_reg': r.vehicle.registration_number if r.vehicle else None,
                    'document_type': r.document_type,
                    'status': r.status,
                    'initiated_by': r.initiated_by.email if r.initiated_by else None,
                    'initiated_at': r.initiated_at.isoformat() if r.initiated_at else None,
                    'documents_submitted_at': r.documents_submitted_at.isoformat()
                    if r.documents_submitted_at
                    else None,
                    'reviewed_at': r.reviewed_at.isoformat() if r.reviewed_at else None,
                    'approved_at': r.approved_at.isoformat() if r.approved_at else None,
                    'new_document_id': str(r.new_document_id) if r.new_document_id else None,
                    'renewal_cost': str(r.renewal_cost),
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
            raise PermissionDenied('Only fleet managers or finance can create renewals.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        document_type = request.data.get('document_type')
        if not document_type:
            raise ValidationError({'document_type': 'Document type is required.'})

        old_document_id = request.data.get('old_document_id')
        if old_document_id:
            old_document = get_object_or_404(
                FleetVehicleDocument.objects.filter(tenant=request.tenant), id=old_document_id
            )
        else:
            old_document = None

        renewal = VehicleDocumentRenewal.objects.create(
            tenant=request.tenant,
            vehicle=vehicle,
            document_type=document_type,
            old_document=old_document,
            status=VehicleDocumentRenewal.Status.INITIATED,
            initiated_by=request.user,
            renewal_cost=Decimal(str(request.data.get('renewal_cost', '0'))),
            cost_breakdown=request.data.get('cost_breakdown', {}),
            notes=request.data.get('notes', '').strip(),
        )

        # Create initial reminders
        self._create_renewal_reminders(renewal)

        return Response({'id': str(renewal.id), 'message': 'Renewal initiated successfully'}, status=201)

    def _create_renewal_reminders(self, renewal):
        """Create standard reminders for renewal workflow."""
        now = timezone.now()
        VehicleDocumentReminder.objects.create(
            tenant=renewal.tenant,
            vehicle_document=renewal.old_document,
            reminder_type=VehicleDocumentReminder.ReminderType.RENEWAL_DUE,
            channel=VehicleDocumentReminder.Channel.IN_APP,
            recipient_user=renewal.initiated_by,
            scheduled_at=now + timezone.timedelta(days=1),
        )


class VehicleDocumentRenewalDetail(APIView):
    """GET/PUT /api/v1/fleet/document-renewals/<renewal_id> — Manage document renewal."""

    permission_classes = [HasTenantMembership]

    def get(self, request, renewal_id):
        renewal = get_object_or_404(
            VehicleDocumentRenewal.objects.select_related(
                'vehicle', 'old_document', 'new_document', 'initiated_by', 'approved_by', 'reviewed_by'
            ).filter(tenant=request.tenant),
            id=renewal_id,
        )
        return Response(
            {
                'id': str(renewal.id),
                'vehicle_id': str(renewal.vehicle_id),
                'vehicle_reg': renewal.vehicle.registration_number if renewal.vehicle else None,
                'document_type': renewal.document_type,
                'old_document_id': str(renewal.old_document_id) if renewal.old_document_id else None,
                'status': renewal.status,
                'initiated_by': renewal.initiated_by.email if renewal.initiated_by else None,
                'initiated_at': renewal.initiated_at.isoformat() if renewal.initiated_at else None,
                'documents_submitted_at': renewal.documents_submitted_at.isoformat()
                if renewal.documents_submitted_at
                else None,
                'reviewed_at': renewal.reviewed_at.isoformat() if renewal.reviewed_at else None,
                'approved_at': renewal.approved_at.isoformat() if renewal.approved_at else None,
                'new_document_id': str(renewal.new_document_id) if renewal.new_document_id else None,
                'renewal_cost': str(renewal.renewal_cost),
                'cost_breakdown': renewal.cost_breakdown,
            }
        )

    def put(self, request, renewal_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update renewals.')

        renewal = get_object_or_404(VehicleDocumentRenewal.objects.filter(tenant=request.tenant), id=renewal_id)

        action = request.data.get('action')
        if action == 'submit_documents':
            if renewal.status != VehicleDocumentRenewal.Status.INITIATED:
                raise ValidationError({'error': 'Only initiated renewals can have documents submitted.'})
            renewal.status = VehicleDocumentRenewal.Status.DOCUMENTS_SUBMITTED
            renewal.documents_submitted_at = timezone.now()
            renewal.submitted_documents = request.data.get('submitted_documents', [])
            renewal.save(update_fields=['status', 'documents_submitted_at', 'submitted_documents', 'updated_at'])

        elif action == 'review':
            if renewal.status not in [
                VehicleDocumentRenewal.Status.DOCUMENTS_SUBMITTED,
                VehicleDocumentRenewal.Status.UNDER_REVIEW,
            ]:
                raise ValidationError({'error': 'Documents must be submitted first.'})
            renewal.status = VehicleDocumentRenewal.Status.UNDER_REVIEW
            renewal.reviewed_by = request.user
            renewal.reviewed_at = timezone.now()
            renewal.review_notes = request.data.get('review_notes', '').strip()
            renewal.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'review_notes', 'updated_at'])

        elif action == 'approve':
            if renewal.status != VehicleDocumentRenewal.Status.UNDER_REVIEW:
                raise ValidationError({'error': 'Renewal must be under review to approve.'})
            renewal.status = VehicleDocumentRenewal.Status.APPROVED
            renewal.approved_by = request.user
            renewal.approved_at = timezone.now()
            renewal.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

        elif action == 'reject':
            if renewal.status not in [
                VehicleDocumentRenewal.Status.DOCUMENTS_SUBMITTED,
                VehicleDocumentRenewal.Status.UNDER_REVIEW,
            ]:
                raise ValidationError({'error': 'Only submitted/under review renewals can be rejected.'})
            renewal.status = VehicleDocumentRenewal.Status.REJECTED
            renewal.rejection_reason = request.data.get('rejection_reason', '').strip()
            renewal.reviewed_by = request.user
            renewal.reviewed_at = timezone.now()
            renewal.save(update_fields=['status', 'rejection_reason', 'reviewed_by', 'reviewed_at', 'updated_at'])

        elif action == 'issue_document':
            if renewal.status != VehicleDocumentRenewal.Status.APPROVED:
                raise ValidationError({'error': 'Renewal must be approved before issuing document.'})

            new_doc_id = request.data.get('new_document_id')
            if not new_doc_id:
                raise ValidationError({'new_document_id': 'New document ID is required.'})

            new_document = get_object_or_404(FleetVehicleDocument.objects.filter(tenant=request.tenant), id=new_doc_id)
            renewal.new_document = new_document
            renewal.status = VehicleDocumentRenewal.Status.ISSUED
            renewal.issued_at = timezone.now()
            renewal.save(update_fields=['status', 'new_document', 'issued_at', 'updated_at'])

            # Update old document
            if renewal.old_document:
                renewal.old_document.expires_on = renewal.new_document.expires_on
                renewal.old_document.save(update_fields=['expires_on', 'updated_at'])

        elif action == 'complete':
            if renewal.status != VehicleDocumentRenewal.Status.ISSUED:
                raise ValidationError({'error': 'Document must be issued before completion.'})
            renewal.status = VehicleDocumentRenewal.Status.COMPLETED
            renewal.completed_at = timezone.now()
            renewal.save(update_fields=['status', 'completed_at', 'updated_at'])

        elif action == 'cancel':
            renewal.status = VehicleDocumentRenewal.Status.CANCELLED
            renewal.save(update_fields=['status', 'updated_at'])

        else:
            # Regular update
            renewal.renewal_cost = Decimal(str(request.data.get('renewal_cost', renewal.renewal_cost)))
            renewal.cost_breakdown = request.data.get('cost_breakdown', renewal.cost_breakdown)
            renewal.notes = request.data.get('notes', renewal.notes)
            renewal.save()

        return Response({'message': 'Renewal updated successfully'})

    def delete(self, request, renewal_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can delete renewals.')

        renewal = get_object_or_404(VehicleDocumentRenewal.objects.filter(tenant=request.tenant), id=renewal_id)
        if renewal.status not in [VehicleDocumentRenewal.Status.INITIATED, VehicleDocumentRenewal.Status.CANCELLED]:
            raise ValidationError({'error': 'Cannot delete renewal that has progressed beyond initiation.'})
        renewal.delete()
        return Response({'message': 'Renewal deleted successfully'})


class VehicleDocumentComplianceList(APIView):
    """GET /api/v1/fleet/document-compliance — List vehicle document compliance status."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        compliance = VehicleDocumentCompliance.objects.filter(tenant=request.tenant).select_related('vehicle')

        status = request.query_params.get('status')
        vehicle_id = request.query_params.get('vehicle_id')

        if status:
            compliance = compliance.filter(compliance_status=status)
        if vehicle_id:
            compliance = compliance.filter(vehicle_id=vehicle_id)

        compliance = compliance.order_by('compliance_status', 'vehicle__registration_number')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = compliance.count()
        items = compliance[start:end]

        results = []
        for c in items:
            results.append(
                {
                    'id': str(c.id),
                    'vehicle_id': str(c.vehicle_id),
                    'vehicle_reg': c.vehicle.registration_number if c.vehicle else None,
                    'compliance_status': c.compliance_status,
                    'total_required': c.total_required,
                    'total_valid': c.total_valid,
                    'total_expiring_30': c.total_expiring_30,
                    'total_expired': c.total_expired,
                    'total_missing': c.total_missing,
                    'permit_status': c.permit_status,
                    'permit_expiry': str(c.permit_expiry) if c.permit_expiry else None,
                    'fitness_status': c.fitness_status,
                    'fitness_expiry': str(c.fitness_expiry) if c.fitness_expiry else None,
                    'insurance_status': c.insurance_status,
                    'insurance_expiry': str(c.insurance_expiry) if c.insurance_expiry else None,
                    'puc_status': c.puc_status,
                    'puc_expiry': str(c.puc_expiry) if c.puc_expiry else None,
                    'registration_status': c.registration_status,
                    'registration_expiry': str(c.registration_expiry) if c.registration_expiry else None,
                    'tax_status': c.tax_status,
                    'tax_expiry': str(c.tax_expiry) if c.tax_expiry else None,
                    'active_renewals': c.active_renewals,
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


class VehicleDocumentComplianceDetail(APIView):
    """GET /api/v1/fleet/document-compliance/<vehicle_id> — Get vehicle document compliance."""

    permission_classes = [HasTenantMembership]

    def get(self, request, vehicle_id):
        compliance = get_object_or_404(
            VehicleDocumentCompliance.objects.select_related('vehicle').filter(tenant=request.tenant),
            vehicle_id=vehicle_id,
        )
        return Response(
            {
                'id': str(compliance.id),
                'vehicle_id': str(compliance.vehicle_id),
                'vehicle_reg': compliance.vehicle.registration_number if compliance.vehicle else None,
                'compliance_status': compliance.compliance_status,
                'total_required': compliance.total_required,
                'total_valid': compliance.total_valid,
                'total_expiring_30': compliance.total_expiring_30,
                'total_expired': compliance.total_expired,
                'total_missing': compliance.total_missing,
                'permit_status': compliance.permit_status,
                'permit_expiry': str(compliance.permit_expiry) if compliance.permit_expiry else None,
                'fitness_status': compliance.fitness_status,
                'fitness_expiry': str(compliance.fitness_expiry) if compliance.fitness_expiry else None,
                'insurance_status': compliance.insurance_status,
                'insurance_expiry': str(compliance.insurance_expiry) if compliance.insurance_expiry else None,
                'puc_status': compliance.puc_status,
                'puc_expiry': str(compliance.puc_expiry) if compliance.puc_expiry else None,
                'registration_status': compliance.registration_status,
                'registration_expiry': str(compliance.registration_expiry) if compliance.registration_expiry else None,
                'tax_status': compliance.tax_status,
                'tax_expiry': str(compliance.tax_expiry) if compliance.tax_expiry else None,
                'active_renewals': compliance.active_renewals,
                'last_calculated_at': compliance.last_calculated_at.isoformat(),
            }
        )


class DocumentLifecycleDashboard(APIView):
    """GET /api/v1/fleet/document-lifecycle/dashboard — Document lifecycle dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Document expiry stats
        now = timezone.localdate()
        in_30 = now + timezone.timedelta(days=30)
        in_60 = now + timezone.timedelta(days=60)
        in_90 = now + timezone.timedelta(days=90)

        docs = FleetVehicleDocument.objects.filter(tenant=request.tenant)
        total_docs = docs.count()
        expired = docs.filter(expires_on__lt=now).count()
        expiring_30 = docs.filter(expires_on__gte=now, expires_on__lte=in_30).count()
        expiring_60 = docs.filter(expires_on__gt=in_30, expires_on__lte=in_60).count()
        expiring_90 = docs.filter(expires_on__gt=in_60, expires_on__lte=in_90).count()
        no_expiry = docs.filter(expires_on__isnull=True).count()

        # By type
        by_type = {}
        for kind in FleetVehicleDocument.Kind.choices:
            kind_docs = docs.filter(kind=kind[0])
            by_type[kind[0]] = {
                'total': kind_docs.count(),
                'expired': kind_docs.filter(expires_on__lt=now).count(),
                'expiring_30': kind_docs.filter(expires_on__gte=now, expires_on__lte=in_30).count(),
            }

        # Renewal stats
        renewals = VehicleDocumentRenewal.objects.filter(tenant=request.tenant)
        pending_renewals = renewals.filter(
            status__in=[
                VehicleDocumentRenewal.Status.INITIATED,
                VehicleDocumentRenewal.Status.DOCUMENTS_SUBMITTED,
                VehicleDocumentRenewal.Status.UNDER_REVIEW,
            ]
        ).count()
        approved_renewals = renewals.filter(status=VehicleDocumentRenewal.Status.APPROVED).count()
        completed_renewals = renewals.filter(status=VehicleDocumentRenewal.Status.COMPLETED).count()

        # Compliance
        compliance = VehicleDocumentCompliance.objects.filter(tenant=request.tenant)
        compliant = compliance.filter(compliance_status=VehicleDocumentCompliance.ComplianceStatus.COMPLIANT).count()
        expiring_soon = compliance.filter(
            compliance_status=VehicleDocumentCompliance.ComplianceStatus.EXPIRING_SOON
        ).count()
        expired = compliance.filter(compliance_status=VehicleDocumentCompliance.ComplianceStatus.EXPIRED).count()
        missing = compliance.filter(compliance_status=VehicleDocumentCompliance.ComplianceStatus.MISSING).count()

        # Reminders
        reminders_pending = VehicleDocumentReminder.objects.filter(
            tenant=request.tenant, status=VehicleDocumentReminder.Status.PENDING
        ).count()
        reminders_overdue = VehicleDocumentReminder.objects.filter(
            tenant=request.tenant,
            status=VehicleDocumentReminder.Status.PENDING,
            scheduled_at__lt=timezone.now(),
        ).count()

        return Response(
            {
                'documents': {
                    'total': total_docs,
                    'expired': expired,
                    'expiring_30': expiring_30,
                    'expiring_60': expiring_60,
                    'expiring_90': expiring_90,
                    'no_expiry': no_expiry,
                    'by_type': by_type,
                },
                'renewals': {
                    'pending': pending_renewals,
                    'approved': approved_renewals,
                    'completed': completed_renewals,
                },
                'compliance': {
                    'compliant': compliant,
                    'expiring_soon': expiring_soon,
                    'expired': expired,
                    'missing': missing,
                },
                'reminders': {
                    'pending': reminders_pending,
                    'overdue': reminders_overdue,
                },
            }
        )
