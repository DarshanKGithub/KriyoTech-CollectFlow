from datetime import timedelta
from decimal import Decimal

from django.db.models import F, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import HasTenantMembership
from fleet_trips.models import ShipmentAccessLink

from .models import (
    FleetExceptionCase,
    FleetTrip,
    GSTEwayBill,
    LorryReceipt,
    TransportCollection,
    TransportCreditNote,
    TransportInvoice,
    TripDeliveryProof,
)
from .shipment_portal import delivery_notice_token


class PublicBillingPortal(APIView):
    """Public billing portal for customers - accessible via shipment link token."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def _get_link(self, token):
        from accounts.workspace_access import workspace_access_denial

        from .access import fleet_enabled

        links = ShipmentAccessLink.objects.filter(
            expires_at__gt=timezone.now(),
            revoked_at__isnull=True,
            tenant__is_deleted=False,
        ).select_related('tenant', 'trip__transport_order__customer')
        if token.startswith('pod.'):
            try:
                link_id = UUID(token.split('.')[1])
            except ValueError:
                return None
            link = links.filter(pk=link_id, notify_email__gt='', consent_note__gt='').first()
            if not link or not constant_time_compare(token, delivery_notice_token(link)):
                return None
        else:
            link = links.filter(token_hash=hashlib.sha256(token.encode()).hexdigest()).first()
        return (
            link
            if link
            and not workspace_access_denial(link.tenant, method='GET')
            and fleet_enabled(link.tenant, 'fleet_portal')
            else None
        )

    def get(self, request, token):
        link = self._get_link(token)
        if not link:
            return Response({'error': 'Invalid or expired billing portal link.'}, status=404)

        trip = link.trip
        order = trip.transport_order
        if not order:
            return Response({'error': 'No order associated with this shipment.'}, status=404)

        customer = order.customer
        tenant = link.tenant

        # Get invoices for this customer (all, not just this trip)
        invoices = (
            TransportInvoice.objects.filter(tenant=tenant, customer=customer)
            .exclude(status='DRAFT')
            .order_by('-invoice_date')
        )

        # Filter by status if provided
        status_filter = request.query_params.get('status')
        if status_filter:
            invoices = invoices.filter(status=status_filter)

        # Date range filter
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        if date_from:
            invoices = invoices.filter(invoice_date__gte=date_from)
        if date_to:
            invoices = invoices.filter(invoice_date__lte=date_to)

        # Pagination
        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 20)), 100)
        start = (page - 1) * page_size
        end = start + page_size

        total = invoices.count()
        items = invoices[start:end]

        invoice_results = []
        for inv in items:
            # Get collections for this invoice
            collections = TransportCollection.objects.filter(tenant=inv.tenant, invoice=inv).order_by('-received_date')

            paid_amount = sum(c.amount for c in collections)
            outstanding = inv.amount - paid_amount

            # Get POD for this invoice's trip
            trip = FleetTrip.objects.filter(tenant=inv.tenant, transport_order=inv.order).first()
            pod_available = False
            if trip:
                pod_available = TripDeliveryProof.objects.filter(trip=trip).exists()

            # Get e-way bill
            eway_bill = (
                GSTEwayBill.objects.filter(tenant=inv.tenant, eway_bill_number=inv.eway_bill_number).first()
                if inv.eway_bill_number
                else None
            )

            # Get Lorry Receipt
            lr = LorryReceipt.objects.filter(tenant=inv.tenant, order=inv.order).first()

            invoice_results.append(
                {
                    'id': str(inv.id),
                    'invoice_number': inv.invoice_number,
                    'invoice_date': str(inv.invoice_date),
                    'due_date': str(inv.due_date) if inv.due_date else None,
                    'amount': str(inv.amount),
                    'taxable_amount': str(inv.taxable_amount) if inv.taxable_amount else None,
                    'cgst_amount': str(inv.cgst_amount),
                    'sgst_amount': str(inv.sgst_amount),
                    'igst_amount': str(inv.igst_amount),
                    'total_tax': str(inv.cgst_amount + inv.sgst_amount + inv.igst_amount + inv.cess_amount),
                    'status': inv.status,
                    'outstanding': str(outstanding.quantize(Decimal('0.01'))),
                    'paid_amount': str(paid_amount.quantize(Decimal('0.01'))),
                    'pod_available': pod_available,
                    'eway_bill_number': inv.eway_bill_number,
                    'lr_number': lr.lr_number if lr else None,
                    'collections': [
                        {
                            'id': str(c.id),
                            'amount': str(c.amount),
                            'received_date': str(c.received_date),
                            'method': c.method,
                            'reference': c.reference,
                        }
                        for c in collections
                    ],
                    'eway_bill': {
                        'number': eway_bill.eway_bill_number if eway_bill else None,
                        'date': str(eway_bill.eway_bill_date) if eway_bill else None,
                    }
                    if eway_bill
                    else None,
                    'lr': {
                        'number': lr.lr_number if lr else None,
                        'date': str(lr.lr_date) if lr else None,
                    }
                    if lr
                    else None,
                }
            )

        # Get summary stats
        total_outstanding = sum(Decimal(inv['outstanding']) for inv in invoice_results)
        total_paid = sum(Decimal(inv['paid_amount']) for inv in invoice_results)

        return Response(
            {
                'customer': {
                    'id': str(customer.id),
                    'name': customer.name,
                    'gstin': customer.gstin,
                    'email': customer.email,
                    'phone': customer.phone,
                },
                'summary': {
                    'total_invoices': total,
                    'total_outstanding': str(Decimal(str(total_outstanding)).quantize(Decimal('0.01'))),
                    'total_paid': str(Decimal(str(total_paid)).quantize(Decimal('0.01'))),
                    'overdue_count': sum(
                        1
                        for inv in invoice_results
                        if inv['due_date']
                        and inv['status'] in ['ISSUED', 'PARTIALLY_PAID']
                        and inv['due_date'] < str(timezone.localdate())
                    ),
                },
                'invoices': {
                    'results': invoice_results,
                    'total': total,
                    'page': page,
                    'page_size': page_size,
                    'total_pages': (total + page_size - 1) // page_size,
                },
            }
        )

    def post(self, request, token):
        """Raise a dispute on an invoice."""
        link = self._get_link(token)
        if not link:
            return Response({'error': 'Invalid or expired billing portal link.'}, status=404)

        invoice_id = request.data.get('invoice_id')
        if not invoice_id:
            return Response({'error': 'invoice_id is required.'}, status=400)

        invoice = get_object_or_404(TransportInvoice.objects.filter(tenant=link.tenant), id=invoice_id)

        if invoice.status not in ['ISSUED', 'PARTIALLY_PAID', 'OVERDUE']:
            return Response({'error': 'Can only dispute issued/overdue invoices.'}, status=400)

        dispute_type = request.data.get('dispute_type', 'AMOUNT')
        description = request.data.get('description', '').strip()
        claimed_amount = (
            Decimal(str(request.data.get('claimed_amount', '0'))) if request.data.get('claimed_amount') else None
        )

        if not description or len(description) < 10:
            return Response({'error': 'Dispute description must be at least 10 characters.'}, status=400)

        # Check if dispute already exists
        from .models import FleetExceptionCase

        existing = FleetExceptionCase.objects.filter(
            tenant=link.tenant, evidence__invoice_id=str(invoice_id), status__in=['OPEN', 'IN_PROGRESS', 'ACKNOWLEDGED']
        ).first()
        if existing:
            return Response(
                {'error': 'Dispute already exists for this invoice.', 'existing_case_id': str(existing.id)}, status=400
            )

        case = FleetExceptionCase.objects.create(
            tenant=link.tenant,
            source_key=f'billing_dispute:{secrets.token_hex(16)}',
            category='BILLING_DISPUTE',
            evidence={
                'invoice_id': str(invoice_id),
                'invoice_number': invoice.invoice_number,
                'dispute_type': dispute_type,
                'description': description,
                'claimed_amount': str(claimed_amount) if claimed_amount else None,
                'portal_id': str(self._get_link(token).id) if self._get_link(token) else None,
            },
            due_at=timezone.now() + timedelta(days=7),
        )

        return Response(
            {
                'id': str(case.id),
                'reference': case.source_key,
                'status': case.status,
                'message': 'Dispute raised successfully. Our team will review within 48 hours.',
            },
            status=201,
        )


class CustomerBillingPortal(APIView):
    """Authenticated customer billing portal - requires login."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Get customer's billing dashboard."""
        customer = request.user.customer_profile if hasattr(request.user, 'customer_profile') else None
        if not customer:
            return Response({'error': 'No customer profile linked to this user.'}, status=403)

        tenant = request.tenant

        # Get invoices
        invoices = (
            TransportInvoice.objects.filter(tenant=tenant, customer=customer)
            .exclude(status='DRAFT')
            .order_by('-invoice_date')
        )

        # Filter
        status_filter = request.query_params.get('status')
        if status_filter:
            invoices = invoices.filter(status=status_filter)

        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        if date_from:
            invoices = invoices.filter(invoice_date__gte=date_from)
        if date_to:
            invoices = invoices.filter(invoice_date__lte=date_to)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 20)), 100)
        start = (page - 1) * page_size
        end = start + page_size

        total = invoices.count()
        items = invoices[start:end]

        results = []
        for inv in items:
            collections = TransportCollection.objects.filter(tenant=tenant, invoice=inv).order_by('-received_date')

            paid_amount = sum(c.amount for c in collections)
            outstanding = inv.amount - paid_amount

            results.append(
                {
                    'id': str(inv.id),
                    'invoice_number': inv.invoice_number,
                    'invoice_date': str(inv.invoice_date),
                    'due_date': str(inv.due_date) if inv.due_date else None,
                    'amount': str(inv.amount),
                    'outstanding': str(outstanding.quantize(Decimal('0.01'))),
                    'paid_amount': str(paid_amount.quantize(Decimal('0.01'))),
                    'status': inv.status,
                    'eway_bill_number': inv.eway_bill_number,
                    'lr_number': LorryReceipt.objects.filter(tenant=inv.tenant, order=inv.order).first().lr_number
                    if LorryReceipt.objects.filter(tenant=inv.tenant, order=inv.order).exists()
                    else None,
                    'collections_count': collections.count(),
                }
            )

        # Summary
        total_outstanding = invoices.filter(status__in=['ISSUED', 'PARTIALLY_PAID', 'OVERDUE']).aggregate(
            total=Sum(F('amount') - F('collections__amount'))
        )['total'] or Decimal('0.00')

        return Response(
            {
                'summary': {
                    'total_invoices': total,
                    'total_outstanding': str(total_outstanding.quantize(Decimal('0.01'))),
                    'overdue_count': TransportInvoice.objects.filter(
                        tenant=tenant,
                        customer=customer,
                        status__in=['ISSUED', 'PARTIALLY_PAID'],
                        due_date__lt=timezone.localdate(),
                    ).count(),
                },
                'invoices': {
                    'results': results,
                    'total': total,
                    'page': page,
                    'page_size': page_size,
                    'total_pages': (total + page_size - 1) // page_size,
                },
            }
        )

    def post(self, request):
        """Raise a dispute on an invoice."""
        invoice_id = request.data.get('invoice_id')
        if not invoice_id:
            return Response({'error': 'invoice_id is required.'}, status=400)

        invoice = get_object_or_404(TransportInvoice.objects.filter(tenant=request.tenant), id=invoice_id)

        dispute_type = request.data.get('dispute_type', 'AMOUNT')
        description = request.data.get('description', '').strip()
        claimed_amount = (
            Decimal(str(request.data.get('claimed_amount', '0'))) if request.data.get('claimed_amount') else None
        )

        if not description or len(description) < 10:
            return Response({'error': 'Dispute description must be at least 10 characters.'}, status=400)

        from .models import FleetExceptionCase

        existing = FleetExceptionCase.objects.filter(
            tenant=request.tenant,
            evidence__invoice_id=str(invoice_id),
            status__in=['OPEN', 'IN_PROGRESS', 'ACKNOWLEDGED'],
        ).first()
        if existing:
            return Response(
                {'error': 'Dispute already exists for this invoice.', 'existing_case_id': str(existing.id)}, status=400
            )

        case = FleetExceptionCase.objects.create(
            tenant=request.tenant,
            source_key=f'billing_dispute:{secrets.token_hex(16)}',
            category='BILLING_DISPUTE',
            evidence={
                'invoice_id': str(invoice_id),
                'invoice_number': invoice.invoice_number,
                'dispute_type': dispute_type,
                'description': description,
                'claimed_amount': str(claimed_amount) if claimed_amount else None,
            },
            due_at=timezone.now() + timedelta(days=7),
        )

        return Response(
            {
                'id': str(case.id),
                'reference': case.source_key,
                'status': case.status,
                'message': 'Dispute raised successfully. Our team will review within 48 hours.',
            },
            status=201,
        )


class CustomerStatementView(APIView):
    """GET /api/v1/fleet/customer/statements — Generate account statement."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        customer = request.user.customer_profile if hasattr(request.user, 'customer_profile') else None
        if not customer:
            return Response({'error': 'No customer profile linked to this user.'}, status=403)

        tenant = request.tenant
        date_from = request.query_params.get('date_from', (timezone.localdate() - timedelta(days=90)).isoformat())
        date_to = request.query_params.get('date_to', timezone.localdate().isoformat())

        # Get all transactions
        invoices = (
            TransportInvoice.objects.filter(
                tenant=tenant, customer=customer, invoice_date__gte=date_from, invoice_date__lte=date_to
            )
            .exclude(status='DRAFT')
            .order_by('invoice_date')
        )

        collections = TransportCollection.objects.filter(
            tenant=tenant, invoice__customer=customer, received_date__gte=date_from, received_date__lte=date_to
        ).order_by('received_date')

        credit_notes = TransportCreditNote.objects.filter(
            tenant=tenant, invoice__customer=customer, credit_note_date__gte=date_from, credit_note_date__lte=date_to
        ).order_by('credit_note_date')

        # Build statement lines
        lines = []

        for inv in invoices:
            lines.append(
                {
                    'date': str(inv.invoice_date),
                    'type': 'INVOICE',
                    'reference': inv.invoice_number,
                    'description': f'Invoice {inv.invoice_number}',
                    'debit': str(inv.amount),
                    'credit': '0.00',
                    'balance': None,  # Will calculate below
                }
            )

        for col in collections:
            lines.append(
                {
                    'date': str(col.received_date),
                    'type': 'RECEIPT',
                    'reference': col.reference or col.id,
                    'description': f'Payment received for Invoice {col.invoice.invoice_number}',
                    'debit': '0.00',
                    'credit': str(col.amount),
                }
            )

        for cn in credit_notes:
            lines.append(
                {
                    'date': str(cn.credit_note_date),
                    'type': 'CREDIT_NOTE',
                    'reference': cn.credit_note_number,
                    'description': f'Credit Note for Invoice {cn.invoice.invoice_number}',
                    'debit': '0.00',
                    'credit': str(cn.amount),
                }
            )

        # Sort by date
        lines.sort(key=lambda x: x['date'])

        # Calculate running balance
        balance = Decimal('0.00')
        for line in lines:
            debit = Decimal(line['debit'])
            credit = Decimal(line['credit'])
            balance += debit - credit
            line['balance'] = str(balance.quantize(Decimal('0.01')))

        # Summary
        total_invoiced = sum(Decimal(line['debit']) for line in lines if line['type'] == 'INVOICE')
        total_received = sum(Decimal(line['credit']) for line in lines if line['type'] == 'RECEIPT')
        total_credited = sum(Decimal(line['credit']) for line in lines if line['type'] == 'CREDIT_NOTE')
        closing_balance = total_invoiced - total_received - total_credited

        return Response(
            {
                'customer': {
                    'name': customer.name,
                    'gstin': customer.gstin,
                    'email': customer.email,
                },
                'period': {
                    'from': date_from,
                    'to': date_to,
                },
                'summary': {
                    'total_invoiced': str(total_invoiced.quantize(Decimal('0.01'))),
                    'total_received': str(total_received.quantize(Decimal('0.01'))),
                    'total_credited': str(total_credited.quantize(Decimal('0.01'))),
                    'closing_balance': str(closing_balance.quantize(Decimal('0.01'))),
                },
                'transactions': lines,
            }
        )


class CustomerDisputeView(APIView):
    """GET/POST /api/v1/fleet/customer/disputes — Manage billing disputes."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        customer = request.user.customer_profile if hasattr(request.user, 'customer_profile') else None
        if not customer:
            return Response({'error': 'No customer profile linked to this user.'}, status=403)

        disputes = FleetExceptionCase.objects.filter(
            tenant=request.tenant, evidence__customer_id=str(customer.id), category='BILLING_DISPUTE'
        ).order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 20)), 100)
        start = (page - 1) * page_size
        end = start + page_size

        total = disputes.count()
        items = disputes[start:end]

        results = []
        for d in items:
            results.append(
                {
                    'id': str(d.id),
                    'reference': d.source_key,
                    'dispute_type': d.evidence.get('dispute_type'),
                    'description': d.evidence.get('description'),
                    'claimed_amount': d.evidence.get('claimed_amount'),
                    'status': d.status,
                    'created_at': d.created_at.isoformat(),
                    'resolved_at': d.resolved_at.isoformat() if d.resolved_at else None,
                    'resolution': d.public_resolution,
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
        """Raise a new billing dispute."""
        invoice_id = request.data.get('invoice_id')
        if not invoice_id:
            return Response({'error': 'invoice_id is required.'}, status=400)

        invoice = get_object_or_404(TransportInvoice.objects.filter(tenant=request.tenant), id=invoice_id)

        dispute_type = request.data.get('dispute_type', 'AMOUNT')
        description = request.data.get('description', '').strip()
        claimed_amount = (
            Decimal(str(request.data.get('claimed_amount', '0'))) if request.data.get('claimed_amount') else None
        )

        if not description or len(description) < 10:
            return Response({'error': 'Dispute description must be at least 10 characters.'}, status=400)

        from .models import FleetExceptionCase

        existing = FleetExceptionCase.objects.filter(
            tenant=request.tenant,
            evidence__invoice_id=str(invoice_id),
            status__in=['OPEN', 'IN_PROGRESS', 'ACKNOWLEDGED'],
        ).first()
        if existing:
            return Response(
                {'error': 'Dispute already exists for this invoice.', 'existing_case_id': str(existing.id)}, status=400
            )

        case = FleetExceptionCase.objects.create(
            tenant=request.tenant,
            source_key=f'billing_dispute:{secrets.token_hex(16)}',
            category='BILLING_DISPUTE',
            evidence={
                'invoice_id': str(invoice_id),
                'invoice_number': invoice.invoice_number,
                'dispute_type': dispute_type,
                'description': description,
                'claimed_amount': str(claimed_amount) if claimed_amount else None,
            },
            due_at=timezone.now() + timedelta(days=7),
        )

        return Response(
            {
                'id': str(case.id),
                'reference': case.source_key,
                'status': case.status,
                'message': 'Dispute raised successfully. Our team will review within 48 hours.',
            },
            status=201,
        )


import hashlib
import secrets
from uuid import UUID

from django.utils.crypto import constant_time_compare
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from accounts.permissions import HasTenantMembership
