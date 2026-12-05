from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid4

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from accounts.permissions import HasTenantMembership
from audit.models import AuditLog
from config.branch_scope import get_selected_branch, get_user_assigned_branches, scope_to_selected_branch
from fleet.models import FleetCustomer
from fleet.serializers import TransportOrderSerializer
from fleet_billing.models import TransportOrder
from tenants.models import Branch, default_branch_for

from .models import Lead, Quotation, QuotationLine
from .serializers import (
    LeadSerializer,
    QuoteCreate,
    QuoteDetailSerializer,
    QuoteListSerializer,
    QuoteStatus,
    QuoteTerms,
)


def record_event(request, record, action, **metadata):
    lead = record.lead if isinstance(record, Quotation) else record
    AuditLog.objects.create(
        tenant=request.tenant,
        branch=lead.branch,
        actor=request.user,
        object_type=type(record).__name__,
        object_id=str(record.pk),
        action=action,
        metadata=metadata,
    )


def set_stage(request, lead, next_stage):
    if lead.stage != next_stage:
        before = lead.stage
        lead.stage = next_stage
        lead.save(update_fields=('stage', 'updated_at'))
        record_event(request, lead, 'COMMERCIAL_LEAD_UPDATED', previous_stage=before, stage=next_stage)


class CommercialView:
    permission_classes = [HasTenantMembership]

    def scope(self, queryset, prefix=''):
        rows = queryset.filter(**{f'{prefix}tenant': self.request.tenant})
        return scope_to_selected_branch(rows, self.request, f'{prefix}branch')

    def lead_branch(self):
        branch = get_selected_branch(self.request)
        if branch:
            return branch
        assigned = get_user_assigned_branches(self.request)
        if assigned is None:
            return default_branch_for(self.request.tenant.pk)
        branches = list(Branch.objects.filter(tenant=self.request.tenant, pk__in=assigned)[:2])
        if len(branches) != 1:
            raise ValidationError({'branch': 'Select a branch before creating a lead.'})
        return branches[0]


class LeadList(CommercialView, generics.ListCreateAPIView):
    serializer_class = LeadSerializer

    def get_queryset(self):
        return self.scope(Lead.objects.select_related('branch'))

    def list(self, request, *args, **kwargs):
        rows = self.get_queryset()
        search = request.query_params.get('search', '').strip()[:200]
        if search:
            rows = rows.filter(
                Q(title__icontains=search) | Q(company_name__icontains=search) | Q(contact_name__icontains=search)
            )
        counts = {row['stage']: row['total'] for row in rows.order_by().values('stage').annotate(total=Count('pk'))}
        stage = request.query_params.get('stage')
        if stage:
            rows = rows.filter(stage=stage)
        response = self.get_paginated_response(self.get_serializer(self.paginate_queryset(rows), many=True).data)
        response.data['stage_counts'] = counts
        return response

    @transaction.atomic
    def perform_create(self, serializer):
        lead = serializer.save(tenant=self.request.tenant, branch=self.lead_branch(), created_by=self.request.user)
        record_event(self.request, lead, 'COMMERCIAL_LEAD_CREATED', stage=lead.stage)


class LeadDetail(CommercialView, generics.RetrieveAPIView):
    serializer_class = LeadSerializer

    def get_queryset(self):
        return self.scope(Lead.objects.select_related('branch'))

    @transaction.atomic
    def patch(self, request, pk):
        lead = get_object_or_404(self.get_queryset().select_for_update(of=('self',)), pk=pk)
        before = lead.stage
        serializer = self.get_serializer(lead, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        after = serializer.validated_data.get('stage', before)
        if after != Lead.Stage.WON and lead.quotations.filter(status=Quotation.Status.ACCEPTED).exists():
            raise ValidationError({'stage': 'This lead has an accepted quotation and must remain Won.'})
        serializer.save()
        record_event(request, lead, 'COMMERCIAL_LEAD_UPDATED', previous_stage=before, stage=after)
        return Response(serializer.data)


def save_quote_terms(quotation, rows):
    lines = []
    for index, row in enumerate(rows, start=1):
        amount = (row['quantity'] * row['unit_price']).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        lines.append(QuotationLine(quotation=quotation, position=index, amount=amount, **row))
    quotation.total = sum(line.amount for line in lines)
    quotation.save()
    quotation.lines.all().delete()
    QuotationLine.objects.bulk_create(lines)


class QuoteAccess(CommercialView):
    def get_queryset(self):
        return self.scope(Quotation.objects.select_related('lead__branch', 'lead__tenant'), prefix='lead__')


class QuoteList(QuoteAccess, generics.ListAPIView):
    serializer_class = QuoteListSerializer

    def get_queryset(self):
        rows = super().get_queryset()
        search = self.request.query_params.get('search', '').strip()[:200]
        if search:
            rows = rows.filter(
                Q(reference__icontains=search) | Q(title__icontains=search) | Q(company_name__icontains=search)
            )
        lead_id = self.request.query_params.get('lead')
        if lead_id:
            try:
                rows = rows.filter(lead_id=UUID(lead_id))
            except ValueError:
                raise ValidationError({'lead': 'Choose a valid lead.'}) from None
        state = self.request.query_params.get('status')
        expired = Q(status__in=(Quotation.Status.DRAFT, Quotation.Status.SENT), valid_until__lt=timezone.localdate())
        if state == 'EXPIRED':
            return rows.filter(expired)
        return rows.filter(status=state).exclude(expired) if state else rows

    @transaction.atomic
    def post(self, request):
        serializer = QuoteCreate(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        lead = get_object_or_404(self.scope(Lead.objects.select_for_update()), pk=values.pop('lead'))
        if lead.stage == Lead.Stage.LOST:
            raise ValidationError({'lead': 'Reopen this lead before creating a quotation.'})
        key = values.pop('request_id', uuid4())
        rows = values.pop('lines')
        quotation, created = Quotation.objects.get_or_create(
            pk=key,
            defaults={
                **values,
                'lead': lead,
                'reference': f'QT-{key.hex.upper()}',
                'company_name': lead.company_name,
                'contact_name': lead.contact_name,
                'email': lead.email,
                'created_by': request.user,
            },
        )
        if quotation.lead_id != lead.pk:
            raise ValidationError({'request_id': 'Start a new quotation request.'})
        if created:
            save_quote_terms(quotation, rows)
            record_event(request, quotation, 'COMMERCIAL_QUOTATION_CREATED')
            if lead.stage in {Lead.Stage.NEW, Lead.Stage.QUALIFIED}:
                set_stage(request, lead, Lead.Stage.PROPOSAL)
        return Response(
            QuoteDetailSerializer(quotation).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class QuoteDetail(QuoteAccess, generics.RetrieveAPIView):
    serializer_class = QuoteDetailSerializer

    @transaction.atomic
    def patch(self, request, pk):
        quotation = get_object_or_404(self.get_queryset().select_for_update(of=('self',)), pk=pk)
        if quotation.status != Quotation.Status.DRAFT:
            raise ValidationError('Only draft quotations can be edited.')
        serializer = QuoteTerms(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        rows = values.pop('lines')
        for field, value in values.items():
            setattr(quotation, field, value)
        save_quote_terms(quotation, rows)
        record_event(request, quotation, 'COMMERCIAL_QUOTATION_UPDATED')
        return Response(self.get_serializer(quotation).data)


class QuoteTransition(QuoteAccess, generics.GenericAPIView):
    serializer_class = QuoteStatus
    transitions = {
        Quotation.Status.DRAFT: {Quotation.Status.SENT, Quotation.Status.CANCELLED},
        Quotation.Status.SENT: {Quotation.Status.ACCEPTED, Quotation.Status.DECLINED, Quotation.Status.CANCELLED},
    }

    @transaction.atomic
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        next_status = serializer.validated_data['status']
        quotation = get_object_or_404(self.get_queryset().select_for_update(of=('self',)), pk=pk)
        previous = quotation.status
        if next_status == previous:
            return Response(QuoteDetailSerializer(quotation).data)
        if next_status not in self.transitions.get(previous, set()):
            raise ValidationError({'status': 'That status change is unavailable.'})
        if quotation.tracking_status == 'EXPIRED' and next_status != Quotation.Status.CANCELLED:
            raise ValidationError({'status': 'This quotation has expired.'})
        if next_status == Quotation.Status.ACCEPTED:
            lead = Lead.objects.select_for_update().get(pk=quotation.lead_id)
            if lead.stage == Lead.Stage.LOST or lead.quotations.filter(status=Quotation.Status.ACCEPTED).exists():
                raise ValidationError({'status': 'The lead is lost or already has an accepted quotation.'})
            set_stage(request, lead, Lead.Stage.WON)
        quotation.status = next_status
        if next_status == Quotation.Status.SENT:
            quotation.sent_at = timezone.now()
        else:
            quotation.decided_at = timezone.now()
        quotation.save(update_fields=('status', 'sent_at', 'decided_at', 'updated_at'))
        record_event(request, quotation, 'COMMERCIAL_QUOTATION_STATUS', previous_status=previous, status=next_status)
        return Response(QuoteDetailSerializer(quotation).data)


class QuoteOrder(QuoteAccess, generics.GenericAPIView):
    serializer_class = TransportOrderSerializer

    def customer_for_quotation(self, quotation):
        branch = Branch.objects.select_for_update().get(pk=quotation.lead.branch_id)
        name = quotation.company_name[:180]
        matches = list(
            FleetCustomer.objects.filter(
                tenant=quotation.lead.tenant, branch=branch, name__iexact=name, status=FleetCustomer.Status.ACTIVE
            )[:2]
        )
        if len(matches) > 1:
            raise ValidationError({'customer_id': 'Select the customer account for this order.'})
        if matches:
            return matches[0]
        return FleetCustomer.objects.create(
            tenant=quotation.lead.tenant,
            branch=branch,
            name=name,
            contact_name=quotation.contact_name,
            email=quotation.email,
        )

    @transaction.atomic
    def post(self, request, pk):
        quotation = get_object_or_404(self.get_queryset().select_for_update(of=('self',)), pk=pk)
        if quotation.status != Quotation.Status.ACCEPTED:
            raise ValidationError({'quotation': 'Only accepted quotations can become transport orders.'})
        context = {'tenant': request.tenant, 'request': request, 'allow_zero_freight': True}
        order = (
            TransportOrder.objects.filter(quotation=quotation, tenant=request.tenant).select_related('customer').first()
        )
        if order:
            return Response(self.serializer_class(order, context=context).data)

        if not isinstance(request.data, Mapping):
            raise ValidationError('Enter the transport order details.')
        values = request.data.copy()
        values['agreed_amount'] = str(quotation.total)
        values.setdefault('order_number', f'ORD-{quotation.reference}')
        try:
            with transaction.atomic():
                if serializers.BooleanField().run_validation(values.get('create_customer', False)):
                    values['customer_id'] = self.customer_for_quotation(quotation).pk
                serializer = self.serializer_class(data=values, context=context)
                serializer.is_valid(raise_exception=True)
                order = serializer.save(
                    tenant=request.tenant,
                    branch_id=quotation.lead.branch_id,
                    quotation=quotation,
                    created_by=request.user,
                )
        except IntegrityError:
            return Response({'error': 'An order with this number already exists in this workspace.'}, status=409)
        record_event(
            request,
            quotation,
            'COMMERCIAL_QUOTATION_ORDER_CREATED',
            order_id=str(order.pk),
            order_number=order.order_number,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class QuotePDF(QuoteAccess, generics.GenericAPIView):
    serializer_class = QuoteDetailSerializer

    def get(self, request, pk):
        from .pdf import render_quote

        quotation = self.get_object()
        return FileResponse(
            render_quote(quotation),
            as_attachment=True,
            filename=f'{quotation.reference}.pdf',
            content_type='application/pdf',
        )
