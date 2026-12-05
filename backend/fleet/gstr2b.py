"""
GSTR-2B ITC Matcher for KriyoPay Fleet module.

Automatically fetches monthly GSTR-2B data from the GST portal
and compares against booked supplier invoices. Flags vendors whose
invoices are missing on the government portal before releasing payment.

Environment variables (set per-deployment, never stored in DB):
    GSTR_GSP_USERNAME         GSP portal username
    GSTR_GSP_PASSWORD         GSP portal password
    GSTR_GSP_CLIENT_ID        GSP client_id
    GSTR_GSP_CLIENT_SECRET    GSP client_secret
    GSTR_GSP_GSTIN            GSTIN of the taxpayer
    GSTR_GSP_BASE_URL         API base, default: https://gsp.karvygst.com
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

logger = logging.getLogger('fleet.gstr2b')

_NOT_CONFIGURED = {
    'status': 'not_configured',
    'message': (
        'GSTR-2B GSP credentials are not configured. '
        'Set GSTR_GSP_USERNAME, GSTR_GSP_PASSWORD, GSTR_GSP_CLIENT_ID, '
        'GSTR_GSP_CLIENT_SECRET, GSTR_GSP_GSTIN in your environment.'
    ),
}


def _post_json(url: str, payload: dict, headers: dict) -> dict:
    """Helper using standard library urllib."""
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode('utf-8'))
        except Exception:
            return {'status': '0', 'error': f'HTTP {exc.code}: {exc.reason}'}
    except Exception as exc:
        return {'status': '0', 'error': str(exc)}


@dataclass
class GSTRConfig:
    username: str
    password: str
    gstin: str
    client_id: str
    client_secret: str
    base_url: str = 'https://gsp.karvygst.com'

    @classmethod
    def from_env(cls) -> GSTRConfig | None:
        required = (
            'GSTR_GSP_USERNAME',
            'GSTR_GSP_PASSWORD',
            'GSTR_GSP_CLIENT_ID',
            'GSTR_GSP_CLIENT_SECRET',
            'GSTR_GSP_GSTIN',
        )
        values = {k: os.environ.get(k, '').strip() for k in required}
        if not all(values.values()):
            return None
        return cls(
            username=values['GSTR_GSP_USERNAME'],
            password=values['GSTR_GSP_PASSWORD'],
            gstin=values['GSTR_GSP_GSTIN'],
            client_id=values['GSTR_GSP_CLIENT_ID'],
            client_secret=values['GSTR_GSP_CLIENT_SECRET'],
            base_url=os.environ.get('GSTR_GSP_BASE_URL', 'https://gsp.karvygst.com').rstrip('/'),
        )


class GSTR2BAdapter:
    """Adapter for fetching and matching GSTR-2B data."""

    def __init__(self, config: GSTRConfig):
        self._cfg = config
        self._auth_token: str | None = None
        self._token_expiry: datetime | None = None

    @classmethod
    def for_tenant(cls, tenant=None) -> GSTR2BAdapter | None:
        config = GSTRConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _authenticate(self) -> str | None:
        if self._auth_token and self._token_expiry and datetime.now(UTC) < self._token_expiry:
            return self._auth_token

        payload = {
            'action': 'ACCESSTOKEN',
            'username': self._cfg.username,
            'password': self._cfg.password,
            'gstin': self._cfg.gstin,
        }
        headers = {
            'client_id': self._cfg.client_id,
            'client_secret': self._cfg.client_secret,
            'Content-Type': 'application/json',
        }
        data = _post_json(f'{self._cfg.base_url}/gstr2b/authenticate', payload, headers)

        if data.get('status') == '1':
            self._auth_token = data.get('authToken')
            self._token_expiry = datetime.now(UTC) + timedelta(hours=5)
            return self._auth_token

        logger.warning('GSTR-2B auth error: %s', data.get('error'))
        return None

    def _signed_headers(self, token: str) -> dict[str, str]:
        return {
            'client_id': self._cfg.client_id,
            'client_secret': self._cfg.client_secret,
            'authtoken': token,
            'Content-Type': 'application/json',
        }

    def fetch_gstr2b(self, return_period: str) -> dict[str, Any]:
        """
        Fetch GSTR-2B data for a given return period.

        Args:
            return_period: Format "MMYYYY" (e.g., "012024" for Jan 2024)

        Returns:
            Parsed GSTR-2B data with supplier-wise invoice details
        """
        token = self._authenticate()
        if not token:
            return {'status': 'error', 'message': 'Could not authenticate with GSP.'}

        payload = {
            'gstin': self._cfg.gstin,
            'ret_period': return_period,
        }
        data = _post_json(
            f'{self._cfg.base_url}/gstr2b/get',
            payload,
            self._signed_headers(token),
        )

        if data.get('status') == '1':
            return {
                'status': 'ok',
                'return_period': return_period,
                'gstin': self._cfg.gstin,
                'data': data.get('data', {}),
                'fetched_at': datetime.now(UTC).isoformat(),
            }

        return {'status': 'error', 'message': str(data.get('error') or data)}

    def parse_gstr2b_data(self, raw_data: dict) -> list[dict[str, Any]]:
        """
        Parse raw GSTR-2B data into normalized supplier invoice records.

        Expected raw structure from GSP:
        {
            "b2b": [
                {
                    "ctin": "07AAAAA0000A1Z5",
                    "cfs": "Y/N",
                    "inv": [
                        {
                            "inum": "INV-001",
                            "idt": "01/01/2024",
                            "val": 11800,
                            "pos": "07",
                            "rchrg": "N",
                            "itc_elg": "ip",
                            "itc_avl": 1800,
                            "itc_ntl": 0,
                            "txval": 10000,
                            "camt": 900,
                            "samt": 900,
                            "iamt": 0,
                            "csamt": 0
                        }
                    ]
                }
            ],
            "cdnr": [...],
            "cdnur": [...]
        }
        """
        invoices = []

        # Process B2B invoices
        for supplier in raw_data.get('b2b', []):
            supplier_gstin = supplier.get('ctin', '')
            supplier_name = supplier.get('trdnm', '') or supplier_gstin

            for inv in supplier.get('inv', []):
                invoices.append(
                    {
                        'supplier_gstin': supplier_gstin,
                        'supplier_name': supplier_name,
                        'invoice_number': inv.get('inum', ''),
                        'invoice_date': inv.get('idt', ''),
                        'invoice_value': float(inv.get('val', 0)),
                        'place_of_supply': inv.get('pos', ''),
                        'reverse_charge': inv.get('rchrg', 'N') == 'Y',
                        'itc_eligibility': inv.get('itc_elg', ''),
                        'itc_available': float(inv.get('itc_avl', 0)),
                        'itc_not_available': float(inv.get('itc_ntl', 0)),
                        'taxable_value': float(inv.get('txval', 0)),
                        'cgst': float(inv.get('camt', 0)),
                        'sgst': float(inv.get('samt', 0)),
                        'igst': float(inv.get('iamt', 0)),
                        'cess': float(inv.get('csamt', 0)),
                        'source': 'GSTR-2B',
                    }
                )

        # Process Credit/Debit Notes (Registered)
        for supplier in raw_data.get('cdnr', []):
            supplier_gstin = supplier.get('ctin', '')
            supplier_name = supplier.get('trdnm', '') or supplier_gstin

            for note in supplier.get('inv', []):
                invoices.append(
                    {
                        'supplier_gstin': supplier_gstin,
                        'supplier_name': supplier_name,
                        'invoice_number': note.get('inum', ''),
                        'invoice_date': note.get('idt', ''),
                        'invoice_value': float(note.get('val', 0)),
                        'place_of_supply': note.get('pos', ''),
                        'note_type': note.get('ntty', ''),  # C/D
                        'taxable_value': float(note.get('txval', 0)),
                        'cgst': float(note.get('camt', 0)),
                        'sgst': float(note.get('samt', 0)),
                        'igst': float(note.get('iamt', 0)),
                        'cess': float(note.get('csamt', 0)),
                        'source': 'GSTR-2B_CDN',
                    }
                )

        return invoices

    def match_invoices(self, gstr2b_invoices: list[dict], booked_invoices: list[dict]) -> dict[str, Any]:
        """
        Match GSTR-2B invoices against booked supplier invoices.

        Returns:
            Matched, unmatched (missing in GSTR-2B), and extra (only in GSTR-2B) invoices
        """
        # Index booked invoices by supplier GSTIN + invoice number
        booked_index = {}
        for inv in booked_invoices:
            key = f'{inv.get("supplier_gstin", "")}|{inv.get("invoice_number", "")}'
            if key not in booked_index:
                booked_index[key] = []
            booked_index[key].append(inv)

        matched = []
        missing_in_gstr2b = []
        extra_in_gstr2b = []

        gstr2b_index = {}
        for inv in gstr2b_invoices:
            key = f'{inv.get("supplier_gstin", "")}|{inv.get("invoice_number", "")}'
            if key not in gstr2b_index:
                gstr2b_index[key] = []
            gstr2b_index[key].append(inv)

        # Find matches and missing
        for key, gstr2b_list in gstr2b_index.items():
            booked_list = booked_index.get(key, [])
            for gstr2b_inv in gstr2b_list:
                match_found = False
                for booked_inv in booked_list:
                    # Match on value within tolerance (1%)
                    gstr_val = gstr2b_inv.get('invoice_value', 0)
                    booked_val = booked_inv.get('invoice_total', booked_inv.get('invoice_value', 0))
                    if abs(gstr_val - booked_val) / max(gstr_val, 1) <= 0.01:
                        matched.append(
                            {
                                'gstr2b': gstr2b_inv,
                                'booked': booked_inv,
                                'match_type': 'EXACT',
                                'difference': gstr_val - booked_val,
                            }
                        )
                        match_found = True
                        break

                if not match_found:
                    extra_in_gstr2b.append(
                        {
                            'gstr2b': gstr2b_inv,
                            'reason': 'No matching booked invoice found',
                        }
                    )

        # Find booked invoices missing in GSTR-2B
        for key, booked_list in booked_index.items():
            gstr2b_list = gstr2b_index.get(key, [])
            for booked_inv in booked_list:
                match_found = False
                for gstr2b_inv in gstr2b_list:
                    gstr_val = gstr2b_inv.get('invoice_value', 0)
                    booked_val = booked_inv.get('invoice_total', booked_inv.get('invoice_value', 0))
                    if abs(gstr_val - booked_val) / max(gstr_val, 1) <= 0.01:
                        match_found = True
                        break
                if not match_found:
                    missing_in_gstr2b.append(
                        {
                            'booked': booked_inv,
                            'reason': 'Invoice not found in GSTR-2B - ITC may not be claimable',
                            'supplier_gstin': booked_inv.get('supplier_gstin', ''),
                            'invoice_number': booked_inv.get('invoice_number', ''),
                            'invoice_value': booked_val,
                        }
                    )

        return {
            'matched_count': len(matched),
            'missing_in_gstr2b_count': len(missing_in_gstr2b),
            'extra_in_gstr2b_count': len(extra_in_gstr2b),
            'matched': matched,
            'missing_in_gstr2b': missing_in_gstr2b,
            'extra_in_gstr2b': extra_in_gstr2b,
            'total_itc_matched': sum(m['gstr2b'].get('itc_available', 0) for m in matched),
            'total_itc_at_risk': sum(
                m['booked'].get(
                    'itc_amount', m['booked'].get('igst', 0) + m['booked'].get('cgst', 0) + m['booked'].get('sgst', 0)
                )
                for m in missing_in_gstr2b
            ),
        }


def fetch_gstr2b(return_period: str, tenant=None) -> dict[str, Any]:
    """Fetch GSTR-2B for a return period."""
    adapter = GSTR2BAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)
    return adapter.fetch_gstr2b(return_period)


def match_gstr2b_with_booked(gstr2b_invoices: list[dict], booked_invoices: list[dict]) -> dict[str, Any]:
    """Match GSTR-2B invoices with booked invoices."""
    adapter = GSTR2BAdapter.for_tenant(None)
    if adapter is None:
        return dict(_NOT_CONFIGURED)
    return adapter.match_invoices(gstr2b_invoices, booked_invoices)


def auto_match_gstr2b(return_period: str, booked_invoices: list[dict], tenant=None) -> dict[str, Any]:
    """Fetch GSTR-2B and match with booked invoices in one call."""
    adapter = GSTR2BAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)

    fetch_result = adapter.fetch_gstr2b(return_period)
    if fetch_result.get('status') != 'ok':
        return fetch_result

    gstr2b_invoices = adapter.parse_gstr2b_data(fetch_result.get('data', {}))
    match_result = adapter.match_invoices(gstr2b_invoices, booked_invoices)

    return {
        'status': 'ok',
        'return_period': return_period,
        'fetched_at': fetch_result.get('fetched_at'),
        'gstr2b_invoice_count': len(gstr2b_invoices),
        'booked_invoice_count': len(booked_invoices),
        **match_result,
    }
