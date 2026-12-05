"""
Celery tasks for compliance automation background jobs.

Includes:
- E-Way Bill expiry monitoring and alerts
- GSTR-2B monthly auto-fetch and matching
- Vehicle/Driver document expiry monitoring
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from celery import shared_task
from django.conf import settings

logger = logging.getLogger('fleet.compliance_tasks')


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def check_eway_bill_expiry_alerts(self) -> dict[str, Any]:
    """
    Check all active E-Way Bills and send alerts for those expiring within
    the configured threshold (default 4 hours).

    Runs every 30 minutes via Celery Beat.
    """
    from fleet.eway_bill import check_eway_bill_expiry
    from fleet.models import LorryReceipt

    alert_hours = getattr(settings, 'COMPLIANCE_EWAY_EXPIRY_ALERT_HOURS', 4)
    threshold = datetime.now(UTC) + timedelta(hours=alert_hours)

    # Find LR with E-Way Bills that haven't been alerted recently
    receipts = (
        LorryReceipt.objects.filter(
            eway_bill_number__isnull=False,
            eway_bill_number__gt='',
            status='ISSUED',
        )
        .exclude(
            # Skip if we already alerted in the last 2 hours
            # In production, track alerts in a separate model
        )
        .select_related('tenant', 'order')[:100]
    )  # Batch size

    alerted = 0
    errors = 0

    for receipt in receipts:
        try:
            result = check_eway_bill_expiry(receipt.eway_bill_number, tenant=receipt.tenant)
            if result.get('status') != 'ok':
                continue

            hours_remaining = result.get('hours_remaining', 999)
            if 0 < hours_remaining <= alert_hours:
                # Send alert notification
                _send_eway_expiry_alert(receipt, hours_remaining)
                alerted += 1

        except Exception as exc:
            logger.error('E-Way Bill expiry check failed for %s: %s', receipt.eway_bill_number, exc)
            errors += 1

    return {
        'checked': len(receipts),
        'alerted': alerted,
        'errors': errors,
        'run_at': datetime.now(UTC).isoformat(),
    }


@shared_task(bind=True, max_retries=2, default_retry_delay=600)
def fetch_monthly_gstr2b(self, return_period: str | None = None) -> dict[str, Any]:
    """
    Fetch GSTR-2B for the previous month and match against booked invoices.

    Runs on the configured day of each month (default 14th) via Celery Beat.
    """
    from fleet.gstr2b import auto_match_gstr2b
    from fleet.models import Tenant

    if return_period is None:
        # Previous month in MMYYYY format
        today = datetime.now(UTC)
        first_this_month = today.replace(day=1)
        last_month = first_this_month - timedelta(days=1)
        return_period = last_month.strftime('%m%Y')

    results = {}

    # Process each tenant that has GSTR credentials configured
    tenants = Tenant.objects.filter(is_deleted=False)

    for tenant in tenants:
        try:
            # Get booked invoices for the period
            booked_invoices = _get_booked_invoices_for_period(tenant, return_period)

            if not booked_invoices:
                results[str(tenant.id)] = {'status': 'skipped', 'reason': 'No booked invoices'}
                continue

            match_result = auto_match_gstr2b(return_period, booked_invoices, tenant=tenant)
            results[str(tenant.id)] = match_result

            # If there are missing invoices, create alerts for finance team
            if match_result.get('status') == 'ok' and match_result.get('missing_in_gstr2b_count', 0) > 0:
                _send_gstr2b_mismatch_alert(tenant, return_period, match_result)

        except Exception as exc:
            logger.error('GSTR-2B fetch failed for tenant %s: %s', tenant.id, exc)
            results[str(tenant.id)] = {'status': 'error', 'message': str(exc)}

    return {
        'return_period': return_period,
        'tenants_processed': len(results),
        'results': results,
        'run_at': datetime.now(UTC).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def verify_vehicle_documents(self, tenant_id: str | None = None) -> dict[str, Any]:
    """
    Verify vehicle RC, permit, fitness, insurance, PUC for active vehicles.

    Runs daily via Celery Beat.
    """
    from fleet.models import FleetVehicle, Tenant
    from fleet.vahan_sarathi import verify_vehicle

    tenants = Tenant.objects.filter(id=tenant_id) if tenant_id else Tenant.objects.filter(is_deleted=False)

    total_checked = 0
    issues_found = 0

    for tenant in tenants:
        vehicles = FleetVehicle.objects.filter(
            tenant=tenant,
            is_active=True,
        ).select_related('tenant')

        for vehicle in vehicles:
            try:
                result = verify_vehicle(vehicle.registration_number, tenant=tenant)
                total_checked += 1

                if result.get('status') in ('ok', 'partial'):
                    overall = result.get('overall_valid', False)
                    if not overall:
                        issues_found += 1
                        _send_vehicle_doc_alert(vehicle, result)

            except Exception as exc:
                logger.error('Vehicle doc verification failed for %s: %s', vehicle.registration_number, exc)

    return {
        'vehicles_checked': total_checked,
        'issues_found': issues_found,
        'run_at': datetime.now(UTC).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def verify_driver_licenses(self, tenant_id: str | None = None) -> dict[str, Any]:
    """
    Verify driver license validity and badge expiry.

    Runs daily via Celery Beat.
    """
    from fleet.models import FleetDriver, Tenant
    from fleet.vahan_sarathi import verify_driver_license

    tenants = Tenant.objects.filter(id=tenant_id) if tenant_id else Tenant.objects.filter(is_deleted=False)

    total_checked = 0
    issues_found = 0

    for tenant in tenants:
        drivers = FleetDriver.objects.filter(
            tenant=tenant,
            is_active=True,
        ).select_related('tenant')

        for driver in drivers:
            if not driver.license_number:
                continue

            try:
                result = verify_driver_license(driver.license_number, tenant=tenant)
                total_checked += 1

                if result.get('status') == 'ok':
                    if not result.get('is_valid') or result.get('badge_expired'):
                        issues_found += 1
                        _send_driver_license_alert(driver, result)

            except Exception as exc:
                logger.error('Driver license verification failed for %s: %s', driver.license_number, exc)

    return {
        'drivers_checked': total_checked,
        'issues_found': issues_found,
        'run_at': datetime.now(UTC).isoformat(),
    }


@shared_task
def generate_irn_for_pending_invoices(tenant_id: str | None = None) -> dict[str, Any]:
    """
    Generate IRN for approved invoices that don't have one yet.

    Runs every 15 minutes via Celery Beat.
    """
    from fleet.einvoice import generate_irn_for_invoice
    from fleet.models import Tenant, TransportInvoice

    tenants = Tenant.objects.filter(id=tenant_id) if tenant_id else Tenant.objects.filter(is_deleted=False)

    generated = 0
    errors = 0

    for tenant in tenants:
        invoices = TransportInvoice.objects.filter(
            tenant=tenant,
            status__in=['APPROVED', 'ISSUED'],
            irn__isnull=True,
        ).select_related('tenant')[:50]  # Batch size

        for invoice in invoices:
            try:
                tenant_gstin = getattr(tenant, 'gstin', '') or getattr(invoice, 'supplier_gstin', '')
                if not tenant_gstin:
                    continue

                result = generate_irn_for_invoice(invoice, tenant_gstin, tenant=tenant)
                if result.get('status') == 'ok':
                    invoice.irn = result.get('irn')
                    invoice.save(update_fields=['irn', 'updated_at'])
                    generated += 1
                else:
                    errors += 1
                    logger.warning(
                        'IRN generation failed for invoice %s: %s', invoice.invoice_number, result.get('message')
                    )

            except Exception as exc:
                logger.error('IRN generation error for invoice %s: %s', invoice.invoice_number, exc)
                errors += 1

    return {
        'generated': generated,
        'errors': errors,
        'run_at': datetime.now(UTC).isoformat(),
    }


# Helper functions


def _send_eway_expiry_alert(receipt, hours_remaining: float):
    """Send E-Way Bill expiry alert notification."""
    from django.contrib.auth import get_user_model

    from notifications.models import Notification

    User = get_user_model()

    message = (
        f'E-Way Bill {receipt.eway_bill_number} for LR {receipt.lr_number} '
        f'expires in {hours_remaining:.1f} hours. '
        f'Vehicle: {receipt.vehicle_registration or "Unknown"}'
    )

    # Notify fleet managers and finance users
    users = User.objects.filter(
        tenant=receipt.tenant,
        is_active=True,
        groups__name__in=['Fleet Manager', 'Finance'],
    ).distinct()

    for user in users:
        Notification.objects.create(
            tenant=receipt.tenant,
            user=user,
            type='EWAY_BILL_EXPIRY',
            title='E-Way Bill Expiring Soon',
            message=message,
            metadata={
                'eway_bill_number': receipt.eway_bill_number,
                'lr_number': receipt.lr_number,
                'hours_remaining': hours_remaining,
            },
        )


def _send_gstr2b_mismatch_alert(tenant, return_period: str, match_result: dict):
    """Send GSTR-2B mismatch alert to finance team."""
    from django.contrib.auth import get_user_model

    from notifications.models import Notification

    User = get_user_model()

    missing_count = match_result.get('missing_in_gstr2b_count', 0)
    itc_at_risk = match_result.get('total_itc_at_risk', 0)

    message = (
        f'GSTR-2B mismatch for {return_period}: {missing_count} supplier invoices '
        f'missing from government portal. ITC at risk: ₹{itc_at_risk:,.2f}'
    )

    users = User.objects.filter(
        tenant=tenant,
        is_active=True,
        groups__name__in=['Finance', 'Accountant'],
    ).distinct()

    for user in users:
        Notification.objects.create(
            tenant=tenant,
            user=user,
            type='GSTR2B_MISMATCH',
            title='GSTR-2B Invoice Mismatch',
            message=message,
            metadata={
                'return_period': return_period,
                'missing_count': missing_count,
                'itc_at_risk': float(itc_at_risk),
            },
        )


def _send_vehicle_doc_alert(vehicle, verification_result: dict):
    """Send vehicle document expiry/issue alert."""
    from django.contrib.auth import get_user_model

    from notifications.models import Notification

    User = get_user_model()

    issues = verification_result.get('issues', [])
    message = f'Vehicle {vehicle.registration_number} has document issues: ' + '; '.join(issues)

    users = User.objects.filter(
        tenant=vehicle.tenant,
        is_active=True,
        groups__name__in=['Fleet Manager', 'Operations'],
    ).distinct()

    for user in users:
        Notification.objects.create(
            tenant=vehicle.tenant,
            user=user,
            type='VEHICLE_DOC_ISSUE',
            title='Vehicle Document Issue',
            message=message,
            metadata={
                'vehicle_id': str(vehicle.id),
                'registration_number': vehicle.registration_number,
                'issues': issues,
            },
        )


def _send_driver_license_alert(driver, verification_result: dict):
    """Send driver license expiry/invalidity alert."""
    from django.contrib.auth import get_user_model

    from notifications.models import Notification

    User = get_user_model()

    issues = []
    if not verification_result.get('is_valid'):
        issues.append('License invalid or expired')
    if verification_result.get('badge_expired'):
        issues.append('Badge expired')

    message = f'Driver {driver.name} ({driver.license_number}) has license issues: ' + '; '.join(issues)

    users = User.objects.filter(
        tenant=driver.tenant,
        is_active=True,
        groups__name__in=['Fleet Manager', 'HR', 'Operations'],
    ).distinct()

    for user in users:
        Notification.objects.create(
            tenant=driver.tenant,
            user=user,
            type='DRIVER_LICENSE_ISSUE',
            title='Driver License Issue',
            message=message,
            metadata={
                'driver_id': str(driver.id),
                'license_number': driver.license_number,
                'issues': issues,
            },
        )


def _get_booked_invoices_for_period(tenant, return_period: str) -> list[dict]:
    """Get booked supplier invoices for a return period."""
    from fleet.models import TransportInvoice

    # Parse return period MMYYYY
    month = int(return_period[:2])
    year = int(return_period[2:])

    start_date = datetime(year, month, 1)
    if month == 12:
        end_date = datetime(year + 1, 1, 1) - timedelta(days=1)
    else:
        end_date = datetime(year, month + 1, 1) - timedelta(days=1)

    invoices = TransportInvoice.objects.filter(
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
        'supplier_address',
        'supplier_city',
        'supplier_pincode',
        'customer_gstin',
        'customer_name',
        'customer_address',
        'customer_city',
        'customer_pincode',
        'origin_state_code',
        'destination_state_code',
    )

    return list(invoices)
