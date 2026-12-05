"""
Compliance Dashboard API Views for KriyoPay Fleet module.

Provides endpoints for:
- E-Way Bill monitoring
- E-Invoice (IRN) status
- GSTR-2B ITC matching
- Vehicle document verification (VAHAN)
- Driver license verification (SARATHI)
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from rest_framework.response import Response
from rest_framework.views import APIView

from fleet.einvoice import EinvoiceAdapter
from fleet.eway_bill import EWayBillAdapter, check_eway_bill_expiry
from fleet.gstr2b import auto_match_gstr2b
from fleet.models import FleetDriver, FleetVehicle, LorryReceipt, TransportInvoice
from fleet.vahan_sarathi import verify_driver_license, verify_vehicle

logger = logging.getLogger('fleet.compliance_views')


class EWayBillMonitorView(APIView):
    """Get active E-Way Bills with expiry status."""

    def get(self, request) -> Response:
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=400)

        # Get LR with E-Way Bills issued in last 30 days
        cutoff = datetime.now(UTC) - timedelta(days=30)
        receipts = LorryReceipt.objects.filter(
            tenant=tenant,
            eway_bill_number__isnull=False,
            eway_bill_number__gt='',
            status='ISSUED',
            created_at__gte=cutoff,
        ).select_related('order', 'trip', 'trip__vehicle')[:100]

        results = []
        adapter = EWayBillAdapter.for_tenant(tenant)

        for receipt in receipts:
            if not receipt.eway_bill_number:
                continue

            # Check expiry status
            expiry_result = check_eway_bill_expiry(receipt.eway_bill_number, tenant=tenant)

            vehicle_reg = receipt.vehicle_registration or ''
            trip = getattr(receipt, 'trip', None)
            if not vehicle_reg and trip:
                vehicle = getattr(trip, 'vehicle', None)
                if vehicle:
                    vehicle_reg = getattr(vehicle, 'registration_number', '')

            if expiry_result.get('status') == 'ok':
                hours = expiry_result.get('hours_remaining', 999)
                if hours <= 0:
                    status_str = 'EXPIRED'
                elif hours <= 4:
                    status_str = 'EXPIRING'
                else:
                    status_str = 'VALID'
            else:
                hours = 0
                status_str = 'UNKNOWN'

            order = getattr(receipt, 'order', None)
            results.append(
                {
                    'eway_bill_number': receipt.eway_bill_number,
                    'lr_number': receipt.lr_number,
                    'vehicle_number': vehicle_reg,
                    'from_place': getattr(order, 'origin', '') if order else receipt.origin,
                    'to_place': getattr(order, 'destination', '') if order else receipt.destination,
                    'valid_until': expiry_result.get('valid_until', ''),
                    'hours_remaining': hours,
                    'status': status_str,
                }
            )

        # Sort by hours remaining (expiring first)
        results.sort(key=lambda x: x['hours_remaining'])

        return Response({'results': results})


class EinvoiceStatusView(APIView):
    """Get E-Invoice (IRN) status for invoices."""

    def get(self, request) -> Response:
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=400)

        invoices = (
            TransportInvoice.objects.filter(
                tenant=tenant,
                irn__isnull=False,
            )
            .exclude(irn='')
            .select_related('tenant')[:100]
        )

        adapter = EinvoiceAdapter.for_tenant(tenant)
        results = []

        for invoice in invoices:
            if not invoice.irn:
                continue

            if adapter:
                detail = adapter.get_irn_details(invoice.irn)
                if detail.get('status') == 'ok':
                    results.append(
                        {
                            'invoice_number': invoice.invoice_number,
                            'irn': invoice.irn,
                            'ack_no': detail.get('ack_no', ''),
                            'ack_dt': detail.get('ack_dt', ''),
                            'status': 'GENERATED',
                            'qr_code': detail.get('signed_qr_code', ''),
                        }
                    )
                    continue

            # Fallback to stored data
            results.append(
                {
                    'invoice_number': invoice.invoice_number,
                    'irn': invoice.irn,
                    'ack_no': '',
                    'ack_dt': '',
                    'status': 'GENERATED',
                    'qr_code': '',
                }
            )

        return Response({'results': results})


class GSTR2BMatchView(APIView):
    """Get GSTR-2B mismatch report for a return period."""

    def get(self, request) -> Response:
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=400)

        return_period = request.GET.get('period')
        if not return_period:
            # Default to previous month
            today = datetime.now(UTC)
            first_this_month = today.replace(day=1)
            last_month = first_this_month - timedelta(days=1)
            return_period = last_month.strftime('%m%Y')

        # Get booked invoices for period
        month = int(return_period[:2])
        year = int(return_period[2:])
        start_date = datetime(year, month, 1, tzinfo=UTC)
        if month == 12:
            end_date = datetime(year + 1, 1, 1, tzinfo=UTC) - timedelta(days=1)
        else:
            end_date = datetime(year, month + 1, 1, tzinfo=UTC) - timedelta(days=1)

        booked_invoices = TransportInvoice.objects.filter(
            tenant=tenant,
            invoice_date__gte=start_date,
            invoice_date__lte=end_date,
            status__in=['APPROVED', 'ISSUED'],
        ).values(
            'id',
            'invoice_number',
            'invoice_date',
            'invoice_total',
            'taxable_total',
            'gst_total',
            'igst_total',
            'cgst_total',
            'sgst_total',
            'supplier_gstin',
            'supplier_name',
        )

        booked_list = list(booked_invoices)

        # Match with GSTR-2B
        match_result = auto_match_gstr2b(return_period, booked_list, tenant=tenant)

        return Response(match_result)


class VehicleComplianceView(APIView):
    """Get vehicle document compliance status."""

    def get(self, request) -> Response:
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=400)

        vehicles = FleetVehicle.objects.filter(
            tenant=tenant,
            is_active=True,
        ).select_related('tenant')[:100]

        results = []
        for vehicle in vehicles:
            # Verify via VAHAN
            result = verify_vehicle(vehicle.registration_number, tenant=tenant)

            if result.get('status') in ('ok', 'partial'):
                rc = result.get('rc', {})
                tax = result.get('road_tax', {})
                permit = result.get('permit', {})
                fitness = result.get('fitness', {})

                issues = []
                if rc.get('status') != 'ok':
                    issues.append('RC not found')
                if tax.get('status') != 'ok':
                    issues.append('Tax info unavailable')
                if permit.get('status') != 'ok':
                    issues.append('Permit info unavailable')
                if fitness.get('status') != 'ok':
                    issues.append('Fitness info unavailable')

                # Check expiry dates
                for field, label in [
                    (rc.get('rc_expiry'), 'RC'),
                    (tax.get('tax_upto'), 'Road Tax'),
                    (permit.get('permit_expiry'), 'Permit'),
                    (fitness.get('fitness_upto'), 'Fitness'),
                ]:
                    if field:
                        try:
                            expiry = datetime.strptime(field, '%Y-%m-%d').replace(tzinfo=UTC)
                            days_left = (expiry - datetime.now(UTC)).days
                            if days_left < 0:
                                issues.append(f'{label} expired')
                            elif days_left <= 30:
                                issues.append(f'{label} expires in {days_left} days')
                        except ValueError:
                            pass

                results.append(
                    {
                        'vehicle_id': str(vehicle.id),
                        'registration_number': vehicle.registration_number,
                        'vehicle_type': getattr(vehicle, 'vehicle_type', ''),
                        'rc_status': 'VALID' if rc.get('status') == 'ok' else 'EXPIRED',
                        'tax_status': 'VALID' if tax.get('status') == 'ok' else 'EXPIRED',
                        'permit_status': 'VALID' if permit.get('status') == 'ok' else 'EXPIRED',
                        'fitness_status': 'VALID' if fitness.get('status') == 'ok' else 'EXPIRED',
                        'insurance_expiry': getattr(vehicle, 'insurance_expiry', None),
                        'puc_expiry': getattr(vehicle, 'puc_expiry', None),
                        'issues': issues,
                    }
                )
            else:
                results.append(
                    {
                        'vehicle_id': str(vehicle.id),
                        'registration_number': vehicle.registration_number,
                        'vehicle_type': getattr(vehicle, 'vehicle_type', ''),
                        'rc_status': 'UNKNOWN',
                        'tax_status': 'UNKNOWN',
                        'permit_status': 'UNKNOWN',
                        'fitness_status': 'UNKNOWN',
                        'insurance_expiry': getattr(vehicle, 'insurance_expiry', None),
                        'puc_expiry': getattr(vehicle, 'puc_expiry', None),
                        'issues': ['VAHAN API not configured'],
                    }
                )

        return Response({'results': results})

    def post(self, request) -> Response:
        """Verify a specific vehicle."""
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=400)

        registration_number = request.data.get('registration_number')
        if not registration_number:
            return Response({'error': 'registration_number required'}, status=400)

        result = verify_vehicle(registration_number, tenant=tenant)
        return Response(result)


class DriverComplianceView(APIView):
    """Get driver license compliance status."""

    def get(self, request) -> Response:
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=400)

        drivers = FleetDriver.objects.filter(
            tenant=tenant,
            is_active=True,
        ).select_related('tenant')[:100]

        results = []
        for driver in drivers:
            if not driver.license_number:
                results.append(
                    {
                        'driver_id': str(driver.id),
                        'driver_name': driver.name,
                        'license_number': '',
                        'license_status': 'UNKNOWN',
                        'badge_status': 'N/A',
                        'expiry_date': '',
                        'badge_expiry': '',
                        'vehicle_classes': [],
                    }
                )
                continue

            result = verify_driver_license(driver.license_number, tenant=tenant)

            if result.get('status') == 'ok':
                details = result.get('details', {})
                results.append(
                    {
                        'driver_id': str(driver.id),
                        'driver_name': driver.name,
                        'license_number': driver.license_number,
                        'license_status': 'VALID' if result.get('is_valid') else 'EXPIRED',
                        'badge_status': 'EXPIRED'
                        if result.get('badge_expired')
                        else ('EXPIRING' if details.get('badge_expiry') else 'VALID'),
                        'expiry_date': details.get('expiry_date', ''),
                        'badge_expiry': details.get('badge_expiry', ''),
                        'vehicle_classes': details.get('vehicle_classes', []),
                    }
                )
            else:
                results.append(
                    {
                        'driver_id': str(driver.id),
                        'driver_name': driver.name,
                        'license_number': driver.license_number,
                        'license_status': 'UNKNOWN',
                        'badge_status': 'UNKNOWN',
                        'expiry_date': '',
                        'badge_expiry': '',
                        'vehicle_classes': [],
                    }
                )

        return Response({'results': results})

    def post(self, request) -> Response:
        """Verify a specific driver license."""
        tenant = getattr(request, 'tenant', None)
        if not tenant:
            return Response({'error': 'Tenant not found'}, status=400)

        license_number = request.data.get('license_number')
        if not license_number:
            return Response({'error': 'license_number required'}, status=400)

        result = verify_driver_license(license_number, tenant=tenant)
        return Response(result)
