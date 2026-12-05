from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .models import (
    CustomerBillingContract,
    CustomerServiceRate,
    FleetCustomer,
    FleetTrip,
    FleetTripManifestItem,
    TransportInvoice,
    TransportOrder,
    TripBillableService,
    TripRevenueLine,
)

FINANCE = {Membership.Role.OWNER, Membership.Role.FINANCE}
OPERATIONS = FINANCE | {Membership.Role.FLEET, Membership.Role.PURCHASE}
CENT = Decimal('0.01')


def log_event(request, action, record, metadata=None):
    AuditLog.objects.create(
        tenant=request.tenant,
        actor=request.user,
        action=action,
        object_type=type(record).__name__,
        object_id=str(record.pk),
        metadata=metadata or {},
    )


def active_contract(customer_id, day):
    return (
        CustomerBillingContract.objects.filter(customer_id=customer_id, starts_on__lte=day)
        .filter(Q(ends_on__isnull=True) | Q(ends_on__gte=day))
        .first()
    )


class RateSerializer(serializers.ModelSerializer):
    unit_rate = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=CENT)

    class Meta:
        model = CustomerServiceRate
        fields = ('id', 'code', 'name', 'unit', 'unit_rate')

    def validate_code(self, value):
        code = value.lower()
        if code in {'freight', 'detention'}:
            raise serializers.ValidationError('Freight and detention have dedicated billing lines.')
        return code


class ContractSerializer(serializers.ModelSerializer):
    freight_rate = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=CENT)
    rates = RateSerializer(many=True, read_only=True)

    class Meta:
        model = CustomerBillingContract
        fields = (
            'id',
            'customer',
            'reference',
            'starts_on',
            'ends_on',
            'freight_rate',
            'payment_days',
            'terms',
            'rates',
        )

    def validate_customer(self, customer):
        if customer.tenant_id != self.context['tenant'].id:
            raise serializers.ValidationError('Select a customer in this workspace.')
        return customer

    def validate(self, attrs):
        if attrs.get('ends_on') and attrs['ends_on'] < attrs['starts_on']:
            raise serializers.ValidationError({'ends_on': 'End date must be on or after the start date.'})
        return attrs


class Contracts(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role not in OPERATIONS:
            raise PermissionDenied()
        rows = (
            CustomerBillingContract.objects.filter(tenant=request.tenant)
            .prefetch_related('rates')
            .order_by('-starts_on', '-id')
        )
        data = ContractSerializer(rows, many=True).data
        if request.membership.role not in FINANCE:
            for contract in data:
                contract.pop('terms', None)
        return Response(data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in FINANCE:
            raise PermissionDenied()
        serializer = ContractSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        customer = FleetCustomer.objects.select_for_update().get(pk=values['customer'].pk, tenant=request.tenant)
        overlapping = customer.billing_contracts.filter(Q(ends_on__isnull=True) | Q(ends_on__gte=values['starts_on']))
        if values.get('ends_on'):
            overlapping = overlapping.filter(starts_on__lte=values['ends_on'])
        if overlapping.exists():
            raise ValidationError({'error': 'This customer already has a contract covering part of that date range.'})
        if customer.billing_contracts.filter(reference=values['reference']).exists():
            raise ValidationError({'error': 'This contract reference already exists for the customer.'})
        contract = serializer.save(tenant=request.tenant, customer=customer)
        log_event(request, 'AR_CONTRACT_CREATED', contract)
        return Response(serializer.data, status=201)


class ContractRates(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, contract_id):
        if request.membership.role not in FINANCE:
            raise PermissionDenied()
        contract = get_object_or_404(
            CustomerBillingContract.objects.select_for_update(), tenant=request.tenant, pk=contract_id
        )
        serializer = RateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if contract.rates.filter(code=serializer.validated_data['code']).exists():
            raise ValidationError({'error': 'A service with this code already exists on the contract.'})
        rate = serializer.save(contract=contract)
        log_event(request, 'AR_SERVICE_RATE_CREATED', rate, {'contract_id': str(contract.pk)})
        return Response(serializer.data, status=201)


class ServiceCaptureSerializer(serializers.Serializer):
    order_id = serializers.UUIDField()
    rate_id = serializers.IntegerField(min_value=1)
    quantity = serializers.DecimalField(max_digits=9, decimal_places=3, min_value=Decimal('0.001'))
    note = serializers.CharField(max_length=240, allow_blank=True, default='')


class TripServices(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        if request.membership.role not in OPERATIONS:
            raise PermissionDenied()
        trip = get_object_or_404(FleetTrip, pk=trip_id, tenant=request.tenant)
        return Response(
            [
                {
                    'id': row.pk,
                    'order_id': str(row.order_id),
                    'rate_id': row.rate_id,
                    'service': row.rate.name,
                    'unit': row.rate.unit,
                    'quantity': str(row.quantity),
                    'note': row.note,
                }
                for row in trip.billable_services.select_related('rate').order_by('id')
            ]
        )

    @transaction.atomic
    def put(self, request, trip_id):
        if request.membership.role not in OPERATIONS:
            raise PermissionDenied()
        trip = get_object_or_404(FleetTrip.objects.select_for_update(), pk=trip_id, tenant=request.tenant)
        if trip.delivery_at or trip.status not in {FleetTrip.Status.DRAFT, FleetTrip.Status.IN_PROGRESS}:
            return Response({'error': 'Service quantities are locked once delivery is finished.'}, status=409)
        serializer = ServiceCaptureSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = get_object_or_404(TransportOrder, pk=data['order_id'], tenant=request.tenant)
        carries_order = (
            trip.transport_order_id == order.pk
            or trip.manifest_items.filter(order=order).exclude(status=FleetTripManifestItem.Status.CANCELLED).exists()
        )
        if not carries_order:
            raise ValidationError({'error': 'Choose an order assigned to this trip.'})
        contract = active_contract(order.customer_id, timezone.localdate())
        rate = get_object_or_404(CustomerServiceRate, pk=data['rate_id'], contract=contract)
        row, created = TripBillableService.objects.update_or_create(
            trip=trip,
            order=order,
            rate=rate,
            defaults={'quantity': data['quantity'], 'note': data['note'], 'recorded_by': request.user},
        )
        log_event(request, 'AR_TRIP_SERVICE_SAVED', row, {'quantity': str(row.quantity), 'order_id': str(order.pk)})
        return Response({'id': row.pk}, status=201 if created else 200)


def contract_invoice_terms(trip, order, contract):
    """Resolve a delivery against its contract and snapshot the billed quantities and rates."""
    if order.status != TransportOrder.Status.DELIVERED or not trip.delivery_at:
        return None, 'The order is not fully delivered.'
    if not trip.delivery_proof_id and not trip.delivery_signature_name.strip():
        return None, 'Delivery proof or a recipient name is required.'
    if (
        FleetTripManifestItem.objects.filter(order=order)
        .exclude(status=FleetTripManifestItem.Status.CANCELLED)
        .exclude(trip_id=trip.pk)
        .exclude(trip__status=FleetTrip.Status.CANCELLED)
        .exists()
    ):
        return None, 'Split shipments require manual billing review.'
    if order.agreed_amount is not None and order.agreed_amount != contract.freight_rate:
        return None, 'The agreed freight differs from the contract freight rate.'
    detention = TripRevenueLine.objects.filter(
        trip=trip,
        tenant=trip.tenant,
        detention_appointment__order=order,
    )
    if detention.exclude(status=TripRevenueLine.ReviewStatus.APPROVED).exists():
        return None, 'Approve pending detention revenue before invoicing.'
    lines = [
        {
            'label': 'Freight',
            'unit': 'shipment',
            'quantity': '1',
            'unit_rate': str(contract.freight_rate),
            'amount': str(contract.freight_rate),
        }
    ]
    for service in trip.billable_services.filter(order=order).select_related('rate').order_by('id'):
        if service.rate.contract_id != contract.pk:
            return None, 'A captured service uses a different contract version.'
        amount = (service.quantity * service.rate.unit_rate).quantize(CENT, rounding=ROUND_HALF_UP)
        lines.append(
            {
                'label': service.rate.name,
                'service_code': service.rate.code,
                'service_id': service.pk,
                'unit': service.rate.unit,
                'quantity': str(service.quantity),
                'unit_rate': str(service.rate.unit_rate),
                'amount': str(amount),
            }
        )
    for charge in detention.filter(is_estimated=False).order_by('id'):
        lines.append(
            {
                'label': charge.description,
                'unit': 'charge',
                'quantity': '1',
                'unit_rate': str(charge.amount),
                'amount': str(charge.amount),
            }
        )
    if sum(Decimal(line['amount']) for line in lines) >= Decimal('10000000000000000'):
        return None, 'The contract charges exceed the maximum invoice amount.'
    return {'contract_id': contract.pk, 'contract_reference': contract.reference, 'lines': lines}, None


def assess_draft(trip, order):
    from .closeout import assess_order, trip_blockers

    if not trip or not trip.delivery_at:
        return 'Finish the trip in the Trip Register before invoicing.'
    _, _, blockers = assess_order(trip, order, trip_blockers(trip))
    return ' '.join(blockers) or None


def delivery_trip(order, *, lock=False):
    manifest = FleetTripManifestItem.objects.filter(trip_id=OuterRef('pk'), order=order).exclude(
        status=FleetTripManifestItem.Status.CANCELLED
    )
    trips = (
        FleetTrip.objects.filter(tenant_id=order.tenant_id, delivery_at__isnull=False)
        .exclude(status=FleetTrip.Status.CANCELLED)
        .filter(Q(transport_order=order) | Q(Exists(manifest)))
        .order_by('-delivery_at', 'id')
    )
    return (trips.select_for_update() if lock else trips).first()


class BillingReadiness(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role not in OPERATIONS:
            raise PermissionDenied()
        rows = TransportOrder.objects.filter(tenant=request.tenant, status=TransportOrder.Status.DELIVERED)
        search = request.query_params.get('q', '').strip()[:100]
        if search:
            rows = rows.filter(Q(order_number__icontains=search) | Q(customer__name__icontains=search))
        rows = rows.select_related('customer', 'customer_invoice__trip').order_by('-updated_at', 'id')
        paginator = PageNumberPagination()
        paginator.page_size = 25
        results = []
        for order in paginator.paginate_queryset(rows, request, view=self):
            invoice = getattr(order, 'customer_invoice', None)
            trip = invoice.trip if invoice else delivery_trip(order)
            if invoice:
                status = 'BLOCKED' if invoice.status == TransportInvoice.Status.CANCELLED else 'DRAFTED'
                reason = (
                    'The existing invoice is cancelled. Review it in Customer invoices.'
                    if status == 'BLOCKED'
                    else None
                )
            else:
                reason = assess_draft(trip, order)
                status = 'BLOCKED' if reason else 'READY'
            results.append(
                {
                    'id': str(order.pk),
                    'order_number': order.order_number,
                    'customer': order.customer.name,
                    'trip_number': trip.trip_number if trip else None,
                    'status': status,
                    'reason': reason,
                    'invoice_number': invoice.invoice_number if invoice else None,
                    'invoice_status': invoice.status if invoice else None,
                    'can_retry': not invoice and request.membership.role in FINANCE,
                }
            )
        return paginator.get_paginated_response(results)


class RetryOrderDraft(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, order_id):
        if request.membership.role not in FINANCE:
            raise PermissionDenied()
        order = get_object_or_404(TransportOrder, tenant=request.tenant, pk=order_id)
        trip = delivery_trip(order, lock=True)
        if not trip:
            return Response({'error': 'No completed delivery was found for this order.'}, status=409)
        from .closeout import prepare_drafts

        results = prepare_drafts(trip, actor=request.user, order_id=order.pk)
        if not results:
            return Response(
                {'error': 'No applicable contract was found, or this order already has an invoice.'}, status=409
            )
        result = results[0]
        if not result['created']:
            return Response({'error': result['reason'] or 'This order already has an invoice.'}, status=409)
        return Response(result, status=201)
