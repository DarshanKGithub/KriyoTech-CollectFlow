"""
E-Way Bill Adapter for KriyoPay Fleet module.

Provides a thin adapter over the NIC GSP E-Way Bill API v1.03.
Credentials are read from environment variables — the adapter
gracefully returns `{"status": "not_configured"}` when they are absent,
so it never blocks LR creation.

Environment variables (set per-deployment, never stored in DB):
    EWAY_NIC_USERNAME       NIC portal username
    EWAY_NIC_PASSWORD       NIC portal password (plain, not hashed)
    EWAY_NIC_GSTIN          GSTIN of the API-registered entity
    EWAY_NIC_CLIENT_ID      Aspire/GSP client_id
    EWAY_NIC_CLIENT_SECRET  Aspire/GSP client_secret
    EWAY_NIC_BASE_URL       API base, default: https://sandboxeinvoiceapi.nic.in/ewayapi
                            Use https://einvoice1.gst.gov.in/ewayapi for production

Usage:
    adapter = EWayBillAdapter.for_tenant(tenant)
    result = adapter.generate(lorry_receipt)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any

from fleet.pin_distance import calculate_distance_km, calculate_eway_bill_validity_hours, get_distance_and_validity

logger = logging.getLogger("fleet.eway_bill")

_NOT_CONFIGURED = {
    "status": "not_configured",
    "message": (
        "E-Way Bill NIC credentials are not configured. "
        "Set EWAY_NIC_USERNAME, EWAY_NIC_PASSWORD, EWAY_NIC_GSTIN, "
        "EWAY_NIC_CLIENT_ID and EWAY_NIC_CLIENT_SECRET in your environment."
    ),
}

_DEFAULT_VALIDITY_HOURS = 24


def _post_json(url: str, payload: dict, headers: dict) -> dict:
    """Helper using standard library urllib."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode("utf-8"))
        except Exception:
            return {"status": "0", "error": f"HTTP {exc.code}: {exc.reason}"}
    except Exception as exc:
        return {"status": "0", "error": str(exc)}


@dataclass
class EWayBillConfig:
    username: str
    password: str
    gstin: str
    client_id: str
    client_secret: str
    base_url: str = "https://sandboxeinvoiceapi.nic.in/ewayapi"

    @classmethod
    def from_env(cls) -> "EWayBillConfig | None":
        required = ("EWAY_NIC_USERNAME", "EWAY_NIC_PASSWORD", "EWAY_NIC_GSTIN",
                    "EWAY_NIC_CLIENT_ID", "EWAY_NIC_CLIENT_SECRET")
        values = {k: os.environ.get(k, "").strip() for k in required}
        if not all(values.values()):
            return None
        return cls(
            username=values["EWAY_NIC_USERNAME"],
            password=values["EWAY_NIC_PASSWORD"],
            gstin=values["EWAY_NIC_GSTIN"],
            client_id=values["EWAY_NIC_CLIENT_ID"],
            client_secret=values["EWAY_NIC_CLIENT_SECRET"],
            base_url=os.environ.get("EWAY_NIC_BASE_URL",
                                    "https://sandboxeinvoiceapi.nic.in/ewayapi").rstrip("/"),
        )


class EWayBillAdapter:
    """Thin adapter over NIC E-Way Bill REST API v1.03."""

    def __init__(self, config: EWayBillConfig):
        self._cfg = config
        self._auth_token: str | None = None
        self._token_expiry: datetime | None = None

    @classmethod
    def for_tenant(cls, tenant=None) -> "EWayBillAdapter | None":
        config = EWayBillConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _authenticate(self) -> str | None:
        if self._auth_token and self._token_expiry and datetime.now(dt_timezone.utc) < self._token_expiry:
            return self._auth_token

        payload = {
            "action": "ACCESSTOKEN",
            "username": self._cfg.username,
            "password": self._cfg.password,
            "gstin": self._cfg.gstin,
        }
        headers = {
            "client_id": self._cfg.client_id,
            "client_secret": self._cfg.client_secret,
            "Content-Type": "application/json",
        }
        data = _post_json(f"{self._cfg.base_url}/authenticate", payload, headers)

        if data.get("status") == "1":
            self._auth_token = data.get("authToken")
            self._token_expiry = datetime.now(dt_timezone.utc) + timedelta(hours=5)
            return self._auth_token

        logger.warning("EWayBill auth error: %s", data.get("error"))
        return None

    def _signed_headers(self, token: str) -> dict[str, str]:
        return {
            "client_id": self._cfg.client_id,
            "client_secret": self._cfg.client_secret,
            "authtoken": token,
            "Content-Type": "application/json",
        }

    @staticmethod
    def _build_generate_payload(receipt) -> dict[str, Any]:
        order = getattr(receipt, "order", None)
        goods = receipt.goods_description or "General Goods"
        value = float(receipt.freight_amount or 0)
        weight = float(receipt.weight_kg or 0)

        from_gstin = ""
        to_gstin = ""
        from_place = ""
        to_place = ""
        from_pincode = 0
        to_pincode = 0

        if order:
            from_place = getattr(order, "origin_city", "") or ""
            to_place = getattr(order, "destination_city", "") or ""
            from_pincode = int(getattr(order, "origin_pincode", 0) or 0)
            to_pincode = int(getattr(order, "destination_pincode", 0) or 0)

        vehicle_no = getattr(receipt, "vehicle_registration", "") or ""
        trip = getattr(receipt, "trip", None)
        if not vehicle_no and trip:
            vehicle = getattr(trip, "vehicle", None)
            if vehicle:
                vehicle_no = getattr(vehicle, "registration_number", "") or ""

        # Calculate distance from pincodes if not already set on order
        trans_distance = getattr(order, "distance_km", 0) or 0
        if trans_distance == 0 and from_pincode and to_pincode:
            calculated = calculate_distance_km(str(from_pincode), str(to_pincode))
            if calculated:
                trans_distance = calculated
                # Optionally persist back to order
                if hasattr(order, "distance_km"):
                    order.distance_km = calculated
                    order.save(update_fields=["distance_km", "updated_at"])

        # Calculate validity based on distance
        validity_hours = calculate_eway_bill_validity_hours(trans_distance) if trans_distance else _DEFAULT_VALIDITY_HOURS

        return {
            "supplyType": "O",
            "subSupplyType": "1",
            "docType": "CHL",
            "docNo": receipt.lr_number,
            "docDate": receipt.lr_date.strftime("%d/%m/%Y") if hasattr(receipt.lr_date, "strftime") else str(receipt.lr_date),
            "fromGstin": from_gstin or "URP",
            "fromTrdName": getattr(order, "consignor_name", "") or receipt.consignor_name or "",
            "fromAddr1": from_place or receipt.origin or "",
            "fromPlace": from_place or receipt.origin or "",
            "fromPincode": from_pincode or 110001,
            "fromStateCode": int(getattr(order, "origin_state_code", 7) or 7),
            "toGstin": to_gstin or "URP",
            "toTrdName": getattr(order, "consignee_name", "") or receipt.consignee_name or "",
            "toAddr1": to_place or receipt.destination or "",
            "toPlace": to_place or receipt.destination or "",
            "toPincode": to_pincode or 110001,
            "toStateCode": int(getattr(order, "destination_state_code", 7) or 7),
            "totalValue": value or 1.0,
            "cgstValue": 0,
            "sgstValue": 0,
            "igstValue": 0,
            "cessValue": 0,
            "transporterName": "",
            "transMode": "1",
            "vehicleNo": vehicle_no or "UNKNOWN",
            "vehicleType": "R",
            "transDistance": str(trans_distance),
            "itemList": [
                {
                    "productName": goods,
                    "hsnCode": getattr(receipt, "hsn_code", "") or "00000000",
                    "productDesc": goods,
                    "quantity": 1,
                    "qtyUnit": "NOS",
                    "taxableAmount": value or 1.0,
                    "sgstRate": 0,
                    "cgstRate": 0,
                    "igstRate": 0,
                    "cessRate": 0,
                    "cessNonAdvol": 0,
                }
            ],
            "validityHours": validity_hours,
        }

    def generate(self, receipt) -> dict[str, Any]:
        token = self._authenticate()
        if not token:
            return {"status": "error", "message": "Could not authenticate with NIC E-Way Bill API."}

        payload = self._build_generate_payload(receipt)
        # Extract validity from payload
        validity_hours = payload.pop("validityHours", _DEFAULT_VALIDITY_HOURS)

        data = _post_json(
            f"{self._cfg.base_url}/generategeneewb",
            payload,
            self._signed_headers(token),
        )

        if data.get("status") == "1":
            ewb_no = str(data.get("ewayBillNo", ""))
            valid_dt = datetime.now(dt_timezone.utc) + timedelta(hours=validity_hours)
            return {
                "status": "ok",
                "eway_bill_number": ewb_no,
                "valid_until": valid_dt.strftime("%Y-%m-%d %H:%M"),
                "distance_km": int(payload.get("transDistance", 0)),
                "validity_hours": validity_hours,
            }

        errors = data.get("error") or data.get("message") or json.dumps(data)
        logger.warning("EWayBill generate failed: %s", errors)
        return {"status": "error", "message": str(errors)}

    def update_part_b(self, eway_bill_number: str, vehicle_registration: str) -> dict[str, Any]:
        token = self._authenticate()
        if not token:
            return {"status": "error", "message": "Could not authenticate with NIC E-Way Bill API."}

        payload = {
            "ewbNo": eway_bill_number,
            "vehicleNo": vehicle_registration,
            "fromPlace": "",
            "fromState": 0,
            "reasonCode": "4",
            "reasonRem": "Vehicle change",
            "transDocNo": "",
            "transDocDate": "",
            "transMode": "1",
            "vehicleType": "R",
        }
        data = _post_json(
            f"{self._cfg.base_url}/vehewb",
            payload,
            self._signed_headers(token),
        )

        if data.get("status") == "1":
            return {"status": "ok", "eway_bill_number": eway_bill_number}

        return {"status": "error", "message": str(data.get("error") or data)}

    def get_eway_bill_details(self, eway_bill_number: str) -> dict[str, Any]:
        """Fetch E-Way Bill details from NIC including validity/expiry."""
        token = self._authenticate()
        if not token:
            return {"status": "error", "message": "Could not authenticate with NIC E-Way Bill API."}

        payload = {"ewbNo": eway_bill_number}
        data = _post_json(
            f"{self._cfg.base_url}/getewayb",
            payload,
            self._signed_headers(token),
        )

        if data.get("status") == "1":
            return {
                "status": "ok",
                "eway_bill_number": eway_bill_number,
                "valid_until": data.get("validUpto"),
                "vehicle_no": data.get("vehicleNo"),
                "from_place": data.get("fromPlace"),
                "to_place": data.get("toPlace"),
                "trans_distance": data.get("transDistance"),
                "ewb_date": data.get("ewbDate"),
            }

        return {"status": "error", "message": str(data.get("error") or data)}

    def check_expiry_status(self, eway_bill_number: str) -> dict[str, Any]:
        """Check if E-Way Bill is expiring within 4 hours."""
        result = self.get_eway_bill_details(eway_bill_number)
        if result.get("status") != "ok":
            return result

        valid_until_str = result.get("valid_until")
        if not valid_until_str:
            return {"status": "error", "message": "No validity date in response"}

        try:
            # NIC returns format like "2024-01-15 23:59"
            valid_until = datetime.strptime(valid_until_str, "%Y-%m-%d %H:%M")
            valid_until = valid_until.replace(tzinfo=dt_timezone.utc)
        except ValueError:
            return {"status": "error", "message": f"Invalid date format: {valid_until_str}"}

        now = datetime.now(dt_timezone.utc)
        hours_remaining = (valid_until - now).total_seconds() / 3600

        return {
            "status": "ok",
            "eway_bill_number": eway_bill_number,
            "valid_until": valid_until_str,
            "hours_remaining": round(hours_remaining, 1),
            "is_expiring_soon": 0 < hours_remaining <= 4,
            "is_expired": hours_remaining <= 0,
        }


def generate_eway_bill_for_receipt(receipt, tenant=None) -> dict[str, Any]:
    adapter = EWayBillAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)
    return adapter.generate(receipt)


def update_eway_bill_vehicle(receipt, new_vehicle_registration: str, tenant=None) -> dict[str, Any]:
    """Update E-Way Bill Part B with new vehicle number when truck changes."""
    adapter = EWayBillAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)

    eway_bill_number = getattr(receipt, "eway_bill_number", "")
    if not eway_bill_number:
        return {"status": "error", "message": "No E-Way Bill number on receipt"}

    return adapter.update_part_b(eway_bill_number, new_vehicle_registration)


def check_eway_bill_expiry(eway_bill_number: str, tenant=None) -> dict[str, Any]:
    """Check E-Way Bill expiry status for alerts."""
    adapter = EWayBillAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)
    return adapter.check_expiry_status(eway_bill_number)
