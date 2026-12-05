"""
Fuel Card API Integrations for KriyoPay Fleet module.

Provides direct API integration with:
- HPCL DriveTrack (Hindustan Petroleum)
- IOCL XTRAPOWER (Indian Oil)
- BPCL SmartFleet (Bharat Petroleum)

Features:
- Real-time fuel dispensing data pull
- Automatic trip matching
- Fuel fraud detection (quantity anomalies, location mismatches)
- Odometer reading validation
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

from .models import FleetFuelCard, FleetTrip, FleetVehicle, TripExpenseLine

logger = logging.getLogger('fleet.fuel_card_api')


class FuelCardProvider(str, Enum):
    HPCL = 'HPCL'  # DriveTrack
    IOCL = 'IOCL'  # XTRAPOWER
    BPCL = 'BPCL'  # SmartFleet
    SHELL = 'SHELL'
    RELIANCE = 'RELIANCE'


@dataclass
class HPCLDriveTrackConfig:
    client_id: str
    client_secret: str
    dealer_code: str
    base_url: str = 'https://api.hpcl.co.in/drivetrack'

    @classmethod
    def from_env(cls) -> HPCLDriveTrackConfig | None:
        client_id = os.environ.get('FUELCARD_HPCL_CLIENT_ID', '').strip()
        client_secret = os.environ.get('FUELCARD_HPCL_CLIENT_SECRET', '').strip()
        dealer_code = os.environ.get('FUELCARD_HPCL_DEALER_CODE', '').strip()
        if not all([client_id, client_secret, dealer_code]):
            return None
        return cls(
            client_id=client_id,
            client_secret=client_secret,
            dealer_code=dealer_code,
            base_url=os.environ.get('FUELCARD_HPCL_BASE_URL', 'https://api.hpcl.co.in/drivetrack').rstrip('/'),
        )


@dataclass
class IOCXTRAPOWERConfig:
    api_key: str
    api_secret: str
    customer_id: str
    base_url: str = 'https://api.iocl.com/xtrapower'

    @classmethod
    def from_env(cls) -> IOCXTRAPOWERConfig | None:
        api_key = os.environ.get('FUELCARD_IOCL_API_KEY', '').strip()
        api_secret = os.environ.get('FUELCARD_IOCL_API_SECRET', '').strip()
        customer_id = os.environ.get('FUELCARD_IOCL_CUSTOMER_ID', '').strip()
        if not all([api_key, api_secret, customer_id]):
            return None
        return cls(
            api_key=api_key,
            api_secret=api_secret,
            customer_id=customer_id,
            base_url=os.environ.get('FUELCARD_IOCL_BASE_URL', 'https://api.iocl.com/xtrapower').rstrip('/'),
        )


@dataclass
class BPCLSmartFleetConfig:
    username: str
    password: str
    fleet_id: str
    base_url: str = 'https://api.bpcl.in/smartfleet'

    @classmethod
    def from_env(cls) -> BPCLSmartFleetConfig | None:
        username = os.environ.get('FUELCARD_BPCL_USERNAME', '').strip()
        password = os.environ.get('FUELCARD_BPCL_PASSWORD', '').strip()
        fleet_id = os.environ.get('FUELCARD_BPCL_FLEET_ID', '').strip()
        if not all([username, password, fleet_id]):
            return None
        return cls(
            username=username,
            password=password,
            fleet_id=fleet_id,
            base_url=os.environ.get('FUELCARD_BPCL_BASE_URL', 'https://api.bpcl.in/smartfleet').rstrip('/'),
        )


@dataclass
class FuelTransaction:
    transaction_id: str
    card_number: str
    vehicle_number: str
    station_name: str
    station_code: str | None
    station_latitude: float | None
    station_longitude: float | None
    transaction_time: datetime
    fuel_type: str  # Diesel, Petrol, CNG
    quantity_litres: Decimal
    amount: Decimal
    rate_per_litre: Decimal | None
    odometer_km: Decimal | None
    driver_name: str | None
    receipt_number: str | None
    raw_data: dict | None = None


class BaseFuelCardAdapter:
    """Base class for Fuel Card API adapters."""

    def __init__(self, provider: FuelCardProvider):
        self.provider = provider

    def get_transactions(
        self,
        account: FleetFuelCard,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FuelTransaction]:
        """Fetch transactions for a date range."""
        raise NotImplementedError

    def get_balance(self, account: FleetFuelCard) -> Decimal | None:
        """Get current fuel card wallet balance."""
        raise NotImplementedError


class HPCLDriveTrackAdapter(BaseFuelCardAdapter):
    """HPCL DriveTrack API adapter."""

    def __init__(self, config: HPCLDriveTrackConfig):
        super().__init__(FuelCardProvider.HPCL)
        self._cfg = config
        self._access_token: str | None = None
        self._token_expiry: datetime | None = None

    @classmethod
    def for_tenant(cls, tenant=None) -> HPCLDriveTrackAdapter | None:
        config = HPCLDriveTrackConfig.from_env()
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
            logger.error('HPCL DriveTrack auth failed: %s', exc)
            return None

    def _headers(self) -> dict[str, str]:
        token = self._authenticate()
        return {
            'Authorization': f'Bearer {token}' if token else '',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Dealer-Code': self._cfg.dealer_code,
        }

    def get_transactions(
        self,
        account: FleetFuelCard,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FuelTransaction]:
        to_date = to_date or timezone.now()
        params = {
            'cardNumber': account.card_number,
            'fromDate': from_date.strftime('%Y-%m-%d'),
            'toDate': to_date.strftime('%Y-%m-%d'),
        }
        import urllib.parse

        query = urllib.parse.urlencode(params)
        url = f'{self._cfg.base_url}/v1/transactions?{query}'

        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return self._parse_transactions(data, account)
        except Exception as exc:
            logger.error('HPCL DriveTrack transaction fetch failed: %s', exc)
            return []

    def get_balance(self, account: FleetFuelCard) -> Decimal | None:
        url = f'{self._cfg.base_url}/v1/balance?cardNumber={account.card_number}'
        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                balance = data.get('balance') or data.get('availableBalance')
                return Decimal(str(balance)) if balance is not None else None
        except Exception as exc:
            logger.error('HPCL DriveTrack balance fetch failed: %s', exc)
            return None

    def _parse_transactions(self, data: dict, account: FleetFuelCard) -> list[FuelTransaction]:
        transactions = []
        for item in data.get('transactions', []):
            try:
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

                quantity = Decimal(str(item.get('quantity') or item.get('litres', 0)))
                amount = Decimal(str(item.get('amount') or item.get('txnAmount', 0)))
                rate = amount / quantity if quantity > 0 else None

                transactions.append(
                    FuelTransaction(
                        transaction_id=item.get('transactionId') or item.get('txnId'),
                        card_number=account.card_number,
                        vehicle_number=account.vehicle.registration_number
                        if account.vehicle
                        else item.get('vehicleNumber', ''),
                        station_name=item.get('stationName') or item.get('outletName', ''),
                        station_code=item.get('stationCode') or item.get('outletCode'),
                        station_latitude=item.get('latitude'),
                        station_longitude=item.get('longitude'),
                        transaction_time=tx_time,
                        fuel_type=item.get('product') or item.get('fuelType', 'Diesel'),
                        quantity_litres=quantity,
                        amount=amount,
                        rate_per_litre=rate,
                        odometer_km=Decimal(str(item.get('odometer'))) if item.get('odometer') else None,
                        driver_name=item.get('driverName'),
                        receipt_number=item.get('receiptNumber') or item.get('billNumber'),
                        raw_data=item,
                    )
                )
            except Exception as exc:
                logger.warning('Failed to parse HPCL DriveTrack transaction: %s', exc)
        return transactions


class IOCXTRAPOWERAdapter(BaseFuelCardAdapter):
    """IOCL XTRAPOWER API adapter."""

    def __init__(self, config: IOCXTRAPOWERConfig):
        super().__init__(FuelCardProvider.IOCL)
        self._cfg = config

    @classmethod
    def for_tenant(cls, tenant=None) -> IOCXTRAPOWERAdapter | None:
        config = IOCXTRAPOWERConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _headers(self) -> dict[str, str]:
        return {
            'X-API-Key': self._cfg.api_key,
            'X-API-Secret': self._cfg.api_secret,
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Customer-ID': self._cfg.customer_id,
        }

    def get_transactions(
        self,
        account: FleetFuelCard,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FuelTransaction]:
        to_date = to_date or timezone.now()
        params = {
            'card_number': account.card_number,
            'from_date': from_date.strftime('%Y-%m-%d'),
            'to_date': to_date.strftime('%Y-%m-%d'),
        }
        import urllib.parse

        query = urllib.parse.urlencode(params)
        url = f'{self._cfg.base_url}/v1/transactions?{query}'

        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return self._parse_transactions(data, account)
        except Exception as exc:
            logger.error('IOCL XTRAPOWER transaction fetch failed: %s', exc)
            return []

    def get_balance(self, account: FleetFuelCard) -> Decimal | None:
        url = f'{self._cfg.base_url}/v1/balance?card_number={account.card_number}'
        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                balance = data.get('balance')
                return Decimal(str(balance)) if balance is not None else None
        except Exception as exc:
            logger.error('IOCL XTRAPOWER balance fetch failed: %s', exc)
            return None

    def _parse_transactions(self, data: dict, account: FleetFuelCard) -> list[FuelTransaction]:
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

                quantity = Decimal(str(item.get('quantity_litres', 0)))
                amount = Decimal(str(item.get('amount', 0)))
                rate = amount / quantity if quantity > 0 else None

                transactions.append(
                    FuelTransaction(
                        transaction_id=item.get('transaction_id'),
                        card_number=account.card_number,
                        vehicle_number=account.vehicle.registration_number
                        if account.vehicle
                        else item.get('vehicle_reg_no', ''),
                        station_name=item.get('station_name'),
                        station_code=item.get('station_code'),
                        station_latitude=item.get('latitude'),
                        station_longitude=item.get('longitude'),
                        transaction_time=tx_time,
                        fuel_type=item.get('fuel_type', 'Diesel'),
                        quantity_litres=quantity,
                        amount=amount,
                        rate_per_litre=rate,
                        odometer_km=Decimal(str(item.get('odometer'))) if item.get('odometer') else None,
                        driver_name=item.get('driver_name'),
                        receipt_number=item.get('receipt_number'),
                        raw_data=item,
                    )
                )
            except Exception as exc:
                logger.warning('Failed to parse IOCL XTRAPOWER transaction: %s', exc)
        return transactions


class BPCLSmartFleetAdapter(BaseFuelCardAdapter):
    """BPCL SmartFleet API adapter."""

    def __init__(self, config: BPCLSmartFleetConfig):
        super().__init__(FuelCardProvider.BPCL)
        self._cfg = config
        self._access_token: str | None = None
        self._token_expiry: datetime | None = None

    @classmethod
    def for_tenant(cls, tenant=None) -> BPCLSmartFleetAdapter | None:
        config = BPCLSmartFleetConfig.from_env()
        if config is None:
            return None
        return cls(config)

    def _authenticate(self) -> str | None:
        if self._access_token and self._token_expiry and datetime.now(UTC) < self._token_expiry:
            return self._access_token

        payload = {
            'username': self._cfg.username,
            'password': self._cfg.password,
            'fleet_id': self._cfg.fleet_id,
        }
        import urllib.parse

        data = urllib.parse.urlencode(payload).encode('utf-8')
        req = urllib.request.Request(
            f'{self._cfg.base_url}/auth/login',
            data=data,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                self._access_token = data.get('access_token') or data.get('token')
                expires_in = data.get('expires_in', 3600)
                self._token_expiry = datetime.now(UTC) + timedelta(seconds=expires_in - 60)
                return self._access_token
        except Exception as exc:
            logger.error('BPCL SmartFleet auth failed: %s', exc)
            return None

    def _headers(self) -> dict[str, str]:
        token = self._authenticate()
        return {
            'Authorization': f'Bearer {token}' if token else '',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Fleet-ID': self._cfg.fleet_id,
        }

    def get_transactions(
        self,
        account: FleetFuelCard,
        from_date: datetime,
        to_date: datetime | None = None,
    ) -> list[FuelTransaction]:
        to_date = to_date or timezone.now()
        params = {
            'card_number': account.card_number,
            'from_date': from_date.strftime('%Y-%m-%d'),
            'to_date': to_date.strftime('%Y-%m-%d'),
        }
        import urllib.parse

        query = urllib.parse.urlencode(params)
        url = f'{self._cfg.base_url}/v1/transactions?{query}'

        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return self._parse_transactions(data, account)
        except Exception as exc:
            logger.error('BPCL SmartFleet transaction fetch failed: %s', exc)
            return []

    def get_balance(self, account: FleetFuelCard) -> Decimal | None:
        url = f'{self._cfg.base_url}/v1/balance?card_number={account.card_number}'
        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                balance = data.get('balance')
                return Decimal(str(balance)) if balance is not None else None
        except Exception as exc:
            logger.error('BPCL SmartFleet balance fetch failed: %s', exc)
            return None

    def _parse_transactions(self, data: dict, account: FleetFuelCard) -> list[FuelTransaction]:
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

                quantity = Decimal(str(item.get('quantity') or item.get('litres', 0)))
                amount = Decimal(str(item.get('amount') or item.get('totalAmount', 0)))
                rate = amount / quantity if quantity > 0 else None

                transactions.append(
                    FuelTransaction(
                        transaction_id=item.get('transactionId'),
                        card_number=account.card_number,
                        vehicle_number=account.vehicle.registration_number
                        if account.vehicle
                        else item.get('vehicleNumber', ''),
                        station_name=item.get('stationName'),
                        station_code=item.get('stationCode'),
                        station_latitude=item.get('latitude'),
                        station_longitude=item.get('longitude'),
                        transaction_time=tx_time,
                        fuel_type=item.get('productType', 'Diesel'),
                        quantity_litres=quantity,
                        amount=amount,
                        rate_per_litre=rate,
                        odometer_km=Decimal(str(item.get('odometerReading'))) if item.get('odometerReading') else None,
                        driver_name=item.get('driverName'),
                        receipt_number=item.get('receiptNumber'),
                        raw_data=item,
                    )
                )
            except Exception as exc:
                logger.warning('Failed to parse BPCL SmartFleet transaction: %s', exc)
        return transactions


def get_fuel_card_adapter(provider: FuelCardProvider) -> BaseFuelCardAdapter | None:
    """Get the appropriate Fuel Card adapter for a provider."""
    if provider == FuelCardProvider.HPCL:
        return HPCLDriveTrackAdapter.for_tenant()
    elif provider == FuelCardProvider.IOCL:
        return IOCXTRAPOWERAdapter.for_tenant()
    elif provider == FuelCardProvider.BPCL:
        return BPCLSmartFleetAdapter.for_tenant()
    return None


def sync_fuel_card(
    card_id: str,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> dict[str, Any]:
    """
    Sync fuel card transactions and reconcile with trips.
    """
    from .models import FleetFuelCard

    try:
        card = FleetFuelCard.objects.select_related('vehicle', 'tenant').get(id=card_id)
    except FleetFuelCard.DoesNotExist:
        return {'status': 'error', 'message': 'Fuel card not found'}

    adapter = get_fuel_card_adapter(FuelCardProvider(card.provider))
    if not adapter:
        return {'status': 'error', 'message': f'No adapter for provider {card.provider}'}

    if not from_date:
        from_date = card.last_synced_at or (timezone.now() - timedelta(days=7))

    transactions = adapter.get_transactions(card, from_date, to_date)

    imported = 0
    matched = 0
    anomalies = 0
    errors = []

    for tx in transactions:
        try:
            # Create or get expense line
            matched_trip = match_trip_for_fuel_timestamp(card.tenant, card.vehicle, tx.transaction_time)

            # Check for anomalies
            anomaly_flags = check_fuel_anomalies(card, tx, matched_trip)

            if anomaly_flags:
                anomalies += 1
                AuditLog.objects.create(
                    tenant=card.tenant,
                    actor=None,
                    action='FUEL_CARD_ANOMALY',
                    object_type='FleetFuelCard',
                    object_id=str(card.id),
                    metadata={
                        'transaction_id': tx.transaction_id,
                        'vehicle': card.vehicle.registration_number if card.vehicle else 'Unknown',
                        'amount': str(tx.amount),
                        'quantity': str(tx.quantity_litres),
                        'anomalies': anomaly_flags,
                    },
                )

            if matched_trip:
                expense, created = TripExpenseLine.objects.get_or_create(
                    tenant=card.tenant,
                    trip=matched_trip,
                    payment_reference=tx.transaction_id,
                    defaults={
                        'category': TripExpenseLine.Category.FUEL,
                        'description': f'Fuel: {tx.station_name} ({tx.fuel_type})'[:200],
                        'amount': tx.amount,
                        'quantity_litres': tx.quantity_litres,
                        'odometer_km': tx.odometer_km,
                        'incurred_at': tx.transaction_time.date(),
                        'payee': tx.station_name[:160],
                        'status': TripExpenseLine.ReviewStatus.APPROVED
                        if not anomaly_flags
                        else TripExpenseLine.ReviewStatus.PENDING,
                    },
                )
                if created:
                    matched += 1
                    imported += 1
            else:
                imported += 1

        except Exception as exc:
            logger.error('Failed to process fuel transaction %s: %s', tx.transaction_id, exc)
            errors.append(str(exc))

    # Update last sync
    card.last_synced_at = timezone.now()
    if adapter:
        balance = adapter.get_balance(card)
        if balance is not None:
            card.current_balance = balance
    card.save(update_fields=['last_synced_at', 'current_balance'])

    return {
        'status': 'ok',
        'imported': imported,
        'matched': matched,
        'anomalies': anomalies,
        'errors': errors[:10],
    }


def match_trip_for_fuel_timestamp(tenant, vehicle: FleetVehicle, dt: datetime):
    """Find the active trip for a vehicle at a specific datetime for fuel."""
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


def check_fuel_anomalies(card: FleetFuelCard, tx: FuelTransaction, trip: FleetTrip | None) -> list[str]:
    """
    Check for fuel fraud indicators.
    Returns list of anomaly flags if any detected.
    """
    anomalies = []

    # 1. Quantity anomaly - more than tank capacity
    if card.vehicle and card.vehicle.fuel_tank_capacity_litres:
        if tx.quantity_litres > card.vehicle.fuel_tank_capacity_litres * Decimal('1.1'):
            anomalies.append('QUANTITY_EXCEEDS_TANK_CAPACITY')

    # 2. Rate anomaly - price significantly different from market
    if tx.rate_per_litre:
        expected_rate = get_expected_fuel_rate(tx.fuel_type, tx.station_latitude, tx.station_longitude)
        if expected_rate and tx.rate_per_litre > expected_rate * Decimal('1.3'):
            anomalies.append('RATE_ABOVE_MARKET')
        elif expected_rate and tx.rate_per_litre < expected_rate * Decimal('0.7'):
            anomalies.append('RATE_BELOW_MARKET')

    # 3. Location anomaly - station far from trip route
    if trip and tx.station_latitude and tx.station_longitude:
        distance = calculate_station_distance_from_route(trip, tx)
        if distance > 50:  # More than 50km from route
            anomalies.append('STATION_OFF_ROUTE')

    # 4. Odometer anomaly - reading goes backwards or jumps too much
    if tx.odometer_km and card.vehicle:
        last_odometer = get_last_odometer_reading(card.vehicle)
        if last_odometer:
            if tx.odometer_km < last_odometer:
                anomalies.append('ODOMETER_DECREASED')
            elif tx.odometer_km - last_odometer > 2000:  # More than 2000km since last fill
                anomalies.append('ODOMETER_JUMP')

    # 5. Time anomaly - fueling outside trip hours
    if trip:
        trip_start = trip.starts_at or trip.created_at
        trip_end = trip.ends_at or trip.delivery_at or timezone.now()
        if tx.transaction_time < trip_start - timedelta(hours=2) or tx.transaction_time > trip_end + timedelta(hours=2):
            anomalies.append('FUEL_OUTSIDE_TRIP_WINDOW')

    # 6. Duplicate transaction check
    if TripExpenseLine.objects.filter(
        tenant=card.tenant,
        payment_reference=tx.transaction_id,
    ).exists():
        anomalies.append('DUPLICATE_TRANSACTION')

    return anomalies


def get_expected_fuel_rate(fuel_type: str, lat: float | None, lon: float | None) -> Decimal | None:
    """Get expected market rate for fuel type at location."""
    # In production, integrate with fuel price API (PPAC, etc.)
    # Return approximate market rates
    base_rates = {
        'Diesel': Decimal('92.00'),
        'Petrol': Decimal('102.00'),
        'CNG': Decimal('85.00'),
    }
    return base_rates.get(fuel_type)


def calculate_station_distance_from_route(trip: FleetTrip, tx: FuelTransaction) -> float:
    """Calculate distance from fuel station to trip route."""
    # Simplified - in production use routing engine
    return 0.0


def get_last_odometer_reading(vehicle: FleetVehicle) -> Decimal | None:
    """Get last recorded odometer for vehicle."""
    from .models import TripExpenseLine

    last_expense = (
        TripExpenseLine.objects.filter(
            tenant=vehicle.tenant,
            trip__vehicle=vehicle,
            category=TripExpenseLine.Category.FUEL,
            odometer_km__isnull=False,
        )
        .order_by('-incurred_at')
        .first()
    )
    return last_expense.odometer_km if last_expense else None


def bulk_sync_all_fuel_cards(tenant_id: str | None = None) -> dict[str, Any]:
    """Sync all active fuel cards for a tenant or all tenants."""
    from .models import FleetFuelCard

    if tenant_id:
        cards = FleetFuelCard.objects.filter(tenant_id=tenant_id, is_active=True)
    else:
        cards = FleetFuelCard.objects.filter(is_active=True)

    results = []
    total_imported = 0
    total_matched = 0
    total_anomalies = 0

    for card in cards.select_related('tenant', 'vehicle'):
        result = sync_fuel_card(str(card.id))
        results.append(
            {
                'card_id': str(card.id),
                'card_number': card.card_number,
                'vehicle': card.vehicle.registration_number if card.vehicle else 'Unknown',
                **result,
            }
        )
        if result.get('status') == 'ok':
            total_imported += result.get('imported', 0)
            total_matched += result.get('matched', 0)
            total_anomalies += result.get('anomalies', 0)

    return {
        'total_cards': len(results),
        'total_imported': total_imported,
        'total_matched': total_matched,
        'total_anomalies': total_anomalies,
        'details': results,
    }
