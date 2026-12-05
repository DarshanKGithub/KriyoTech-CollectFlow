"""Trip closeout readiness and idempotent customer invoice drafts."""

import logging
from datetime import timedelta
from decimal import Decimal

from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .ar_automation import FINANCE, OPERATIONS, active_contract, contract_invoice_terms
from .models import (
    FleetFollowUp,
    FleetTrip,
    FleetTripManifestItem,
    TransportInvoice,
    TransportOrder,
    TripExpenseLine,
    TripRevenueLine,
)

READ_ROLES = OPERATIONS | {Membership.Role.APPROVER}
ZERO = Decimal('0.00')
INVOICED = {TransportInvoice.Status.ISSUED, TransportInvoice.Status.PARTIALLY_PAID, TransportInvoice.Status.PAID}
EXPENSE_HOLD_CATEGORIES = ('FUEL_RECEIPT', 'MISSING_RECEIPT', 'BUDGET_VARIANCE')
logger = logging.getLogger(__name__)


def carried_orders(trip):
    allocations = FleetTripManifestItem.objects.filter(tenant_id=trip.tenant_id, trip=trip)
    active = allocations.exclude(status=FleetTripManifestItem.Status.CANCELLED)
    # Prefer the manifest. A cancelled allocation must not re-enter via the legacy link.
    return (
        TransportOrder.objects.filter(tenant_id=trip.tenant_id)
        .filter(
            Q(pk__in=active.values('order_id'))
            | (Q(pk=trip.transport_order_id) & ~Q(pk__in=allocations.values('order_id')))
        )
        .order_by('pk')
    )


def delivered_trips(tenant=None):
    rows = FleetTrip.objects.filter(delivery_at__isnull=False).exclude(status=FleetTrip.Status.CANCELLED)
    allocations = FleetTripManifestItem.objects.filter(trip_id=OuterRef('pk')).exclude(
        status=FleetTripManifestItem.Status.CANCELLED
    )
    rows = rows.exclude(Q(load_state=FleetTrip.LoadState.EMPTY, transport_order__isnull=True) & ~Q(Exists(allocations)))
    return rows.filter(tenant=tenant) if tenant is not None else rows


def has_delivery_exception(trip):
    proof = getattr(trip, 'epod', None)
    return bool(proof and (proof.shortage.strip() or proof.damage.strip()))


def delivery_exception_needs_review(trip):
    return has_delivery_exception(trip) and not trip.review_note.strip()


def has_delivery_evidence(trip):
    return bool(trip.delivery_proof_id or trip.delivery_signature_name.strip() or getattr(trip, 'epod', None))


def open_cost_holds(trip):
    return trip.follow_ups.filter(
        tenant_id=trip.tenant_id,
        category__in=EXPENSE_HOLD_CATEGORIES,
        status__in=[FleetFollowUp.Status.OPEN, FleetFollowUp.Status.IN_PROGRESS],
    )


def trip_blockers(trip):
    blockers = []
    if not has_delivery_evidence(trip):
        blockers.append('Record proof of delivery or the receiver’s name.')
    else:
        proof = getattr(trip, 'epod', None)
        if proof and proof.verification_status == 'REJECTED':
            blockers.append(
                'Proof of delivery was rejected: ' + (proof.verification_notes or 'Review rejection notes.')
            )
    if trip.status != FleetTrip.Status.APPROVED:
        blockers.append('Submit and approve the trip to review its revenue and expenses.')
    if delivery_exception_needs_review(trip):
        blockers.append('Record how the reported delivery shortage or damage was reviewed.')
    if trip.expense_lines.filter(
        tenant_id=trip.tenant_id,
        status__in=[TripExpenseLine.ReviewStatus.DRAFT, TripExpenseLine.ReviewStatus.SUBMITTED],
    ).exists():
        blockers.append('Review pending trip expenses.')
    if open_cost_holds(trip).exists():
        blockers.append('Resolve or waive the open receipt and budget follow-ups.')
    return blockers


def invoice_terms(trip, order):
    """Return a freight snapshot and due date, or a specific blocking reason."""
    if order.status != TransportOrder.Status.DELIVERED:
        return None, None, 'Complete delivery of this transport order.'
    if (
        trip.manifest_items.filter(tenant_id=trip.tenant_id, order=order)
        .exclude(status=FleetTripManifestItem.Status.DELIVERED)
        .exists()
    ):
        return None, None, 'Complete the delivery allocation for this order on the trip.'
    if (
        FleetTripManifestItem.objects.filter(tenant_id=trip.tenant_id, order=order)
        .exclude(status=FleetTripManifestItem.Status.CANCELLED)
        .exclude(trip_id=trip.pk)
        .exclude(trip__status=FleetTrip.Status.CANCELLED)
        .exists()
    ):
        return None, None, 'Review split shipments in Customer invoices.'
    day = timezone.localdate(trip.delivery_at)
    contract = active_contract(order.customer_id, day)
    if contract:
        snapshot, reason = contract_invoice_terms(trip, order, contract)
        return snapshot, day + timedelta(days=contract.payment_days), reason
    if trip.billable_services.filter(order=order).exists():
        return None, None, 'Add a customer contract covering the recorded billable services.'
    if order.agreed_amount is None or order.agreed_amount <= ZERO:
        return None, None, 'Record a positive agreed freight amount or an applicable customer contract.'
    detention = trip.revenue_lines.filter(
        tenant_id=trip.tenant_id, detention_appointment__order=order, is_estimated=False
    ).order_by('pk')
    if detention.exclude(status=TripRevenueLine.ReviewStatus.APPROVED).exists():
        return None, None, 'Approve the detention charges for this order.'
    charges = [('Freight', 'shipment', order.agreed_amount)]
    charges.extend((charge.description, 'charge', charge.amount) for charge in detention)
    lines = [
        {'label': label, 'unit': unit, 'quantity': '1', 'unit_rate': str(amount), 'amount': str(amount)}
        for label, unit, amount in charges
    ]
    return {'rate_source': 'AGREED_ORDER', 'lines': lines}, None, None


def total_amount(snapshot):
    return sum((Decimal(line['amount']) for line in snapshot['lines']), ZERO)


def assess_order(trip, order, blockers):
    snapshot, due_date, reason = invoice_terms(trip, order)
    issues = [*blockers, *([reason] if reason else [])]
    if snapshot and not ZERO < total_amount(snapshot) < Decimal('10000000000000000'):
        issues.append('Review the freight total. The invoice amount is outside the supported range.')
    return snapshot, due_date, issues


@transaction.atomic
def prepare_drafts(trip, *, actor=None, order_id=None):
    """Serialize retries with trip review, manual drafts, and other automation runs."""
    from accounts.workspace_access import workspace_access_denial

    from .access import fleet_enabled

    trip = FleetTrip.objects.select_for_update(of=('self',)).select_related('tenant').get(pk=trip.pk)
    if not trip.delivery_at or trip.status == FleetTrip.Status.CANCELLED:
        return []
    if workspace_access_denial(trip.tenant, method='POST') or not fleet_enabled(trip.tenant, 'fleet_customer_billing'):
        return []
    orders = carried_orders(trip).select_for_update()
    if order_id is not None:
        orders = orders.filter(pk=order_id)
    blockers = trip_blockers(trip)
    results = []
    for order in orders:
        invoice = TransportInvoice.objects.filter(tenant_id=trip.tenant_id, order=order).first()
        result = {'order_number': order.order_number, 'created': False, 'reason': None}
        if invoice:
            result['invoice_number'] = invoice.invoice_number
        else:
            snapshot, due_date, issues = assess_order(trip, order, blockers)
            if issues:
                result['reason'] = ' '.join(issues)
            else:
                snapshot['closeout_version'] = 1
                try:
                    with transaction.atomic():
                        invoice = TransportInvoice.objects.create(
                            tenant_id=trip.tenant_id,
                            customer_id=order.customer_id,
                            order=order,
                            trip=trip,
                            invoice_number=f'AR-{order.pk}',
                            due_date=due_date,
                            amount=total_amount(snapshot),
                            billing_snapshot=snapshot,
                            created_by=actor,
                        )
                        AuditLog.objects.create(
                            tenant_id=trip.tenant_id,
                            actor=actor,
                            action='AR_INVOICE_DRAFT_CREATED',
                            object_type='TransportInvoice',
                            object_id=str(invoice.pk),
                            metadata={
                                'trip_id': str(trip.pk),
                                'order_id': str(order.pk),
                                'amount': str(invoice.amount),
                            },
                        )
                except IntegrityError:
                    result['reason'] = 'Check for an existing invoice or conflicting invoice number.'
                else:
                    result.update(invoice_number=invoice.invoice_number, created=True)
        results.append(result)
    return results


def prepare_after_update(trip, actor):
    # prepare_drafts uses its own savepoint. A draft failure must not undo
    # a completed approval or correction. The scheduled job will recheck it.
    try:
        return {'orders': prepare_drafts(trip, actor=actor)}
    except DatabaseError:
        logger.exception('Could not prepare invoice drafts for trip %s', trip.pk)
        return {'orders': [], 'warning': 'Changes saved. Invoice drafting will be retried.'}


def queue_row(trip):
    blockers = trip_blockers(trip)
    orders = list(carried_orders(trip).select_related('customer', 'customer_invoice'))
    proof = getattr(trip, 'epod', None)
    if not orders:
        blockers.append('No customer order is linked. Review the booking and delivery records.')
    shipments = []
    for order in orders:
        invoice = getattr(order, 'customer_invoice', None)
        if invoice:
            issues = []
            if invoice.status == TransportInvoice.Status.CANCELLED:
                issues.append('Review the cancelled invoice in Customer invoices.')
            elif invoice.status == TransportInvoice.Status.DRAFT and invoice.billing_snapshot.get('closeout_version'):
                issues = list(blockers)
                if order.status != TransportOrder.Status.DELIVERED:
                    issues.append('Complete delivery of this transport order.')
            state = 'INVOICED' if invoice.status in INVOICED else 'MISSING' if issues else 'REVIEW'
            amount = invoice.amount
        else:
            snapshot, _, issues = assess_order(trip, order, blockers)
            state = 'MISSING' if issues else 'REVIEW'
            amount = total_amount(snapshot) if snapshot else None
        shipments.append(
            {
                'id': order.pk,
                'order_number': order.order_number,
                'customer': order.customer.name,
                'state': state,
                'blockers': issues,
                'amount': str(amount) if amount is not None else None,
                'invoice_number': invoice.invoice_number if invoice else None,
                'invoice_status': invoice.status if invoice else None,
                'needs_rate': not invoice
                and any(issue.startswith('Record a positive agreed freight') for issue in issues),
            }
        )
    state = 'REVIEW'
    if not shipments or any(row['state'] == 'MISSING' for row in shipments):
        state = 'MISSING'
    elif all(row['state'] == 'INVOICED' for row in shipments):
        state = 'INVOICED'
    costs = list(
        trip.expense_lines.filter(
            tenant_id=trip.tenant_id, status=TripExpenseLine.ReviewStatus.APPROVED, is_estimated=False
        ).values_list('amount', 'is_refund')
    )
    cost = sum((-amount if refund else amount for amount, refund in costs), ZERO)
    margin = None
    if costs and state != 'MISSING' and trip.status == FleetTrip.Status.APPROVED:
        margin = sum((Decimal(row['amount']) for row in shipments), ZERO) - cost
    return {
        'id': trip.pk,
        'trip_number': trip.trip_number,
        'origin': trip.origin,
        'destination': trip.destination,
        'delivered_at': trip.delivery_at,
        'trip_status': trip.status,
        'state': state,
        'blockers': blockers,
        'shipments': shipments,
        'approved_cost': str(cost) if costs else None,
        'estimated_margin': str(margin) if margin is not None else None,
        'can_retry': any(row['state'] == 'REVIEW' and not row['invoice_number'] for row in shipments),
        'needs_receiver': not has_delivery_evidence(trip) and bool(shipments),
        'needs_exception_review': trip.status == FleetTrip.Status.APPROVED and delivery_exception_needs_review(trip),
        'delivery_exception': {'shortage': proof.shortage, 'damage': proof.damage} if proof else None,
        'pod_info': {
            'id': proof.id,
            'receiver_name': proof.receiver_name,
            'verification_status': proof.verification_status,
            'verification_notes': proof.verification_notes,
            'shortage_claim_amount': str(proof.shortage_claim_amount),
            'damage_claim_amount': str(proof.damage_claim_amount),
            'has_claims': bool(proof.shortage_claim_amount > 0 or proof.damage_claim_amount > 0),
        }
        if proof
        else None,
        'cost_holds': list(open_cost_holds(trip).order_by('created_at', 'pk').values('id', 'description')[:20]),
    }


class ReadyToBill(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role not in READ_ROLES:
            raise PermissionDenied()
        rows = delivered_trips(request.tenant).select_related('epod').defer('epod__pdf')
        search = request.query_params.get('q', '').strip()[:100]
        if search:
            manifest = (
                FleetTripManifestItem.objects.filter(tenant=request.tenant, trip_id=OuterRef('pk'))
                .exclude(status=FleetTripManifestItem.Status.CANCELLED)
                .filter(Q(order__order_number__icontains=search) | Q(order__customer__name__icontains=search))
            )
            rows = rows.filter(
                Q(trip_number__icontains=search)
                | Q(transport_order__order_number__icontains=search)
                | Q(transport_order__customer__name__icontains=search)
                | Q(Exists(manifest))
            )
        paginator = PageNumberPagination()
        paginator.page_size = 20
        trips = paginator.paginate_queryset(rows.order_by('-delivery_at', 'pk'), request, view=self)
        return paginator.get_paginated_response(
            {
                'can_prepare': request.membership.role in FINANCE,
                'trips': [queue_row(trip) for trip in trips],
            }
        )


class PrepareTripDrafts(APIView):
    permission_classes = [HasTenantMembership]

    def post(self, request, trip_id):
        if request.membership.role not in FINANCE:
            raise PermissionDenied()
        trip = get_object_or_404(delivered_trips(request.tenant), pk=trip_id)
        return Response({'orders': prepare_drafts(trip, actor=request.user)})


class CorrectionInput(serializers.Serializer):
    order_id = serializers.UUIDField(required=False)
    agreed_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal('0.01'), required=False)
    receiver_name = serializers.CharField(max_length=160, required=False)
    exception_review = serializers.BooleanField(required=False)
    followup_id = serializers.UUIDField(required=False)
    followup_action = serializers.ChoiceField(choices=('resolve', 'waive'), required=False)
    reason = serializers.CharField(max_length=500)

    def validate(self, values):
        corrections = {'agreed_amount', 'receiver_name', 'exception_review', 'followup_id'} & values.keys()
        if (
            len(corrections) != 1
            or ('agreed_amount' in values) != ('order_id' in values)
            or (('followup_id' in values) != ('followup_action' in values))
        ):
            raise serializers.ValidationError('Submit one complete correction at a time.')
        return values


class CloseoutCorrection(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, trip_id):
        if request.membership.role not in FINANCE:
            raise PermissionDenied()
        serializer = CorrectionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        trip = get_object_or_404(delivered_trips(request.tenant).select_for_update(), pk=trip_id)
        metadata = {'reason': values['reason']}
        if 'agreed_amount' in values:
            order = get_object_or_404(carried_orders(trip).select_for_update(), pk=values['order_id'])
            if TransportInvoice.objects.filter(order=order).exists():
                return Response(
                    {'error': 'This order already has an invoice. Review it in Customer invoices.'}, status=409
                )
            metadata.update(order_id=str(order.pk), before=str(order.agreed_amount), after=str(values['agreed_amount']))
            order.agreed_amount = values['agreed_amount']
            order.save(update_fields=['agreed_amount', 'updated_at'])
        elif 'receiver_name' in values:
            if has_delivery_evidence(trip):
                return Response({'error': 'Delivery evidence is already recorded.'}, status=409)
            trip.delivery_signature_name = values['receiver_name']
            trip.save(update_fields=['delivery_signature_name', 'updated_at'])
            metadata['field'] = 'delivery_signature_name'
        elif 'followup_id' in values:
            followup = get_object_or_404(open_cost_holds(trip).select_for_update(), pk=values['followup_id'])
            waived = values['followup_action'] == 'waive'
            followup.status = FleetFollowUp.Status.WAIVED if waived else FleetFollowUp.Status.RESOLVED
            followup.resolved_by = request.user
            followup.resolved_at = timezone.now()
            followup.resolution_note = values['reason']
            followup.save(update_fields=['status', 'resolved_by', 'resolved_at', 'resolution_note'])
            metadata.update(followup_id=str(followup.pk), status=followup.status)
        else:
            if (
                not values['exception_review']
                or trip.status != FleetTrip.Status.APPROVED
                or not delivery_exception_needs_review(trip)
            ):
                return Response(
                    {'error': 'No approved trip with an unreviewed delivery exception was found.'}, status=409
                )
            trip.review_note = values['reason']
            trip.save(update_fields=['review_note', 'updated_at'])
            metadata['field'] = 'review_note'
        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='FLEET_CLOSEOUT_CORRECTED',
            object_type='FleetTrip',
            object_id=str(trip.pk),
            metadata=metadata,
        )
        return Response(prepare_after_update(trip, request.user))
