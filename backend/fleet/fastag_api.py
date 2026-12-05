"""
Automated FASTag Toll Reconciliation for KriyoPay Fleet module.

Provides direct API integration with:
- ICICI FASTag (ICICI Bank NETC API)
- IDFC FASTag (IDFC Bank API)
- Paytm FASTag (Paytm Payments Bank API)

Features:
- Automatic transaction fetch and reconciliation
- Trip matching with route deviation detection
- Unauthorized route detection
- Real-time toll expense creation
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import Enum
from typing import Any

from django.utils import timezone

from audit.models import AuditLog

from .models import FleetFastagAccount, FleetTollTransaction, FleetTrip, FleetVehicle, TripExpenseLine

logger = logging.getLogger('fleet.fastag_api')


class FastagProvider(str, Enum):
    ICICI = 'ICICI'
    IDFC = 'IDFC'
    PAYTM = 'PAYTM'
    AXIS = 'AXIS'
    HDFC = 'HDFC'


@dataclass
class ICICIFastagConfig:
    client_id: str
    client_secret: str
    corporate_id: str
    user_id: str
    base_url: str = 'https://api.icicibank.com/fastag'

    @classmethod
    def from_env(cls) -> ICICIFastagConfig | None:
        client_id = os.environ.get('FASTAG_ICICI_CLIENT_ID', '').strip()
        client_secret = os.environ.get('FASTAG_ICICI_CLIENT_SECRET', '').strip()
        corporate_id = os.environ.get('FASTAG_ICICI_CORPORATE_ID', '').strip()
        user_id = os.environ.get('FASTAG_ICICI_USER_ID', '').strip()
        if not all([client_id, client_secret, corporate_id, user_id]):
            return None
        return cls(
            client_id=client_id,
            client_secret=client_secret,
            corporate_id=corporate_id,
            user_id=user_id,
            base_url=os.environ.get('FASTAG_ICICI_BASE_URL', 'https://api.icicibank.com/fastag').rstrip('/'),
        )


@dataclass
class IDFCFastagConfig:
    api_key: str
    client_id: str
    base_url: str = 'https://api.idfcbank.com/fastag'

    @classmethod
    def from_env(cls) -> IDFCFastagConfig | None:
        api_key = os.environ.get('FASTAG_IDFC_API_KEY', '').strip()
        client_id = os.environ.get('FASTAG_IDFC_CLIENT_ID', '').strip()
        if not all([api_key, client_id]):
            return None
        return cls(
            api_key=api_key,
            client_id=client_id,
            base_url=os.environ.get('FASTAG_IDFC_BASE_URL', 'https://api.idfcbank.com/fastag').rstrip('/'),
        )


@dataclass
class PaytmFastagConfig:
    merchant_id: str
    merchant_key: str
    base_url: str = 'https://api.paytm.com/fastag'

    @classmethod
    def from_env(cls) -> PaytmFastagConfig | None:
        merchant_id = os.environ.get('FASTAG_PAYTM_MERCHANT_ID', '').strip()
        merchant_key = os.environ.get('FASTAG_PAYTM_MERCHANT_KEY', '').strip()
        if not all([merchant_id, merchant_key]):
            return None
        return cls(
            merchant_id=merchant_id,
            merchant_key=merchant_key,
            base_url=os.environ.get('FASTAG_PAYTM_BASE_URL', 'https://api.paytm.com/fastag').rstrip('/'),
        )


@dataclass
class FastagTransaction:
    transaction_id: str
    tag_id: str
    vehicle_number: str
    plaza_name: str
    plaza_code: str | None
    transaction_time: datetime
    amount: Decimal
    lane: str | None = None
    direction: str | None = None  # Entry/Exit
    vehicle_class: str | None = None
    raw_data: dict | None = None


class BaseFastagAdapter:
    """Base class for FASTag API adapters."""

    def __init__(self, provider: FastagProvider):
        self.provider = provider

    def get_transactions(
        self,
        account: FleetFastagAccount,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FastagTransaction]:
        """Fetch transactions for a date range."""
        raise NotImplementedError

    def get_balance(self, account: FleetFastagAccount) -> Decimal | None:
        """Get current FASTag wallet balance."""
        raise NotImplementedError


class ICICIFastagAdapter(BaseFastagAdapter):
    """ICICI FASTag API adapter."""

    def __init__(self, config: ICICIFastagConfig):
        super().__init__(FastagProvider.ICICI)
        self._cfg = config
        self._access_token: str | None = None
        self._token_expiry: datetime | None = None

    @classmethod
    def for_tenant(cls, tenant=None) -> ICICIFastagAdapter | None:
        config = ICICIFastagConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _authenticate(self) -> str | None:
        if self._access_token and self._token_expiry and datetime.now(UTC) < self._token_expiry:
            return self._access_token

        payload = {
            'grant_type': 'client_credentials',
            'client_id': self._cfg.client_id,
            'client_secret': self._cfg.client_secret,
        }
        import urllib.parse

        data = urllib.parse.urlencode(payload).encode('utf-8')
        req = urllib.request.Request(
            f'{self._cfg.base_url}/oauth/token',
            data=data,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                self._access_token = data.get('access_token')
                expires_in = data.get('expires_in', 3600)
                self._token_expiry = datetime.now(UTC) + timedelta(seconds=expires_in - 60)
                return self._access_token
        except Exception as exc:
            logger.error('ICICI FASTag auth failed: %s', exc)
            return None

    def _headers(self) -> dict[str, str]:
        token = self._authenticate()
        return {
            'Authorization': f'Bearer {token}' if token else '',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Corporate-ID': self._cfg.corporate_id,
            'X-User-ID': self._cfg.user_id,
        }

    def get_transactions(
        self,
        account: FleetFastagAccount,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FastagTransaction]:
        to_date = to_date or timezone.now()
        params = {
            'fromDate': from_date.strftime('%Y-%m-%d'),
            'toDate': to_date.strftime('%Y-%m-%d'),
            'tagId': account.tag_id,
        }
        query = urllib.parse.urlencode(params)
        url = f'{self._cfg.base_url}/v1/transactions?{query}'

        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return self._parse_transactions(data, account)
        except Exception as exc:
            logger.error('ICICI FASTag transaction fetch failed: %s', exc)
            return []

    def get_balance(self, account: FleetFastagAccount) -> Decimal | None:
        url = f'{self._cfg.base_url}/v1/balance?tagId={account.tag_id}'
        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                balance = data.get('balance') or data.get('availableBalance')
                return Decimal(str(balance)) if balance is not None else None
        except Exception as exc:
            logger.error('ICICI FASTag balance fetch failed: %s', exc)
            return None

    def _parse_transactions(self, data: dict, account: FleetFastagAccount) -> list[FastagTransaction]:
        transactions = []
        for item in data.get('transactions', []):
            try:
                # Parse datetime
                dt_str = item.get('transactionDateTime') or item.get('txnDateTime')
                tx_time = None
                for fmt in ('%Y-%m-%d %H:%M:%S', '%d-%m-%Y %H:%M:%S', '%Y-%m-%dT%H:%M:%S'):
                    try:
                        tx_time = datetime.strptime(dt_str, fmt)
                        if timezone.is_naive(tx_time):
                            tx_time = timezone.make_aware(tx_time)
                        break
                    except ValueError:
                        continue

                if not tx_time:
                    tx_time = timezone.now()

                transactions.append(
                    FastagTransaction(
                        transaction_id=item.get('transactionId') or item.get('txnId'),
                        tag_id=account.tag_id,
                        vehicle_number=account.vehicle.registration_number
                        if account.vehicle
                        else item.get('vehicleNumber', ''),
                        plaza_name=item.get('plazaName') or item.get('tollPlaza', ''),
                        plaza_code=item.get('plazaCode'),
                        transaction_time=tx_time,
                        amount=Decimal(str(item.get('amount') or item.get('txnAmount', 0))),
                        lane=item.get('laneNumber'),
                        direction=item.get('direction'),
                        vehicle_class=item.get('vehicleClass'),
                        raw_data=item,
                    )
                )
            except Exception as exc:
                logger.warning('Failed to parse ICICI FASTag transaction: %s', exc)
        return transactions


class IDFCFastagAdapter(BaseFastagAdapter):
    """IDFC FASTag API adapter."""

    def __init__(self, config: IDFCFastagConfig):
        super().__init__(FastagProvider.IDFC)
        self._cfg = config

    @classmethod
    def for_tenant(cls, tenant=None) -> IDFCFastagAdapter | None:
        config = IDFCFastagConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _headers(self) -> dict[str, str]:
        return {
            'X-API-Key': self._cfg.api_key,
            'X-Client-ID': self._cfg.client_id,
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }

    def get_transactions(
        self,
        account: FleetFastagAccount,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FastagTransaction]:
        to_date = to_date or timezone.now()
        params = {
            'tag_id': account.tag_id,
            'from_date': from_date.strftime('%Y-%m-%d'),
            'to_date': to_date.strftime('%Y-%m-%d'),
        }
        query = urllib.parse.urlencode(params)
        url = f'{self._cfg.base_url}/v1/transactions?{query}'

        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return self._parse_transactions(data, account)
        except Exception as exc:
            logger.error('IDFC FASTag transaction fetch failed: %s', exc)
            return []

    def get_balance(self, account: FleetFastagAccount) -> Decimal | None:
        url = f'{self._cfg.base_url}/v1/balance?tag_id={account.tag_id}'
        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                balance = data.get('balance')
                return Decimal(str(balance)) if balance is not None else None
        except Exception as exc:
            logger.error('IDFC FASTag balance fetch failed: %s', exc)
            return None

    def _parse_transactions(self, data: dict, account: FleetFastagAccount) -> list[FastagTransaction]:
        transactions = []
        for item in data.get('data', {}).get('transactions', []):
            try:
                dt_str = item.get('transaction_date_time')
                tx_time = None
                for fmt in ('%Y-%m-%d %H:%M:%S', '%d-%m-%Y %H:%M:%S'):
                    try:
                        tx_time = datetime.strptime(dt_str, fmt)
                        if timezone.is_naive(tx_time):
                            tx_time = timezone.make_aware(tx_time)
                        break
                    except ValueError:
                        continue

                if not tx_time:
                    tx_time = timezone.now()

                transactions.append(
                    FastagTransaction(
                        transaction_id=item.get('transaction_id'),
                        tag_id=account.tag_id,
                        vehicle_number=account.vehicle.registration_number
                        if account.vehicle
                        else item.get('vehicle_reg_no', ''),
                        plaza_name=item.get('plaza_name'),
                        plaza_code=item.get('plaza_code'),
                        transaction_time=tx_time,
                        amount=Decimal(str(item.get('amount', 0))),
                        lane=item.get('lane'),
                        direction=item.get('direction'),
                        vehicle_class=item.get('vehicle_class'),
                        raw_data=item,
                    )
                )
            except Exception as exc:
                logger.warning('Failed to parse IDFC FASTag transaction: %s', exc)
        return transactions


class PaytmFastagAdapter(BaseFastagAdapter):
    """Paytm FASTag API adapter."""

    def __init__(self, config: PaytmFastagConfig):
        super().__init__(FastagProvider.PAYTM)
        self._cfg = config

    @classmethod
    def for_tenant(cls, tenant=None) -> PaytmFastagAdapter | None:
        config = PaytmFastagConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _headers(self) -> dict[str, str]:
        return {
            'Authorization': f'Bearer {self._cfg.merchant_key}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }

    def get_transactions(
        self,
        account: FleetFastagAccount,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FastagTransaction]:
        to_date = to_date or timezone.now()
        payload = {
            'merchant_id': self._cfg.merchant_id,
            'tag_id': account.tag_id,
            'from_date': from_date.strftime('%Y-%m-%d'),
            'to_date': to_date.strftime('%Y-%m-%d'),
        }
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f'{self._cfg.base_url}/v1/transactions',
            data=data,
            headers=self._headers(),
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return self._parse_transactions(data, account)
        except Exception as exc:
            logger.error('Paytm FASTag transaction fetch failed: %s', exc)
            return []

    def get_balance(self, account: FleetFastagAccount) -> Decimal | None:
        payload = {'merchant_id': self._cfg.merchant_id, 'tag_id': account.tag_id}
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f'{self._cfg.base_url}/v1/balance',
            data=data,
            headers=self._headers(),
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                balance = data.get('balance')
                return Decimal(str(balance)) if balance is not None else None
        except Exception as exc:
            logger.error('Paytm FASTag balance fetch failed: %s', exc)
            return None

    def _parse_transactions(self, data: dict, account: FleetFastagAccount) -> list[FastagTransaction]:
        transactions = []
        for item in data.get('transactions', []):
            try:
                dt_str = item.get('transactionDateTime')
                tx_time = None
                for fmt in ('%Y-%m-%d %H:%M:%S', '%d-%m-%Y %H:%M:%S'):
                    try:
                        tx_time = datetime.strptime(dt_str, fmt)
                        if timezone.is_naive(tx_time):
                            tx_time = timezone.make_aware(tx_time)
                        break
                    except ValueError:
                        continue

                if not tx_time:
                    tx_time = timezone.now()

                transactions.append(
                    FastagTransaction(
                        transaction_id=item.get('transactionId'),
                        tag_id=account.tag_id,
                        vehicle_number=account.vehicle.registration_number
                        if account.vehicle
                        else item.get('vehicleNumber', ''),
                        plaza_name=item.get('plazaName'),
                        plaza_code=item.get('plazaCode'),
                        transaction_time=tx_time,
                        amount=Decimal(str(item.get('amount', 0))),
                        lane=item.get('laneNumber'),
                        direction=item.get('direction'),
                        vehicle_class=item.get('vehicleClass'),
                        raw_data=item,
                    )
                )
            except Exception as exc:
                logger.warning('Failed to parse Paytm FASTag transaction: %s', exc)
        return transactions


def get_fastag_adapter(provider: FastagProvider) -> BaseFastagAdapter | None:
    """Get the appropriate FASTag adapter for a provider."""
    if provider == FastagProvider.ICICI:
        return ICICIFastagAdapter.for_tenant()
    elif provider == FastagProvider.IDFC:
        return IDFCFastagAdapter.for_tenant()
    elif provider == FastagProvider.PAYTM:
        return PaytmFastagAdapter.for_tenant()
    return None


def sync_fastag_account(
    account_id: str,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> dict[str, Any]:
    """
    Sync FASTag transactions for an account and reconcile with trips.
    """
    from .models import FleetFastagAccount

    try:
        account = FleetFastagAccount.objects.select_related('vehicle', 'tenant').get(id=account_id)
    except FleetFastagAccount.DoesNotExist:
        return {'status': 'error', 'message': 'FASTag account not found'}

    adapter = get_fastag_adapter(FastagProvider(account.provider))
    if not adapter:
        return {'status': 'error', 'message': f'No adapter for provider {account.provider}'}

    if not from_date:
        # Default to last sync or 7 days ago
        from_date = account.last_synced_at or (timezone.now() - timedelta(days=7))

    transactions = adapter.get_transactions(account, from_date, to_date)

    imported = 0
    matched = 0
    unmatched = 0
    route_deviations = 0
    errors = []

    for tx in transactions:
        try:
            # Record toll transaction
            toll_tx, created = FleetTollTransaction.objects.get_or_create(
                tenant=account.tenant,
                transaction_id=tx.transaction_id,
                defaults={
                    'vehicle': account.vehicle,
                    'toll_plaza': tx.plaza_name,
                    'tag_id': tx.tag_id,
                    'transaction_time': tx.transaction_time,
                    'amount': tx.amount,
                    'lane': tx.lane or '',
                },
            )

            if not created:
                continue

            imported += 1

            # Attempt trip match
            matched_trip = match_trip_for_vehicle_timestamp(account.tenant, account.vehicle, tx.transaction_time)

            if matched_trip:
                # Check for route deviation
                deviation = check_route_deviation(matched_trip, tx)
                if deviation:
                    route_deviations += 1
                    # Create alert for unauthorized route
                    AuditLog.objects.create(
                        tenant=account.tenant,
                        actor=None,
                        action='FASTAG_ROUTE_DEVIATION',
                        object_type='FleetTollTransaction',
                        object_id=str(toll_tx.id),
                        metadata={
                            'trip_number': matched_trip.trip_number,
                            'vehicle': account.vehicle.registration_number,
                            'expected_route': deviation.get('expected'),
                            'actual_plaza': tx.plaza_name,
                            'deviation_km': deviation.get('deviation_km'),
                        },
                    )

                # Create expense line
                desc = f'FASTag: {tx.plaza_name}'
                expense, _ = TripExpenseLine.objects.get_or_create(
                    tenant=account.tenant,
                    trip=matched_trip,
                    payment_reference=tx.transaction_id,
                    defaults={
                        'category': TripExpenseLine.Category.TOLL,
                        'description': desc[:200],
                        'amount': tx.amount,
                        'incurred_at': tx.transaction_time.date(),
                        'payee': tx.plaza_name[:160],
                        'status': TripExpenseLine.ReviewStatus.APPROVED,
                    },
                )

                toll_tx.trip = matched_trip
                toll_tx.expense_line = expense
                toll_tx.match_status = FleetTollTransaction.MatchStatus.MATCHED
                toll_tx.save(update_fields=['trip', 'expense_line', 'match_status'])
                matched += 1
            else:
                toll_tx.match_status = FleetTollTransaction.MatchStatus.UNMATCHED
                toll_tx.save(update_fields=['match_status'])
                unmatched += 1

        except Exception as exc:
            logger.error('Failed to process FASTag transaction %s: %s', tx.transaction_id, exc)
            errors.append(str(exc))

    # Update last sync
    account.last_synced_at = timezone.now()
    if adapter:
        balance = adapter.get_balance(account)
        if balance is not None:
            account.current_balance = balance
    account.save(update_fields=['last_synced_at', 'current_balance'])

    return {
        'status': 'ok',
        'imported': imported,
        'matched': matched,
        'unmatched': unmatched,
        'route_deviations': route_deviations,
        'errors': errors[:10],
    }


def match_trip_for_vehicle_timestamp(tenant, vehicle: FleetVehicle, dt: datetime):
    """Find the active trip for a vehicle at a specific datetime."""
    bounded = FleetTrip.objects.filter(
        tenant=tenant,
        vehicle=vehicle,
        starts_at__isnull=False,
        starts_at__lte=dt,
    ).exclude(status=FleetTrip.Status.CANCELLED)

    for trip in bounded.order_by('-starts_at'):
        end_time = trip.ends_at or trip.delivery_at
        if end_time is None or end_time >= dt:
            return trip

    # Check trips by created_at
    recent = (
        FleetTrip.objects.filter(
            tenant=tenant,
            vehicle=vehicle,
            created_at__lte=dt,
        )
        .exclude(status=FleetTrip.Status.CANCELLED)
        .order_by('-created_at')
    )

    for trip in recent:
        end_time = trip.ends_at or trip.delivery_at
        if end_time is None or end_time >= dt:
            return trip

    # Fallback: latest active trip
    return (
        FleetTrip.objects.filter(
            tenant=tenant,
            vehicle=vehicle,
        )
        .exclude(status=FleetTrip.Status.CANCELLED)
        .order_by('-created_at')
        .first()
    )


def check_route_deviation(trip: FleetTrip, tx: FastagTransaction) -> dict | None:
    """
    Check if a toll plaza is on the expected route for a trip.
    Returns deviation info if unauthorized route detected.
    """
    if not trip.order or not trip.order.origin or not trip.order.destination:
        return None

    # Get expected route plazas (simplified - in production use Google Maps or similar)
    expected_plazas = get_expected_toll_plazas(trip.order.origin, trip.order.destination)

    if tx.plaza_name not in expected_plazas:
        # Calculate deviation distance (simplified)
        return {
            'expected': expected_plazas[:5],  # First 5 expected plazas
            'actual': tx.plaza_name,
            'deviation_km': calculate_deviation_km(trip, tx),
            'severity': 'HIGH' if tx.amount > 500 else 'MEDIUM',
        }

    return None


def get_expected_toll_plazas(origin: str, destination: str) -> list[str]:
    """Get expected toll plazas for a route. In production, use Google Maps Directions API."""
    # This is a placeholder - in production, integrate with mapping service
    # For now, return common corridors
    common_routes = {
        ('Mumbai', 'Pune'): ['Khalapur', 'Kusgaon'],
        ('Delhi', 'Mumbai'): [
            'Kishangarh',
            'Kota',
            'Bhilwara',
            'Chittorgarh',
            'Udaipur',
            'Ahmedabad',
            'Vadodara',
            'Surat',
        ],
        ('Bangalore', 'Chennai'): ['Hosur', 'Krishnagiri', 'Vellore', 'Sriperumbudur'],
        ('Delhi', 'Bangalore'): ['Agra', 'Gwalior', 'Jhansi', 'Sagar', 'Nagpur', 'Hyderabad', 'Anantapur'],
    }
    key = (origin, destination)
    return common_routes.get(key, [])


def calculate_deviation_km(trip: FleetTrip, tx: FastagTransaction) -> float:
    """Calculate approximate deviation distance in km."""
    # Simplified - in production use geocoding and routing
    return 50.0  # Default assumption


def bulk_sync_all_fastag_accounts(tenant_id: str | None = None) -> dict[str, Any]:
    """Sync all active FASTag accounts for a tenant or all tenants."""
    from .models import FleetFastagAccount

    if tenant_id:
        accounts = FleetFastagAccount.objects.filter(tenant_id=tenant_id, is_active=True)
    else:
        accounts = FleetFastagAccount.objects.filter(is_active=True)

    results = []
    total_imported = 0
    total_matched = 0
    total_deviations = 0

    for account in accounts.select_related('tenant', 'vehicle'):
        result = sync_fastag_account(str(account.id))
        results.append(
            {
                'account_id': str(account.id),
                'vehicle': account.vehicle.registration_number if account.vehicle else 'Unknown',
                **result,
            }
        )
        if result.get('status') == 'ok':
            total_imported += result.get('imported', 0)
            total_matched += result.get('matched', 0)
            total_deviations += result.get('route_deviations', 0)

    return {
        'total_accounts': len(results),
        'total_imported': total_imported,
        'total_matched': total_matched,
        'total_route_deviations': total_deviations,
        'details': results,
    }
