from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from tenants.models import Branch

from .models import (
    ClaimDocument,
    ClaimSettlement,
    InsuranceBroker,
    InsuranceClaim,
    InsurancePolicy,
    InsurancePremiumPayment,
    InsuranceRenewal,
)
from .serializers import (
    ClaimDocumentSerializer,
    ClaimSettlementSerializer,
    InsuranceBrokerSerializer,
    InsuranceClaimSerializer,
    InsurancePolicySerializer,
    InsurancePremiumPaymentSerializer,
    InsuranceRenewalSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# INSURANCE POLICIES
# =============================================================================


class InsurancePolicyCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        policies = (
            InsurancePolicy.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'driver')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            policies = policies.filter(status=status_filter)

        policy_type = request.query_params.get('policy_type')
        if policy_type:
            policies = policies.filter(policy_type=policy_type)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            policies = policies.filter(vehicle_id=vehicle_id)

        renewal_due = request.query_params.get('renewal_due')
        if renewal_due == 'true':
            policies = [p for p in policies if p.is_renewal_due()]

        return Response(InsurancePolicySerializer(policies, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = InsurancePolicySerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class InsurancePolicyDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, policy_id):
        policy = get_object_or_404(
            InsurancePolicy.objects.select_related('vehicle', 'driver'), tenant=request.tenant, id=policy_id
        )
        return Response(InsurancePolicySerializer(policy).data)

    @transaction.atomic
    def patch(self, request, policy_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        policy = get_object_or_404(InsurancePolicy.objects.select_for_update(), tenant=request.tenant, id=policy_id)
        serializer = InsurancePolicySerializer(
            policy, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class InsurancePolicyActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, policy_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        policy = get_object_or_404(InsurancePolicy.objects.select_for_update(), tenant=request.tenant, id=policy_id)

        if action == 'cancel':
            if policy.status in [InsurancePolicy.Status.CANCELLED, InsurancePolicy.Status.EXPIRED]:
                return Response({'error': 'Policy already cancelled or expired'}, status=409)
            policy.status = InsurancePolicy.Status.CANCELLED
            policy.cancellation_reason = request.data.get('reason', '')
            policy.cancelled_at = timezone.now()
            policy.cancelled_by = request.user
            policy.save(update_fields=['status', 'cancellation_reason', 'cancelled_at', 'cancelled_by', 'updated_at'])

        elif action == 'renew':
            if policy.status not in [
                InsurancePolicy.Status.ACTIVE,
                InsurancePolicy.Status.EXPIRED,
                InsurancePolicy.Status.LAPSED,
            ]:
                return Response({'error': 'Policy cannot be renewed in current state'}, status=409)
            # Create renewal record
            InsuranceRenewal.objects.create(
                tenant=request.tenant,
                policy=policy,
                renewal_number=f'REN-{timezone.now().year}-{InsuranceRenewal.objects.filter(tenant=request.tenant).count() + 1:05d}',
                renewal_due_date=policy.end_date,
                status=InsuranceRenewal.Status.PENDING,
                created_by=request.user,
            )
            policy.status = InsurancePolicy.Status.PENDING_RENEWAL
            policy.save(update_fields=['status', 'updated_at'])

        elif action == 'lapse':
            policy.status = InsurancePolicy.Status.LAPSED
            policy.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(InsurancePolicySerializer(policy).data)


# =============================================================================
# INSURANCE CLAIMS
# =============================================================================


class InsuranceClaimCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        claims = (
            InsuranceClaim.objects.filter(tenant=request.tenant)
            .select_related('policy', 'vehicle', 'driver', 'trip')
            .order_by('-intimated_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            claims = claims.filter(status=status_filter)

        claim_type = request.query_params.get('claim_type')
        if claim_type:
            claims = claims.filter(claim_type=claim_type)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            claims = claims.filter(vehicle_id=vehicle_id)

        return Response(InsuranceClaimSerializer(claims, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = InsuranceClaimSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class InsuranceClaimDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, claim_id):
        claim = get_object_or_404(
            InsuranceClaim.objects.select_related('policy', 'vehicle', 'driver', 'trip'),
            tenant=request.tenant,
            id=claim_id,
        )
        return Response(InsuranceClaimSerializer(claim).data)

    @transaction.atomic
    def patch(self, request, claim_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        claim = get_object_or_404(InsuranceClaim.objects.select_for_update(), tenant=request.tenant, id=claim_id)
        serializer = InsuranceClaimSerializer(
            claim, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class InsuranceClaimActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, claim_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        claim = get_object_or_404(InsuranceClaim.objects.select_for_update(), tenant=request.tenant, id=claim_id)

        status_map = {
            'register': InsuranceClaim.Status.REGISTERED,
            'submit_docs': InsuranceClaim.Status.DOCUMENTS_PENDING,
            'survey': InsuranceClaim.Status.UNDER_SURVEY,
            'survey_complete': InsuranceClaim.Status.SURVEY_COMPLETED,
            'approve': InsuranceClaim.Status.APPROVED,
            'reject': InsuranceClaim.Status.REJECTED,
            'settle': InsuranceClaim.Status.SETTLED,
            'close': InsuranceClaim.Status.CLOSED,
            'reopen': InsuranceClaim.Status.REOPENED,
        }

        if action not in status_map:
            return Response({'error': 'Unknown action'}, status=404)

        claim.status = status_map[action]
        if action == 'register':
            claim.registered_at = timezone.now()
        elif action == 'survey_complete':
            claim.survey_completed_at = timezone.now()
            claim.survey_report_id = request.data.get('survey_report_id')
            claim.survey_remarks = request.data.get('survey_remarks', '')
        elif action == 'approve':
            claim.approved_at = timezone.now()
            claim.approved_amount = request.data.get('approved_amount')
            claim.settlement_mode = request.data.get('settlement_mode', '')
        elif action == 'reject':
            claim.settled_amount = Decimal('0.00')
        elif action == 'settle':
            claim.settled_at = timezone.now()
            claim.settled_amount = request.data.get('settled_amount')
        elif action == 'close':
            claim.closed_at = timezone.now()
        elif action == 'reopen':
            claim.status = InsuranceClaim.Status.REOPENED

        claim.save(
            update_fields=[
                'status',
                'registered_at',
                'survey_completed_at',
                'survey_report_id',
                'survey_remarks',
                'approved_at',
                'approved_amount',
                'settled_amount',
                'settled_at',
                'closed_at',
                'updated_at',
            ]
        )

        return Response(InsuranceClaimSerializer(claim).data)


class ClaimDocumentView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, claim_id):
        docs = (
            ClaimDocument.objects.filter(tenant=request.tenant, claim_id=claim_id)
            .select_related('document', 'uploaded_by')
            .order_by('document_type')
        )
        return Response(ClaimDocumentSerializer(docs, many=True).data)

    @transaction.atomic
    def post(self, request, claim_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        claim = get_object_or_404(InsuranceClaim, tenant=request.tenant, id=claim_id)
        serializer = ClaimDocumentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, claim=claim, uploaded_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# CLAIM SETTLEMENTS
# =============================================================================


class ClaimSettlementView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        settlements = (
            ClaimSettlement.objects.filter(tenant=request.tenant)
            .select_related('claim', 'approved_by', 'paid_by')
            .order_by('-created_at')
        )

        claim_id = request.query_params.get('claim_id')
        if claim_id:
            settlements = settlements.filter(claim_id=claim_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            settlements = settlements.filter(status=status_filter)

        return Response(ClaimSettlementSerializer(settlements, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ClaimSettlementSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class ClaimSettlementActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, settlement_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        settlement = get_object_or_404(
            ClaimSettlement.objects.select_for_update(), tenant=request.tenant, id=settlement_id
        )

        if action == 'approve':
            if settlement.status != ClaimSettlement.Status.PENDING:
                return Response({'error': 'Only pending settlements can be approved'}, status=409)
            settlement.status = ClaimSettlement.Status.APPROVED
            settlement.approved_by = request.user
            settlement.approved_at = timezone.now()
            settlement.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

        elif action == 'process':
            if settlement.status != ClaimSettlement.Status.APPROVED:
                return Response({'error': 'Only approved settlements can be processed'}, status=409)
            settlement.status = ClaimSettlement.Status.PROCESSING
            settlement.save(update_fields=['status', 'updated_at'])

        elif action == 'pay':
            if settlement.status not in [ClaimSettlement.Status.APPROVED, ClaimSettlement.Status.PROCESSING]:
                return Response({'error': 'Settlement cannot be paid in current state'}, status=409)
            settlement.status = ClaimSettlement.Status.PAID
            settlement.paid_at = timezone.now()
            settlement.paid_by = request.user
            settlement.payment_reference = request.data.get('payment_reference', '')
            settlement.utr_number = request.data.get('utr_number', '')
            settlement.bank_account = request.data.get('bank_account', '')
            settlement.save(
                update_fields=[
                    'status',
                    'paid_at',
                    'paid_by',
                    'payment_reference',
                    'utr_number',
                    'bank_account',
                    'updated_at',
                ]
            )

        elif action == 'fail':
            settlement.status = ClaimSettlement.Status.FAILED
            settlement.save(update_fields=['status', 'updated_at'])

        elif action == 'reverse':
            if settlement.status != ClaimSettlement.Status.PAID:
                return Response({'error': 'Only paid settlements can be reversed'}, status=409)
            settlement.status = ClaimSettlement.Status.REVERSED
            settlement.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(ClaimSettlementSerializer(settlement).data)


# =============================================================================
# PREMIUM PAYMENTS
# =============================================================================


class PremiumPaymentView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        payments = (
            InsurancePremiumPayment.objects.filter(tenant=request.tenant)
            .select_related('policy', 'paid_by')
            .order_by('-due_date')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            payments = payments.filter(status=status_filter)

        policy_id = request.query_params.get('policy_id')
        if policy_id:
            payments = payments.filter(policy_id=policy_id)

        overdue = request.query_params.get('overdue')
        if overdue == 'true':
            payments = payments.filter(status=InsurancePremiumPayment.Status.OVERDUE, due_date__lt=date.today())

        return Response(InsurancePremiumPaymentSerializer(payments, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = InsurancePremiumPaymentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class PremiumPaymentActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, payment_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        payment = get_object_or_404(
            InsurancePremiumPayment.objects.select_for_update(), tenant=request.tenant, id=payment_id
        )

        if action == 'pay':
            if payment.status not in [
                InsurancePremiumPayment.Status.PENDING,
                InsurancePremiumPayment.Status.OVERDUE,
                InsurancePremiumPayment.Status.PARTIAL,
            ]:
                return Response({'error': 'Payment cannot be paid in current state'}, status=409)

            payment.status = InsurancePremiumPayment.Status.PAID
            payment.paid_at = timezone.now()
            payment.paid_by = request.user
            payment.payment_reference = request.data.get('payment_reference', '')
            payment.utr_number = request.data.get('utr_number', '')
            payment.payment_mode = request.data.get('payment_mode', 'BANK')
            payment.amount_paid = request.data.get('amount_paid', payment.amount_due)
            payment.save(
                update_fields=[
                    'status',
                    'paid_at',
                    'paid_by',
                    'payment_reference',
                    'utr_number',
                    'payment_mode',
                    'amount_paid',
                    'updated_at',
                ]
            )

        elif action == 'partial_pay':
            payment.status = InsurancePremiumPayment.Status.PARTIAL
            payment.amount_paid = request.data.get('amount_paid', Decimal('0.00'))
            payment.payment_reference = request.data.get('payment_reference', '')
            payment.utr_number = request.data.get('utr_number', '')
            payment.payment_mode = request.data.get('payment_mode', 'BANK')
            payment.paid_at = timezone.now()
            payment.paid_by = request.user
            payment.save(
                update_fields=[
                    'status',
                    'amount_paid',
                    'paid_at',
                    'paid_by',
                    'payment_reference',
                    'utr_number',
                    'payment_mode',
                    'updated_at',
                ]
            )

        elif action == 'waive':
            payment.status = InsurancePremiumPayment.Status.WAIVED
            payment.save(update_fields=['status', 'updated_at'])

        elif action == 'refund':
            if payment.status != InsurancePremiumPayment.Status.PAID:
                return Response({'error': 'Only paid payments can be refunded'}, status=409)
            payment.status = InsurancePremiumPayment.Status.REFUNDED
            payment.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(InsurancePremiumPaymentSerializer(payment).data)


# =============================================================================
# RENEWALS
# =============================================================================


class InsuranceRenewalView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        renewals = (
            InsuranceRenewal.objects.filter(tenant=request.tenant)
            .select_related('policy', 'quotation_document', 'decided_by', 'renewed_policy')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            renewals = renewals.filter(status=status_filter)

        policy_id = request.query_params.get('policy_id')
        if policy_id:
            renewals = renewals.filter(policy_id=policy_id)

        return Response(InsuranceRenewalSerializer(renewals, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = InsuranceRenewalSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class InsuranceRenewalActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, renewal_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        renewal = get_object_or_404(InsuranceRenewal.objects.select_for_update(), tenant=request.tenant, id=renewal_id)

        if action == 'quote':
            if renewal.status != InsuranceRenewal.Status.PENDING:
                return Response({'error': 'Only pending renewals can be quoted'}, status=409)
            renewal.status = InsuranceRenewal.Status.QUOTED
            renewal.quoted_premium = request.data.get('quoted_premium')
            renewal.quoted_sum_insured = request.data.get('quoted_sum_insured')
            renewal.quotation_date = timezone.now().date()
            renewal.quotation_valid_till = request.data.get('quotation_valid_till')
            renewal.quotation_document_id = request.data.get('quotation_document_id')
            renewal.save(
                update_fields=[
                    'status',
                    'quoted_premium',
                    'quoted_sum_insured',
                    'quotation_date',
                    'quotation_valid_till',
                    'quotation_document_id',
                    'updated_at',
                ]
            )

        elif action == 'negotiate':
            if renewal.status not in [InsuranceRenewal.Status.PENDING, InsuranceRenewal.Status.QUOTED]:
                return Response({'error': 'Only pending or quoted renewals can be negotiated'}, status=409)
            renewal.status = InsuranceRenewal.Status.NEGOTIATING
            renewal.negotiated_premium = request.data.get('negotiated_premium')
            renewal.negotiation_notes = request.data.get('notes', '')
            renewal.save(update_fields=['status', 'negotiated_premium', 'negotiation_notes', 'updated_at'])

        elif action == 'accept':
            if renewal.status not in [InsuranceRenewal.Status.QUOTED, InsuranceRenewal.Status.NEGOTIATING]:
                return Response({'error': 'Only quoted or negotiated renewals can be accepted'}, status=409)
            renewal.status = InsuranceRenewal.Status.ACCEPTED
            renewal.decision_date = timezone.now().date()
            renewal.decided_by = request.user
            renewal.save(update_fields=['status', 'decision_date', 'decided_by', 'updated_at'])

        elif action == 'decline':
            if renewal.status not in [InsuranceRenewal.Status.QUOTED, InsuranceRenewal.Status.NEGOTIATING]:
                return Response({'error': 'Only quoted or negotiated renewals can be declined'}, status=409)
            renewal.status = InsuranceRenewal.Status.DECLINED
            renewal.decline_reason = request.data.get('reason', '')
            renewal.decision_date = timezone.now().date()
            renewal.decided_by = request.user
            renewal.save(update_fields=['status', 'decline_reason', 'decision_date', 'decided_by', 'updated_at'])

        elif action == 'renew':
            if renewal.status != InsuranceRenewal.Status.ACCEPTED:
                return Response({'error': 'Only accepted renewals can be renewed'}, status=409)

            # Create new policy

            old_policy = renewal.policy
            new_policy = InsurancePolicy.objects.create(
                tenant=request.tenant,
                policy_number=f'POL-{timezone.now().year}-{InsurancePolicy.objects.filter(tenant=request.tenant).count() + 1:05d}',
                policy_type=old_policy.policy_type,
                insurer_name=old_policy.insurer_name,
                insurer_branch=old_policy.insurer_branch,
                insurer_contact_person=old_policy.insurer_contact_person,
                insurer_phone=old_policy.insurer_phone,
                insurer_email=old_policy.insurer_email,
                sum_insured=renewal.quoted_sum_insured or old_policy.sum_insured,
                premium_amount=renewal.negotiated_premium or renewal.quoted_premium or old_policy.premium_amount,
                gst_amount=old_policy.gst_amount,
                total_premium=(renewal.negotiated_premium or renewal.quoted_premium or old_policy.premium_amount)
                + old_policy.gst_amount,
                start_date=old_policy.end_date + timedelta(days=1),
                end_date=old_policy.end_date + timedelta(days=365),
                payment_frequency=old_policy.payment_frequency,
                vehicle=old_policy.vehicle,
                driver=old_policy.driver,
                deductible_amount=old_policy.deductible_amount,
                coverage_details=old_policy.coverage_details,
                addon_covers=old_policy.addon_covers,
                policy_document=old_policy.policy_document,
                auto_renew=old_policy.auto_renew,
                renewal_notice_days=old_policy.renewal_notice_days,
                status=InsurancePolicy.Status.ACTIVE,
                created_by=request.user,
            )

            renewal.status = InsuranceRenewal.Status.RENEWED
            renewal.renewed_at = timezone.now()
            renewal.renewed_policy = new_policy
            renewal.new_policy_number = new_policy.policy_number
            renewal.save(update_fields=['status', 'renewed_at', 'renewed_policy', 'new_policy_number', 'updated_at'])

        elif action == 'lapse':
            renewal.status = InsuranceRenewal.Status.LAPSED
            renewal.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(InsuranceRenewalSerializer(renewal).data)


# =============================================================================
# BROKERS
# =============================================================================


class InsuranceBrokerView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        brokers = InsuranceBroker.objects.filter(tenant=request.tenant, is_active=True).order_by('name')
        return Response(InsuranceBrokerSerializer(brokers, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = InsuranceBrokerSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class InsuranceBrokerDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, broker_id):
        broker = get_object_or_404(InsuranceBroker, tenant=request.tenant, id=broker_id)
        return Response(InsuranceBrokerSerializer(broker).data)

    @transaction.atomic
    def patch(self, request, broker_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        broker = get_object_or_404(InsuranceBroker.objects.select_for_update(), tenant=request.tenant, id=broker_id)
        serializer = InsuranceBrokerSerializer(
            broker, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, broker_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete brokers'}, status=403)

        broker = get_object_or_404(InsuranceBroker, tenant=request.tenant, id=broker_id)
        broker.is_active = False
        broker.save(update_fields=['is_active', 'updated_at'])
        return Response(status=204)


# =============================================================================
# INSURANCE ANALYTICS
# =============================================================================


class InsuranceAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate insurance analytics"""
        total_policies = InsurancePolicy.objects.filter(tenant=request.tenant).count()
        active_policies = InsurancePolicy.objects.filter(
            tenant=request.tenant, status=InsurancePolicy.Status.ACTIVE
        ).count()
        expired_policies = InsurancePolicy.objects.filter(
            tenant=request.tenant, status=InsurancePolicy.Status.EXPIRED
        ).count()
        cancelled_policies = InsurancePolicy.objects.filter(
            tenant=request.tenant, status=InsurancePolicy.Status.CANCELLED
        ).count()

        # Renewal due
        renewal_due = [
            p
            for p in InsurancePolicy.objects.filter(tenant=request.tenant, status=InsurancePolicy.Status.ACTIVE)
            if p.is_renewal_due()
        ]

        # Claims
        total_claims = InsuranceClaim.objects.filter(tenant=request.tenant).count()
        open_claims = (
            InsuranceClaim.objects.filter(tenant=request.tenant)
            .exclude(
                status__in=[InsuranceClaim.Status.CLOSED, InsuranceClaim.Status.REJECTED, InsuranceClaim.Status.SETTLED]
            )
            .count()
        )
        critical_claims = InsuranceClaim.objects.filter(
            tenant=request.tenant, priority=InsuranceClaim.Priority.CRITICAL
        ).count()

        # Claims by type
        claims_by_type = (
            InsuranceClaim.objects.filter(tenant=request.tenant).values('claim_type').annotate(count=Count('id'))
        )

        # Settlements
        pending_settlements = ClaimSettlement.objects.filter(
            tenant=request.tenant, status=ClaimSettlement.Status.PENDING
        ).count()
        paid_settlements = ClaimSettlement.objects.filter(
            tenant=request.tenant, status=ClaimSettlement.Status.PAID
        ).count()
        total_settled_amount = ClaimSettlement.objects.filter(
            tenant=request.tenant, status=ClaimSettlement.Status.PAID
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')

        # Premium payments
        overdue_payments = InsurancePremiumPayment.objects.filter(
            tenant=request.tenant, status=InsurancePremiumPayment.Status.OVERDUE
        ).count()
        pending_payments = InsurancePremiumPayment.objects.filter(
            tenant=request.tenant, status=InsurancePremiumPayment.Status.PENDING
        ).count()

        # Renewals
        pending_renewals = InsuranceRenewal.objects.filter(
            tenant=request.tenant, status=InsuranceRenewal.Status.PENDING
        ).count()
        pending_renewal_30 = [
            r
            for r in InsuranceRenewal.objects.filter(tenant=request.tenant, status=InsuranceRenewal.Status.PENDING)
            if r.renewal_due_date <= date.today() + timedelta(days=30)
        ]

        return Response(
            {
                'policies': {
                    'total': total_policies,
                    'active': active_policies,
                    'expired': expired_policies,
                    'cancelled': cancelled_policies,
                    'renewal_due_30_days': len(renewal_due),
                },
                'claims': {
                    'total': total_claims,
                    'open': open_claims,
                    'critical': critical_claims,
                    'by_type': list(claims_by_type),
                },
                'settlements': {
                    'pending': pending_settlements,
                    'paid': paid_settlements,
                    'total_paid_amount': str(total_settled_amount),
                },
                'premium_payments': {
                    'overdue': overdue_payments,
                    'pending': pending_payments,
                },
                'renewals': {
                    'pending': pending_renewals,
                    'due_30_days': len(pending_renewal_30),
                },
            }
        )
