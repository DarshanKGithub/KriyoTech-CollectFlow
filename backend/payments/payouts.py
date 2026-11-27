"""
Direct Bank Payouts for KriyoPay Payments module.

Provides integration with:
- RazorpayX Payouts (instant NEFT/RTGS/IMPS/UPI)
- ICICI Corporate Internet Banking (CIB) API

Supports:
- Vendor/Supplier payouts from approved invoices
- Bulk payout processing
- Real-time status tracking
- Idempotency and audit logging
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from typing import Any
from enum import Enum

from django.conf import settings
from django.db import transaction

from audit.models import AuditLog
from tenants.models import Tenant
from accounts.models import User
from payments.models import PayoutInstruction, Payment
from invoices.models import Invoice
from vendors.models import Vendor

logger = logging.getLogger("payments.payouts")


class PayoutMode(str, Enum):
    NEFT = "NEFT"
    RTGS = "RTGS"
    IMPS = "IMPS"
    UPI = "UPI"


class PayoutProvider(str, Enum):
    RAZORPAYX = "RAZORPAYX"
    ICICI_CIB = "ICICI_CIB"


@dataclass
class RazorpayXConfig:
    key_id: str
    key_secret: str
    base_url: str = "https://api.razorpay.com/v1"
    contact_id: str = ""  # RazorpayX contact for payouts
    fund_account_id: str = ""  # RazorpayX fund account

    @classmethod
    def from_env(cls) -> "RazorpayXConfig | None":
        key_id = os.environ.get("RAZORPAYX_KEY_ID", "").strip()
        key_secret = os.environ.get("RAZORPAYX_KEY_SECRET", "").strip()
        if not key_id or not key_secret:
            return None
        return cls(
            key_id=key_id,
            key_secret=key_secret,
            base_url=os.environ.get("RAZORPAYX_BASE_URL", "https://api.razorpay.com/v1").rstrip("/"),
            contact_id=os.environ.get("RAZORPAYX_CONTACT_ID", "").strip(),
            fund_account_id=os.environ.get("RAZORPAYX_FUND_ACCOUNT_ID", "").strip(),
        )


@dataclass
class ICICICIBConfig:
    client_id: str
    client_secret: str
    corporate_id: str
    user_id: str
    base_url: str = "https://api.icicibank.com/cib"

    @classmethod
    def from_env(cls) -> "ICICICIBConfig | None":
        client_id = os.environ.get("ICICI_CIB_CLIENT_ID", "").strip()
        client_secret = os.environ.get("ICICI_CIB_CLIENT_SECRET", "").strip()
        corporate_id = os.environ.get("ICICI_CIB_CORPORATE_ID", "").strip()
        user_id = os.environ.get("ICICI_CIB_USER_ID", "").strip()
        if not all([client_id, client_secret, corporate_id, user_id]):
            return None
        return cls(
            client_id=client_id,
            client_secret=client_secret,
            corporate_id=corporate_id,
            user_id=user_id,
            base_url=os.environ.get("ICICI_CIB_BASE_URL", "https://api.icicibank.com/cib").rstrip("/"),
        )


@dataclass
class PayoutRequest:
    amount: Decimal
    currency: str
    mode: PayoutMode
    beneficiary_name: str
    beneficiary_account: str
    beneficiary_ifsc: str
    beneficiary_upi: str | None = None
    purpose: str = ""
    narration: str = ""
    reference: str = ""
    email: str = ""
    phone: str = ""


@dataclass
class PayoutResponse:
    status: str  # success, failed, pending
    payout_id: str
    provider_ref: str | None = None
    utm_ref: str | None = None  # For IMPS/UPI
    error: str | None = None
    raw_response: dict | None = None


def _post_json(url: str, payload: dict, headers: dict, auth: tuple | None = None) -> dict:
    """Helper for POST requests with optional basic auth."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    if auth:
        import base64
        credentials = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {credentials}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode("utf-8"))
        except Exception:
            return {"error": f"HTTP {exc.code}: {exc.reason}"}
    except Exception as exc:
        return {"error": str(exc)}


def _get_json(url: str, headers: dict, auth: tuple | None = None) -> dict:
    """Helper for GET requests with optional basic auth."""
    req = urllib.request.Request(url, headers=headers, method="GET")
    if auth:
        import base64
        credentials = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {credentials}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode("utf-8"))
        except Exception:
            return {"error": f"HTTP {exc.code}: {exc.reason}"}
    except Exception as exc:
        return {"error": str(exc)}


class RazorpayXPayoutAdapter:
    """Adapter for RazorpayX Payouts API."""

    def __init__(self, config: RazorpayXConfig):
        self._cfg = config
        self._auth = (config.key_id, config.key_secret)

    @classmethod
    def for_tenant(cls, tenant=None) -> "RazorpayXPayoutAdapter | None":
        config = RazorpayXConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def create_contact(self, name: str, email: str, phone: str, reference: str) -> dict[str, Any]:
        """Create a contact (beneficiary) in RazorpayX."""
        payload = {
            "name": name,
            "email": email,
            "contact": phone,
            "reference_id": reference,
            "type": "vendor",
        }
        return _post_json(
            f"{self._cfg.base_url}/contacts",
            payload,
            self._headers(),
            self._auth,
        )

    def create_fund_account(
        self,
        contact_id: str,
        account_number: str,
        ifsc: str,
        name: str,
    ) -> dict[str, Any]:
        """Create a fund account (bank account) for a contact."""
        payload = {
            "contact_id": contact_id,
            "account_type": "bank_account",
            "bank_account": {
                "name": name,
                "ifsc": ifsc,
                "account_number": account_number,
            },
        }
        return _post_json(
            f"{self._cfg.base_url}/fund_accounts",
            payload,
            self._headers(),
            self._auth,
        )

    def create_payout(
        self,
        fund_account_id: str,
        amount_paise: int,
        currency: str,
        mode: PayoutMode,
        purpose: str,
        narration: str,
        reference: str,
        queue_if_low_balance: bool = True,
    ) -> dict[str, Any]:
        """Create a payout via RazorpayX."""
        mode_map = {
            PayoutMode.NEFT: "neft",
            PayoutMode.RTGS: "rtgs",
            PayoutMode.IMPS: "imps",
            PayoutMode.UPI: "upi",
        }
        payload = {
            "account_number": self._cfg.fund_account_id,
            "fund_account_id": fund_account_id,
            "amount": amount_paise,
            "currency": currency,
            "mode": mode_map.get(mode, "neft"),
            "purpose": purpose,
            "narration": narration,
            "reference_id": reference,
            "queue_if_low_balance": queue_if_low_balance,
        }
        return _post_json(
            f"{self._cfg.base_url}/payouts",
            payload,
            self._headers(),
            self._auth,
        )

    def get_payout_status(self, payout_id: str) -> dict[str, Any]:
        """Get payout status from RazorpayX."""
        return _get_json(
            f"{self._cfg.base_url}/payouts/{payout_id}",
            self._headers(),
            self._auth,
        )

    def get_contact(self, contact_id: str) -> dict[str, Any]:
        """Get contact details."""
        return _get_json(
            f"{self._cfg.base_url}/contacts/{contact_id}",
            self._headers(),
            self._auth,
        )

    def get_fund_account(self, fund_account_id: str) -> dict[str, Any]:
        """Get fund account details."""
        return _get_json(
            f"{self._cfg.base_url}/fund_accounts/{fund_account_id}",
            self._headers(),
            self._auth,
        )


class ICICICIBPayoutAdapter:
    """Adapter for ICICI Corporate Internet Banking API."""

    def __init__(self, config: ICICICIBConfig):
        self._cfg = config
        self._access_token: str | None = None
        self._token_expiry: datetime | None = None

    @classmethod
    def for_tenant(cls, tenant=None) -> "ICICICIBPayoutAdapter | None":
        config = ICICICIBConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _authenticate(self) -> str | None:
        """Get OAuth2 access token from ICICI."""
        if self._access_token and self._token_expiry and datetime.now(dt_timezone.utc) < self._token_expiry:
            return self._access_token

        payload = {
            "grant_type": "client_credentials",
            "client_id": self._cfg.client_id,
            "client_secret": self._cfg.client_secret,
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
        }
        import urllib.parse
        data = urllib.parse.urlencode(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self._cfg.base_url}/oauth/token",
            data=data,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self._access_token = data.get("access_token")
                expires_in = data.get("expires_in", 3600)
                self._token_expiry = datetime.now(dt_timezone.utc) + timedelta(seconds=expires_in - 60)
                return self._access_token
        except Exception as exc:
            logger.error("ICICI CIB auth failed: %s", exc)
            return None

    def _headers(self) -> dict[str, str]:
        token = self._authenticate()
        if not token:
            return {}
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Corporate-ID": self._cfg.corporate_id,
            "X-User-ID": self._cfg.user_id,
        }

    def add_beneficiary(
        self,
        name: str,
        account_number: str,
        ifsc: str,
        nickname: str,
        email: str = "",
        mobile: str = "",
    ) -> dict[str, Any]:
        """Add a beneficiary for payouts."""
        payload = {
            "beneficiaryName": name,
            "accountNumber": account_number,
            "ifscCode": ifsc,
            "nickname": nickname,
            "email": email,
            "mobileNumber": mobile,
            "transferType": "IMPS",  # Default, can be overridden per payout
        }
        return _post_json(
            f"{self._cfg.base_url}/v1/beneficiaries",
            payload,
            self._headers(),
        )

    def initiate_payout(
        self,
        beneficiary_id: str,
        amount: Decimal,
        transfer_type: str,  # NEFT, RTGS, IMPS
        reference: str,
        remarks: str = "",
    ) -> dict[str, Any]:
        """Initiate a fund transfer."""
        payload = {
            "beneficiaryId": beneficiary_id,
            "amount": str(amount),
            "transferType": transfer_type,
            "referenceNumber": reference,
            "remarks": remarks,
            "corporateId": self._cfg.corporate_id,
        }
        return _post_json(
            f"{self._cfg.base_url}/v1/fund-transfer",
            payload,
            self._headers(),
        )

    def get_payout_status(self, transaction_id: str) -> dict[str, Any]:
        """Get fund transfer status."""
        return _get_json(
            f"{self._cfg.base_url}/v1/fund-transfer/{transaction_id}",
            self._headers(),
        )

    def get_beneficiary(self, beneficiary_id: str) -> dict[str, Any]:
        """Get beneficiary details."""
        return _get_json(
            f"{self._cfg.base_url}/v1/beneficiaries/{beneficiary_id}",
            self._headers(),
        )


def process_payout_instruction(
    instruction_id: str,
    provider: PayoutProvider = PayoutProvider.RAZORPAYX,
    tenant=None,
) -> PayoutResponse:
    """
    Process a single approved payout instruction.
    """
    try:
        instruction = PayoutInstruction.objects.select_related(
            "tenant", "invoice", "vendor", "invoice__vendor"
        ).get(id=instruction_id)

        if instruction.status != PayoutInstruction.Status.APPROVED:
            return PayoutResponse(
                status="failed",
                payout_id="",
                error=f"Instruction not approved (status: {instruction.status})",
            )

        vendor = instruction.vendor
        if not vendor.bank_account_number or not vendor.bank_ifsc:
            return PayoutResponse(
                status="failed",
                payout_id="",
                error="Vendor bank details not configured",
            )

        # Create payout request
        request = PayoutRequest(
            amount=instruction.amount,
            currency=instruction.currency,
            mode=PayoutMode(vendor.preferred_payout_mode or "NEFT"),
            beneficiary_name=vendor.name,
            beneficiary_account=vendor.bank_account_number,
            beneficiary_ifsc=vendor.bank_ifsc,
            beneficiary_upi=vendor.upi_id or None,
            purpose=f"Invoice {instruction.invoice.invoice_number}",
            narration=f"Payment for invoice {instruction.invoice.invoice_number}",
            reference=str(instruction.idempotency_key),
            email=vendor.email or "",
            phone=vendor.phone or "",
        )

        # Process based on provider
        if provider == PayoutProvider.RAZORPAYX:
            return _process_razorpayx_payout(instruction, request)
        elif provider == PayoutProvider.ICICI_CIB:
            return _process_icici_cib_payout(instruction, request)

        return PayoutResponse(
            status="failed",
            payout_id="",
            error="Unknown provider",
        )

    except PayoutInstruction.DoesNotExist:
        return PayoutResponse(status="failed", payout_id="", error="Instruction not found")
    except Exception as exc:
        logger.error("Payout processing failed: %s", exc)
        return PayoutResponse(status="failed", payout_id="", error=str(exc))


def _process_razorpayx_payout(
    instruction: PayoutInstruction,
    request: PayoutRequest,
) -> PayoutResponse:
    """Process payout via RazorpayX."""
    adapter = RazorpayXPayoutAdapter.for_tenant(instruction.tenant)
    if adapter is None:
        return PayoutResponse(
            status="failed",
            payout_id="",
            error="RazorpayX not configured",
        )

    try:
        # Create or get contact
        contact_ref = f"vendor_{instruction.vendor.id}"
        contact_resp = adapter.create_contact(
            name=request.beneficiary_name,
            email=request.email,
            phone=request.phone,
            reference=contact_ref,
        )
        if "error" in contact_resp:
            # Contact might exist, try to get it
            contact_resp = adapter.get_contact(contact_ref)

        contact_id = contact_resp.get("id", contact_ref)

        # Create or get fund account
        fund_account_resp = adapter.create_fund_account(
            contact_id=contact_id,
            account_number=request.beneficiary_account,
            ifsc=request.beneficiary_ifsc,
            name=request.beneficiary_name,
        )
        if "error" in fund_account_resp:
            return PayoutResponse(
                status="failed",
                payout_id="",
                error=fund_account_resp.get("error", "Fund account creation failed"),
            )

        fund_account_id = fund_account_resp.get("id")

        # Create payout
        amount_paise = int(request.amount * 100)
        payout_resp = adapter.create_payout(
            fund_account_id=fund_account_id,
            amount_paise=amount_paise,
            currency=request.currency,
            mode=request.mode,
            purpose=request.purpose,
            narration=request.narration,
            reference=request.reference,
        )

        if "error" in payout_resp:
            return PayoutResponse(
                status="failed",
                payout_id="",
                error=payout_resp.get("error", "Payout creation failed"),
            )

        payout_id = payout_resp.get("id")

        # Update instruction with provider reference
        instruction.status = PayoutInstruction.Status.APPROVED
        instruction.provider_ref = payout_id
        instruction.save(update_fields=["status", "provider_ref", "updated_at"])

        # Create Payment record
        with transaction.atomic():
            payment = Payment.objects.create(
                tenant=instruction.tenant,
                vendor=instruction.vendor,
                amount=instruction.amount,
                currency=instruction.currency,
                mode=Payment.Mode.BANK_TRANSFER,
                reference_number=payout_id,
                paid_at=datetime.now(dt_timezone.utc).date(),
                remarks=f"Auto-payout via RazorpayX for invoice {instruction.invoice.invoice_number}",
                idempotency_key=instruction.idempotency_key,
                source_account=instruction.invoice.tenant.settlement_account if hasattr(instruction.invoice.tenant, "settlement_account") else None,
            )

        # Audit log
        AuditLog.objects.create(
            tenant=instruction.tenant,
            actor=instruction.reviewed_by,
            action="PAYOUT_PROCESSED",
            object_type="PayoutInstruction",
            object_id=str(instruction.id),
            metadata={
                "provider": "RAZORPAYX",
                "payout_id": payout_id,
                "amount": str(instruction.amount),
                "vendor": instruction.vendor.name,
            },
        )

        return PayoutResponse(
            status="success",
            payout_id=payout_id,
            provider_ref=payout_id,
            raw_response=payout_resp,
        )

    except Exception as exc:
        logger.error("RazorpayX payout failed: %s", exc)
        return PayoutResponse(
            status="failed",
            payout_id="",
            error=str(exc),
        )


def _process_icici_cib_payout(
    instruction: PayoutInstruction,
    request: PayoutRequest,
) -> PayoutResponse:
    """Process payout via ICICI CIB."""
    adapter = ICICICIBPayoutAdapter.for_tenant(instruction.tenant)
    if adapter is None:
        return PayoutResponse(
            status="failed",
            payout_id="",
            error="ICICI CIB not configured",
        )

    try:
        # Add beneficiary
        beneficiary_resp = adapter.add_beneficiary(
            name=request.beneficiary_name,
            account_number=request.beneficiary_account,
            ifsc=request.beneficiary_ifsc,
            nickname=f"vendor_{instruction.vendor.id}",
            email=request.email,
            mobile=request.phone,
        )

        if "error" in beneficiary_resp:
            return PayoutResponse(
                status="failed",
                payout_id="",
                error=beneficiary_resp.get("error", "Beneficiary creation failed"),
            )

        beneficiary_id = beneficiary_resp.get("beneficiaryId")

        # Map mode to ICICI transfer type
        mode_map = {
            PayoutMode.NEFT: "NEFT",
            PayoutMode.RTGS: "RTGS",
            PayoutMode.IMPS: "IMPS",
            PayoutMode.UPI: "IMPS",  # UPI via IMPS channel
        }

        # Initiate payout
        payout_resp = adapter.initiate_payout(
            beneficiary_id=beneficiary_id,
            amount=request.amount,
            transfer_type=mode_map.get(request.mode, "NEFT"),
            reference=request.reference,
            remarks=request.narration,
        )

        if "error" in payout_resp:
            return PayoutResponse(
                status="failed",
                payout_id="",
                error=payout_resp.get("error", "Payout initiation failed"),
            )

        transaction_id = payout_resp.get("transactionId") or payout_resp.get("referenceNumber")

        # Update instruction
        instruction.status = PayoutInstruction.Status.APPROVED
        instruction.provider_ref = transaction_id
        instruction.save(update_fields=["status", "provider_ref", "updated_at"])

        # Create Payment record
        with transaction.atomic():
            payment = Payment.objects.create(
                tenant=instruction.tenant,
                vendor=instruction.vendor,
                amount=instruction.amount,
                currency=instruction.currency,
                mode=Payment.Mode.BANK_TRANSFER,
                reference_number=transaction_id,
                paid_at=datetime.now(dt_timezone.utc).date(),
                remarks=f"Auto-payout via ICICI CIB for invoice {instruction.invoice.invoice_number}",
                idempotency_key=instruction.idempotency_key,
            )

        # Audit log
        AuditLog.objects.create(
            tenant=instruction.tenant,
            actor=instruction.reviewed_by,
            action="PAYOUT_PROCESSED",
            object_type="PayoutInstruction",
            object_id=str(instruction.id),
            metadata={
                "provider": "ICICI_CIB",
                "transaction_id": transaction_id,
                "amount": str(instruction.amount),
                "vendor": instruction.vendor.name,
            },
        )

        return PayoutResponse(
            status="success",
            payout_id=transaction_id,
            provider_ref=transaction_id,
            raw_response=payout_resp,
        )

    except Exception as exc:
        logger.error("ICICI CIB payout failed: %s", exc)
        return PayoutResponse(
            status="failed",
            payout_id="",
            error=str(exc),
        )


def bulk_process_payouts(
    instruction_ids: list[str],
    provider: PayoutProvider = PayoutProvider.RAZORPAYX,
) -> list[PayoutResponse]:
    """Process multiple payout instructions in batch."""
    results = []
    for instruction_id in instruction_ids:
        result = process_payout_instruction(instruction_id, provider)
        results.append(result)
    return results


def check_payout_status(
    payout_id: str,
    provider: PayoutProvider = PayoutProvider.RAZORPAYX,
    tenant=None,
) -> dict[str, Any]:
    """Check status of a processed payout."""
    if provider == PayoutProvider.RAZORPAYX:
        adapter = RazorpayXPayoutAdapter.for_tenant(tenant)
        if adapter:
            return adapter.get_payout_status(payout_id)
    elif provider == PayoutProvider.ICICI_CIB:
        adapter = ICICICIBPayoutAdapter.for_tenant(tenant)
        if adapter:
            return adapter.get_payout_status(payout_id)
    return {"status": "error", "error": "Provider not configured"}