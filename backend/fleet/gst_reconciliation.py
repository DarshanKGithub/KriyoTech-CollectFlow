from decimal import Decimal

from django.db.models import Avg, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership

from .models import (
    FreightImportRow,
    GSTComplianceReport,
    GSTEwayBill,
    GSTInvoice,
    GSTReconciliation,
    GSTReconciliationConfig,
    GSTVendorScore,
    LorryReceipt,
)

# =============================================================================
# GST RECONCILIATION CONFIG APIs
# =============================================================================


class GSTReconciliationConfigView(APIView):
    """GET/PUT /api/v1/fleet/gst/config — Manage GST reconciliation configuration."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        config, _ = GSTReconciliationConfig.objects.get_or_create(tenant=request.tenant)
        return Response(
            {
                'auto_fetch_gstr2a': config.auto_fetch_gstr2a,
                'auto_fetch_gstr2b': config.auto_fetch_gstr2b,
                'auto_fetch_einvoices': config.auto_fetch_einvoices,
                'auto_fetch_ewaybills': config.auto_fetch_ewaybills,
                'amount_tolerance': str(config.amount_tolerance),
                'date_tolerance_days': config.date_tolerance_days,
                'auto_match_threshold': str(config.auto_match_threshold),
                'fetch_frequency_hours': config.fetch_frequency_hours,
                'last_fetch_at': config.last_fetch_at.isoformat() if config.last_fetch_at else None,
                'auto_generate_mismatch_report': config.auto_generate_mismatch_report,
                'mismatch_alert_threshold': config.mismatch_alert_threshold,
            }
        )

    def put(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update GST config.')

        config, _ = GSTReconciliationConfig.objects.get_or_create(tenant=request.tenant)

        config.auto_fetch_gstr2a = request.data.get('auto_fetch_gstr2a', config.auto_fetch_gstr2a)
        config.auto_fetch_gstr2b = request.data.get('auto_fetch_gstr2b', config.auto_fetch_gstr2b)
        config.auto_fetch_einvoices = request.data.get('auto_fetch_einvoices', config.auto_fetch_einvoices)
        config.auto_fetch_ewaybills = request.data.get('auto_fetch_ewaybills', config.auto_fetch_ewaybills)
        config.amount_tolerance = Decimal(str(request.data.get('amount_tolerance', config.amount_tolerance)))
        config.date_tolerance_days = int(request.data.get('date_tolerance_days', config.date_tolerance_days))
        config.auto_match_threshold = Decimal(
            str(request.data.get('auto_match_threshold', config.auto_match_threshold))
        )
        config.fetch_frequency_hours = int(request.data.get('fetch_frequency_hours', config.fetch_frequency_hours))
        config.auto_generate_mismatch_report = request.data.get(
            'auto_generate_mismatch_report', config.auto_generate_mismatch_report
        )
        config.mismatch_alert_threshold = int(
            request.data.get('mismatch_alert_threshold', config.mismatch_alert_threshold)
        )
        config.save()

        return Response({'message': 'GST reconciliation configuration updated successfully'})


# =============================================================================
# GST INVOICE APIs
# =============================================================================


class GSTInvoiceListCreate(APIView):
    """GET/POST /api/v1/fleet/gst/invoices — List and create GST invoices."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        invoices = GSTInvoice.objects.filter(tenant=request.tenant).select_related(
            'matched_ewaybill', 'matched_freight_bill', 'matched_lorry_receipt'
        )

        status = request.query_params.get('status')
        supplier_gstin = request.query_params.get('supplier_gstin')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        has_mismatch = request.query_params.get('has_mismatch')

        if status:
            invoices = invoices.filter(status=status)
        if supplier_gstin:
            invoices = invoices.filter(supplier_gstin=supplier_gstin)
        if date_from:
            invoices = invoices.filter(invoice_date__gte=date_from)
        if date_to:
            invoices = invoices.filter(invoice_date__lte=date_to)
        if has_mismatch is not None:
            if has_mismatch.lower() == 'true':
                invoices = invoices.filter(status__in=['MISMATCH', 'MANUAL_REVIEW'])
            else:
                invoices = invoices.exclude(status__in=['MISMATCH', 'MANUAL_REVIEW'])

        invoices = invoices.order_by('-invoice_date')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = invoices.count()
        items = invoices[start:end]

        results = []
        for inv in items:
            results.append(
                {
                    'id': str(inv.id),
                    'invoice_number': inv.invoice_number,
                    'invoice_date': str(inv.invoice_date),
                    'irn': inv.irn,
                    'supplier_gstin': inv.supplier_gstin,
                    'supplier_name': inv.supplier_name,
                    'recipient_gstin': inv.recipient_gstin,
                    'supply_type': inv.supply_type,
                    'taxable_value': str(inv.taxable_value),
                    'total_tax': str(inv.total_tax),
                    'total_amount': str(inv.total_amount),
                    'eway_bill_number': inv.eway_bill_number,
                    'vehicle_number': inv.vehicle_number,
                    'status': inv.status,
                    'source': inv.source,
                    'matched_ewaybill': inv.matched_ewaybill_id is not None,
                    'matched_freight_bill': inv.matched_freight_bill_id is not None,
                    'mismatch_count': len(inv.mismatch_reasons),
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create GST invoices.')

        invoice = GSTInvoice.objects.create(
            tenant=request.tenant,
            invoice_number=request.data.get('invoice_number', '').strip(),
            invoice_date=request.data.get('invoice_date'),
            irn=request.data.get('irn', '').strip(),
            ack_number=request.data.get('ack_number', '').strip(),
            ack_date=request.data.get('ack_date') or None,
            supplier_gstin=request.data.get('supplier_gstin', '').strip().upper(),
            supplier_name=request.data.get('supplier_name', '').strip(),
            supplier_address=request.data.get('supplier_address', '').strip(),
            supplier_state=request.data.get('supplier_state', '').strip(),
            recipient_gstin=request.data.get('recipient_gstin', '').strip().upper(),
            recipient_name=request.data.get('recipient_name', '').strip(),
            recipient_address=request.data.get('recipient_address', '').strip(),
            recipient_state=request.data.get('recipient_state', '').strip(),
            place_of_supply=request.data.get('place_of_supply', '').strip(),
            supply_type=request.data.get('supply_type', 'INTRA'),
            taxable_value=Decimal(str(request.data.get('taxable_value', '0'))),
            cgst_rate=Decimal(str(request.data.get('cgst_rate', '0'))),
            cgst_amount=Decimal(str(request.data.get('cgst_amount', '0'))),
            sgst_rate=Decimal(str(request.data.get('sgst_rate', '0'))),
            sgst_amount=Decimal(str(request.data.get('sgst_amount', '0'))),
            igst_rate=Decimal(str(request.data.get('igst_rate', '0'))),
            igst_amount=Decimal(str(request.data.get('igst_amount', '0'))),
            cess_rate=Decimal(str(request.data.get('cess_rate', '0'))),
            cess_amount=Decimal(str(request.data.get('cess_amount', '0'))),
            total_tax=Decimal(str(request.data.get('total_tax', '0'))),
            total_amount=Decimal(str(request.data.get('total_amount', '0'))),
            items=request.data.get('items', []),
            transporter_gstin=request.data.get('transporter_gstin', '').strip().upper(),
            transporter_name=request.data.get('transporter_name', '').strip(),
            vehicle_number=request.data.get('vehicle_number', '').strip().upper(),
            eway_bill_number=request.data.get('eway_bill_number', '').strip(),
            eway_bill_date=request.data.get('eway_bill_date') or None,
            source=request.data.get('source', 'MANUAL'),
            status=GSTInvoice.Status.DRAFT,
            created_by=request.user,
        )

        # Auto-match with e-way bill if available
        if invoice.eway_bill_number:
            self._auto_match_ewaybill(invoice)

        return Response(
            {
                'id': str(invoice.id),
                'invoice_number': invoice.invoice_number,
                'message': 'GST invoice created successfully',
            },
            status=201,
        )

    def _auto_match_ewaybill(self, invoice):
        ewaybill = GSTEwayBill.objects.filter(
            tenant=invoice.tenant,
            eway_bill_number=invoice.eway_bill_number,
        ).first()

        if ewaybill:
            # Check if amounts match within tolerance
            from .models import GSTReconciliationConfig

            config = GSTReconciliationConfig.objects.filter(tenant=invoice.tenant).first()
            tolerance = config.amount_tolerance if config else Decimal('1.00')

            amount_diff = abs(invoice.total_amount - ewaybill.value)
            if amount_diff <= tolerance:
                invoice.matched_ewaybill = ewaybill
                ewaybill.matched_invoice = invoice
                ewaybill.save(update_fields=['matched_invoice', 'updated_at'])
                invoice.status = GSTInvoice.Status.MATCHED
                invoice.save(update_fields=['matched_ewaybill', 'status', 'updated_at'])

                # Create reconciliation record
                GSTReconciliation.objects.create(
                    tenant=invoice.tenant,
                    reconciliation_type=GSTReconciliation.ReconciliationType.INVOICE_EWAYBILL,
                    financial_year=f'{invoice.invoice_date.year}-{invoice.invoice_date.year + 1}'[2:],
                    month=invoice.invoice_date.month,
                    invoice=invoice,
                    ewaybill=ewaybill,
                    status=GSTReconciliation.Status.MATCHED,
                    auto_resolved=True,
                    resolved_at=timezone.now(),
                )


class GSTInvoiceDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/gst/invoices/<invoice_id> — Manage GST invoice."""

    permission_classes = [HasTenantMembership]

    def get(self, request, invoice_id):
        invoice = get_object_or_404(
            GSTInvoice.objects.select_related(
                'matched_ewaybill', 'matched_freight_bill', 'matched_lorry_receipt'
            ).filter(tenant=request.tenant),
            id=invoice_id,
        )
        return Response(
            {
                'id': str(invoice.id),
                'invoice_number': invoice.invoice_number,
                'invoice_date': str(invoice.invoice_date),
                'irn': invoice.irn,
                'ack_number': invoice.ack_number,
                'supplier_gstin': invoice.supplier_gstin,
                'supplier_name': invoice.supplier_name,
                'supplier_address': invoice.supplier_address,
                'supplier_state': invoice.supplier_state,
                'recipient_gstin': invoice.recipient_gstin,
                'recipient_name': invoice.recipient_name,
                'place_of_supply': invoice.place_of_supply,
                'supply_type': invoice.supply_type,
                'taxable_value': str(invoice.taxable_value),
                'cgst_rate': str(invoice.cgst_rate),
                'cgst_amount': str(invoice.cgst_amount),
                'sgst_rate': str(invoice.sgst_rate),
                'sgst_amount': str(invoice.sgst_amount),
                'igst_rate': str(invoice.igst_rate),
                'igst_amount': str(invoice.igst_amount),
                'cess_rate': str(invoice.cess_rate),
                'cess_amount': str(invoice.cess_amount),
                'total_tax': str(invoice.total_tax),
                'total_amount': str(invoice.total_amount),
                'items': invoice.items,
                'transporter_gstin': invoice.transporter_gstin,
                'transporter_name': invoice.transporter_name,
                'vehicle_number': invoice.vehicle_number,
                'eway_bill_number': invoice.eway_bill_number,
                'eway_bill_date': str(invoice.eway_bill_date) if invoice.eway_bill_date else None,
                'source': invoice.source,
                'status': invoice.status,
                'mismatch_reasons': invoice.mismatch_reasons,
                'matched_ewaybill_id': str(invoice.matched_ewaybill_id) if invoice.matched_ewaybill_id else None,
                'matched_freight_bill_id': str(invoice.matched_freight_bill_id)
                if invoice.matched_freight_bill_id
                else None,
                'matched_lorry_receipt_id': str(invoice.matched_lorry_receipt_id)
                if invoice.matched_lorry_receipt_id
                else None,
            }
        )

    def put(self, request, invoice_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update GST invoices.')

        invoice = get_object_or_404(GSTInvoice.objects.filter(tenant=request.tenant), id=invoice_id)

        action = request.data.get('action')
        if action == 'validate':
            if invoice.status != GSTInvoice.Status.DRAFT:
                raise ValidationError({'error': 'Only draft invoices can be validated.'})
            invoice.status = GSTInvoice.Status.VALIDATED
            invoice.save(update_fields=['status', 'updated_at'])

        elif action == 'match_ewaybill':
            ewaybill_id = request.data.get('ewaybill_id')
            if not ewaybill_id:
                raise ValidationError({'ewaybill_id': 'E-way bill ID required.'})
            ewaybill = get_object_or_404(GSTEwayBill.objects.filter(tenant=request.tenant), id=ewaybill_id)

            # Check match
            tolerance = Decimal('1.00')  # Configurable
            amount_diff = abs(invoice.total_amount - ewaybill.value)
            if amount_diff > tolerance:
                raise ValidationError(
                    {'error': f'Amount mismatch: invoice ₹{invoice.total_amount}, e-way bill ₹{ewaybill.value}'}
                )

            invoice.matched_ewaybill = ewaybill
            ewaybill.matched_invoice = invoice
            ewaybill.save(update_fields=['matched_invoice', 'updated_at'])
            invoice.status = GSTInvoice.Status.MATCHED
            invoice.save(update_fields=['matched_ewaybill', 'status', 'updated_at'])

        elif action == 'match_freight_bill':
            freight_bill_id = request.data.get('freight_bill_id')
            if not freight_bill_id:
                raise ValidationError({'freight_bill_id': 'Freight bill ID required.'})
            freight_bill = get_object_or_404(FreightImportRow.objects.filter(tenant=request.tenant), id=freight_bill_id)

            invoice.matched_freight_bill = freight_bill
            invoice.status = GSTInvoice.Status.MATCHED
            invoice.save(update_fields=['matched_freight_bill', 'status', 'updated_at'])

        elif action == 'match_lorry_receipt':
            lr_id = request.data.get('lorry_receipt_id')
            if not lr_id:
                raise ValidationError({'lorry_receipt_id': 'Lorry receipt ID required.'})
            lr = get_object_or_404(LorryReceipt.objects.filter(tenant=request.tenant), id=lr_id)

            invoice.matched_lorry_receipt = lr
            invoice.status = GSTInvoice.Status.MATCHED
            invoice.save(update_fields=['matched_lorry_receipt', 'status', 'updated_at'])

        else:
            # Regular update
            invoice.invoice_number = request.data.get('invoice_number', invoice.invoice_number).strip()
            invoice.invoice_date = request.data.get('invoice_date', invoice.invoice_date)
            invoice.supplier_gstin = request.data.get('supplier_gstin', invoice.supplier_gstin).strip().upper()
            invoice.supplier_name = request.data.get('supplier_name', invoice.supplier_name).strip()
            invoice.taxable_value = Decimal(str(request.data.get('taxable_value', invoice.taxable_value)))
            invoice.total_tax = Decimal(str(request.data.get('total_tax', invoice.total_tax)))
            invoice.total_amount = Decimal(str(request.data.get('total_amount', invoice.total_amount)))
            invoice.status = request.data.get('status', invoice.status)
            invoice.save()

        return Response({'message': 'GST invoice updated successfully'})

    def delete(self, request, invoice_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can delete GST invoices.')

        invoice = get_object_or_404(GSTInvoice.objects.filter(tenant=request.tenant), id=invoice_id)
        if invoice.status in [GSTInvoice.Status.MATCHED, GSTInvoice.Status.RECONCILED]:
            raise ValidationError({'error': 'Cannot delete matched/reconciled invoice.'})
        invoice.delete()
        return Response({'message': 'GST invoice deleted successfully'})


# =============================================================================
# GST E-WAY BILL APIs
# =============================================================================


class GSTEwayBillListCreate(APIView):
    """GET/POST /api/v1/fleet/gst/ewaybills — List and create e-way bills."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        ewaybills = GSTEwayBill.objects.filter(tenant=request.tenant).select_related('matched_invoice')

        status = request.query_params.get('status')
        vehicle_number = request.query_params.get('vehicle_number')
        from_gstin = request.query_params.get('from_gstin')
        to_gstin = request.query_params.get('to_gstin')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if status:
            ewaybills = ewaybills.filter(status=status)
        if vehicle_number:
            ewaybills = ewaybills.filter(vehicle_number__icontains=vehicle_number)
        if from_gstin:
            ewaybills = ewaybills.filter(from_gstin=from_gstin)
        if to_gstin:
            ewaybills = ewaybills.filter(to_gstin=to_gstin)
        if date_from:
            ewaybills = ewaybills.filter(eway_bill_date__gte=date_from)
        if date_to:
            ewaybills = ewaybills.filter(eway_bill_date__lte=date_to)

        ewaybills = ewaybills.order_by('-eway_bill_date')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = ewaybills.count()
        items = ewaybills[start:end]

        results = []
        for e in items:
            results.append(
                {
                    'id': str(e.id),
                    'eway_bill_number': e.eway_bill_number,
                    'eway_bill_date': str(e.eway_bill_date),
                    'validity_start': e.validity_start.isoformat(),
                    'validity_end': e.validity_end.isoformat(),
                    'generator_gstin': e.generator_gstin,
                    'generator_name': e.generator_name,
                    'from_gstin': e.from_gstin,
                    'from_name': e.from_name,
                    'to_gstin': e.to_gstin,
                    'to_name': e.to_name,
                    'from_place': e.from_place,
                    'to_place': e.to_place,
                    'distance_km': str(e.distance_km),
                    'vehicle_number': e.vehicle_number,
                    'transporter_gstin': e.transporter_gstin,
                    'transporter_name': e.transporter_name,
                    'goods_description': e.goods_description,
                    'hsn_code': e.hsn_code,
                    'quantity': str(e.quantity),
                    'value': str(e.value),
                    'taxable_value': str(e.taxable_value),
                    'status': e.status,
                    'matched_invoice': e.matched_invoice_id is not None,
                    'matched_freight_bill': e.matched_freight_bill_id is not None,
                    'matched_lorry_receipt': e.matched_lorry_receipt_id is not None,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create e-way bills.')

        ewaybill = GSTEwayBill.objects.create(
            tenant=request.tenant,
            eway_bill_number=request.data.get('eway_bill_number', '').strip(),
            eway_bill_date=request.data.get('eway_bill_date'),
            validity_start=request.data.get('validity_start'),
            validity_end=request.data.get('validity_end'),
            generator_gstin=request.data.get('generator_gstin', '').strip().upper(),
            generator_name=request.data.get('generator_name', '').strip(),
            from_gstin=request.data.get('from_gstin', '').strip().upper(),
            from_name=request.data.get('from_name', '').strip(),
            from_address=request.data.get('from_address', '').strip(),
            from_state=request.data.get('from_state', '').strip(),
            from_place=request.data.get('from_place', '').strip(),
            to_gstin=request.data.get('to_gstin', '').strip().upper(),
            to_name=request.data.get('to_name', '').strip(),
            to_address=request.data.get('to_address', '').strip(),
            to_state=request.data.get('to_state', '').strip(),
            to_place=request.data.get('to_place', '').strip(),
            distance_km=Decimal(str(request.data.get('distance_km', '0'))),
            vehicle_number=request.data.get('vehicle_number', '').strip().upper(),
            transporter_gstin=request.data.get('transporter_gstin', '').strip().upper(),
            transporter_name=request.data.get('transporter_name', '').strip(),
            transporter_id=request.data.get('transporter_id', '').strip(),
            goods_description=request.data.get('goods_description', '').strip(),
            hsn_code=request.data.get('hsn_code', '').strip(),
            quantity=Decimal(str(request.data.get('quantity', '0'))),
            unit=request.data.get('unit', '').strip(),
            value=Decimal(str(request.data.get('value', '0'))),
            taxable_value=Decimal(str(request.data.get('taxable_value', '0'))),
            cgst=Decimal(str(request.data.get('cgst', '0'))),
            sgst=Decimal(str(request.data.get('sgst', '0'))),
            igst=Decimal(str(request.data.get('igst', '0'))),
            cess=Decimal(str(request.data.get('cess', '0'))),
            source=request.data.get('source', 'MANUAL'),
            status=GSTEwayBill.Status.ACTIVE,
            created_by=request.user,
        )

        # Auto-match with invoice if available
        self._auto_match_invoice(ewaybill)

        return Response(
            {
                'id': str(ewaybill.id),
                'eway_bill_number': ewaybill.eway_bill_number,
                'message': 'E-way bill created successfully',
            },
            status=201,
        )

    def _auto_match_invoice(self, ewaybill):
        invoice = GSTInvoice.objects.filter(
            tenant=ewaybill.tenant,
            eway_bill_number=ewaybill.eway_bill_number,
        ).first()

        if invoice:
            invoice.matched_ewaybill = ewaybill
            ewaybill.matched_invoice = invoice
            ewaybill.save(update_fields=['matched_invoice', 'updated_at'])
            invoice.status = GSTInvoice.Status.MATCHED
            invoice.save(update_fields=['matched_ewaybill', 'status', 'updated_at'])


class GSTEwayBillDetail(APIView):
    """GET/PUT/DELETE /api/v1/fleet/gst/ewaybills/<ewaybill_id> — Manage e-way bill."""

    permission_classes = [HasTenantMembership]

    def get(self, request, ewaybill_id):
        ewaybill = get_object_or_404(
            GSTEwayBill.objects.select_related('matched_invoice').filter(tenant=request.tenant),
            id=ewaybill_id,
        )
        return Response(
            {
                'id': str(ewaybill.id),
                'eway_bill_number': ewaybill.eway_bill_number,
                'eway_bill_date': str(ewaybill.eway_bill_date),
                'validity_start': ewaybill.validity_start.isoformat(),
                'validity_end': ewaybill.validity_end.isoformat(),
                'generator_gstin': ewaybill.generator_gstin,
                'generator_name': ewaybill.generator_name,
                'from_gstin': ewaybill.from_gstin,
                'from_name': ewaybill.from_name,
                'to_gstin': ewaybill.to_gstin,
                'to_name': ewaybill.to_name,
                'from_place': ewaybill.from_place,
                'to_place': ewaybill.to_place,
                'distance_km': str(ewaybill.distance_km),
                'vehicle_number': ewaybill.vehicle_number,
                'transporter_gstin': ewaybill.transporter_gstin,
                'transporter_name': ewaybill.transporter_name,
                'goods_description': ewaybill.goods_description,
                'hsn_code': ewaybill.hsn_code,
                'quantity': str(ewaybill.quantity),
                'unit': ewaybill.unit,
                'value': str(ewaybill.value),
                'taxable_value': str(ewaybill.taxable_value),
                'cgst': str(ewaybill.cgst),
                'sgst': str(ewaybill.sgst),
                'igst': str(ewaybill.igst),
                'cess': str(ewaybill.cess),
                'status': ewaybill.status,
                'matched_invoice_id': str(ewaybill.matched_invoice_id) if ewaybill.matched_invoice_id else None,
                'matched_freight_bill_id': str(ewaybill.matched_freight_bill_id)
                if ewaybill.matched_freight_bill_id
                else None,
                'matched_lorry_receipt_id': str(ewaybill.matched_lorry_receipt_id)
                if ewaybill.matched_lorry_receipt_id
                else None,
            }
        )

    def put(self, request, ewaybill_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update e-way bills.')

        ewaybill = get_object_or_404(GSTEwayBill.objects.filter(tenant=request.tenant), id=ewaybill_id)

        action = request.data.get('action')
        if action == 'cancel':
            if ewaybill.status != GSTEwayBill.Status.ACTIVE:
                raise ValidationError({'error': 'Only active e-way bills can be cancelled.'})
            ewaybill.status = GSTEwayBill.Status.CANCELLED
            ewaybill.save(update_fields=['status', 'updated_at'])

        elif action == 'extend':
            new_validity_end = request.data.get('new_validity_end')
            if not new_validity_end:
                raise ValidationError({'new_validity_end': 'New validity end date required.'})
            ewaybill.validity_end = new_validity_end
            ewaybill.status = GSTEwayBill.Status.EXTENDED
            ewaybill.save(update_fields=['validity_end', 'status', 'updated_at'])

        else:
            # Regular update
            ewaybill.eway_bill_number = request.data.get('eway_bill_number', ewaybill.eway_bill_number).strip()
            ewaybill.generator_gstin = request.data.get('generator_gstin', ewaybill.generator_gstin).strip().upper()
            ewaybill.generator_name = request.data.get('generator_name', ewaybill.generator_name).strip()
            ewaybill.from_gstin = request.data.get('from_gstin', ewaybill.from_gstin).strip().upper()
            ewaybill.from_name = request.data.get('from_name', ewaybill.from_name).strip()
            ewaybill.to_gstin = request.data.get('to_gstin', ewaybill.to_gstin).strip().upper()
            ewaybill.to_name = request.data.get('to_name', ewaybill.to_name).strip()
            ewaybill.distance_km = Decimal(str(request.data.get('distance_km', ewaybill.distance_km)))
            ewaybill.vehicle_number = request.data.get('vehicle_number', ewaybill.vehicle_number).strip().upper()
            ewaybill.transporter_gstin = (
                request.data.get('transporter_gstin', ewaybill.transporter_gstin).strip().upper()
            )
            ewaybill.transporter_name = request.data.get('transporter_name', ewaybill.transporter_name).strip()
            ewaybill.distance_km = Decimal(str(request.data.get('distance_km', ewaybill.distance_km)))
            ewaybill.goods_description = request.data.get('goods_description', ewaybill.goods_description).strip()
            ewaybill.hsn_code = request.data.get('hsn_code', ewaybill.hsn_code).strip()
            ewaybill.quantity = Decimal(str(request.data.get('quantity', ewaybill.quantity)))
            ewaybill.value = Decimal(str(request.data.get('value', ewaybill.value)))
            ewaybill.taxable_value = Decimal(str(request.data.get('taxable_value', ewaybill.taxable_value)))
            ewaybill.cgst = Decimal(str(request.data.get('cgst', ewaybill.cgst)))
            ewaybill.sgst = Decimal(str(request.data.get('sgst', ewaybill.sgst)))
            ewaybill.igst = Decimal(str(request.data.get('igst', ewaybill.igst)))
            ewaybill.cess = Decimal(str(request.data.get('cess', ewaybill.cess)))
            ewaybill.status = request.data.get('status', ewaybill.status)
            ewaybill.save()

        return Response({'message': 'E-way bill updated successfully'})

    def delete(self, request, ewaybill_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can delete e-way bills.')

        ewaybill = get_object_or_404(GSTEwayBill.objects.filter(tenant=request.tenant), id=ewaybill_id)
        if ewaybill.status != GSTEwayBill.Status.ACTIVE:
            raise ValidationError({'error': 'Can only delete cancelled/expired e-way bills.'})
        ewaybill.delete()
        return Response({'message': 'E-way bill deleted successfully'})


# =============================================================================
# GST RECONCILIATION APIs
# =============================================================================


class GSTReconciliationListCreate(APIView):
    """GET/POST /api/v1/fleet/gst/reconciliation — List and create GST reconciliations."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        reconciliations = GSTReconciliation.objects.filter(tenant=request.tenant).select_related(
            'invoice', 'ewaybill', 'freight_bill', 'lorry_receipt'
        )

        recon_type = request.query_params.get('reconciliation_type')
        status = request.query_params.get('status')
        financial_year = request.query_params.get('financial_year')
        month = request.query_params.get('month')

        if recon_type:
            reconciliations = reconciliations.filter(reconciliation_type=recon_type)
        if status:
            reconciliations = reconciliations.filter(status=status)
        if financial_year:
            reconciliations = reconciliations.filter(financial_year=financial_year)
        if month:
            reconciliations = reconciliations.filter(month=month)

        reconciliations = reconciliations.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = reconciliations.count()
        items = reconciliations[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'reconciliation_type': r.reconciliation_type,
                    'financial_year': r.financial_year,
                    'month': r.month,
                    'invoice_id': str(r.invoice_id) if r.invoice_id else None,
                    'invoice_number': r.invoice.invoice_number if r.invoice_id else None,
                    'ewaybill_id': str(r.ewaybill_id) if r.ewaybill_id else None,
                    'ewaybill_number': r.ewaybill.eway_bill_number if r.ewaybill_id else None,
                    'freight_bill_id': str(r.freight_bill_id) if r.freight_bill_id else None,
                    'lorry_receipt_id': str(r.lorry_receipt_id) if r.lorry_receipt_id else None,
                    'mismatched_fields': r.mismatched_fields,
                    'amount_difference': str(r.amount_difference),
                    'gst_difference': str(r.gst_difference),
                    'status': r.status,
                    'auto_resolved': r.auto_resolved,
                    'resolved_at': r.resolved_at.isoformat() if r.resolved_at else None,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create reconciliations.')

        recon_type = request.data.get('reconciliation_type')
        if not recon_type:
            raise ValidationError({'reconciliation_type': 'Reconciliation type is required.'})

        invoice_id = request.data.get('invoice_id')
        ewaybill_id = request.data.get('ewaybill_id')
        freight_bill_id = request.data.get('freight_bill_id')
        lorry_receipt_id = request.data.get('lorry_receipt_id')

        reconciliation = GSTReconciliation.objects.create(
            tenant=request.tenant,
            reconciliation_type=recon_type,
            financial_year=request.data.get('financial_year', f'{timezone.now().year}-{timezone.now().year + 1}'[2:]),
            month=int(request.data.get('month', timezone.now().month)),
            invoice_id=invoice_id or None,
            ewaybill_id=ewaybill_id or None,
            freight_bill_id=freight_bill_id or None,
            lorry_receipt_id=lorry_receipt_id or None,
            created_by=request.user,
        )

        return Response({'id': str(reconciliation.id), 'message': 'Reconciliation created successfully'}, status=201)


class GSTReconciliationAutoMatch(APIView):
    """POST /api/v1/fleet/gst/reconciliation/auto-match — Auto-match invoices with e-way bills/freight bills."""

    permission_classes = [HasTenantMembership]

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can run auto-match.')

        recon_type = request.data.get('reconciliation_type', 'INVOICE_EWAYBILL')
        financial_year = request.data.get('financial_year', f'{timezone.now().year}-{timezone.now().year + 1}'[2:])
        month = int(request.data.get('month', timezone.now().month))
        tolerance = Decimal(str(request.data.get('tolerance', '1.00')))

        matched = 0
        mismatched = 0

        if recon_type == 'INVOICE_EWAYBILL':
            invoices = GSTInvoice.objects.filter(
                tenant=request.tenant,
                invoice_date__year=timezone.now().year,
                invoice_date__month=timezone.now().month,
            ).filter(Q(matched_ewaybill__isnull=True) & Q(eway_bill_number__isnull=False) & ~Q(eway_bill_number=''))

            for invoice in invoices:
                ewaybill = GSTEwayBill.objects.filter(
                    tenant=request.tenant,
                    eway_bill_number=invoice.eway_bill_number,
                    status=GSTEwayBill.Status.ACTIVE,
                ).first()

                if ewaybill:
                    amount_diff = abs(invoice.total_amount - ewaybill.value)
                    if amount_diff <= Decimal('1.00'):  # Tolerance
                        invoice.matched_ewaybill = ewaybill
                        ewaybill.matched_invoice = invoice
                        ewaybill.save(update_fields=['matched_invoice', 'updated_at'])
                        invoice.matched_ewaybill = ewaybill
                        invoice.status = GSTInvoice.Status.MATCHED
                        invoice.save(update_fields=['matched_ewaybill', 'status', 'updated_at'])
                        ewaybill.save(update_fields=['matched_invoice', 'updated_at'])

                        GSTReconciliation.objects.create(
                            tenant=request.tenant,
                            reconciliation_type=GSTReconciliation.ReconciliationType.INVOICE_EWAYBILL,
                            financial_year=f'{timezone.now().year}-{timezone.now().year + 1}'[2:],
                            month=timezone.now().month,
                            invoice=invoice,
                            ewaybill=ewaybill,
                            status=GSTReconciliation.Status.MATCHED,
                            auto_resolved=True,
                            resolved_at=timezone.now(),
                        )
                        matched += 1
                    else:
                        GSTReconciliation.objects.create(
                            tenant=request.tenant,
                            reconciliation_type=GSTReconciliation.ReconciliationType.INVOICE_EWAYBILL,
                            financial_year=f'{timezone.now().year}-{timezone.now().year + 1}'[2:],
                            month=timezone.now().month,
                            invoice=invoice,
                            ewaybill=ewaybill,
                            mismatched_fields=[
                                {
                                    'field': 'total_amount',
                                    'invoice': str(invoice.total_amount),
                                    'ewaybill': str(ewaybill.value),
                                    'diff': str(abs(invoice.total_amount - ewaybill.value)),
                                }
                            ],
                            amount_difference=abs(invoice.total_amount - ewaybill.value),
                            status=GSTReconciliation.Status.MISMATCH,
                            created_by=request.user,
                        )
                        mismatched += 1

        return Response(
            {
                'matched': matched,
                'mismatched': mismatched,
                'message': f'Auto-match completed: {matched} matched, {mismatched} mismatched',
            }
        )


class GSTReconciliationDetail(APIView):
    """GET/PUT /api/v1/fleet/gst/reconciliation/<reconciliation_id> — Manage reconciliation."""

    permission_classes = [HasTenantMembership]

    def get(self, request, reconciliation_id):
        reconciliation = get_object_or_404(
            GSTReconciliation.objects.select_related(
                'invoice', 'ewaybill', 'freight_bill', 'lorry_receipt', 'resolved_by'
            ).filter(tenant=request.tenant),
            id=reconciliation_id,
        )
        return Response(
            {
                'id': str(reconciliation.id),
                'reconciliation_type': reconciliation.reconciliation_type,
                'financial_year': reconciliation.financial_year,
                'month': reconciliation.month,
                'invoice_id': str(reconciliation.invoice_id) if reconciliation.invoice_id else None,
                'ewaybill_id': str(reconciliation.ewaybill_id) if reconciliation.ewaybill_id else None,
                'freight_bill_id': str(reconciliation.freight_bill_id) if reconciliation.freight_bill_id else None,
                'lorry_receipt_id': str(reconciliation.lorry_receipt_id) if reconciliation.lorry_receipt_id else None,
                'mismatched_fields': reconciliation.mismatched_fields,
                'amount_difference': str(reconciliation.amount_difference),
                'gst_difference': str(reconciliation.gst_difference),
                'status': reconciliation.status,
                'auto_resolved': reconciliation.auto_resolved,
                'resolution_notes': reconciliation.resolution_notes,
                'resolved_by': reconciliation.resolved_by.email if reconciliation.resolved_by else None,
                'resolved_at': reconciliation.resolved_at.isoformat() if reconciliation.resolved_at else None,
            }
        )

    def put(self, request, reconciliation_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can update reconciliations.')

        reconciliation = get_object_or_404(
            GSTReconciliation.objects.filter(tenant=request.tenant), id=reconciliation_id
        )

        action = request.data.get('action')
        if action == 'resolve':
            if reconciliation.status in [GSTReconciliation.Status.RESOLVED, GSTReconciliation.Status.MATCHED]:
                raise ValidationError({'error': 'Already resolved.'})
            reconciliation.status = GSTReconciliation.Status.RESOLVED
            reconciliation.resolved_by = request.user
            reconciliation.resolved_at = timezone.now()
            reconciliation.resolution_notes = request.data.get('resolution_notes', '').strip()
            reconciliation.save(
                update_fields=['status', 'resolved_by', 'resolved_at', 'resolution_notes', 'updated_at']
            )

        elif action == 'mark_mismatch':
            reconciliation.status = GSTReconciliation.Status.MISMATCH
            reconciliation.mismatched_fields = request.data.get('mismatched_fields', [])
            reconciliation.amount_difference = Decimal(str(request.data.get('amount_difference', '0')))
            reconciliation.gst_difference = Decimal(str(request.data.get('gst_difference', '0')))
            reconciliation.save(
                update_fields=['status', 'mismatched_fields', 'amount_difference', 'gst_difference', 'updated_at']
            )

        elif action == 'mark_manual_review':
            reconciliation.status = GSTReconciliation.Status.MANUAL_REVIEW
            reconciliation.save(update_fields=['status', 'updated_at'])

        return Response({'message': 'Reconciliation updated successfully', 'status': reconciliation.status})


# =============================================================================
# GST COMPLIANCE REPORT APIs
# =============================================================================


class GSTComplianceReportListCreate(APIView):
    """GET/POST /api/v1/fleet/gst/compliance-reports — List and create compliance reports."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        reports = GSTComplianceReport.objects.filter(tenant=request.tenant).select_related('filed_by')

        report_type = request.query_params.get('report_type')
        financial_year = request.query_params.get('financial_year')
        status = request.query_params.get('status')

        if report_type:
            reports = reports.filter(report_type=report_type)
        if financial_year:
            reports = reports.filter(financial_year=financial_year)
        if status:
            reports = reports.filter(status=status)

        reports = reports.order_by('-created_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = reports.count()
        items = reports[start:end]

        results = []
        for r in items:
            results.append(
                {
                    'id': str(r.id),
                    'report_number': r.report_number,
                    'report_type': r.report_type,
                    'financial_year': r.financial_year,
                    'period': r.period,
                    'total_invoices': r.total_invoices,
                    'total_taxable_value': str(r.total_taxable_value),
                    'total_tax': str(r.total_tax),
                    'total_ewaybills': r.total_ewaybills,
                    'matched_count': r.matched_count,
                    'mismatched_count': r.mismatched_count,
                    'status': r.status,
                    'filed_at': r.filed_at.isoformat() if r.filed_at else None,
                    'acknowledgment_number': r.acknowledgment_number,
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
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can create compliance reports.')

        report = GSTComplianceReport.objects.create(
            tenant=request.tenant,
            report_type=request.data.get('report_type', 'GSTR1'),
            financial_year=request.data.get('financial_year', f'{timezone.now().year}-{timezone.now().year + 1}'[2:]),
            period=request.data.get('period', timezone.now().strftime('%Y-%m')),
            status=GSTComplianceReport.Status.DRAFT,
            created_by=request.user,
        )

        return Response({'id': str(report.id), 'message': 'Compliance report created successfully'}, status=201)


class GSTComplianceReportGenerate(APIView):
    """POST /api/v1/fleet/gst/compliance-reports/<report_id>/generate — Generate compliance report."""

    permission_classes = [HasTenantMembership]

    def post(self, request, report_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only finance or owners can generate compliance reports.')

        report = get_object_or_404(GSTComplianceReport.objects.filter(tenant=request.tenant), id=report_id)

        if report.status != GSTComplianceReport.Status.DRAFT:
            raise ValidationError({'error': 'Only draft reports can be generated.'})

        # Generate report data
        data = self._generate_report_data(report)

        # In production, generate PDF/Excel/JSON file
        # For now, update report with summary data
        invoices = GSTInvoice.objects.filter(
            tenant=request.tenant,
            invoice_date__year=int(report.financial_year.split('-')[0]),
            invoice_date__month__gte=1,
            invoice_date__month__lte=12,
        )

        report.total_invoices = invoices.count()
        report.total_b2b_invoices = (
            invoices.filter(supply_type='INTER').count() + invoices.filter(supply_type='INTRA').count()
        )
        report.total_taxable_value = invoices.aggregate(Sum('taxable_value'))['taxable_value__sum'] or Decimal('0.00')
        report.total_tax = invoices.aggregate(Sum('total_tax'))['total_tax__sum'] or Decimal('0.00')
        report.total_cgst = invoices.aggregate(Sum('cgst_amount'))['cgst_amount__sum'] or Decimal('0.00')
        report.total_sgst = invoices.aggregate(Sum('sgst_amount'))['sgst_amount__sum'] or Decimal('0.00')
        report.total_igst = invoices.aggregate(Sum('igst_amount'))['igst_amount__sum'] or Decimal('0.00')
        report.total_cess = invoices.aggregate(Sum('cess_amount'))['cess_amount__sum'] or Decimal('0.00')

        ewaybills = GSTEwayBill.objects.filter(tenant=request.tenant)
        report.total_ewaybills = ewaybills.count()
        report.total_ewaybill_value = ewaybills.aggregate(Sum('value'))['value__sum'] or Decimal('0.00')

        matched = GSTReconciliation.objects.filter(
            tenant=request.tenant, status=GSTReconciliation.Status.MATCHED
        ).count()
        mismatched = GSTReconciliation.objects.filter(
            tenant=request.tenant, status=GSTReconciliation.Status.MISMATCH
        ).count()
        pending = GSTReconciliation.objects.filter(
            tenant=request.tenant, status__in=[GSTReconciliation.Status.PENDING, GSTReconciliation.Status.MANUAL_REVIEW]
        ).count()

        report.matched_count = matched
        report.mismatched_count = mismatched
        report.pending_review_count = pending
        report.status = GSTComplianceReport.Status.GENERATED
        report.generated_by = request.user
        report.save(
            update_fields=[
                'total_invoices',
                'total_b2b_invoices',
                'total_b2c_invoices',
                'total_export_invoices',
                'total_taxable_value',
                'total_tax',
                'total_cgst',
                'total_sgst',
                'total_igst',
                'total_cess',
                'total_ewaybills',
                'total_ewaybill_value',
                'matched_count',
                'mismatched_count',
                'pending_review_count',
                'status',
                'updated_at',
            ]
        )

        return Response({'message': 'Compliance report generated successfully', 'report_id': str(report.id)})


# =============================================================================
# GST VENDOR SCORE APIs
# =============================================================================


class GSTVendorScoreList(APIView):
    """GET /api/v1/fleet/gst/vendor-scores — List vendor GST compliance scores."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        scores = GSTVendorScore.objects.filter(tenant=request.tenant).select_related('vendor')

        financial_year = request.query_params.get('financial_year')
        month = request.query_params.get('month')
        rating = request.query_params.get('rating')

        if financial_year:
            scores = scores.filter(financial_year=financial_year)
        if month:
            scores = scores.filter(month=month)
        if rating:
            scores = scores.filter(rating=rating)

        scores = scores.order_by('-overall_score')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = scores.count()
        items = scores[start:end]

        results = []
        for s in items:
            results.append(
                {
                    'id': str(s.id),
                    'vendor_id': str(s.vendor_id),
                    'vendor_name': s.vendor.name,
                    'vendor_gstin': s.vendor.gstin,
                    'financial_year': s.financial_year,
                    'month': s.month,
                    'filing_score': str(s.filing_score),
                    'accuracy_score': str(s.accuracy_score),
                    'compliance_score': str(s.compliance_score),
                    'overall_score': str(s.overall_score),
                    'rating': s.rating,
                    'invoices_received': s.invoices_received,
                    'invoices_matched': s.invoices_matched,
                    'invoices_mismatched': s.invoices_mismatched,
                    'late_filing_penalties': str(s.late_filing_penalties),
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


class GSTVendorScoreDetail(APIView):
    """GET /api/v1/fleet/gst/vendor-scores/<vendor_id> — Get vendor GST score."""

    permission_classes = [HasTenantMembership]

    def get(self, request, vendor_id):
        financial_year = request.query_params.get(
            'financial_year', f'{timezone.now().year}-{timezone.now().year + 1}'[2:]
        )
        month = int(request.query_params.get('month', timezone.now().month))

        score = get_object_or_404(
            GSTVendorScore.objects.select_related('vendor').filter(tenant=request.tenant),
            vendor_id=vendor_id,
            financial_year=financial_year,
            month=month,
        )
        return Response(
            {
                'id': str(score.id),
                'vendor_id': str(score.vendor_id),
                'vendor_name': score.vendor.name,
                'vendor_gstin': score.vendor.gstin,
                'financial_year': score.financial_year,
                'month': score.month,
                'filing_score': str(score.filing_score),
                'accuracy_score': str(score.accuracy_score),
                'compliance_score': str(score.compliance_score),
                'overall_score': str(score.overall_score),
                'rating': score.rating,
                'invoices_received': score.invoices_received,
                'invoices_matched': score.invoices_matched,
                'invoices_mismatched': score.invoices_mismatched,
                'invoices_missing_in_gstr2b': score.invoices_missing_in_gstr2b,
                'ewaybills_received': score.ewaybills_received,
                'ewaybills_matched': score.ewaybills_matched,
                'ewaybills_mismatched': score.ewaybills_mismatched,
                'late_filing_penalties': str(score.late_filing_penalties),
                'interest_paid': str(score.interest_paid),
            }
        )


# =============================================================================
# GST DASHBOARD
# =============================================================================


class GSTDashboard(APIView):
    """GET /api/v1/fleet/gst/dashboard — GST reconciliation dashboard."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        # Invoice stats
        invoices = GSTInvoice.objects.filter(tenant=request.tenant)
        total_invoices = invoices.count()
        draft_invoices = invoices.filter(status=GSTInvoice.Status.DRAFT).count()
        matched_invoices = invoices.filter(status=GSTInvoice.Status.MATCHED).count()
        mismatched_invoices = invoices.filter(status=GSTInvoice.Status.MISMATCH).count()
        einvoice_count = invoices.filter(irn__isnull=False).exclude(irn='').count()

        # E-way bill stats
        ewaybills = GSTEwayBill.objects.filter(tenant=request.tenant)
        total_ewaybills = ewaybills.count()
        active_ewaybills = ewaybills.filter(status=GSTEwayBill.Status.ACTIVE).count()
        expired_ewaybills = ewaybills.filter(status=GSTEwayBill.Status.EXPIRED).count()
        cancelled_ewaybills = ewaybills.filter(status=GSTEwayBill.Status.CANCELLED).count()

        # Reconciliation stats
        reconciliations = GSTReconciliation.objects.filter(tenant=request.tenant)
        matched = reconciliations.filter(status=GSTReconciliation.Status.MATCHED).count()
        mismatched = reconciliations.filter(status=GSTReconciliation.Status.MISMATCH).count()
        pending = reconciliations.filter(
            status__in=[GSTReconciliation.Status.PENDING, GSTReconciliation.Status.MANUAL_REVIEW]
        ).count()

        # E-invoice stats
        einvoice_count = GSTInvoice.objects.filter(tenant=request.tenant, irn__isnull=False).exclude(irn='').count()

        # Compliance reports
        reports = GSTComplianceReport.objects.filter(tenant=request.tenant)
        filed_reports = reports.filter(status=GSTComplianceReport.Status.FILED).count()
        pending_reports = reports.filter(
            status__in=[GSTComplianceReport.Status.DRAFT, GSTComplianceReport.Status.GENERATED]
        ).count()

        # Vendor scores
        avg_score = GSTVendorScore.objects.filter(tenant=request.tenant).aggregate(Avg('overall_score'))[
            'overall_score__avg'
        ] or Decimal('0.00')
        compliant_vendors = GSTVendorScore.objects.filter(tenant=request.tenant, rating__in=['AAA', 'AA', 'A']).count()
        risky_vendors = GSTVendorScore.objects.filter(tenant=request.tenant, rating__in=['BB', 'B', 'C']).count()

        return Response(
            {
                'invoices': {
                    'total': total_invoices,
                    'draft': draft_invoices,
                    'matched': matched_invoices,
                    'mismatched': mismatched_invoices,
                    'einvoice_count': einvoice_count,
                },
                'ewaybills': {
                    'total': total_ewaybills,
                    'active': active_ewaybills,
                    'expired': expired_ewaybills,
                    'cancelled': cancelled_ewaybills,
                },
                'reconciliation': {
                    'matched': matched,
                    'mismatched': mismatched,
                    'pending': pending,
                    'match_rate': str((matched / max(1, matched + mismatched) * 100).quantize(Decimal('0.01'))),
                },
                'einvoice': {
                    'total': einvoice_count,
                },
                'compliance': {
                    'reports_filed': filed_reports,
                    'reports_pending': pending_reports,
                },
                'vendors': {
                    'avg_score': str(avg_score.quantize(Decimal('0.01'))),
                    'compliant': compliant_vendors,
                    'risky': risky_vendors,
                },
            }
        )


# Add to imports (handled at top of file)
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
