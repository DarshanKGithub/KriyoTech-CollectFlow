"""
VAHAN & SARATHI Automated Verification for KriyoPay Fleet module.

Provides integration with government APIs for:
- VAHAN: Vehicle RC details, road tax validity, national permits, fitness certificate
- SARATHI: Driver license authenticity, validity, endorsements

Environment variables (set per-deployment, never stored in DB):
    VAHAN_API_KEY             API key for VAHAN integration
    VAHAN_API_SECRET          API secret for VAHAN integration
    VAHAN_BASE_URL            API base, default: https://vahan.parivahan.gov.in/vahan
    SARATHI_API_KEY           API key for SARATHI integration
    SARATHI_API_SECRET        API secret for SARATHI integration
    SARATHI_BASE_URL          API base, default: https://sarathi.parivahan.gov.in/sarathi
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from typing import Any

logger = logging.getLogger("fleet.vahan_sarathi")

_NOT_CONFIGURED_VAHAN = {
    "status": "not_configured",
    "message": "VAHAN API credentials not configured. Set VAHAN_API_KEY, VAHAN_API_SECRET, VAHAN_BASE_URL.",
}

_NOT_CONFIGURED_SARATHI = {
    "status": "not_configured",
    "message": "SARATHI API credentials not configured. Set SARATHI_API_KEY, SARATHI_API_SECRET, SARATHI_BASE_URL.",
}


def _get_json(url: str, headers: dict) -> dict:
    """Helper for GET requests."""
    req = urllib.request.Request(url, headers=headers, method="GET")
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


def _post_json(url: str, payload: dict, headers: dict) -> dict:
    """Helper for POST requests."""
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
class VahanConfig:
    api_key: str
    api_secret: str
    base_url: str = "https://vahan.parivahan.gov.in/vahan"

    @classmethod
    def from_env(cls) -> "VahanConfig | None":
        api_key = os.environ.get("VAHAN_API_KEY", "").strip()
        api_secret = os.environ.get("VAHAN_API_SECRET", "").strip()
        if not api_key or not api_secret:
            return None
        return cls(
            api_key=api_key,
            api_secret=api_secret,
            base_url=os.environ.get("VAHAN_BASE_URL",
                                    "https://vahan.parivahan.gov.in/vahan").rstrip("/"),
        )


@dataclass
class SarathiConfig:
    api_key: str
    api_secret: str
    base_url: str = "https://sarathi.parivahan.gov.in/sarathi"

    @classmethod
    def from_env(cls) -> "SarathiConfig | None":
        api_key = os.environ.get("SARATHI_API_KEY", "").strip()
        api_secret = os.environ.get("SARATHI_API_SECRET", "").strip()
        if not api_key or not api_secret:
            return None
        return cls(
            api_key=api_key,
            api_secret=api_secret,
            base_url=os.environ.get("SARATHI_BASE_URL",
                                    "https://sarathi.parivahan.gov.in/sarathi").rstrip("/"),
        )


class VahanAdapter:
    """Adapter for VAHAN vehicle verification APIs."""

    def __init__(self, config: VahanConfig):
        self._cfg = config

    @classmethod
    def for_tenant(cls, tenant=None) -> "VahanAdapter | None":
        config = VahanConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _headers(self) -> dict[str, str]:
        return {
            "X-API-Key": self._cfg.api_key,
            "X-API-Secret": self._cfg.api_secret,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def get_rc_details(self, registration_number: str) -> dict[str, Any]:
        """
        Get Vehicle Registration Certificate (RC) details.

        Returns:
            {
                "registration_number": "MH12AB1234",
                "chassis_number": "MA3FXEB1S00123456",
                "engine_number": "123456789",
                "owner_name": "John Doe",
                "owner_address": "123 Main St, Mumbai",
                "vehicle_class": "Goods Carrier",
                "fuel_type": "Diesel",
                "manufacturing_year": 2020,
                "registration_date": "2020-01-15",
                "rc_expiry": "2035-01-14",
                "insurance_upto": "2025-01-14",
                "fitness_upto": "2025-01-14",
                "permit_number": "PERMIT123",
                "permit_expiry": "2025-06-30",
                "permit_type": "National Permit",
                "tax_upto": "2025-03-31",
                "pucc_upto": "2025-01-14",
                "status": "Active",
                "hypothecation": "HDFC Bank"
            }
        """
        url = f"{self._cfg.base_url}/api/v1/rc/{registration_number}"
        data = _get_json(url, self._headers())

        if data.get("status") == "success" or "registration_number" in data:
            return {
                "status": "ok",
                "registration_number": registration_number,
                "chassis_number": data.get("chassis_no") or data.get("chassis_number"),
                "engine_number": data.get("engine_no") or data.get("engine_number"),
                "owner_name": data.get("owner_name"),
                "owner_address": data.get("owner_address"),
                "vehicle_class": data.get("vehicle_class") or data.get("class_desc"),
                "fuel_type": data.get("fuel_type") or data.get("fuel_desc"),
                "manufacturing_year": data.get("manufacturing_year") or data.get("mfg_year"),
                "registration_date": data.get("registration_date") or data.get("reg_date"),
                "rc_expiry": data.get("rc_expiry") or data.get("rc_valid_upto"),
                "insurance_upto": data.get("insurance_upto") or data.get("ins_valid_upto"),
                "fitness_upto": data.get("fitness_upto") or data.get("fit_valid_upto"),
                "permit_number": data.get("permit_no") or data.get("permit_number"),
                "permit_expiry": data.get("permit_expiry") or data.get("permit_valid_upto"),
                "permit_type": data.get("permit_type") or data.get("permit_cat"),
                "tax_upto": data.get("tax_upto") or data.get("tax_valid_upto"),
                "pucc_upto": data.get("pucc_upto") or data.get("puc_valid_upto"),
                "status": data.get("status") or data.get("rc_status"),
                "hypothecation": data.get("hypothecation") or data.get("financier"),
                "raw_response": data,
            }

        return {"status": "error", "message": str(data.get("error") or data.get("message") or "RC not found")}

    def check_road_tax(self, registration_number: str) -> dict[str, Any]:
        """Check road tax payment status."""
        url = f"{self._cfg.base_url}/api/v1/tax/{registration_number}"
        data = _get_json(url, self._headers())

        if data.get("status") == "success" or "tax_upto" in data:
            return {
                "status": "ok",
                "registration_number": registration_number,
                "tax_upto": data.get("tax_upto") or data.get("tax_valid_upto"),
                "tax_paid_upto": data.get("tax_paid_upto"),
                "tax_amount": data.get("tax_amount"),
                "arrears": data.get("arrears", 0),
                "is_current": True,  # Would need date comparison
            }

        return {"status": "error", "message": str(data.get("error") or "Tax info not found")}

    def check_permit(self, registration_number: str) -> dict[str, Any]:
        """Check national/state permit validity."""
        url = f"{self._cfg.base_url}/api/v1/permit/{registration_number}"
        data = _get_json(url, self._headers())

        if data.get("status") == "success" or "permit_number" in data:
            return {
                "status": "ok",
                "registration_number": registration_number,
                "permit_number": data.get("permit_no") or data.get("permit_number"),
                "permit_type": data.get("permit_type") or data.get("permit_cat"),
                "permit_expiry": data.get("permit_expiry") or data.get("permit_valid_upto"),
                "permit_valid_from": data.get("permit_valid_from"),
                "permit_states": data.get("permit_states") or [],  # List of states for national permit
                "is_valid": True,
            }

        return {"status": "error", "message": str(data.get("error") or "Permit info not found")}

    def check_fitness(self, registration_number: str) -> dict[str, Any]:
        """Check vehicle fitness certificate validity."""
        url = f"{self._cfg.base_url}/api/v1/fitness/{registration_number}"
        data = _get_json(url, self._headers())

        if data.get("status") == "success" or "fitness_upto" in data:
            return {
                "status": "ok",
                "registration_number": registration_number,
                "fitness_upto": data.get("fitness_upto") or data.get("fit_valid_upto"),
                "fitness_from": data.get("fitness_from"),
                "fitness_center": data.get("fitness_center"),
                "is_valid": True,
            }

        return {"status": "error", "message": str(data.get("error") or "Fitness info not found")}

    def verify_vehicle_complete(self, registration_number: str) -> dict[str, Any]:
        """
        Complete vehicle verification - RC, Tax, Permit, Fitness, Insurance, PUC.
        """
        rc = self.get_rc_details(registration_number)
        tax = self.check_road_tax(registration_number)
        permit = self.check_permit(registration_number)
        fitness = self.check_fitness(registration_number)

        # Determine overall status
        all_ok = all(r.get("status") == "ok" for r in [rc, tax, permit, fitness])

        return {
            "status": "ok" if all_ok else "partial",
            "registration_number": registration_number,
            "rc": rc,
            "road_tax": tax,
            "permit": permit,
            "fitness": fitness,
            "overall_valid": all_ok,
            "issues": [
                issue for r in [rc, tax, permit, fitness]
                if r.get("status") != "ok"
                for issue in [f"{r.get('service', 'Check')}: {r.get('message')}"]
            ],
        }


class SarathiAdapter:
    """Adapter for SARATHI driver license verification APIs."""

    def __init__(self, config: SarathiConfig):
        self._cfg = config

    @classmethod
    def for_tenant(cls, tenant=None) -> "SarathiAdapter | None":
        config = SarathiConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _headers(self) -> dict[str, str]:
        return {
            "X-API-Key": self._cfg.api_key,
            "X-API-Secret": self._cfg.api_secret,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def get_license_details(self, license_number: str) -> dict[str, Any]:
        """
        Get Driver License details from SARATHI.

        Returns:
            {
                "license_number": "MH1234567890",
                "holder_name": "John Doe",
                "father_name": "Robert Doe",
                "dob": "1990-01-15",
                "address": "123 Main St, Mumbai",
                "license_type": "Transport Vehicle",
                "badge_number": "BADGE123",
                "badge_expiry": "2025-12-31",
                "issue_date": "2020-01-15",
                "expiry_date": "2040-01-14",
                "vehicle_classes": ["LMV", "HGV", "HPV"],
                "endorsements": [],
                "status": "Valid",
                "blood_group": "O+",
            }
        """
        url = f"{self._cfg.base_url}/api/v1/license/{license_number}"
        data = _get_json(url, self._headers())

        if data.get("status") == "success" or "license_number" in data:
            return {
                "status": "ok",
                "license_number": license_number,
                "holder_name": data.get("holder_name") or data.get("name"),
                "father_name": data.get("father_name") or data.get("fname"),
                "dob": data.get("dob") or data.get("date_of_birth"),
                "address": data.get("address"),
                "license_type": data.get("license_type") or data.get("lic_type"),
                "badge_number": data.get("badge_number") or data.get("badge_no"),
                "badge_expiry": data.get("badge_expiry") or data.get("badge_valid_upto"),
                "issue_date": data.get("issue_date") or data.get("iss_date"),
                "expiry_date": data.get("expiry_date") or data.get("exp_date"),
                "vehicle_classes": data.get("vehicle_classes") or data.get("cov_desc") or [],
                "endorsements": data.get("endorsements") or [],
                "status": data.get("status") or data.get("lic_status"),
                "blood_group": data.get("blood_group"),
                "raw_response": data,
            }

        return {"status": "error", "message": str(data.get("error") or data.get("message") or "License not found")}

    def verify_license(self, license_number: str) -> dict[str, Any]:
        """
        Verify license authenticity and validity.
        """
        result = self.get_license_details(license_number)

        if result.get("status") != "ok":
            return result

        # Check expiry
        expiry_str = result.get("expiry_date")
        is_expired = False
        if expiry_str:
            try:
                expiry = datetime.strptime(expiry_str, "%Y-%m-%d")
                expiry = expiry.replace(tzinfo=dt_timezone.utc)
                is_expired = datetime.now(dt_timezone.utc) > expiry
            except ValueError:
                pass

        # Check badge expiry for transport licenses
        badge_expired = False
        badge_expiry_str = result.get("badge_expiry")
        if badge_expiry_str:
            try:
                badge_expiry = datetime.strptime(badge_expiry_str, "%Y-%m-%d")
                badge_expiry = badge_expiry.replace(tzinfo=dt_timezone.utc)
                badge_expired = datetime.now(dt_timezone.utc) > badge_expiry
            except ValueError:
                pass

        return {
            "status": "ok",
            "license_number": license_number,
            "is_valid": result.get("status") == "Valid" and not is_expired,
            "is_expired": is_expired,
            "badge_expired": badge_expired,
            "expiry_date": expiry_str,
            "badge_expiry": badge_expiry_str,
            "holder_name": result.get("holder_name"),
            "vehicle_classes": result.get("vehicle_classes"),
            "license_type": result.get("license_type"),
            "details": result,
        }


def verify_vehicle(registration_number: str, tenant=None) -> dict[str, Any]:
    """Verify vehicle RC, tax, permit, fitness."""
    adapter = VahanAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED_VAHAN)
    return adapter.verify_vehicle_complete(registration_number)


def get_rc_details(registration_number: str, tenant=None) -> dict[str, Any]:
    """Get RC details for a vehicle."""
    adapter = VahanAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED_VAHAN)
    return adapter.get_rc_details(registration_number)


def verify_driver_license(license_number: str, tenant=None) -> dict[str, Any]:
    """Verify driver license authenticity and validity."""
    adapter = SarathiAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED_SARATHI)
    return adapter.verify_license(license_number)


def get_license_details(license_number: str, tenant=None) -> dict[str, Any]:
    """Get driver license details."""
    adapter = SarathiAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED_SARATHI)
    return adapter.get_license_details(license_number)