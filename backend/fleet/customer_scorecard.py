from decimal import Decimal

from django.db.models import Avg, DurationField, ExpressionWrapper, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    CustomerScoreCard,
    DetentionClaim,
    FleetCustomer,
    FleetExceptionCase,
    FleetTrip,
    TransportInvoice,
    TransportOrder,
)

# =============================================================================
# CUSTOMER SCORECARD APIs
# =============================================================================


class CustomerScoreCardListCreate(APIView):
    """GET/POST /api/v1/fleet/customer-scorecards — List and create customer scorecards."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        scorecards = CustomerScoreCard.objects.filter(tenant=request.tenant).select_related('customer', 'calculated_by')

        customer_id = request.query_params.get('customer_id')
        period = request.query_params.get('period')
        rating = request.query_params.get('rating')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if customer_id:
            scorecards = scorecards.filter(customer_id=customer_id)
        if period:
            scorecards = scorecards.filter(period=period)
        if rating:
            scorecards = scorecards.filter(rating=rating)
        if date_from:
            scorecards = scorecards.filter(period_start__gte=date_from)
        if date_to:
            scorecards = scorecards.filter(period_end__lte=date_to)

        scorecards = scorecards.order_by('-period_start', '-overall_score')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = scorecards.count()
        items = scorecards[start:end]

        results = []
        for sc in items:
            results.append(
                {
                    'id': str(sc.id),
                    'customer_id': str(sc.customer_id),
                    'customer_name': sc.customer.name,
                    'period': sc.period,
                    'period_start': str(sc.period_start),
                    'period_end': str(sc.period_end),
                    'total_orders': sc.total_orders,
                    'on_time_percentage': str(sc.on_time_percentage),
                    'pod_turnaround_avg_hours': str(sc.pod_turnaround_avg_hours)
                    if sc.pod_turnaround_avg_hours
                    else None,
                    'pod_on_time_percentage': str(sc.pod_on_time_percentage),
                    'total_claims': sc.total_claims,
                    'claims_resolved': sc.claims_resolved,
                    'claims_pending': sc.claims_pending,
                    'detention_incidents': sc.total_detention_incidents,
                    'detention_charges': str(sc.detention_charges),
                    'detention_recovered': str(sc.detention_recovered),
                    'invoice_accuracy_percentage': str(sc.invoice_accuracy_percentage),
                    'overall_score': str(sc.overall_score),
                    'rating': sc.rating,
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
            raise PermissionDenied('Only fleet managers or finance can create scorecards.')

        customer_id = request.data.get('customer_id')
        period = request.data.get('period', 'MONTHLY')
        period_start = request.data.get('period_start')
        period_end = request.data.get('period_end')

        if not customer_id or not period_start or not period_end:
            raise ValidationError({'error': 'customer_id, period_start, and period_end are required.'})

        customer = get_object_or_404(FleetCustomer.objects.filter(tenant=request.tenant), id=customer_id)

        scorecard = CustomerScoreCard.objects.create(
            tenant=request.tenant,
            customer=customer,
            period=period,
            period_start=period_start,
            period_end=period_end,
            calculated_by=request.user,
        )

        # Trigger calculation
        self._calculate_scorecard(scorecard)

        return Response({'id': str(scorecard.id), 'message': 'Scorecard created successfully'}, status=201)

    def _calculate_scorecard(self, scorecard):
        """Calculate all metrics for the scorecard."""

        customer = scorecard.customer
        period_start = scorecard.period_start
        period_end = scorecard.period_end

        # Get orders in period
        orders = TransportOrder.objects.filter(
            tenant=scorecard.tenant,
            customer=scorecard.customer,
            created_at__date__gte=scorecard.period_start,
            created_at__date__lte=scorecard.period_end,
        ).select_related('trip')

        total_orders = orders.count()
        scorecard.total_orders = total_orders

        if total_orders == 0:
            scorecard.save(update_fields=['total_orders'])
            return

        # Get trips for these orders
        trips = FleetTrip.objects.filter(
            tenant=scorecard.tenant,
            transport_order__in=orders,
        ).select_related('delivery_proof')

        # On-Time Delivery
        delivered_trips = trips.filter(status=FleetTrip.Status.DELIVERED)
        delivered_count = delivered_trips.count()

        on_time = 0
        late = 0
        for trip in delivered_trips:
            if trip.delivery_at and trip.delivery_due_at:
                if trip.delivery_at <= trip.delivery_due_at:
                    on_time += 1
                else:
                    late += 1
            else:
                late += 1  # No delivery date = late

        scorecard.total_orders = total_orders
        scorecard.on_time_deliveries = on_time
        scorecard.late_deliveries = late
        if total_orders > 0:
            scorecard.on_time_percentage = Decimal(str((on_time / total_orders * 100).quantize(Decimal('0.01'))))

        # POD Turnaround
        deliveries_with_pod = delivered_trips.filter(delivery_proof__isnull=False)
        pod_count = deliveries_with_pod.count()
        scorecard.total_deliveries = delivered_count
        scorecard.pod_received_count = pod_count

        if pod_count > 0:
            # Calculate avg POD turnaround (delivery_at to POD captured_at)
            pod_turnarounds = []
            for trip in deliveries_with_pod:
                if trip.delivery_at and trip.delivery_proof:
                    delta = trip.delivery_proof.captured_at - trip.delivery_at
                    hours = delta.total_seconds() / 3600
                    pod_turnarounds.append(hours)

            if pod_turnarounds:
                avg_hours = sum(pod_turnarounds) / len(pod_turnarounds)
                scorecard.pod_turnaround_avg_hours = Decimal(str(avg_hours)).quantize(Decimal('0.01'))

        # POD on-time percentage (within 24h of delivery)
        pod_on_time = sum(1 for h in pod_turnarounds if h <= 24) if pod_turnarounds else 0
        if pod_count > 0:
            scorecard.pod_on_time_percentage = Decimal(str((pod_on_time / pod_count * 100).quantize(Decimal('0.01'))))

        # Claims
        claims = FleetExceptionCase.objects.filter(
            tenant=scorecard.tenant,
            evidence__customer_id=str(scorecard.customer_id),
            created_at__date__gte=scorecard.period_start,
            created_at__date__lte=scorecard.period_end,
        )
        scorecard.total_claims = claims.count()
        scorecard.claims_resolved = claims.filter(status__in=['RESOLVED', 'CLOSED']).count()
        scorecard.claims_pending = claims.filter(status__in=['OPEN', 'IN_PROGRESS', 'ACKNOWLEDGED']).count()
        scorecard.claims_rejected = claims.filter(status='REJECTED').count()

        # Claims turnaround
        resolved_claims = claims.filter(status__in=['RESOLVED', 'CLOSED'], resolved_at__isnull=False)
        if resolved_claims.exists():
            avg_days = resolved_claims.annotate(
                days=ExpressionWrapper(F('resolved_at') - F('created_at'), output_field=DurationField())
            ).aggregate(avg=Avg('days'))['avg']
            if avg_days:
                avg_days_val = avg_days.total_seconds() / 86400
                scorecard.claims_turnaround_avg_days = Decimal(str(avg_days_val)).quantize(Decimal('0.01'))

        # Claims value
        invoices = TransportInvoice.objects.filter(
            tenant=scorecard.tenant,
            customer=scorecard.customer,
            invoice_date__gte=scorecard.period_start,
            invoice_date__lte=scorecard.period_end,
        )
        scorecard.claims_value = invoices.aggregate(total=Sum('amount'))['amount__sum'] or Decimal('0.00')
        scorecard.claims_resolved_value = Decimal('0.00')  # Would need settlement tracking

        # Detention
        detention_claims = DetentionClaim.objects.filter(
            tenant=scorecard.tenant,
            dock_appointment__order__customer=scorecard.customer,
            created_at__date__gte=scorecard.period_start,
            created_at__date__lte=scorecard.period_end,
        )
        scorecard.total_detention_incidents = detention_claims.count()
        detention_hours = detention_claims.aggregate(Sum('detention_hours'))['detention_hours__sum'] or Decimal('0.00')
        scorecard.detention_hours_total = detention_hours
        detention_amount = detention_claims.aggregate(Sum('claim_amount'))['claim_amount__sum'] or Decimal('0.00')
        scorecard.detention_charges = detention_amount

        settled_claims = detention_claims.filter(status=DetentionClaim.Status.SETTLED)
        scorecard.detention_recovered = settled_claims.aggregate(Sum('settled_amount'))[
            'settled_amount__sum'
        ] or Decimal('0.00')
        if scorecard.total_detention_incidents > 0:
            scorecard.avg_detention_hours = (
                Decimal(str(scorecard.detention_hours_total)) / scorecard.total_detention_incidents
            ).quantize(Decimal('0.01'))

        # Invoice accuracy
        invoices = TransportInvoice.objects.filter(
            tenant=scorecard.tenant,
            customer=scorecard.customer,
            invoice_date__gte=scorecard.period_start,
            invoice_date__lte=scorecard.period_end,
            status__in=['ISSUED', 'PARTIALLY_PAID', 'PAID'],
        )
        total_invoices = invoices.count()
        if total_invoices > 0:
            # Accuracy: percentage of invoices without disputes/mismatches
            disputed = (
                TransportInvoice.objects.filter(
                    tenant=scorecard.tenant,
                    customer=scorecard.customer,
                    invoice_date__gte=scorecard.period_start,
                    invoice_date__lte=scorecard.period_end,
                )
                .filter(Q(status='DISPUTED') | Q(notes__icontains='dispute'))
                .count()
            )
            accuracy = ((total_invoices - disputed) / total_invoices * 100).quantize(Decimal('0.01'))
            scorecard.invoice_accuracy_percentage = accuracy

        # Document accuracy - from document mismatches
        from .models import FleetLogisticsDocument

        doc_mismatches = FleetLogisticsDocument.objects.filter(
            tenant=scorecard.tenant,
            order__customer=scorecard.customer,
            created_at__date__gte=scorecard.period_start,
            created_at__lte=scorecard.period_end,
            status__in=['NEEDS_REVIEW', 'REJECTED'],
        ).count()
        total_docs = FleetLogisticsDocument.objects.filter(
            tenant=scorecard.tenant,
            order__customer=scorecard.customer,
            created_at__date__gte=scorecard.period_start,
            created_at__date__lte=scorecard.period_end,
        ).count()
        if total_docs > 0:
            doc_accuracy = ((total_docs - doc_mismatches) / total_docs * 100).quantize(Decimal('0.01'))
        else:
            doc_accuracy = Decimal('100.00')
        scorecard.document_accuracy_percentage = doc_accuracy

        # Calculate composite scores
        self._calculate_composite_scores(scorecard)

        scorecard.calculated_at = timezone.now()
        scorecard.save()

    def _calculate_composite_scores(self, scorecard):
        """Calculate composite scores and overall rating."""
        # On-time score (0-100)
        scorecard.on_time_score = scorecard.on_time_percentage

        # POD score (0-100)
        scorecard.pod_score = scorecard.pod_on_time_percentage

        # Claims score (0-100)
        if scorecard.total_claims > 0:
            resolution_rate = scorecard.claims_resolved / scorecard.total_claims * 100
            scorecard.claims_score = Decimal(str(resolution_rate)).quantize(Decimal('0.01'))
        else:
            scorecard.claims_score = Decimal('100.00')

        # Detention score (0-100)
        if scorecard.total_detention_incidents > 0:
            recovery_rate = (
                (scorecard.detention_recovered / scorecard.detention_charges * 100)
                if scorecard.detention_charges > 0
                else Decimal('0')
            )
            scorecard.detention_score = Decimal(
                str(
                    min(
                        100,
                        float(scorecard.detention_recovered / scorecard.detention_charges * 100)
                        if scorecard.detention_charges > 0
                        else 0,
                    )
                )
            ).quantize(Decimal('0.01'))
        else:
            scorecard.detention_score = Decimal('100.00')

        # Accuracy score
        scorecard.accuracy_score = (scorecard.invoice_accuracy_percentage + scorecard.document_accuracy_percentage) / 2

        # Overall score (weighted average)
        weights = {
            'on_time': 0.25,
            'pod': 0.20,
            'claims': 0.20,
            'detention': 0.20,
            'accuracy': 0.15,
        }
        overall = (
            scorecard.on_time_score * Decimal(str(weights['on_time']))
            + scorecard.pod_score * Decimal(str(weights['pod']))
            + scorecard.claims_score * Decimal(str(weights['claims']))
            + scorecard.detention_score * Decimal(str(weights['detention']))
            + scorecard.accuracy_score * Decimal(str(weights['accuracy']))
        )
        scorecard.overall_score = overall.quantize(Decimal('0.01'))

        # Rating
        if scorecard.overall_score >= 90:
            scorecard.rating = CustomerScoreCard.Rating.AAA
        elif scorecard.overall_score >= 80:
            scorecard.rating = CustomerScoreCard.Rating.AA
        elif scorecard.overall_score >= 70:
            scorecard.rating = CustomerScoreCard.Rating.A
        elif scorecard.overall_score >= 60:
            scorecard.rating = CustomerScoreCard.Rating.BBB
        elif scorecard.overall_score >= 50:
            scorecard.rating = CustomerScoreCard.Rating.BB
        elif scorecard.overall_score >= 40:
            scorecard.rating = CustomerScoreCard.Rating.B
        else:
            scorecard.rating = CustomerScoreCard.Rating.C

        scorecard.save(
            update_fields=[
                'on_time_score',
                'pod_score',
                'claims_score',
                'detention_score',
                'accuracy_score',
                'overall_score',
                'rating',
                'updated_at',
            ]
        )


class CustomerScoreCardDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/customer-scorecards/<scorecard_id> — Manage customer scorecard."""

    permission_classes = [HasTenantMembership]

    def get(self, request, scorecard_id):
        scorecard = get_object_or_404(
            CustomerScoreCard.objects.select_related('customer', 'calculated_by').filter(tenant=request.tenant),
            id=scorecard_id,
        )
        return Response(
            {
                'id': str(scorecard.id),
                'customer_id': str(scorecard.customer_id),
                'customer_name': scorecard.customer.name,
                'period': scorecard.period,
                'period_start': str(scorecard.period_start),
                'period_end': str(scorecard.period_end),
                'total_orders': scorecard.total_orders,
                'on_time_deliveries': scorecard.on_time_deliveries,
                'late_deliveries': scorecard.late_deliveries,
                'on_time_percentage': str(scorecard.on_time_percentage),
                'total_deliveries': scorecard.total_deliveries,
                'pod_received_count': scorecard.pod_received_count,
                'pod_turnaround_avg_hours': str(scorecard.pod_turnaround_avg_hours)
                if scorecard.pod_turnaround_avg_hours
                else None,
                'pod_on_time_percentage': str(scorecard.pod_on_time_percentage),
                'total_claims': scorecard.total_claims,
                'claims_resolved': scorecard.claims_resolved,
                'claims_pending': scorecard.claims_pending,
                'claims_rejected': scorecard.claims_rejected,
                'claims_turnaround_avg_days': str(scorecard.claims_turnaround_avg_days)
                if scorecard.claims_turnaround_avg_days
                else None,
                'claims_value': str(scorecard.claims_value),
                'claims_resolved_value': str(scorecard.claims_resolved_value),
                'total_detention_incidents': scorecard.total_detention_incidents,
                'detention_hours_total': str(scorecard.detention_hours_total),
                'detention_charges': str(scorecard.detention_charges),
                'detention_recovered': str(scorecard.detention_recovered),
                'avg_detention_hours': str(scorecard.avg_detention_hours) if scorecard.avg_detention_hours else None,
                'invoice_accuracy_percentage': str(scorecard.invoice_accuracy_percentage),
                'document_accuracy_percentage': str(scorecard.document_accuracy_percentage),
                'communication_rating': str(scorecard.communication_rating) if scorecard.communication_rating else None,
                'on_time_score': str(scorecard.on_time_score),
                'pod_score': str(scorecard.pod_score),
                'claims_score': str(scorecard.claims_score),
                'detention_score': str(scorecard.detention_score),
                'accuracy_score': str(scorecard.accuracy_score),
                'overall_score': str(scorecard.overall_score),
                'rating': scorecard.rating,
                'calculated_at': scorecard.calculated_at.isoformat(),
                'calculated_by': scorecard.calculated_by.email if scorecard.calculated_by else None,
            }
        )

    def put(self, request, scorecard_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update scorecards.')

        scorecard = get_object_or_404(CustomerScoreCard.objects.filter(tenant=request.tenant), id=scorecard_id)

        action = request.data.get('action')
        if action == 'recalculate':
            self._calculate_scorecard(scorecard)
            return Response({'message': 'Scorecard recalculated successfully'})

        return Response({'message': 'Scorecards are auto-calculated. Use action=recalculate to refresh.'})


class CustomerScoreCardBulkCalculate(APIView):
    """POST /api/v1/fleet/customer-scorecards/bulk-calculate — Calculate scorecards for multiple customers."""

    permission_classes = [HasTenantMembership]

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can calculate scorecards.')

        period = request.data.get('period', 'MONTHLY')
        period_start = request.data.get('period_start')
        period_end = request.data.get('period_end')
        customer_ids = request.data.get('customer_ids')

        if not period_start or not period_end:
            raise ValidationError({'error': 'period_start and period_end are required.'})

        from .models import FleetCustomer

        customers = FleetCustomer.objects.filter(tenant=request.tenant, status='ACTIVE')
        if customer_ids:
            customers = customers.filter(id__in=customer_ids)

        created = 0
        updated = 0
        for customer in customers:
            scorecard, created = CustomerScoreCard.objects.get_or_create(
                tenant=request.tenant,
                customer=customer,
                period=period,
                period_start=period_start,
                period_end=period_end,
                defaults={'calculated_by': request.user},
            )
            if created:
                created += 1
            else:
                updated += 1
            # Always recalculate
            scorecard = CustomerScoreCardListCreate()
            scorecard._calculate_scorecard(scorecard)

        return Response(
            {
                'created': created,
                'updated': updated,
                'message': f'Calculated scorecards for {created + updated} customers',
            }
        )


from rest_framework.views import APIView
