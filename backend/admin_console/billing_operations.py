"""
Billing Operations - Proration, Dunning, Invoice PDF, Tally Export
"""

import json
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from admin_console.models import BillingInvoice, Payment, Plan, Subscription
from tenants.models import Tenant


class ProrationCalculator:
    """Calculate prorated amounts for plan changes."""

    @staticmethod
    def calculate_proration(
        current_plan: Plan,
        new_plan: Plan,
        current_period_start: timezone.datetime,
        current_period_end: timezone.datetime,
        billing_cycle: str,
        change_date: timezone.datetime = None,
    ) -> dict:
        """
        Calculate prorated credit/charge for plan change.
        Returns dict with credit_amount, charge_amount, proration_details.
        """
        change_date = change_date or timezone.now()

        # Get prices for billing cycle
        current_price = ProrationCalculator._get_price_for_cycle(current_plan, billing_cycle)
        new_price = ProrationCalculator._get_price_for_cycle(new_plan, billing_cycle)

        if current_price is None or new_price is None:
            return {'credit_amount': 0, 'charge_amount': 0, 'error': 'Price not available for billing cycle'}

        # Calculate unused portion of current plan
        total_days = (current_period_end - current_period_start).days
        if total_days <= 0:
            return {'credit_amount': 0, 'charge_amount': 0, 'error': 'Invalid period'}

        used_days = (change_date - current_period_start).days
        unused_days = max(0, total_days - used_days)

        if unused_days == 0:
            return {'credit_amount': 0, 'charge_amount': 0, 'note': 'No unused period'}

        # Daily rate
        daily_rate_current = Decimal(str(current_price)) / Decimal(str(total_days))
        daily_rate_new = Decimal(str(new_price)) / Decimal(str(total_days))

        # Credit for unused current plan
        credit_amount = (daily_rate_current * Decimal(str(unused_days))).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )

        # Charge for new plan for unused period
        charge_amount = (daily_rate_new * Decimal(str(unused_days))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        net_amount = charge_amount - credit_amount

        return {
            'credit_amount': float(credit_amount),
            'charge_amount': float(charge_amount),
            'net_amount': float(net_amount),
            'unused_days': unused_days,
            'total_days': total_days,
            'daily_rate_current': float(daily_rate_current.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)),
            'daily_rate_new': float(daily_rate_new.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)),
            'current_plan_price': current_price,
            'new_plan_price': new_price,
        }

    @staticmethod
    def _get_price_for_cycle(plan: Plan, cycle: str):
        if cycle == 'MONTHLY':
            return plan.monthly_price
        elif cycle == 'QUARTERLY':
            return plan.quarterly_price
        elif cycle == 'ANNUAL':
            return plan.annual_price
        return None


class DunningManager:
    """Manage dunning process for failed payments."""

    DUNNING_SCHEDULE = [
        {'day': 1, 'action': 'retry', 'email_template': 'payment_failed_day_1'},
        {'day': 3, 'action': 'retry', 'email_template': 'payment_failed_day_3'},
        {'day': 7, 'action': 'retry', 'email_template': 'payment_failed_day_7'},
        {'day': 14, 'action': 'retry', 'email_template': 'payment_failed_day_14'},
        {'day': 21, 'action': 'final_notice', 'email_template': 'payment_final_notice'},
        {'day': 30, 'action': 'suspend', 'email_template': 'account_suspended'},
    ]

    @classmethod
    def process_dunning(cls):
        """Process all overdue payments according to dunning schedule."""
        from admin_console.models import Payment

        overdue_payments = Payment.objects.filter(
            status=Payment.Status.FAILED,
            created_at__lt=timezone.now() - timedelta(days=1),
        ).select_related('tenant', 'subscription')

        results = {'processed': 0, 'retried': 0, 'notified': 0, 'suspended': 0, 'errors': []}

        for payment in overdue_payments:
            try:
                days_overdue = (timezone.now() - payment.created_at).days
                schedule_item = cls._get_dunning_step(days_overdue)

                if not schedule_item:
                    continue

                if schedule_item['action'] == 'retry':
                    # Trigger payment retry via Razorpay
                    cls._retry_payment(payment)
                    results['retried'] += 1
                elif schedule_item['action'] == 'final_notice':
                    cls._send_notification(payment, schedule_item['email_template'])
                    results['notified'] += 1
                elif schedule_item['action'] == 'suspend':
                    cls._suspend_workspace(payment.tenant)
                    results['suspended'] += 1

                results['processed'] += 1

            except Exception as e:
                results['errors'].append({'payment_id': str(payment.id), 'error': str(e)})

        return results

    @classmethod
    def _get_dunning_step(cls, days_overdue: int):
        for step in cls.DUNNING_SCHEDULE:
            if days_overdue >= step['day']:
                return step
        return None

    @classmethod
    def _retry_payment(cls, payment):
        """Trigger payment retry via Razorpay webhook."""
        # This would integrate with Razorpay's retry API
        # For now, update payment status to trigger webhook processing
        payment.status = Payment.Status.PENDING
        payment.save(update_fields=['status', 'updated_at'])

    @classmethod
    def _send_notification(cls, payment, template: str):
        """Send dunning notification email."""
        # Integrate with email system
        from communications.views import send_dunning_email

        send_dunning_email(payment.tenant, template, {'payment_id': str(payment.id)})

    @classmethod
    def _suspend_workspace(cls, tenant: Tenant):
        """Suspend workspace for non-payment."""
        subscription = tenant.admin_subscriptions.first()
        if subscription and subscription.status not in [Subscription.Status.SUSPENDED, Subscription.Status.CANCELLED]:
            subscription.status = Subscription.Status.SUSPENDED
            subscription.save(update_fields=['status', 'updated_at'])


class GSTInvoiceGenerator:
    """Generate GST-compliant invoice PDFs."""

    @staticmethod
    def generate_invoice_data(billing_invoice: BillingInvoice) -> dict:
        """Prepare invoice data for PDF generation."""
        tenant = billing_invoice.tenant
        subscription = billing_invoice.subscription

        return {
            'invoice_number': billing_invoice.invoice_number,
            'invoice_date': billing_invoice.billing_period_start,
            'due_date': billing_invoice.due_date,
            'place_of_supply': tenant.settings.get('state', 'Karnataka'),
            'gstin': tenant.settings.get('gstin', ''),
            'company_name': tenant.name,
            'company_address': tenant.settings.get('address', ''),
            'billing_period': f'{billing_invoice.billing_period_start} to {billing_invoice.billing_period_end}',
            'plan_name': billing_invoice.plan_name,
            'base_amount': billing_invoice.base_amount,
            'discount_amount': billing_invoice.discount_amount,
            'tax_amount': billing_invoice.tax_amount,
            'total_amount': billing_invoice.total_amount,
            'cgst': billing_invoice.tax_amount // 2,
            'sgst': billing_invoice.tax_amount // 2,
            'igst': 0,
            'hsn_code': '998314',  # IT services
            'sac_code': '998314',
        }

    @staticmethod
    def generate_pdf(invoice_data: dict) -> bytes:
        """Generate PDF using reportlab."""
        try:
            from io import BytesIO

            from reportlab.lib import colors
            from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

            buffer = BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20 * mm, bottomMargin=20 * mm)
            styles = getSampleStyleSheet()
            elements = []

            # Title
            title_style = ParagraphStyle(
                'Title', parent=styles['Title'], fontSize=18, alignment=TA_CENTER, spaceAfter=10
            )
            elements.append(Paragraph('TAX INVOICE', title_style))
            elements.append(Spacer(1, 5))

            # Invoice details
            details = [
                [
                    'Invoice No:',
                    invoice_data['invoice_number'],
                    'Date:',
                    invoice_data['invoice_date'].strftime('%d-%m-%Y'),
                ],
                [
                    'Due Date:',
                    invoice_data['due_date'].strftime('%d-%m-%Y'),
                    'Place of Supply:',
                    invoice_data['place_of_supply'],
                ],
                ['GSTIN:', invoice_data['gstin'] or 'Not provided', '', ''],
            ]
            details_table = Table(details, colWidths=[30 * mm, 50 * mm, 30 * mm, 50 * mm])
            details_table.setStyle(
                TableStyle(
                    [
                        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ]
                )
            )
            elements.append(details_table)
            elements.append(Spacer(1, 10))

            # Company info
            elements.append(Paragraph('<b>Bill To:</b>', styles['Normal']))
            elements.append(Paragraph(invoice_data['company_name'], styles['Normal']))
            if invoice_data['company_address']:
                elements.append(Paragraph(invoice_data['company_address'], styles['Normal']))
            elements.append(Spacer(1, 10))

            # Line items
            item_data = [
                ['#', 'Description', 'HSN/SAC', 'Qty', 'Unit Price', 'CGST', 'SGST', 'IGST', 'Total'],
                [
                    '1',
                    f'{invoice_data["plan_name"]} - {invoice_data["billing_period"]}',
                    invoice_data['hsn_code'],
                    '1',
                    f'₹{invoice_data["base_amount"]:,}',
                    f'₹{invoice_data["cgst"]:,}',
                    f'₹{invoice_data["sgst"]:,}',
                    f'₹{invoice_data["igst"]:,}',
                    f'₹{invoice_data["total_amount"]:,}',
                ],
            ]
            item_table = Table(
                item_data, colWidths=[10 * mm, 55 * mm, 20 * mm, 15 * mm, 25 * mm, 20 * mm, 20 * mm, 20 * mm, 25 * mm]
            )
            item_table.setStyle(
                TableStyle(
                    [
                        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 8),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                        ('ALIGN', (1, 1), (1, -1), 'LEFT'),
                    ]
                )
            )
            elements.append(item_table)
            elements.append(Spacer(1, 10))

            # Totals
            totals = [
                ['', '', '', '', 'Subtotal:', f'₹{invoice_data["base_amount"]:,}'],
                ['', '', '', '', 'CGST (9%):', f'₹{invoice_data["cgst"]:,}'],
                ['', '', '', '', 'SGST (9%):', f'₹{invoice_data["sgst"]:,}'],
                ['', '', '', '', 'IGST:', f'₹{invoice_data["igst"]:,}'],
                ['', '', '', '', '<b>Total:</b>', f'<b>₹{invoice_data["total_amount"]:,}</b>'],
            ]
            totals_table = Table(totals, colWidths=[10 * mm, 55 * mm, 20 * mm, 15 * mm, 40 * mm, 25 * mm])
            totals_table.setStyle(
                TableStyle(
                    [
                        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('LINEABOVE', (-2, -1), (-1, -1), 1, colors.black),
                    ]
                )
            )
            elements.append(totals_table)
            elements.append(Spacer(1, 20))

            # Footer
            elements.append(
                Paragraph(
                    'This is a computer-generated invoice. No signature required.',
                    ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, textColor=colors.grey),
                )
            )

            doc.build(elements)
            return buffer.getvalue()

        except ImportError:
            # reportlab not installed, return JSON instead
            return json.dumps(invoice_data, default=str).encode()


class TallyExporter:
    """Export invoices and payments to Tally XML format."""

    @staticmethod
    def export_invoices(tenant: Tenant, start_date, end_date) -> str:
        """Export invoices to Tally XML format."""
        from invoices.models import Invoice

        invoices = Invoice.objects.filter(
            tenant=tenant,
            created_at__date__gte=start_date,
            created_at__date__lte=end_date,
            status__in=['APPROVED', 'PAID', 'PARTIALLY_PAID'],
        ).select_related('vendor')

        xml_parts = ['<ENVELOPE>']
        xml_parts.append(
            '<HEADER><VERSION>1</VERSION><TALLYREQUEST>Import</TALLYREQUEST><TYPE>Data</TYPE><ID>All Masters</ID></HEADER>'
        )
        xml_parts.append(
            '<BODY><IMPORTDATA><REQUESTDESC><REPORTNAME>All Masters</REPORTNAME></REQUESTDESC><REQUESTDATA>'
        )

        for inv in invoices:
            xml_parts.append(TallyExporter._invoice_to_tally_xml(inv))

        xml_parts.append('</REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>')
        return '\n'.join(xml_parts)

    @staticmethod
    def _invoice_to_tally_xml(invoice) -> str:
        """Convert single invoice to Tally XML voucher."""
        # Simplified Tally XML for sales voucher
        return f"""
        <TALLYMESSAGE xmlns:UDF="TallyUDF">
          <VOUCHER VCHTYPE="Sales" ACTION="Create">
            <DATE>{invoice.created_at.strftime('%Y%m%d')}</DATE>
            <VOUCHERNUMBER>{invoice.invoice_number}</VOUCHERNUMBER>
            <PARTYLEDGERNAME>{invoice.vendor.name}</PARTYLEDGERNAME>
            <AMOUNT>{invoice.invoice_total}</AMOUNT>
            <NARRATION>Invoice {invoice.invoice_number} - {invoice.vendor.name}</NARRATION>
            <GSTDETAILS>
              <GSTIN>{invoice.vendor.gstin or ''}</GSTIN>
              <HSN>{invoice.hsn_code or '998314'}</HSN>
              <TAXABLEVALUE>{invoice.taxable_amount}</TAXABLEVALUE>
              <CGSTAMOUNT>{invoice.cgst_amount}</CGSTAMOUNT>
              <SGSTAMOUNT>{invoice.sgst_amount}</SGSTAMOUNT>
              <IGSTAMOUNT>{invoice.igst_amount}</IGSTAMOUNT>
            </GSTDETAILS>
          </VOUCHER>
        </TALLYMESSAGE>
        """

    @staticmethod
    def export_payments(tenant: Tenant, start_date, end_date) -> str:
        """Export payments to Tally XML format (receipt vouchers)."""
        from payments.models import Payment

        payments = Payment.objects.filter(
            tenant=tenant,
            created_at__date__gte=start_date,
            created_at__date__lte=end_date,
            status='PAID',
        )

        xml_parts = ['<ENVELOPE>']
        xml_parts.append(
            '<HEADER><VERSION>1</VERSION><TALLYREQUEST>Import</TALLYREQUEST><TYPE>Data</TYPE><ID>All Masters</ID></HEADER>'
        )
        xml_parts.append(
            '<BODY><IMPORTDATA><REQUESTDESC><REPORTNAME>All Masters</REPORTNAME></REQUESTDESC><REQUESTDATA>'
        )

        for payment in payments:
            xml_parts.append(TallyExporter._payment_to_tally_xml(payment))

        xml_parts.append('</REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>')
        return '\n'.join(xml_parts)

    @staticmethod
    def _payment_to_tally_xml(payment) -> str:
        """Convert payment to Tally XML receipt voucher."""
        return f"""
        <TALLYMESSAGE xmlns:UDF="TallyUDF">
          <VOUCHER VCHTYPE="Receipt" ACTION="Create">
            <DATE>{payment.paid_at.strftime('%Y%m%d') if payment.paid_at else payment.created_at.strftime('%Y%m%d')}</DATE>
            <VOUCHERNUMBER>{payment.razorpay_payment_id or payment.id}</VOUCHERNUMBER>
            <PARTYLEDGERNAME>{payment.tenant.name}</PARTYLEDGERNAME>
            <AMOUNT>{payment.amount}</AMOUNT>
            <NARRATION>Payment received via {payment.payment_method or 'Razorpay'}</NARRATION>
          </VOUCHER>
        </TALLYMESSAGE>
        """
