"""
FASTag & Fuel Card Expense Ingestion for KriyoPay Fleet module.

Provides:
1. `FastagSyncService`: Ingests NETC FASTag transactions and matches them to trips.
2. `parse_fastag_statement_csv`: Ingests bank/NETC FASTag statement CSV exports.
3. `parse_fuel_statement_csv`: Ingests fuel card statements (IOCL, BPCL, HPCL) and creates fuel expense lines.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from audit.models import AuditLog

from .models import FleetTollTransaction, FleetTrip, FleetVehicle, TripExpenseLine

logger = logging.getLogger('fleet.fastag')


def match_trip_for_vehicle_timestamp(tenant, vehicle: FleetVehicle, dt: datetime) -> FleetTrip | None:
    """
    Finds the active trip for a vehicle at a specific datetime.
    Considers trips where:
    - vehicle matches
    - starts_at <= dt (or created_at <= dt if starts_at not set)
    - ends_at >= dt or delivery_at >= dt or (ends_at is NULL and delivery_at is NULL)
    """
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


class FastagSyncService:
    """Service to process and reconcile FASTag toll transactions against fleet trips."""

    @classmethod
    @transaction.atomic
    def record_toll_transaction(
        cls,
        tenant,
        vehicle: FleetVehicle,
        toll_plaza: str,
        transaction_id: str,
        transaction_time: datetime,
        amount: Decimal,
        tag_id: str = '',
        lane: str = '',
        actor=None,
    ) -> tuple[FleetTollTransaction, bool]:
        """
        Records a toll transaction. If an active trip is found for the vehicle
        at transaction_time, automatically creates a corresponding TripExpenseLine.
        """
        tx, created = FleetTollTransaction.objects.get_or_create(
            tenant=tenant,
            transaction_id=transaction_id,
            defaults={
                'vehicle': vehicle,
                'toll_plaza': toll_plaza,
                'tag_id': tag_id,
                'transaction_time': transaction_time,
                'amount': amount,
                'lane': lane,
            },
        )
        if not created and tx.match_status == FleetTollTransaction.MatchStatus.MATCHED:
            return tx, False

        # Attempt trip match
        matched_trip = match_trip_for_vehicle_timestamp(tenant, vehicle, transaction_time)
        if matched_trip:
            # Create or find existing toll expense line for this trip
            desc = f'FASTag: {toll_plaza}'
            expense, line_created = TripExpenseLine.objects.get_or_create(
                tenant=tenant,
                trip=matched_trip,
                payment_reference=transaction_id,
                defaults={
                    'category': TripExpenseLine.Category.TOLL,
                    'description': desc[:200],
                    'amount': amount,
                    'incurred_at': transaction_time.date(),
                    'payee': toll_plaza[:160],
                    'status': TripExpenseLine.ReviewStatus.APPROVED,  # auto-verified from FASTag feed
                    'created_by': actor,
                },
            )
            tx.trip = matched_trip
            tx.expense_line = expense
            tx.match_status = FleetTollTransaction.MatchStatus.MATCHED
            tx.save(update_fields=['trip', 'expense_line', 'match_status'])

            AuditLog.objects.create(
                tenant=tenant,
                actor=actor,
                action='FLEET_FASTAG_TOLL_MATCHED',
                object_type='FleetTollTransaction',
                object_id=str(tx.id),
                metadata={
                    'vehicle': vehicle.registration_number,
                    'trip_number': matched_trip.trip_number,
                    'amount': str(amount),
                    'plaza': toll_plaza,
                },
            )
        else:
            tx.match_status = FleetTollTransaction.MatchStatus.UNMATCHED
            tx.save(update_fields=['match_status'])

        return tx, created

    @classmethod
    def recheck_unmatched(cls, tenant, vehicle: FleetVehicle = None) -> int:
        """
        Rechecks UNMATCHED toll transactions to see if a trip has since been created/scheduled.
        Returns the number of transactions successfully matched.
        """
        qs = FleetTollTransaction.objects.filter(tenant=tenant, match_status=FleetTollTransaction.MatchStatus.UNMATCHED)
        if vehicle:
            qs = qs.filter(vehicle=vehicle)

        matched_count = 0
        for tx in qs.select_related('vehicle'):
            trip = match_trip_for_vehicle_timestamp(tenant, tx.vehicle, tx.transaction_time)
            if trip:
                with transaction.atomic():
                    desc = f'FASTag: {tx.toll_plaza}'
                    expense, _ = TripExpenseLine.objects.get_or_create(
                        tenant=tenant,
                        trip=trip,
                        payment_reference=tx.transaction_id,
                        defaults={
                            'category': TripExpenseLine.Category.TOLL,
                            'description': desc[:200],
                            'amount': tx.amount,
                            'incurred_at': tx.transaction_time.date(),
                            'payee': tx.toll_plaza[:160],
                            'status': TripExpenseLine.ReviewStatus.APPROVED,
                        },
                    )
                    tx.trip = trip
                    tx.expense_line = expense
                    tx.match_status = FleetTollTransaction.MatchStatus.MATCHED
                    tx.save(update_fields=['trip', 'expense_line', 'match_status'])
                    matched_count += 1

        return matched_count


def parse_fastag_statement_csv(csv_content: str, tenant, actor=None) -> dict[str, Any]:
    """
    Parses a FASTag statement CSV.
    Expected flexible headers:
    Vehicle Number / Reg No, Toll Plaza / Location, Date Time / Date, Amount / Toll Fare, Txn ID / Reference
    """
    reader = csv.DictReader(io.StringIO(csv_content))
    if not reader.fieldnames:
        return {'imported': 0, 'matched': 0, 'errors': ['Empty or invalid CSV file.']}

    # Normalize header mapping
    header_map: dict[str, str] = {}
    for col in reader.fieldnames:
        c = col.strip().lower().replace('_', ' ')
        if any(k in c for k in ['vehicle', 'reg no', 'registration']):
            header_map['vehicle'] = col
        elif any(k in c for k in ['plaza', 'toll', 'location']):
            header_map['plaza'] = col
        elif any(k in c for k in ['date', 'time', 'timestamp']):
            header_map['time'] = col
        elif any(k in c for k in ['amount', 'fare', 'fee', 'debit']):
            header_map['amount'] = col
        elif any(k in c for k in ['txn', 'txnid', 'reference', 'ref no', 'id']):
            header_map['tx_id'] = col

    required = ['vehicle', 'plaza', 'time', 'amount']
    missing = [r for r in required if r not in header_map]
    if missing:
        return {'imported': 0, 'matched': 0, 'errors': [f'Missing required columns: {", ".join(missing)}']}

    imported = 0
    matched = 0
    errors = []

    # Cache vehicles
    vehicles = {v.registration_number.replace(' ', '').upper(): v for v in FleetVehicle.objects.filter(tenant=tenant)}

    for row_idx, row in enumerate(reader, start=2):
        raw_veh = (row.get(header_map['vehicle']) or '').strip().replace(' ', '').upper()
        raw_plaza = (row.get(header_map['plaza']) or '').strip()
        raw_time = (row.get(header_map['time']) or '').strip()
        raw_amt = (row.get(header_map['amount']) or '').strip().replace('₹', '').replace(',', '')
        raw_tx_id = (row.get(header_map.get('tx_id', '')) or f'CSV-{tenant.id}-{row_idx}').strip()

        if not raw_veh or not raw_amt:
            continue

        vehicle = vehicles.get(raw_veh)
        if not vehicle:
            # Try fuzzy match normalized
            norm_map = {v.normalized_registration: v for v in vehicles.values()}
            vehicle = norm_map.get(raw_veh)

        if not vehicle:
            errors.append(f'Row {row_idx}: Vehicle {raw_veh} not found in fleet.')
            continue

        try:
            amt = Decimal(raw_amt)
            if amt < 0:
                amt = abs(amt)
        except Exception:
            errors.append(f"Row {row_idx}: Invalid amount '{raw_amt}'.")
            continue

        # Try parsing datetime formats
        dt_val = None
        for fmt in (
            '%Y-%m-%d %H:%M:%S',
            '%d-%m-%Y %H:%M:%S',
            '%d/%m/%Y %H:%M:%S',
            '%Y-%m-%d %H:%M',
            '%d-%m-%Y %H:%M',
            '%d/%m/%Y %H:%M',
            '%Y-%m-%d',
            '%d-%m-%Y',
            '%d/%m/%Y',
        ):
            try:
                parsed = datetime.strptime(raw_time, fmt)
                dt_val = timezone.make_aware(parsed) if timezone.is_naive(parsed) else parsed
                break
            except ValueError:
                continue

        if not dt_val:
            dt_val = timezone.now()

        tx, created = FastagSyncService.record_toll_transaction(
            tenant=tenant,
            vehicle=vehicle,
            toll_plaza=raw_plaza or 'Toll Plaza',
            transaction_id=raw_tx_id,
            transaction_time=dt_val,
            amount=amt,
            actor=actor,
        )
        if created:
            imported += 1
            if tx.match_status == FleetTollTransaction.MatchStatus.MATCHED:
                matched += 1

    return {'imported': imported, 'matched': matched, 'errors': errors[:15]}


def parse_fuel_statement_csv(csv_content: str, tenant, actor=None) -> dict[str, Any]:
    """
    Parses a Fuel Card Statement CSV (IOCL XTRAPOWER, BPCL SmartFleet, HPCL DriveTrack).
    Columns: Vehicle, Date, Station / City, Volume / Litres, Amount, Odometer (optional)
    """
    reader = csv.DictReader(io.StringIO(csv_content))
    if not reader.fieldnames:
        return {'imported': 0, 'errors': ['Empty or invalid CSV file.']}

    header_map: dict[str, str] = {}
    for col in reader.fieldnames:
        c = col.strip().lower().replace('_', ' ')
        if any(k in c for k in ['vehicle', 'reg no', 'registration']):
            header_map['vehicle'] = col
        elif any(k in c for k in ['station', 'pump', 'location', 'outlet']):
            header_map['station'] = col
        elif any(k in c for k in ['date', 'time']):
            header_map['date'] = col
        elif any(k in c for k in ['litres', 'volume', 'quantity', 'qty']):
            header_map['litres'] = col
        elif any(k in c for k in ['amount', 'cost', 'total', 'spend']):
            header_map['amount'] = col
        elif any(k in c for k in ['odometer', 'odo', 'km']):
            header_map['odometer'] = col
        elif any(k in c for k in ['txn', 'receipt', 'invoice', 'ref']):
            header_map['ref'] = col

    required = ['vehicle', 'date', 'amount']
    missing = [r for r in required if r not in header_map]
    if missing:
        return {'imported': 0, 'errors': [f'Missing required columns: {", ".join(missing)}']}

    vehicles = {v.registration_number.replace(' ', '').upper(): v for v in FleetVehicle.objects.filter(tenant=tenant)}
    imported = 0
    errors = []

    for row_idx, row in enumerate(reader, start=2):
        raw_veh = (row.get(header_map['vehicle']) or '').strip().replace(' ', '').upper()
        raw_amt = (row.get(header_map['amount']) or '').strip().replace('₹', '').replace(',', '')
        raw_date = (row.get(header_map['date']) or '').strip()
        raw_station = (row.get(header_map.get('station', '')) or 'Fuel Station').strip()
        raw_litres = (row.get(header_map.get('litres', '')) or '').strip()
        raw_odo = (row.get(header_map.get('odometer', '')) or '').strip()
        raw_ref = (row.get(header_map.get('ref', '')) or f'FUEL-CSV-{tenant.id}-{row_idx}').strip()

        if not raw_veh or not raw_amt:
            continue

        vehicle = vehicles.get(raw_veh)
        if not vehicle:
            norm_map = {v.normalized_registration: v for v in vehicles.values()}
            vehicle = norm_map.get(raw_veh)

        if not vehicle:
            errors.append(f'Row {row_idx}: Vehicle {raw_veh} not found.')
            continue

        try:
            amt = Decimal(raw_amt)
        except Exception:
            errors.append(f"Row {row_idx}: Invalid amount '{raw_amt}'.")
            continue

        litres = None
        if raw_litres:
            try:
                litres = Decimal(raw_litres)
            except Exception:
                pass

        odometer = None
        if raw_odo:
            try:
                odometer = Decimal(raw_odo)
            except Exception:
                pass

        dt_val = None
        for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S', '%d-%m-%Y %H:%M:%S'):
            try:
                parsed = datetime.strptime(raw_date, fmt)
                dt_val = timezone.make_aware(parsed) if timezone.is_naive(parsed) else parsed
                break
            except ValueError:
                continue

        incurred_date = dt_val.date() if dt_val else date.today()
        matched_trip = match_trip_for_vehicle_timestamp(tenant, vehicle, dt_val or timezone.now())

        if not matched_trip:
            # Fallback: find latest trip for vehicle around this date
            matched_trip = (
                FleetTrip.objects.filter(tenant=tenant, vehicle=vehicle)
                .exclude(status=FleetTrip.Status.CANCELLED)
                .order_by('-created_at')
                .first()
            )

        if not matched_trip:
            errors.append(f'Row {row_idx}: No trip found for vehicle {raw_veh} to assign fuel spend.')
            continue

        with transaction.atomic():
            line, created = TripExpenseLine.objects.get_or_create(
                tenant=tenant,
                trip=matched_trip,
                payment_reference=raw_ref,
                defaults={
                    'category': TripExpenseLine.Category.FUEL,
                    'description': f'Fuel: {raw_station}'[:200],
                    'amount': amt,
                    'quantity_litres': litres,
                    'odometer_km': odometer,
                    'incurred_at': incurred_date,
                    'payee': raw_station[:160],
                    'status': TripExpenseLine.ReviewStatus.APPROVED,
                    'created_by': actor,
                },
            )
            if created:
                imported += 1
                AuditLog.objects.create(
                    tenant=tenant,
                    actor=actor,
                    action='FLEET_FUEL_STATEMENT_IMPORTED',
                    object_type='TripExpenseLine',
                    object_id=str(line.id),
                    metadata={
                        'vehicle': vehicle.registration_number,
                        'trip': matched_trip.trip_number,
                        'amount': str(amt),
                    },
                )

    return {'imported': imported, 'errors': errors[:15]}
