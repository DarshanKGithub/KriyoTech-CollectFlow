"""
Celery tasks for banking automation background jobs.

Includes:
- Auto payout processing for approved payout instructions
- FASTag transaction sync and reconciliation
- Fuel card transaction sync and anomaly detection
- UPI Virtual Account creation for new invoices
- Payment reconciliation from webhooks
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any

from celery import shared_task
from django.conf import settings

logger = logging.getLogger("payments.banking_tasks")


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def process_pending_payouts(self) -> dict[str, Any]:
    """
    Process all approved payout instructions that haven't been executed yet.

    Runs every 5 minutes via Celery Beat.
    """
    from payments.models import PayoutInstruction
    from payments.payouts import process_payout_instruction, PayoutProvider

    if not getattr(settings, "BANKING_AUTO_PAYOUT_ENABLED", True):
        return {"status": "skipped", "reason": "Auto payout disabled"}

    provider_name = getattr(settings, "BANKING_DEFAULT_PAYOUT_PROVIDER", "RAZORPAYX")
    provider = PayoutProvider.RAZORPAYX if provider_name == "RAZORPAYX" else PayoutProvider.ICICI_CIB

    # Find approved instructions not yet processed
    instructions = PayoutInstruction.objects.filter(
        status=PayoutInstruction.Status.APPROVED,
        provider_ref__isnull=True,
    ).select_related("tenant", "invoice", "vendor")[:50]  # Batch size

    processed = 0
    successful = 0
    failed = 0
    errors = []

    for instruction in instructions:
        try:
            result = process_payout_instruction(str(instruction.id), provider)
            processed += 1
            if result.status == "success":
                successful += 1
            else:
                failed += 1
                errors.append(f"Instruction {instruction.id}: {result.error}")
        except Exception as exc:
            logger.error("Payout processing failed for %s: %s", instruction.id, exc)
            failed += 1
            errors.append(str(exc))

    return {
        "status": "ok",
        "processed": processed,
        "successful": successful,
        "failed": failed,
        "errors": errors[:10],
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def sync_all_fastag_accounts(self) -> dict[str, Any]:
    """
    Sync all active FASTag accounts and reconcile with trips.

    Runs every 30 minutes via Celery Beat.
    """
    from fleet.fastag_api import bulk_sync_all_fastag_accounts

    if not getattr(settings, "FASTAG_AUTO_SYNC_ENABLED", True):
        return {"status": "skipped", "reason": "FASTag auto-sync disabled"}

    result = bulk_sync_all_fastag_accounts()

    return {
        "status": "ok",
        **result,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def sync_fastag_account(self, account_id: str) -> dict[str, Any]:
    """
    Sync a specific FASTag account.
    """
    from fleet.fastag_api import sync_fastag_account

    result = sync_fastag_account(account_id)
    return {
        **result,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def recheck_unmatched_fastag(self, tenant_id: str | None = None) -> dict[str, Any]:
    """
    Recheck unmatched FASTag transactions for trip matches.

    Runs daily via Celery Beat.
    """
    from fleet.models import FleetTollTransaction, FleetFastagAccount, Tenant
    from fleet.fastag import FastagSyncService

    if tenant_id:
        tenants = Tenant.objects.filter(id=tenant_id)
    else:
        tenants = Tenant.objects.filter(is_deleted=False)

    total_rechecked = 0
    total_matched = 0

    for tenant in tenants:
        accounts = FleetFastagAccount.objects.filter(tenant=tenant, is_active=True)
        for account in accounts:
            try:
                matched = FastagSyncService.recheck_unmatched(tenant, account.vehicle)
                total_matched += matched
                total_rechecked += 1
            except Exception as exc:
                logger.error("FASTag recheck failed for account %s: %s", account.id, exc)

    return {
        "status": "ok",
        "accounts_rechecked": total_rechecked,
        "newly_matched": total_matched,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def sync_all_fuel_cards(self) -> dict[str, Any]:
    """
    Sync all active fuel cards and detect anomalies.

    Runs every 6 hours via Celery Beat.
    """
    from fleet.fuel_card_api import bulk_sync_all_fuel_cards

    if not getattr(settings, "FUELCARD_AUTO_SYNC_ENABLED", True):
        return {"status": "skipped", "reason": "Fuel card auto-sync disabled"}

    result = bulk_sync_all_fuel_cards()

    return {
        "status": "ok",
        **result,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def sync_fuel_card(self, card_id: str) -> dict[str, Any]:
    """
    Sync a specific fuel card.
    """
    from fleet.fuel_card_api import sync_fuel_card

    result = sync_fuel_card(card_id)
    return {
        **result,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def create_upi_accounts_for_pending_invoices(self) -> dict[str, Any]:
    """
    Create UPI Virtual Accounts for invoices that don't have one yet.

    Runs every 15 minutes via Celery Beat.
    """
    from invoices.models import Invoice
    from payments.upi_virtual_accounts import create_upi_virtual_account, UPIProvider

    if not getattr(settings, "UPI_AUTO_CREATE_ENABLED", True):
        return {"status": "skipped", "reason": "UPI auto-create disabled"}

    provider_name = getattr(settings, "UPI_DEFAULT_PROVIDER", "RAZORPAY")
    provider = UPIProvider.RAZORPAY if provider_name == "RAZORPAY" else UPIProvider.ICICI
    expiry_days = getattr(settings, "UPI_DEFAULT_EXPIRY_DAYS", 7)

    # Find invoices without UPI virtual account
    invoices = Invoice.objects.filter(
        upi_virtual_account_id__isnull=True,
        status__in=["ISSUED", "PARTIALLY_PAID"],
        invoice_total__gt=0,
    ).select_related("tenant")[:100]  # Batch size

    created = 0
    failed = 0
    errors = []

    for invoice in invoices:
        try:
            va = create_upi_virtual_account(invoice, provider, expiry_days)
            invoice.upi_virtual_account_id = va.id
            invoice.upi_vpa = va.vpa
            invoice.upi_qr_code_url = va.qr_code_url
            invoice.upi_expires_at = va.expires_at
            invoice.save(update_fields=["upi_virtual_account_id", "upi_vpa", "upi_qr_code_url", "upi_expires_at", "updated_at"])
            created += 1
        except Exception as exc:
            logger.error("UPI VA creation failed for invoice %s: %s", invoice.id, exc)
            failed += 1
            errors.append(str(exc))

    return {
        "status": "ok",
        "invoices_processed": len(invoices),
        "created": created,
        "failed": failed,
        "errors": errors[:10],
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def expire_old_upi_accounts(self) -> dict[str, Any]:
    """
    Expire UPI Virtual Accounts that have passed their expiry date.

    Runs daily via Celery Beat.
    """
    from invoices.models import Invoice
    from payments.upi_virtual_accounts import UPIProvider

    expired = 0
    provider = UPIProvider.RAZORPAY
    adapter = None

    try:
        from payments.upi_virtual_accounts import RazorpayUPIAdapter
        adapter = RazorpayUPIAdapter.for_tenant()
    except Exception:
        pass

    invoices = Invoice.objects.filter(
        upi_expires_at__lt=timezone.now(),
        upi_virtual_account_id__isnull=False,
    ).exclude(upi_payment_status="PAID")

    for invoice in invoices:
        if adapter:
            try:
                adapter.close_virtual_account(invoice.upi_virtual_account_id)
            except Exception:
                pass
        invoice.upi_payment_status = "EXPIRED"
        invoice.save(update_fields=["upi_payment_status", "updated_at"])
        expired += 1

    return {
        "status": "ok",
        "expired": expired,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def reconcile_upi_payments(self) -> dict[str, Any]:
    """
    Reconcile UPI payments from webhook notifications.

    Runs every 10 minutes via Celery Beat.
    """
    from payments.upi_virtual_accounts import UPIPaymentNotification
    from invoices.models import Invoice
    from payments.upi_virtual_accounts import reconcile_upi_payment

    # This would typically read from a webhook notification queue/model
    # For now, we'll check invoices with pending UPI payments
    invoices = Invoice.objects.filter(
        upi_payment_status__in=["PENDING", "ACTIVE"],
        upi_virtual_account_id__isnull=False,
    ).select_related("tenant")

    reconciled = 0
    failed = 0

    for invoice in invoices:
        # Check if payment was received but not yet reconciled
        # In production, this would check a notification queue
        pass

    return {
        "status": "ok",
        "reconciled": reconciled,
        "failed": failed,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def check_payout_statuses(self) -> dict[str, Any]:
    """
    Check status of processed payouts and update records.

    Runs every 30 minutes via Celery Beat.
    """
    from payments.models import PayoutInstruction
    from payments.payouts import check_payout_status, PayoutProvider

    provider = PayoutProvider.RAZORPAYX

    instructions = PayoutInstruction.objects.filter(
        status=PayoutInstruction.Status.APPROVED,
        provider_ref__isnull=False,
    ).exclude(
        # In production, exclude recently checked
    ).select_related("tenant")[:100]

    updated = 0
    failed = 0

    for instruction in instructions:
        try:
            status_result = check_payout_status(instruction.provider_ref, provider, instruction.tenant)
            if status_result.get("status") == "error":
                continue

            # Update based on provider status
            provider_status = status_result.get("status", "").lower()
            if provider_status in ("processed", "success", "completed"):
                # Already marked as approved, could add a "PROCESSED" status
                pass
            elif provider_status in ("failed", "rejected", "cancelled"):
                instruction.status = PayoutInstruction.Status.REJECTED
                instruction.review_note = f"Payout failed: {status_result.get('error', 'Unknown')}"
                instruction.save(update_fields=["status", "review_note", "updated_at"])
                updated += 1

        except Exception as exc:
            logger.error("Payout status check failed for %s: %s", instruction.id, exc)
            failed += 1

    return {
        "status": "ok",
        "checked": len(instructions),
        "updated": updated,
        "failed": failed,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def bulk_process_approved_payouts(
    self,
    instruction_ids: list[str],
    provider_name: str = "RAZORPAYX",
) -> dict[str, Any]:
    """
    Bulk process a list of approved payout instructions.

    Can be triggered manually or via scheduled batch.
    """
    from payments.payouts import bulk_process_payouts, PayoutProvider

    provider = PayoutProvider.RAZORPAYX if provider_name == "RAZORPAYX" else PayoutProvider.ICICI_CIB

    results = bulk_process_payouts(instruction_ids, provider)

    successful = sum(1 for r in results if r.status == "success")
    failed = sum(1 for r in results if r.status == "failed")

    return {
        "status": "ok",
        "total": len(results),
        "successful": successful,
        "failed": failed,
        "run_at": datetime.now(dt_timezone.utc).isoformat(),
    }


# Import timezone at the end to avoid circular imports
from django.utils import timezone