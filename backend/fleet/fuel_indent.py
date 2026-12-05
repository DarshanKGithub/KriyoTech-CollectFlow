import uuid
from decimal import Decimal

from django.db import transaction as db_transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .models import (
    FleetDriver,
    FleetFuelCardTransaction,
    FleetVehicle,
    FuelIndentRequest,
    FuelWallet,
    FuelWalletTransaction,
)


class FuelIndentRequestListCreate(APIView):
    """GET/POST /api/v1/fleet/fuel/indents — List and create fuel indent requests."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        indents = FuelIndentRequest.objects.filter(tenant=request.tenant).select_related(
            'vehicle', 'driver', 'trip', 'requested_by', 'approved_by'
        )

        vehicle_id = request.query_params.get('vehicle_id')
        driver_id = request.query_params.get('driver_id')
        status = request.query_params.get('status')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vehicle_id:
            indents = indents.filter(vehicle_id=vehicle_id)
        if driver_id:
            indents = indents.filter(driver_id=driver_id)
        if status:
            indents = indents.filter(status=status)
        if date_from:
            indents = indents.filter(requested_at__date__gte=date_from)
        if date_to:
            indents = indents.filter(requested_at__date__lte=date_to)

        indents = indents.order_by('-requested_at')

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = indents.count()
        items = indents[start:end]

        results = []
        for indent in items:
            results.append(
                {
                    'id': str(indent.id),
                    'indent_number': indent.indent_number,
                    'vehicle_id': str(indent.vehicle_id),
                    'vehicle_reg': indent.vehicle.registration_number,
                    'driver_id': str(indent.driver_id),
                    'driver_name': indent.driver.name,
                    'trip_id': str(indent.trip_id) if indent.trip_id else None,
                    'trip_number': indent.trip.trip_number if indent.trip_id else None,
                    'requested_quantity_litres': str(indent.requested_quantity_litres),
                    'fuel_type': indent.fuel_type,
                    'estimated_amount': str(indent.estimated_amount) if indent.estimated_amount else None,
                    'current_odometer_km': str(indent.current_odometer_km) if indent.current_odometer_km else None,
                    'urgency': indent.urgency,
                    'status': indent.status,
                    'requested_at': indent.requested_at.isoformat(),
                    'approved_at': indent.approved_at.isoformat() if indent.approved_at else None,
                    'approved_quantity_litres': str(indent.approved_quantity_litres)
                    if indent.approved_quantity_litres
                    else None,
                    'approved_amount': str(indent.approved_amount) if indent.approved_amount else None,
                    'fulfilled_at': indent.fulfilled_at.isoformat() if indent.fulfilled_at else None,
                    'actual_quantity_litres': str(indent.actual_quantity_litres)
                    if indent.actual_quantity_litres
                    else None,
                    'actual_amount': str(indent.actual_amount) if indent.actual_amount else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE, Membership.Role.DRIVER}
        if role not in allowed:
            raise PermissionDenied('Only authorized users can create fuel indent requests.')

        vehicle_id = request.data.get('vehicle_id')
        if not vehicle_id:
            raise ValidationError({'vehicle_id': 'Vehicle is required.'})

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)

        # Get driver - either from request or vehicle's assigned driver
        driver_id = request.data.get('driver_id') or (
            vehicle.assigned_driver_id if hasattr(vehicle, 'assigned_driver_id') else None
        )
        if not driver_id:
            raise ValidationError({'driver_id': 'Driver is required.'})

        driver = get_object_or_404(FleetDriver.objects.filter(tenant=request.tenant), id=driver_id)

        indent = FuelIndentRequest.objects.create(
            tenant=request.tenant,
            indent_number=f'FUEL-{timezone.now().strftime("%Y%m%d")}-{FuelIndentRequest.objects.filter(tenant=request.tenant).count() + 1:04d}',
            vehicle=vehicle,
            driver=driver,
            trip_id=request.data.get('trip_id') or None,
            requested_quantity_litres=Decimal(str(request.data.get('requested_quantity_litres'))),
            fuel_type=request.data.get('fuel_type', 'DIESEL'),
            estimated_amount=Decimal(str(request.data['estimated_amount']))
            if request.data.get('estimated_amount')
            else None,
            current_odometer_km=Decimal(str(request.data['current_odometer_km']))
            if request.data.get('current_odometer_km')
            else None,
            expected_efficiency_kmpl=Decimal(str(request.data['expected_efficiency_kmpl']))
            if request.data.get('expected_efficiency_kmpl')
            else None,
            preferred_station=request.data.get('preferred_station', ''),
            location_latitude=Decimal(str(request.data['location_latitude']))
            if request.data.get('location_latitude')
            else None,
            location_longitude=Decimal(str(request.data['location_longitude']))
            if request.data.get('location_longitude')
            else None,
            urgency=request.data.get('urgency', 'NORMAL'),
            notes=request.data.get('notes', ''),
            status=FuelIndentRequest.Status.PENDING
            if role != Membership.Role.DRIVER
            else FuelIndentRequest.Status.DRAFT,
            requested_by=request.user,
        )

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='FUEL_INDENT_CREATED',
            object_type='FuelIndentRequest',
            object_id=str(indent.id),
            metadata={
                'indent_number': indent.indent_number,
                'vehicle_reg': vehicle.registration_number,
                'driver_name': driver.name,
                'quantity_litres': str(indent.requested_quantity_litres),
            },
        )

        return Response(
            {
                'id': str(indent.id),
                'indent_number': indent.indent_number,
                'status': indent.status,
                'message': 'Fuel indent request created successfully',
            },
            status=201,
        )


class FuelIndentRequestDetail(APIView):
    """GET/PUT /api/v1/fleet/fuel/indents/<indent_id> — Manage fuel indent request."""

    permission_classes = [HasTenantMembership]

    def get(self, request, indent_id):
        indent = get_object_or_404(
            FuelIndentRequest.objects.select_related(
                'vehicle', 'driver', 'trip', 'requested_by', 'approved_by', 'fulfilled_by'
            ).filter(tenant=request.tenant),
            id=indent_id,
        )
        return Response(
            {
                'id': str(indent.id),
                'indent_number': indent.indent_number,
                'vehicle_id': str(indent.vehicle_id),
                'vehicle_reg': indent.vehicle.registration_number,
                'driver_id': str(indent.driver_id),
                'driver_name': indent.driver.name,
                'trip_id': str(indent.trip_id) if indent.trip_id else None,
                'trip_number': indent.trip.trip_number if indent.trip_id else None,
                'requested_quantity_litres': str(indent.requested_quantity_litres),
                'fuel_type': indent.fuel_type,
                'estimated_amount': str(indent.estimated_amount) if indent.estimated_amount else None,
                'current_odometer_km': str(indent.current_odometer_km) if indent.current_odometer_km else None,
                'expected_efficiency_kmpl': str(indent.expected_efficiency_kmpl)
                if indent.expected_efficiency_kmpl
                else None,
                'preferred_station': indent.preferred_station,
                'location_latitude': str(indent.location_latitude) if indent.location_latitude else None,
                'location_longitude': str(indent.location_longitude) if indent.location_longitude else None,
                'urgency': indent.urgency,
                'notes': indent.notes,
                'status': indent.status,
                'requested_by': indent.requested_by.email if indent.requested_by else None,
                'requested_at': indent.requested_at.isoformat(),
                'approved_by': indent.approved_by.email if indent.approved_by else None,
                'approved_at': indent.approved_at.isoformat() if indent.approved_at else None,
                'approved_quantity_litres': str(indent.approved_quantity_litres)
                if indent.approved_quantity_litres
                else None,
                'approved_amount': str(indent.approved_amount) if indent.approved_amount else None,
                'rejection_reason': indent.rejection_reason,
                'fulfilled_at': indent.fulfilled_at.isoformat() if indent.fulfilled_at else None,
                'fulfilled_by': indent.fulfilled_by.email if indent.fulfilled_by else None,
                'actual_quantity_litres': str(indent.actual_quantity_litres) if indent.actual_quantity_litres else None,
                'actual_amount': str(indent.actual_amount) if indent.actual_amount else None,
                'station_name': indent.station_name,
                'station_receipt_number': indent.station_receipt_number,
            }
        )

    def put(self, request, indent_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update fuel indents.')

        indent = get_object_or_404(FuelIndentRequest.objects.filter(tenant=request.tenant), id=indent_id)

        action = request.data.get('action')
        if action == 'approve':
            if indent.status not in [FuelIndentRequest.Status.DRAFT, FuelIndentRequest.Status.PENDING]:
                raise ValidationError({'error': 'Only draft or pending indents can be approved.'})

            indent.status = FuelIndentRequest.Status.APPROVED
            indent.approved_by = request.user
            indent.approved_at = timezone.now()
            indent.approved_quantity_litres = Decimal(
                str(request.data.get('approved_quantity_litres', indent.requested_quantity_litres))
            )
            indent.approved_amount = (
                Decimal(str(request.data['approved_amount']))
                if request.data.get('approved_amount')
                else indent.estimated_amount
            )
            indent.save(
                update_fields=[
                    'status',
                    'approved_by',
                    'approved_at',
                    'approved_quantity_litres',
                    'approved_amount',
                    'updated_at',
                ]
            )

            # Credit wallet if driver has one
            self._credit_driver_wallet(indent, request.user)

            AuditLog.objects.create(
                tenant=request.tenant,
                actor=request.user,
                action='FUEL_INDENT_APPROVED',
                object_type='FuelIndentRequest',
                object_id=str(indent.id),
                metadata={
                    'indent_number': indent.indent_number,
                    'approved_quantity': str(indent.approved_quantity_litres),
                },
            )

        elif action == 'reject':
            if indent.status not in [FuelIndentRequest.Status.DRAFT, FuelIndentRequest.Status.PENDING]:
                raise ValidationError({'error': 'Only draft or pending indents can be rejected.'})

            indent.status = FuelIndentRequest.Status.REJECTED
            indent.rejection_reason = request.data.get('rejection_reason', '')
            indent.save(update_fields=['status', 'rejection_reason', 'updated_at'])

            AuditLog.objects.create(
                tenant=request.tenant,
                actor=request.user,
                action='FUEL_INDENT_REJECTED',
                object_type='FuelIndentRequest',
                object_id=str(indent.id),
                metadata={'indent_number': indent.indent_number, 'reason': indent.rejection_reason},
            )

        elif action == 'fulfill':
            if indent.status != FuelIndentRequest.Status.APPROVED:
                raise ValidationError({'error': 'Only approved indents can be fulfilled.'})

            indent.status = FuelIndentRequest.Status.FULFILLED
            indent.fulfilled_by = request.user
            indent.fulfilled_at = timezone.now()
            indent.actual_quantity_litres = Decimal(
                str(request.data.get('actual_quantity_litres', indent.approved_quantity_litres))
            )
            indent.actual_amount = (
                Decimal(str(request.data['actual_amount']))
                if request.data.get('actual_amount')
                else indent.approved_amount
            )
            indent.station_name = request.data.get('station_name', '')
            indent.station_receipt_number = request.data.get('station_receipt_number', '')
            indent.receipt_document_id = request.data.get('receipt_document_id') or None
            indent.save(
                update_fields=[
                    'status',
                    'fulfilled_by',
                    'fulfilled_at',
                    'actual_quantity_litres',
                    'actual_amount',
                    'station_name',
                    'station_receipt_number',
                    'receipt_document',
                    'updated_at',
                ]
            )

            AuditLog.objects.create(
                tenant=request.tenant,
                actor=request.user,
                action='FUEL_INDENT_FULFILLED',
                object_type='FuelIndentRequest',
                object_id=str(indent.id),
                metadata={'indent_number': indent.indent_number, 'actual_quantity': str(indent.actual_quantity_litres)},
            )

        elif action == 'cancel':
            if indent.status in [FuelIndentRequest.Status.FULFILLED, FuelIndentRequest.Status.CANCELLED]:
                raise ValidationError({'error': 'Cannot cancel fulfilled or already cancelled indent.'})

            indent.status = FuelIndentRequest.Status.CANCELLED
            indent.save(update_fields=['status', 'updated_at'])

            # Reverse wallet credit if applicable
            self._reverse_wallet_credit(indent, request.user)

        return Response({'message': f'Indent {action} successful', 'status': indent.status})

    def _credit_driver_wallet(self, indent, user):
        """Credit driver's fuel wallet when indent is approved."""
        wallet, created = FuelWallet.objects.get_or_create(
            tenant=indent.tenant,
            driver=indent.driver,
            wallet_type=FuelWallet.WalletType.DRIVER,
            defaults={
                'wallet_name': f'Fuel Wallet - {indent.driver.name}',
                'balance': Decimal('0.00'),
                'credit_limit': Decimal('0.00'),
                'created_by': user,
            },
        )

        if indent.approved_amount:
            with db_transaction.atomic():
                balance_before = wallet.balance
                wallet.balance += indent.approved_amount
                wallet.last_transaction_at = timezone.now()
                wallet.save(update_fields=['balance', 'last_transaction_at', 'updated_at'])

                FuelWalletTransaction.objects.create(
                    tenant=indent.tenant,
                    wallet=wallet,
                    transaction_type=FuelWalletTransaction.TransactionType.CREDIT,
                    status=FuelWalletTransaction.Status.COMPLETED,
                    amount=indent.approved_amount,
                    balance_before=balance_before,
                    balance_after=wallet.balance,
                    description=f'Fuel indent approved: {indent.indent_number}',
                    reference_type='indent',
                    reference_id=indent.id,
                    processed_by=user,
                    processed_at=timezone.now(),
                )

    def _reverse_wallet_credit(self, indent, user):
        """Reverse wallet credit when indent is cancelled."""
        if indent.status == FuelIndentRequest.Status.APPROVED and indent.approved_amount:
            wallet = FuelWallet.objects.filter(
                tenant=indent.tenant, driver=indent.driver, wallet_type=FuelWallet.WalletType.DRIVER
            ).first()
            if wallet:
                with db_transaction.atomic():
                    balance_before = wallet.balance
                    wallet.balance -= indent.approved_amount
                    wallet.last_transaction_at = timezone.now()
                    wallet.save(update_fields=['balance', 'last_transaction_at', 'updated_at'])

                    FuelWalletTransaction.objects.create(
                        tenant=indent.tenant,
                        wallet=wallet,
                        transaction_type=FuelWalletTransaction.TransactionType.DEBIT,
                        status=FuelWalletTransaction.Status.COMPLETED,
                        amount=indent.approved_amount,
                        balance_before=balance_before,
                        balance_after=wallet.balance,
                        description=f'Fuel indent cancelled: {indent.indent_number}',
                        reference_type='indent',
                        reference_id=indent.id,
                        processed_by=user,
                        processed_at=timezone.now(),
                    )


class FuelWalletListCreate(APIView):
    """GET/POST /api/v1/fleet/fuel/wallets — List and create fuel wallets."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        wallets = FuelWallet.objects.filter(tenant=request.tenant).select_related('vehicle', 'driver')

        wallet_type = request.query_params.get('wallet_type')
        vehicle_id = request.query_params.get('vehicle_id')
        driver_id = request.query_params.get('driver_id')
        is_active = request.query_params.get('is_active')

        if wallet_type:
            wallets = wallets.filter(wallet_type=wallet_type)
        if vehicle_id:
            wallets = wallets.filter(vehicle_id=vehicle_id)
        if driver_id:
            wallets = wallets.filter(driver_id=driver_id)
        if is_active is not None:
            wallets = wallets.filter(is_active=is_active.lower() == 'true')

        wallets = wallets.order_by('-created_at')

        results = []
        for wallet in wallets:
            results.append(
                {
                    'id': str(wallet.id),
                    'wallet_type': wallet.wallet_type,
                    'vehicle_id': str(wallet.vehicle_id) if wallet.vehicle_id else None,
                    'vehicle_reg': wallet.vehicle.registration_number if wallet.vehicle_id else None,
                    'driver_id': str(wallet.driver_id) if wallet.driver_id else None,
                    'driver_name': wallet.driver.name if wallet.driver_id else None,
                    'wallet_name': wallet.wallet_name,
                    'balance': str(wallet.balance),
                    'credit_limit': str(wallet.credit_limit),
                    'currency': wallet.currency,
                    'is_active': wallet.is_active,
                    'last_transaction_at': wallet.last_transaction_at.isoformat()
                    if wallet.last_transaction_at
                    else None,
                }
            )

        return Response({'results': results})

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can create fuel wallets.')

        wallet_type = request.data.get('wallet_type', 'VEHICLE')

        if wallet_type == FuelWallet.WalletType.VEHICLE:
            vehicle_id = request.data.get('vehicle_id')
            if not vehicle_id:
                raise ValidationError({'vehicle_id': 'Vehicle is required for vehicle wallet.'})
            vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)
            wallet_name = request.data.get('wallet_name', f'Fuel Wallet - {vehicle.registration_number}')

            wallet = FuelWallet.objects.create(
                tenant=request.tenant,
                wallet_type=FuelWallet.WalletType.VEHICLE,
                vehicle=vehicle,
                wallet_name=wallet_name,
                balance=Decimal(str(request.data.get('initial_balance', '0'))),
                credit_limit=Decimal(str(request.data.get('credit_limit', '0'))),
                created_by=request.user,
            )

        elif wallet_type == FuelWallet.WalletType.DRIVER:
            driver_id = request.data.get('driver_id')
            if not driver_id:
                raise ValidationError({'driver_id': 'Driver is required for driver wallet.'})
            driver = get_object_or_404(FleetDriver.objects.filter(tenant=request.tenant), id=driver_id)
            wallet_name = request.data.get('wallet_name', f'Fuel Wallet - {driver.name}')

            wallet = FuelWallet.objects.create(
                tenant=request.tenant,
                wallet_type=FuelWallet.WalletType.DRIVER,
                driver=driver,
                wallet_name=wallet_name,
                balance=Decimal(str(request.data.get('initial_balance', '0'))),
                credit_limit=Decimal(str(request.data.get('credit_limit', '0'))),
                created_by=request.user,
            )

        elif wallet_type == FuelWallet.WalletType.FLEET:
            wallet_name = request.data.get('wallet_name', 'Fleet Fuel Wallet')
            wallet = FuelWallet.objects.create(
                tenant=request.tenant,
                wallet_type=FuelWallet.WalletType.FLEET,
                wallet_name=wallet_name,
                balance=Decimal(str(request.data.get('initial_balance', '0'))),
                credit_limit=Decimal(str(request.data.get('credit_limit', '0'))),
                created_by=request.user,
            )

        else:
            raise ValidationError({'wallet_type': 'Invalid wallet type.'})

        return Response(
            {
                'id': str(wallet.id),
                'wallet_name': wallet.wallet_name,
                'balance': str(wallet.balance),
                'message': 'Fuel wallet created successfully',
            },
            status=201,
        )


class FuelWalletDetail(APIView):
    """GET/PUT /api/v1/fleet/fuel/wallets/<wallet_id> — Manage fuel wallet."""

    permission_classes = [HasTenantMembership]

    def get(self, request, wallet_id):
        wallet = get_object_or_404(
            FuelWallet.objects.select_related('vehicle', 'driver').filter(tenant=request.tenant),
            id=wallet_id,
        )
        return Response(
            {
                'id': str(wallet.id),
                'wallet_type': wallet.wallet_type,
                'vehicle_id': str(wallet.vehicle_id) if wallet.vehicle_id else None,
                'vehicle_reg': wallet.vehicle.registration_number if wallet.vehicle_id else None,
                'driver_id': str(wallet.driver_id) if wallet.driver_id else None,
                'driver_name': wallet.driver.name if wallet.driver_id else None,
                'wallet_name': wallet.wallet_name,
                'balance': str(wallet.balance),
                'credit_limit': str(wallet.credit_limit),
                'currency': wallet.currency,
                'is_active': wallet.is_active,
                'last_transaction_at': wallet.last_transaction_at.isoformat() if wallet.last_transaction_at else None,
            }
        )

    def put(self, request, wallet_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can update fuel wallets.')

        wallet = get_object_or_404(FuelWallet.objects.filter(tenant=request.tenant), id=wallet_id)

        action = request.data.get('action')
        if action == 'topup':
            amount = Decimal(str(request.data.get('amount', '0')))
            if amount <= 0:
                raise ValidationError({'amount': 'Amount must be positive.'})

            with db_transaction.atomic():
                balance_before = wallet.balance
                wallet.balance += amount
                wallet.last_transaction_at = timezone.now()
                wallet.save(update_fields=['balance', 'last_transaction_at', 'updated_at'])

                FuelWalletTransaction.objects.create(
                    tenant=request.tenant,
                    wallet=wallet,
                    transaction_type=FuelWalletTransaction.TransactionType.CREDIT,
                    status=FuelWalletTransaction.Status.COMPLETED,
                    amount=amount,
                    balance_before=balance_before,
                    balance_after=wallet.balance,
                    description=f'Wallet top-up: {request.data.get("description", "Manual top-up")}',
                    reference_type='manual',
                    processed_by=request.user,
                    processed_at=timezone.now(),
                )

            return Response({'message': 'Wallet topped up successfully', 'new_balance': str(wallet.balance)})

        elif action == 'adjust':
            amount = Decimal(str(request.data.get('amount', '0')))
            description = request.data.get('description', 'Manual adjustment')

            with db_transaction.atomic():
                balance_before = wallet.balance
                wallet.balance += amount  # Can be negative for deduction
                wallet.last_transaction_at = timezone.now()
                wallet.save(update_fields=['balance', 'last_transaction_at', 'updated_at'])

                FuelWalletTransaction.objects.create(
                    tenant=request.tenant,
                    wallet=wallet,
                    transaction_type=FuelWalletTransaction.TransactionType.ADJUSTMENT,
                    status=FuelWalletTransaction.Status.COMPLETED,
                    amount=amount,
                    balance_before=balance_before,
                    balance_after=wallet.balance,
                    description=description,
                    reference_type='manual',
                    processed_by=request.user,
                    processed_at=timezone.now(),
                )

            return Response({'message': 'Wallet adjusted successfully', 'new_balance': str(wallet.balance)})

        elif action == 'toggle_active':
            wallet.is_active = not wallet.is_active
            wallet.save(update_fields=['is_active', 'updated_at'])
            return Response(
                {
                    'message': f'Wallet {"activated" if wallet.is_active else "deactivated"} successfully',
                    'is_active': wallet.is_active,
                }
            )

        else:
            raise ValidationError({'action': "Invalid action. Use 'topup', 'adjust', or 'toggle_active'."})


class FuelWalletTransactionList(APIView):
    """GET /api/v1/fleet/fuel/wallets/<wallet_id>/transactions — List wallet transactions."""

    permission_classes = [HasTenantMembership]

    def get(self, request, wallet_id):
        wallet = get_object_or_404(FuelWallet.objects.filter(tenant=request.tenant), id=wallet_id)

        transactions = (
            FuelWalletTransaction.objects.filter(tenant=request.tenant, wallet=wallet)
            .select_related('wallet', 'processed_by')
            .order_by('-created_at')
        )

        transaction_type = request.query_params.get('transaction_type')
        status = request.query_params.get('status')

        if transaction_type:
            transactions = transactions.filter(transaction_type=transaction_type)
        if status:
            transactions = transactions.filter(status=status)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = transactions.count()
        items = transactions[start:end]

        results = []
        for tx in items:
            results.append(
                {
                    'id': str(tx.id),
                    'transaction_type': tx.transaction_type,
                    'status': tx.status,
                    'amount': str(tx.amount),
                    'balance_before': str(tx.balance_before),
                    'balance_after': str(tx.balance_after),
                    'description': tx.description,
                    'reference_type': tx.reference_type,
                    'reference_id': str(tx.reference_id) if tx.reference_id else None,
                    'processed_by': tx.processed_by.email if tx.processed_by else None,
                    'processed_at': tx.processed_at.isoformat() if tx.processed_at else None,
                    'created_at': tx.created_at.isoformat(),
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )


class FuelCardTransactionList(APIView):
    """GET /api/v1/fleet/fuel/card-transactions — List fuel card transactions."""

    permission_classes = [HasTenantMembership]

    def get(self, request):
        transactions = (
            FleetFuelCardTransaction.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'driver', 'indent')
            .order_by('-transaction_datetime')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        driver_id = request.query_params.get('driver_id')
        match_status = request.query_params.get('match_status')
        card_provider = request.query_params.get('card_provider')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if vehicle_id:
            transactions = transactions.filter(vehicle_id=vehicle_id)
        if driver_id:
            transactions = transactions.filter(driver_id=driver_id)
        if match_status:
            transactions = transactions.filter(match_status=match_status)
        if card_provider:
            transactions = transactions.filter(card_provider=card_provider)
        if date_from:
            transactions = transactions.filter(transaction_datetime__date__gte=date_from)
        if date_to:
            transactions = transactions.filter(transaction_datetime__date__lte=date_to)

        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size

        total = transactions.count()
        items = transactions[start:end]

        results = []
        for tx in items:
            results.append(
                {
                    'id': str(tx.id),
                    'card_provider': tx.card_provider,
                    'transaction_id': tx.transaction_id,
                    'station_name': tx.station_name,
                    'fuel_type': tx.fuel_type,
                    'quantity_litres': str(tx.quantity_litres),
                    'rate_per_litre': str(tx.rate_per_litre),
                    'net_amount': str(tx.net_amount),
                    'transaction_datetime': tx.transaction_datetime.isoformat(),
                    'vehicle_reg': tx.vehicle.registration_number if tx.vehicle_id else None,
                    'driver_name': tx.driver.name if tx.driver_id else None,
                    'match_status': tx.match_status,
                    'matched_at': tx.matched_at.isoformat() if tx.matched_at else None,
                    'indent_id': str(tx.indent_id) if tx.indent_id else None,
                }
            )

        return Response(
            {
                'results': results,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size,
            }
        )


class FuelCardTransactionMatch(APIView):
    """POST /api/v1/fleet/fuel/card-transactions/<tx_id>/match — Match card transaction to indent."""

    permission_classes = [HasTenantMembership]

    def post(self, request, tx_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can match fuel card transactions.')

        tx = get_object_or_404(FleetFuelCardTransaction.objects.filter(tenant=request.tenant), id=tx_id)

        indent_id = request.data.get('indent_id')
        if not indent_id:
            raise ValidationError({'indent_id': 'Indent ID is required.'})

        indent = get_object_or_404(FuelIndentRequest.objects.filter(tenant=request.tenant), id=indent_id)

        if indent.status != FuelIndentRequest.Status.APPROVED:
            raise ValidationError({'error': 'Can only match to approved indents.'})

        tx.indent = indent
        tx.match_status = FleetFuelCardTransaction.MatchStatus.MATCHED
        tx.matched_at = timezone.now()
        tx.matched_by = request.user
        tx.save(update_fields=['indent', 'match_status', 'matched_at', 'matched_by', 'updated_at'])

        # Update indent with actual data
        indent.actual_quantity_litres = tx.quantity_litres
        indent.actual_amount = tx.net_amount
        indent.station_name = tx.station_name
        indent.station_receipt_number = tx.transaction_id
        indent.save(
            update_fields=[
                'actual_quantity_litres',
                'actual_amount',
                'station_name',
                'station_receipt_number',
                'updated_at',
            ]
        )

        # Create wallet transaction if driver has wallet
        wallet = FuelWallet.objects.filter(
            tenant=request.tenant, driver=indent.driver, wallet_type=FuelWallet.WalletType.DRIVER
        ).first()

        if wallet and tx.net_amount:
            with db_transaction.atomic():
                balance_before = wallet.balance
                wallet.balance -= tx.net_amount
                wallet.last_transaction_at = timezone.now()
                wallet.save(update_fields=['balance', 'last_transaction_at', 'updated_at'])

                FuelWalletTransaction.objects.create(
                    tenant=request.tenant,
                    wallet=wallet,
                    transaction_type=FuelWalletTransaction.TransactionType.DEBIT,
                    status=FuelWalletTransaction.Status.COMPLETED,
                    amount=tx.net_amount,
                    balance_before=balance_before,
                    balance_after=wallet.balance,
                    description=f'Fuel purchase via card: {tx.transaction_id}',
                    reference_type='card',
                    reference_id=tx.id,
                    fuel_card_transaction=tx,
                    processed_by=request.user,
                    processed_at=timezone.now(),
                )

        return Response({'message': 'Card transaction matched successfully'})


class FuelCardTransactionImport(APIView):
    """POST /api/v1/fleet/fuel/card-transactions/import — Import fuel card transactions from CSV/Excel."""

    permission_classes = [HasTenantMembership]

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can import fuel card transactions.')

        file = request.FILES.get('file')
        if not file:
            raise ValidationError({'file': 'File is required.'})

        import csv
        import io
        from datetime import datetime

        decoded = file.read().decode('utf-8')
        reader = csv.DictReader(io.StringIO(decoded))

        batch_id = uuid.uuid4()
        imported = 0
        errors = []

        for row_num, row in enumerate(reader, start=2):
            try:
                # Expected columns: card_number, card_provider, transaction_id, station_name,
                # fuel_type, quantity_litres, rate_per_litre, net_amount, transaction_datetime, vehicle_registration
                vehicle_reg = row.get('vehicle_registration', '').strip()
                if not vehicle_reg:
                    errors.append(f'Row {row_num}: Missing vehicle registration')
                    continue

                vehicle = FleetVehicle.objects.filter(
                    tenant=request.tenant, normalized_registration=vehicle_reg.upper().replace(' ', '').replace('-', '')
                ).first()

                if not vehicle:
                    errors.append(f'Row {row_num}: Vehicle {vehicle_reg} not found')
                    continue

                # Parse datetime
                tx_datetime = datetime.fromisoformat(row.get('transaction_datetime', '').replace('Z', '+00:00'))

                tx = FleetFuelCardTransaction.objects.create(
                    tenant=request.tenant,
                    vehicle=vehicle,
                    card_number=row.get('card_number', '')[-4:].rjust(4, '*'),  # Masked
                    card_provider=row.get('card_provider', ''),
                    transaction_id=row.get('transaction_id', ''),
                    station_name=row.get('station_name', ''),
                    station_code=row.get('station_code', ''),
                    station_address=row.get('station_address', ''),
                    fuel_type=row.get('fuel_type', 'DIESEL'),
                    quantity_litres=Decimal(str(row.get('quantity_litres', '0'))),
                    rate_per_litre=Decimal(str(row.get('rate_per_litre', '0'))),
                    gross_amount=Decimal(str(row.get('gross_amount', '0'))),
                    discount_amount=Decimal(str(row.get('discount_amount', '0'))),
                    tax_amount=Decimal(str(row.get('tax_amount', '0'))),
                    net_amount=Decimal(str(row.get('net_amount', '0'))),
                    transaction_datetime=tx_datetime,
                    vehicle_odometer_km=Decimal(str(row.get('vehicle_odometer_km', '0')))
                    if row.get('vehicle_odometer_km')
                    else None,
                    vehicle_registration=vehicle_reg,
                    raw_payload=row,
                    imported_batch_id=batch_id,
                )
                imported += 1
            except Exception as e:
                errors.append(f'Row {row_num}: {str(e)}')

        return Response(
            {
                'message': f'Imported {imported} transactions',
                'imported': imported,
                'errors': errors,
                'batch_id': str(batch_id),
            }
        )
