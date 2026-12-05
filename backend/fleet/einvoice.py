"""
E-Invoice (IRN & QR Code) Adapter for KriyoPay Fleet module.

Provides integration with the GST IRP (Invoice Registration Portal)
for generating IRNs (Invoice Reference Numbers) and digitally signed
QR codes for B2B transport freight invoices.

Environment variables (set per-deployment, never stored in DB):
    EINVOICE_NIC_USERNAME       NIC portal username
    EINVOICE_NIC_PASSWORD       NIC portal password (plain, not hashed)
    EINVOICE_NIC_GSTIN          GSTIN of the API-registered entity
    EINVOICE_NIC_CLIENT_ID      Aspire/GSP client_id
    EINVOICE_NIC_CLIENT_SECRET  Aspire/GSP client_secret
    EINVOICE_NIC_BASE_URL       API base, default: https://sandboxeinvoiceapi.nic.in
                                Use https://einvoice1.gst.gov.in for production
"""

from __future__ import annotations

import base64
import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

logger = logging.getLogger('fleet.einvoice')

_NOT_CONFIGURED = {
    'status': 'not_configured',
    'message': (
        'E-Invoice NIC credentials are not configured. '
        'Set EINVOICE_NIC_USERNAME, EINVOICE_NIC_PASSWORD, EINVOICE_NIC_GSTIN, '
        'EINVOICE_NIC_CLIENT_ID and EINVOICE_NIC_CLIENT_SECRET in your environment.'
    ),
}


def _post_json(url: str, payload: dict, headers: dict) -> dict:
    """Helper using standard library urllib."""
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode('utf-8'))
        except Exception:
            return {'status': '0', 'error': f'HTTP {exc.code}: {exc.reason}'}
    except Exception as exc:
        return {'status': '0', 'error': str(exc)}


@dataclass
class EinvoiceConfig:
    username: str
    password: str
    gstin: str
    client_id: str
    client_secret: str
    base_url: str = 'https://sandboxeinvoiceapi.nic.in'

    @classmethod
    def from_env(cls) -> EinvoiceConfig | None:
        required = (
            'EINVOICE_NIC_USERNAME',
            'EINVOICE_NIC_PASSWORD',
            'EINVOICE_NIC_GSTIN',
            'EINVOICE_NIC_CLIENT_ID',
            'EINVOICE_NIC_CLIENT_SECRET',
        )
        values = {k: os.environ.get(k, '').strip() for k in required}
        if not all(values.values()):
            return None
        return cls(
            username=values['EINVOICE_NIC_USERNAME'],
            password=values['EINVOICE_NIC_PASSWORD'],
            gstin=values['EINVOICE_NIC_GSTIN'],
            client_id=values['EINVOICE_NIC_CLIENT_ID'],
            client_secret=values['EINVOICE_NIC_CLIENT_SECRET'],
            base_url=os.environ.get('EINVOICE_NIC_BASE_URL', 'https://sandboxeinvoiceapi.nic.in').rstrip('/'),
        )


class EinvoiceAdapter:
    """Thin adapter over NIC E-Invoice IRP API."""

    def __init__(self, config: EinvoiceConfig):
        self._cfg = config
        self._auth_token: str | None = None
        self._token_expiry: datetime | None = None

    @classmethod
    def for_tenant(cls, tenant=None) -> EinvoiceAdapter | None:
        config = EinvoiceConfig.from_env()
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
        data = _post_json(f'{self._cfg.base_url}/einvoice/authenticate', payload, headers)

        if data.get('status') == '1':
            self._auth_token = data.get('authToken')
            self._token_expiry = datetime.now(UTC) + timedelta(hours=5)
            return self._auth_token

        logger.warning('Einvoice auth error: %s', data.get('error'))
        return None

    def _signed_headers(self, token: str) -> dict[str, str]:
        return {
            'client_id': self._cfg.client_id,
            'client_secret': self._cfg.client_secret,
            'authtoken': token,
            'Content-Type': 'application/json',
        }

    @staticmethod
    def _build_invoice_payload(invoice, tenant_gstin: str) -> dict[str, Any]:
        """Build E-Invoice payload as per IRP schema v1.1."""
        # Determine supply type based on origin/destination states
        from_state = getattr(invoice, 'origin_state_code', 0) or 0
        to_state = getattr(invoice, 'destination_state_code', 0) or 0

        if from_state == to_state:
            supply_type = 'B2B'  # Intra-state
        else:
            supply_type = 'B2B'  # Inter-state

        # Build line items
        line_items = []
        if hasattr(invoice, 'lines'):
            for idx, line in enumerate(invoice.lines.all(), 1):
                line_items.append(
                    {
                        'slNo': idx,
                        'prdDesc': line.description or 'Freight Service',
                        'isServc': 'Y',
                        'hsnCode': str(line.hsn_code or '996511'),  # Freight transport services
                        'qty': float(line.quantity or 1),
                        'unit': line.unit or 'NOS',
                        'unitPrice': float(line.rate or 0),
                        'totAmt': float(line.amount or 0),
                        'discount': float(line.discount or 0),
                        'assAmt': float(line.taxable_amount or line.amount or 0),
                        'gstRate': float(line.gst_rate or 0),
                        'igstAmt': float(line.igst_amount or 0),
                        'cgstAmt': float(line.cgst_amount or 0),
                        'sgstAmt': float(line.sgst_amount or 0),
                        'cessAmt': float(line.cess_amount or 0),
                    }
                )

        # If no lines, create a default freight line
        if not line_items:
            line_items.append(
                {
                    'slNo': 1,
                    'prdDesc': 'Freight Transport Service',
                    'isServc': 'Y',
                    'hsnCode': '996511',
                    'qty': 1,
                    'unit': 'NOS',
                    'unitPrice': float(invoice.taxable_total or invoice.invoice_total or 0),
                    'totAmt': float(invoice.invoice_total or 0),
                    'discount': 0,
                    'assAmt': float(invoice.taxable_total or 0),
                    'gstRate': float(invoice.gst_total or 0) * 100 / float(invoice.taxable_total or 1)
                    if invoice.taxable_total
                    else 0,
                    'igstAmt': float(invoice.igst_total or 0),
                    'cgstAmt': float(invoice.cgst_total or 0),
                    'sgstAmt': float(invoice.sgst_total or 0),
                    'cessAmt': 0,
                }
            )

        return {
            'version': '1.1',
            'tranDtls': {
                'taxSch': 'GST',
                'supTyp': supply_type,
                'regRev': 'N',
                'ewbNo': getattr(invoice, 'eway_bill_number', '') or '',
                'ewbDt': getattr(invoice, 'eway_bill_date', '') or '',
            },
            'docDtls': {
                'typ': 'INV',
                'no': invoice.invoice_number,
                'dt': invoice.invoice_date.strftime('%d/%m/%Y')
                if hasattr(invoice.invoice_date, 'strftime')
                else str(invoice.invoice_date),
            },
            'sellerDtls': {
                'gstin': tenant_gstin,
                'lglNm': getattr(invoice, 'supplier_name', '') or 'Supplier',
                'addr1': getattr(invoice, 'supplier_address', '') or '',
                'addr2': '',
                'loc': getattr(invoice, 'supplier_city', '') or '',
                'pin': int(getattr(invoice, 'supplier_pincode', 0) or 0),
                'stcd': str(from_state),
            },
            'buyerDtls': {
                'gstin': getattr(invoice, 'customer_gstin', '') or 'URP',
                'lglNm': getattr(invoice, 'customer_name', '') or 'Customer',
                'addr1': getattr(invoice, 'customer_address', '') or '',
                'addr2': '',
                'loc': getattr(invoice, 'customer_city', '') or '',
                'pin': int(getattr(invoice, 'customer_pincode', 0) or 0),
                'stcd': str(to_state),
            },
            'itemList': line_items,
            'valDtls': {
                'assVal': float(invoice.taxable_total or 0),
                'cgstVal': float(invoice.cgst_total or 0),
                'sgstVal': float(invoice.sgst_total or 0),
                'igstVal': float(invoice.igst_total or 0),
                'cessVal': 0,
                'stVal': 0,
                'discount': 0,
                'totInvVal': float(invoice.invoice_total or 0),
                'roundOff': 0,
            },
        }

    def generate_irn(self, invoice, tenant_gstin: str) -> dict[str, Any]:
        """Generate IRN (Invoice Reference Number) for an invoice."""
        token = self._authenticate()
        if not token:
            return {'status': 'error', 'message': 'Could not authenticate with NIC E-Invoice API.'}

        payload = self._build_invoice_payload(invoice, tenant_gstin)
        data = _post_json(
            f'{self._cfg.base_url}/einvoice/generate',
            payload,
            self._signed_headers(token),
        )

        if data.get('status') == '1':
            irn = data.get('Irn', '')
            signed_invoice = data.get('SignedInvoice', '')
            signed_qr = data.get('SignedQRCode', '')
            ack_no = data.get('AckNo', '')
            ack_dt = data.get('AckDt', '')

            # Decode QR code if it's base64
            qr_code_data = ''
            if signed_qr:
                try:
                    qr_code_data = base64.b64decode(signed_qr).decode('utf-8')
                except Exception:
                    qr_code_data = signed_qr

            return {
                'status': 'ok',
                'irn': irn,
                'signed_invoice': signed_invoice,
                'signed_qr_code': signed_qr,
                'qr_code_data': qr_code_data,
                'ack_no': ack_no,
                'ack_dt': ack_dt,
            }

        errors = data.get('error') or data.get('message') or json.dumps(data)
        logger.warning('E-Invoice generate failed: %s', errors)
        return {'status': 'error', 'message': str(errors)}

    def get_irn_details(self, irn: str) -> dict[str, Any]:
        """Fetch IRN details from IRP."""
        token = self._authenticate()
        if not token:
            return {'status': 'error', 'message': 'Could not authenticate with NIC E-Invoice API.'}

        payload = {'irn': irn}
        data = _post_json(
            f'{self._cfg.base_url}/einvoice/getirn',
            payload,
            self._signed_headers(token),
        )

        if data.get('status') == '1':
            return {
                'status': 'ok',
                'irn': irn,
                'signed_invoice': data.get('SignedInvoice'),
                'signed_qr_code': data.get('SignedQRCode'),
                'ack_no': data.get('AckNo'),
                'ack_dt': data.get('AckDt'),
            }

        return {'status': 'error', 'message': str(data.get('error') or data)}

    def cancel_irn(self, irn: str, reason: str, remarks: str) -> dict[str, Any]:
        """Cancel an IRN within 24 hours of generation."""
        token = self._authenticate()
        if not token:
            return {'status': 'error', 'message': 'Could not authenticate with NIC E-Invoice API.'}

        payload = {
            'irn': irn,
            'cnlRsn': reason,  # 1: Duplicate, 2: Data Entry Error, 3: Order Cancelled, 4: Others
            'cnlRem': remarks,
        }
        data = _post_json(
            f'{self._cfg.base_url}/einvoice/cancel',
            payload,
            self._signed_headers(token),
        )

        if data.get('status') == '1':
            return {
                'status': 'ok',
                'irn': irn,
                'cancel_date': data.get('CancelDate'),
            }

        return {'status': 'error', 'message': str(data.get('error') or data)}


def generate_irn_for_invoice(invoice, tenant_gstin: str, tenant=None) -> dict[str, Any]:
    """Generate IRN for a transport invoice."""
    adapter = EinvoiceAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)
    return adapter.generate_irn(invoice, tenant_gstin)


def get_irn_details(irn: str, tenant=None) -> dict[str, Any]:
    """Get IRN details from IRP."""
    adapter = EinvoiceAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)
    return adapter.get_irn_details(irn)


def cancel_irn(irn: str, reason: str, remarks: str, tenant=None) -> dict[str, Any]:
    """Cancel an IRN."""
    adapter = EinvoiceAdapter.for_tenant(tenant)
    if adapter is None:
        return dict(_NOT_CONFIGURED)
    return adapter.cancel_irn(irn, reason, remarks)
