from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from tenants.models import Branch

from .models import (
    MarketTruck,
    MarketTruckAdvance,
    MarketTruckDeductionRule,
    MarketTruckOwner,
    MarketTruckPayment,
    MarketTruckTripSettlement,
)
from .serializers import (
    MarketTruckAdvanceSerializer,
    MarketTruckDeductionRuleSerializer,
    MarketTruckOwnerSerializer,
    MarketTruckPaymentSerializer,
    MarketTruckSerializer,
    MarketTruckTripSettlementSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# MARKET TRUCK OWNERS
# =============================================================================


class MarketTruckOwnerCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        owners = MarketTruckOwner.objects.filter(tenant=request.tenant).order_by('-created_at')

        status_filter = request.query_params.get('status')
        if status_filter:
            owners = owners.filter(status=status_filter)

        owner_type = request.query_params.get('owner_type')
        if owner_type:
            owners = owners.filter(owner_type=owner_type)

        is_verified = request.query_params.get('is_verified')
        if is_verified is not None:
            owners = owners.filter(is_verified=is_verified == 'true')

        return Response(MarketTruckOwnerSerializer(owners, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MarketTruckOwnerSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class MarketTruckOwnerDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, owner_id):
        owner = get_object_or_404(
            MarketTruckOwner.objects.select_related('verified_by', 'created_by'), tenant=request.tenant, id=owner_id
        )
        return Response(MarketTruckOwnerSerializer(owner).data)

    @transaction.atomic
    def patch(self, request, owner_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        owner = get_object_or_404(MarketTruckOwner.objects.select_for_update(), tenant=request.tenant, id=owner_id)
        serializer = MarketTruckOwnerSerializer(
            owner, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, owner_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete owners'}, status=403)

        owner = get_object_or_404(MarketTruckOwner, tenant=request.tenant, id=owner_id)

        # Check for active trucks
        if owner.trucks.filter(status=MarketTruck.Status.ACTIVE).exists():
            return Response({'error': 'Owner has active trucks. Deactivate or reassign them first.'}, status=409)

        owner.delete()
        return Response(status=204)


class MarketTruckOwnerVerifyView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, owner_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        owner = get_object_or_404(MarketTruckOwner.objects.select_for_update(), tenant=request.tenant, id=owner_id)

        if action == 'verify':
            if owner.is_verified:
                return Response({'error': 'Owner already verified'}, status=409)
            owner.is_verified = True
            owner.verified_at = timezone.now()
            owner.verified_by = request.user
            owner.status = MarketTruckOwner.Status.VERIFIED
            owner.save(update_fields=['is_verified', 'verified_at', 'verified_by', 'status', 'updated_at'])

        elif action == 'suspend':
            owner.status = MarketTruckOwner.Status.BLACKLISTED
            owner.save(update_fields=['status', 'updated_at'])

        elif action == 'activate':
            owner.status = MarketTruckOwner.Status.ACTIVE
            owner.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MarketTruckOwnerSerializer(owner).data)


# =============================================================================
# MARKET TRUCKS
# =============================================================================


class MarketTruckCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        trucks = (
            MarketTruck.objects.filter(tenant=request.tenant)
            .select_related('owner', 'assigned_driver')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            trucks = trucks.filter(status=status_filter)

        owner_id = request.query_params.get('owner_id')
        if owner_id:
            trucks = trucks.filter(owner_id=owner_id)

        ownership_type = request.query_params.get('ownership_type')
        if ownership_type:
            trucks = trucks.filter(ownership_type=ownership_type)

        return Response(MarketTruckSerializer(trucks, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MarketTruckSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class MarketTruckDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, truck_id):
        truck = get_object_or_404(
            MarketTruck.objects.select_related('owner', 'assigned_driver'), tenant=request.tenant, id=truck_id
        )
        return Response(MarketTruckSerializer(truck).data)

    @transaction.atomic
    def patch(self, request, truck_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        truck = get_object_or_404(MarketTruck.objects.select_for_update(), tenant=request.tenant, id=truck_id)
        serializer = MarketTruckSerializer(truck, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, truck_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete trucks'}, status=403)

        truck = get_object_or_404(MarketTruck, tenant=request.tenant, id=truck_id)
        truck.delete()
        return Response(status=204)


class MarketTruckActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, truck_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        truck = get_object_or_404(MarketTruck.objects.select_for_update(), tenant=request.tenant, id=truck_id)

        if action == 'maintenance':
            truck.status = MarketTruck.Status.MAINTENANCE
            truck.save(update_fields=['status', 'updated_at'])

        elif action == 'off_hire':
            truck.status = MarketTruck.Status.OFF_HIRE
            truck.save(update_fields=['status', 'updated_at'])

        elif action == 'activate':
            truck.status = MarketTruck.Status.ACTIVE
            truck.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MarketTruckSerializer(truck).data)


# =============================================================================
# MARKET TRUCK ADVANCES
# =============================================================================


class MarketTruckAdvanceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        advances = (
            MarketTruckAdvance.objects.filter(tenant=request.tenant)
            .select_related('owner', 'truck', 'driver', 'trip', 'disbursed_by', 'approved_by', 'created_by')
            .order_by('-created_at')
        )

        owner_id = request.query_params.get('owner_id')
        if owner_id:
            advances = advances.filter(owner_id=owner_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            advances = advances.filter(status=status_filter)

        return Response(MarketTruckAdvanceSerializer(advances, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MarketTruckAdvanceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class MarketTruckAdvanceActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, advance_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        advance = get_object_or_404(
            MarketTruckAdvance.objects.select_for_update(), tenant=request.tenant, id=advance_id
        )

        if action == 'approve':
            if advance.status != MarketTruckAdvance.Status.PENDING:
                return Response({'error': 'Only pending advances can be approved'}, status=409)
            advance.status = MarketTruckAdvance.Status.APPROVED
            advance.approved_by = request.user
            advance.approved_at = timezone.now()
            advance.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])

        elif action == 'disburse':
            if advance.status != MarketTruckAdvance.Status.APPROVED:
                return Response({'error': 'Only approved advances can be disbursed'}, status=409)
            advance.status = MarketTruckAdvance.Status.DISBURSED
            advance.disbursed_at = timezone.now()
            advance.disbursed_by = request.user
            advance.save(update_fields=['status', 'disbursed_at', 'disbursed_by', 'updated_at'])

        elif action == 'recover':
            amount = request.data.get('amount')
            if not amount:
                return Response({'error': 'Amount required'}, status=400)

            amount = Decimal(str(amount))
            advance.total_recovered += amount
            advance.recovery_count += 1

            if advance.total_recovered >= advance.amount:
                advance.status = MarketTruckAdvance.Status.RECOVERED
            elif advance.total_recovered > 0:
                advance.status = MarketTruckAdvance.Status.PARTIALLY_RECOVERED

            advance.save(update_fields=['total_recovered', 'recovery_count', 'status', 'updated_at'])

        elif action == 'cancel':
            if advance.status in [MarketTruckAdvance.Status.RECOVERED, MarketTruckAdvance.Status.CANCELLED]:
                return Response({'error': 'Cannot cancel recovered or already cancelled advance'}, status=409)
            advance.status = MarketTruckAdvance.Status.CANCELLED
            advance.cancelled_reason = request.data.get('reason', '')
            advance.save(update_fields=['status', 'cancelled_reason', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MarketTruckAdvanceSerializer(advance).data)


# =============================================================================
# MARKET TRUCK TRIP SETTLEMENTS
# =============================================================================


class MarketTruckTripSettlementView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        settlements = (
            MarketTruckTripSettlement.objects.filter(tenant=request.tenant)
            .select_related(
                'owner', 'truck', 'driver', 'trip', 'generated_by', 'paid_by', 'dispute_resolved_by', 'created_by'
            )
            .order_by('-created_at')
        )

        owner_id = request.query_params.get('owner_id')
        if owner_id:
            settlements = settlements.filter(owner_id=owner_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            settlements = settlements.filter(status=status_filter)

        return Response(MarketTruckTripSettlementSerializer(settlements, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MarketTruckTripSettlementSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class MarketTruckTripSettlementDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, settlement_id):
        settlement = get_object_or_404(
            MarketTruckTripSettlement.objects.select_related(
                'owner', 'truck', 'driver', 'trip', 'generated_by', 'paid_by', 'dispute_resolved_by', 'created_by'
            ),
            tenant=request.tenant,
            id=settlement_id,
        )
        return Response(MarketTruckTripSettlementSerializer(settlement).data)

    @transaction.atomic
    def patch(self, request, settlement_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        settlement = get_object_or_404(
            MarketTruckTripSettlement.objects.select_for_update(), tenant=request.tenant, id=settlement_id
        )
        serializer = MarketTruckTripSettlementSerializer(
            settlement, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class MarketTruckTripSettlementActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, settlement_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        settlement = get_object_or_404(
            MarketTruckTripSettlement.objects.select_for_update(), tenant=request.tenant, id=settlement_id
        )

        if action == 'generate':
            if settlement.status != MarketTruckTripSettlement.Status.DRAFT:
                return Response({'error': 'Only draft settlements can be generated'}, status=409)

            # Calculate totals
            settlement.gross_revenue = settlement.trip_freight + settlement.detention_revenue + settlement.other_revenue
            settlement.total_deductions = (
                settlement.hire_charge
                + settlement.km_charge
                + settlement.fuel_surcharge
                + settlement.toll_deduction
                + settlement.repair_deduction
                + settlement.damage_deduction
                + settlement.penalty_deduction
                + settlement.tds_deduction
                + settlement.other_deductions
            )
            settlement.net_payable = (
                settlement.gross_revenue - settlement.total_deductions - settlement.advance_recovery
            )

            # Calculate TDS
            if settlement.tds_applicable:
                settlement.tds_deduction = (settlement.net_payable * settlement.tds_rate / Decimal('100')).quantize(
                    Decimal('0.01')
                )
                settlement.net_payable -= settlement.tds_deduction

            settlement.status = MarketTruckTripSettlement.Status.GENERATED
            settlement.generated_at = timezone.now()
            settlement.generated_by = request.user
            settlement.save(
                update_fields=[
                    'gross_revenue',
                    'total_deductions',
                    'net_payable',
                    'tds_deduction',
                    'status',
                    'generated_at',
                    'generated_by',
                    'updated_at',
                ]
            )

        elif action == 'send':
            if settlement.status != MarketTruckTripSettlement.Status.GENERATED:
                return Response({'error': 'Only generated settlements can be sent'}, status=409)
            settlement.status = MarketTruckTripSettlement.Status.SENT
            settlement.save(update_fields=['status', 'updated_at'])

        elif action == 'acknowledge':
            if settlement.status not in [
                MarketTruckTripSettlement.Status.GENERATED,
                MarketTruckTripSettlement.Status.SENT,
            ]:
                return Response({'error': 'Only generated or sent settlements can be acknowledged'}, status=409)
            settlement.status = MarketTruckTripSettlement.Status.ACKNOWLEDGED
            settlement.acknowledged_at = timezone.now()
            settlement.save(update_fields=['status', 'acknowledged_at', 'updated_at'])

        elif action == 'pay':
            if settlement.status not in [
                MarketTruckTripSettlement.Status.GENERATED,
                MarketTruckTripSettlement.Status.SENT,
                MarketTruckTripSettlement.Status.ACKNOWLEDGED,
            ]:
                return Response({'error': 'Settlement cannot be paid in current state'}, status=409)
            settlement.status = MarketTruckTripSettlement.Status.PAID
            settlement.paid_at = timezone.now()
            settlement.paid_by = request.user
            settlement.payment_reference = request.data.get('payment_reference', '')
            settlement.save(update_fields=['status', 'paid_at', 'paid_by', 'payment_reference', 'updated_at'])

        elif action == 'dispute':
            settlement.status = MarketTruckTripSettlement.Status.DISPUTED
            settlement.dispute_notes = request.data.get('notes', '')
            settlement.save(update_fields=['status', 'dispute_notes', 'updated_at'])

        elif action == 'resolve_dispute':
            if settlement.status != MarketTruckTripSettlement.Status.DISPUTED:
                return Response({'error': 'Only disputed settlements can be resolved'}, status=409)
            settlement.status = MarketTruckTripSettlement.Status.PAID
            settlement.dispute_resolved_at = timezone.now()
            settlement.dispute_resolved_by = request.user
            settlement.dispute_notes = request.data.get('resolution_notes', '')
            settlement.save(
                update_fields=['status', 'dispute_resolved_at', 'dispute_resolved_by', 'dispute_notes', 'updated_at']
            )

        elif action == 'cancel':
            if settlement.status in [MarketTruckTripSettlement.Status.PAID, MarketTruckTripSettlement.Status.CANCELLED]:
                return Response({'error': 'Cannot cancel paid or already cancelled settlement'}, status=409)
            settlement.status = MarketTruckTripSettlement.Status.CANCELLED
            settlement.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MarketTruckTripSettlementSerializer(settlement).data)


# =============================================================================
# MARKET TRUCK PAYMENTS
# =============================================================================


class MarketTruckPaymentView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        payments = (
            MarketTruckPayment.objects.filter(tenant=request.tenant)
            .select_related('owner', 'settlement', 'advance', 'paid_by', 'created_by')
            .order_by('-created_at')
        )

        owner_id = request.query_params.get('owner_id')
        if owner_id:
            payments = payments.filter(owner_id=owner_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            payments = payments.filter(status=status_filter)

        return Response(MarketTruckPaymentSerializer(payments, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MarketTruckPaymentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class MarketTruckPaymentActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, payment_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        payment = get_object_or_404(
            MarketTruckPayment.objects.select_for_update(), tenant=request.tenant, id=payment_id
        )

        if action == 'process':
            if payment.status != MarketTruckPayment.Status.PENDING:
                return Response({'error': 'Only pending payments can be processed'}, status=409)
            payment.status = MarketTruckPayment.Status.PROCESSING
            payment.save(update_fields=['status', 'updated_at'])

        elif action == 'complete':
            if payment.status != MarketTruckPayment.Status.PROCESSING:
                return Response({'error': 'Only processing payments can be completed'}, status=409)
            payment.status = MarketTruckPayment.Status.COMPLETED
            payment.paid_at = timezone.now()
            payment.paid_by = request.user
            payment.payment_reference = request.data.get('payment_reference', '')
            payment.utr_number = request.data.get('utr_number', '')
            payment.save(
                update_fields=['status', 'paid_at', 'paid_by', 'payment_reference', 'utr_number', 'updated_at']
            )

        elif action == 'fail':
            payment.status = MarketTruckPayment.Status.FAILED
            payment.save(update_fields=['status', 'updated_at'])

        elif action == 'refund':
            if payment.status != MarketTruckPayment.Status.COMPLETED:
                return Response({'error': 'Only completed payments can be refunded'}, status=409)
            payment.status = MarketTruckPayment.Status.REFUNDED
            payment.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MarketTruckPaymentSerializer(payment).data)


# =============================================================================
# DEDUCTION RULES
# =============================================================================


class MarketTruckDeductionRuleView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        rules = (
            MarketTruckDeductionRule.objects.filter(tenant=request.tenant, is_active=True)
            .select_related('owner', 'truck')
            .order_by('-priority', 'deduction_type')
        )

        owner_id = request.query_params.get('owner_id')
        if owner_id:
            rules = rules.filter(owner_id=owner_id)

        deduction_type = request.query_params.get('deduction_type')
        if deduction_type:
            rules = rules.filter(deduction_type=deduction_type)

        return Response(MarketTruckDeductionRuleSerializer(rules, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MarketTruckDeductionRuleSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class MarketTruckDeductionRuleDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, rule_id):
        rule = get_object_or_404(
            MarketTruckDeductionRule.objects.select_related('owner', 'truck'), tenant=request.tenant, id=rule_id
        )
        return Response(MarketTruckDeductionRuleSerializer(rule).data)

    @transaction.atomic
    def patch(self, request, rule_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        rule = get_object_or_404(
            MarketTruckDeductionRule.objects.select_for_update(), tenant=request.tenant, id=rule_id
        )
        serializer = MarketTruckDeductionRuleSerializer(
            rule, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, rule_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete rules'}, status=403)

        rule = get_object_or_404(MarketTruckDeductionRule, tenant=request.tenant, id=rule_id)
        rule.is_active = False
        rule.save(update_fields=['is_active', 'updated_at'])
        return Response(status=204)


# =============================================================================
# MARKET TRUCK ANALYTICS
# =============================================================================


class MarketTruckAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate market truck analytics"""
        total_owners = MarketTruckOwner.objects.filter(tenant=request.tenant).count()
        active_owners = MarketTruckOwner.objects.filter(
            tenant=request.tenant, status=MarketTruckOwner.Status.ACTIVE, is_verified=True
        ).count()

        total_trucks = MarketTruck.objects.filter(tenant=request.tenant).count()
        active_trucks = MarketTruck.objects.filter(tenant=request.tenant, status=MarketTruck.Status.ACTIVE).count()

        # Advances
        pending_advances = MarketTruckAdvance.objects.filter(
            tenant=request.tenant, status=MarketTruckAdvance.Status.PENDING
        ).count()
        overdue_advances = MarketTruckAdvance.objects.filter(
            tenant=request.tenant,
            status__in=[MarketTruckAdvance.Status.APPROVED, MarketTruckAdvance.Status.DISBURSED],
            total_recovered__lt=F('amount'),
        ).count()

        # Settlements
        pending_settlements = MarketTruckTripSettlement.objects.filter(
            tenant=request.tenant, status=MarketTruckTripSettlement.Status.DRAFT
        ).count()
        pending_payments = MarketTruckTripSettlement.objects.filter(
            tenant=request.tenant,
            status__in=[
                MarketTruckTripSettlement.Status.GENERATED,
                MarketTruckTripSettlement.Status.SENT,
                MarketTruckTripSettlement.Status.ACKNOWLEDGED,
            ],
        ).count()
        overdue_settlements = MarketTruckTripSettlement.objects.filter(
            tenant=request.tenant, status=MarketTruckTripSettlement.Status.ACKNOWLEDGED
        ).count()

        # Payments
        pending_payments = MarketTruckPayment.objects.filter(
            tenant=request.tenant, status=MarketTruckPayment.Status.PENDING
        ).count()

        return Response(
            {
                'owners': {
                    'total': total_owners,
                    'active_verified': active_owners,
                },
                'trucks': {
                    'total': total_trucks,
                    'active': active_trucks,
                },
                'advances': {
                    'pending_approval': pending_advances,
                    'overdue_recovery': overdue_advances,
                },
                'settlements': {
                    'draft': MarketTruckTripSettlement.objects.filter(
                        tenant=request.tenant, status=MarketTruckTripSettlement.Status.DRAFT
                    ).count(),
                    'pending_payment': MarketTruckTripSettlement.objects.filter(
                        tenant=request.tenant,
                        status__in=[
                            MarketTruckTripSettlement.Status.GENERATED,
                            MarketTruckTripSettlement.Status.SENT,
                            MarketTruckTripSettlement.Status.ACKNOWLEDGED,
                        ],
                    ).count(),
                    'paid': MarketTruckTripSettlement.objects.filter(
                        tenant=request.tenant, status=MarketTruckTripSettlement.Status.PAID
                    ).count(),
                },
                'payments': {
                    'pending': pending_payments,
                },
            }
        )
