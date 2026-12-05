from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from tenants.models import Branch

from .models import (
    FleetFASTagTransaction,
    FleetFuelBudget,
    FleetFuelCardTransaction,
    FleetTollTransaction,
    FuelIndentRequest,
    FuelWallet,
    FuelWalletTransaction,
)
from .serializers import (
    FleetFASTagTransactionSerializer,
    FleetFuelBudgetSerializer,
    FleetFuelCardTransactionSerializer,
    FleetTollTransactionSerializer,
    FuelIndentRequestSerializer,
    FuelWalletSerializer,
    FuelWalletTransactionSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# TOLL TRANSACTIONS
# =============================================================================


class TollTransactionView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        transactions = (
            FleetTollTransaction.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'trip', 'expense_line')
            .order_by('-transaction_time')
        )

        match_status = request.query_params.get('match_status')
        if match_status:
            transactions = transactions.filter(match_status=match_status)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            transactions = transactions.filter(vehicle_id=vehicle_id)

        return Response(FleetTollTransactionSerializer(transactions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetTollTransactionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TollTransactionActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, transaction_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        tx = get_object_or_404(
            FleetTollTransaction.objects.select_for_update(), tenant=request.tenant, id=transaction_id
        )

        if action == 'match':
            trip_id = request.data.get('trip_id')
            if trip_id:
                from fleet_trips.models import FleetTrip

                trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)
                tx.trip = trip
                tx.match_status = FleetTollTransaction.MatchStatus.MATCHED
            else:
                tx.match_status = FleetTollTransaction.MatchStatus.MATCHED
            tx.save(update_fields=['match_status', 'trip', 'updated_at'])

        elif action == 'unmatch':
            tx.match_status = FleetTollTransaction.MatchStatus.UNMATCHED
            tx.trip = None
            tx.save(update_fields=['match_status', 'trip', 'updated_at'])

        elif action == 'ignore':
            tx.match_status = FleetTollTransaction.MatchStatus.IGNORED
            tx.save(update_fields=['match_status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FleetTollTransactionSerializer(tx).data)


# =============================================================================
# FUEL BUDGETS
# =============================================================================


class FuelBudgetView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        budgets = (
            FleetFuelBudget.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'updated_by')
            .order_by('-updated_at')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            budgets = budgets.filter(vehicle_id=vehicle_id)

        return Response(FleetFuelBudgetSerializer(budgets, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetFuelBudgetSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class FuelBudgetDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, vehicle_id):
        budget = get_object_or_404(
            FleetFuelBudget.objects.select_related('vehicle', 'updated_by'),
            tenant=request.tenant,
            vehicle_id=vehicle_id,
        )
        return Response(FleetFuelBudgetSerializer(budget).data)

    @transaction.atomic
    def patch(self, request, vehicle_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        budget = get_object_or_404(
            FleetFuelBudget.objects.select_for_update(), tenant=request.tenant, vehicle_id=vehicle_id
        )
        serializer = FleetFuelBudgetSerializer(
            budget, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, updated_by=request.user)
        return Response(serializer.data)


# =============================================================================
# FUEL INDENT REQUESTS
# =============================================================================


class FuelIndentRequestView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        indents = (
            FuelIndentRequest.objects.filter(tenant=request.tenant)
            .select_related(
                'vehicle', 'driver', 'trip', 'requested_by', 'approved_by', 'fulfilled_by', 'receipt_document'
            )
            .order_by('-requested_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            indents = indents.filter(status=status_filter)

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            indents = indents.filter(vehicle_id=vehicle_id)

        driver_id = request.query_params.get('driver_id')
        if driver_id:
            indents = indents.filter(driver_id=driver_id)

        return Response(FuelIndentRequestSerializer(indents, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FuelIndentRequestSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, requested_by=request.user)
        return Response(serializer.data, status=201)


class FuelIndentRequestDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, indent_id):
        indent = get_object_or_404(
            FuelIndentRequest.objects.select_related(
                'vehicle', 'driver', 'trip', 'requested_by', 'approved_by', 'fulfilled_by', 'receipt_document'
            ),
            tenant=request.tenant,
            id=indent_id,
        )
        return Response(FuelIndentRequestSerializer(indent).data)

    @transaction.atomic
    def patch(self, request, indent_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        indent = get_object_or_404(FuelIndentRequest.objects.select_for_update(), tenant=request.tenant, id=indent_id)
        serializer = FuelIndentRequestSerializer(
            indent, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class FuelIndentActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, indent_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        indent = get_object_or_404(FuelIndentRequest.objects.select_for_update(), tenant=request.tenant, id=indent_id)

        if action == 'approve':
            if indent.status != FuelIndentRequest.Status.PENDING:
                return Response({'error': 'Only pending indents can be approved'}, status=409)
            indent.status = FuelIndentRequest.Status.APPROVED
            indent.approved_by = request.user
            indent.approved_at = timezone.now()
            indent.approved_quantity_litres = request.data.get('approved_quantity_litres')
            indent.approved_amount = request.data.get('approved_amount')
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

        elif action == 'reject':
            if indent.status != FuelIndentRequest.Status.PENDING:
                return Response({'error': 'Only pending indents can be rejected'}, status=409)
            indent.status = FuelIndentRequest.Status.REJECTED
            indent.rejection_reason = request.data.get('reason', '')
            indent.save(update_fields=['status', 'rejection_reason', 'updated_at'])

        elif action == 'fulfill':
            if indent.status != FuelIndentRequest.Status.APPROVED:
                return Response({'error': 'Only approved indents can be fulfilled'}, status=409)
            indent.status = FuelIndentRequest.Status.FULFILLED
            indent.fulfilled_at = timezone.now()
            indent.fulfilled_by = request.user
            indent.actual_quantity_litres = request.data.get('actual_quantity_litres')
            indent.actual_amount = request.data.get('actual_amount')
            indent.station_name = request.data.get('station_name', '')
            indent.station_receipt_number = request.data.get('station_receipt_number', '')
            indent.receipt_document_id = request.data.get('receipt_document_id')
            indent.save(
                update_fields=[
                    'status',
                    'fulfilled_at',
                    'fulfilled_by',
                    'actual_quantity_litres',
                    'actual_amount',
                    'station_name',
                    'station_receipt_number',
                    'receipt_document_id',
                    'updated_at',
                ]
            )

        elif action == 'cancel':
            if indent.status in [FuelIndentRequest.Status.FULFILLED, FuelIndentRequest.Status.CANCELLED]:
                return Response({'error': 'Cannot cancel fulfilled or already cancelled indent'}, status=409)
            indent.status = FuelIndentRequest.Status.CANCELLED
            indent.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FuelIndentRequestSerializer(indent).data)


# =============================================================================
# FUEL WALLETS
# =============================================================================


class FuelWalletView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        wallets = (
            FuelWallet.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'driver', 'created_by')
            .order_by('-created_at')
        )

        wallet_type = request.query_params.get('wallet_type')
        if wallet_type:
            wallets = wallets.filter(wallet_type=wallet_type)

        is_active = request.query_params.get('is_active')
        if is_active is not None:
            wallets = wallets.filter(is_active=is_active == 'true')

        return Response(FuelWalletSerializer(wallets, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FuelWalletSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class FuelWalletDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, wallet_id):
        wallet = get_object_or_404(
            FuelWallet.objects.select_related('vehicle', 'driver', 'created_by'), tenant=request.tenant, id=wallet_id
        )
        return Response(FuelWalletSerializer(wallet).data)

    @transaction.atomic
    def patch(self, request, wallet_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        wallet = get_object_or_404(FuelWallet.objects.select_for_update(), tenant=request.tenant, id=wallet_id)
        serializer = FuelWalletSerializer(wallet, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class FuelWalletTransactionView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        transactions = (
            FuelWalletTransaction.objects.filter(tenant=request.tenant)
            .select_related('wallet', 'fuel_card_transaction', 'processed_by')
            .order_by('-created_at')
        )

        wallet_id = request.query_params.get('wallet_id')
        if wallet_id:
            transactions = transactions.filter(wallet_id=wallet_id)

        tx_type = request.query_params.get('transaction_type')
        if tx_type:
            transactions = transactions.filter(transaction_type=tx_type)

        return Response(FuelWalletTransactionSerializer(transactions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FuelWalletTransactionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)

        # Calculate balance before/after
        wallet = get_object_or_404(FuelWallet, tenant=request.tenant, id=serializer.validated_data['wallet_id'])
        balance_before = wallet.balance

        if serializer.validated_data['transaction_type'] == FuelWalletTransaction.TransactionType.CREDIT:
            balance_after = balance_before + serializer.validated_data['amount']
        elif serializer.validated_data['transaction_type'] == FuelWalletTransaction.TransactionType.DEBIT:
            balance_after = balance_before - serializer.validated_data['amount']
        else:
            balance_after = balance_before + serializer.validated_data['amount']

        if balance_after < 0:
            return Response({'error': 'Insufficient wallet balance'}, status=409)

        wallet.balance = balance_after
        wallet.last_transaction_at = timezone.now()
        wallet.save(update_fields=['balance', 'last_transaction_at', 'updated_at'])

        serializer.save(
            tenant=request.tenant,
            wallet=wallet,
            balance_before=balance_before,
            balance_after=balance_after,
            processed_by=request.user,
            processed_at=timezone.now(),
        )
        return Response(serializer.data, status=201)


# =============================================================================
# FUEL CARD TRANSACTIONS
# =============================================================================


class FuelCardTransactionView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        transactions = (
            FleetFuelCardTransaction.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'driver', 'indent', 'matched_by')
            .order_by('-transaction_datetime')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            transactions = transactions.filter(vehicle_id=vehicle_id)

        match_status = request.query_params.get('match_status')
        if match_status:
            transactions = transactions.filter(match_status=match_status)

        card_provider = request.query_params.get('card_provider')
        if card_provider:
            transactions = transactions.filter(card_provider=card_provider)

        return Response(FleetFuelCardTransactionSerializer(transactions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetFuelCardTransactionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class FuelCardTransactionActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, transaction_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        tx = get_object_or_404(
            FleetFuelCardTransaction.objects.select_for_update(), tenant=request.tenant, id=transaction_id
        )

        if action == 'match':
            indent_id = request.data.get('indent_id')
            if indent_id:
                indent = get_object_or_404(FuelIndentRequest, tenant=request.tenant, id=indent_id)
                tx.indent = indent
                tx.match_status = FleetFuelCardTransaction.MatchStatus.MATCHED
                tx.matched_at = timezone.now()
                tx.matched_by = request.user
                tx.save(update_fields=['indent_id', 'match_status', 'matched_at', 'matched_by', 'updated_at'])

        elif action == 'unmatch':
            tx.match_status = FleetFuelCardTransaction.MatchStatus.UNMATCHED
            tx.indent = None
            tx.save(update_fields=['indent_id', 'match_status', 'updated_at'])

        elif action == 'dispute':
            tx.match_status = FleetFuelCardTransaction.MatchStatus.DISPUTED
            tx.save(update_fields=['match_status', 'updated_at'])

        elif action == 'ignore':
            tx.match_status = FleetFuelCardTransaction.MatchStatus.IGNORED
            tx.save(update_fields=['match_status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FleetFuelCardTransactionSerializer(tx).data)


# =============================================================================
# FASTAG TRANSACTIONS
# =============================================================================


class FASTagTransactionView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        transactions = (
            FleetFASTagTransaction.objects.filter(tenant=request.tenant)
            .select_related('vehicle', 'trip', 'expense_line')
            .order_by('-transaction_datetime')
        )

        vehicle_id = request.query_params.get('vehicle_id')
        if vehicle_id:
            transactions = transactions.filter(vehicle_id=vehicle_id)

        match_status = request.query_params.get('match_status')
        if match_status:
            transactions = transactions.filter(match_status=match_status)

        return Response(FleetFASTagTransactionSerializer(transactions, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FleetFASTagTransactionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class FASTagTransactionActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, transaction_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        tx = get_object_or_404(
            FleetFASTagTransaction.objects.select_for_update(), tenant=request.tenant, id=transaction_id
        )

        if action == 'match':
            trip_id = request.data.get('trip_id')
            if trip_id:
                from fleet_trips.models import FleetTrip

                trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)
                tx.trip = trip
                tx.match_status = FleetFASTagTransaction.MatchStatus.MATCHED
            else:
                tx.match_status = FleetFASTagTransaction.MatchStatus.MATCHED
            tx.save(update_fields=['match_status', 'trip', 'updated_at'])

        elif action == 'unmatch':
            tx.match_status = FleetFASTagTransaction.MatchStatus.UNMATCHED
            tx.trip = None
            tx.save(update_fields=['match_status', 'trip', 'updated_at'])

        elif action == 'ignore':
            tx.match_status = FleetFASTagTransaction.MatchStatus.IGNORED
            tx.save(update_fields=['match_status', 'updated_at'])

        elif action == 'dispute':
            tx.match_status = FleetFASTagTransaction.MatchStatus.DISPUTED
            tx.save(update_fields=['match_status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(FleetFASTagTransactionSerializer(tx).data)


class FuelAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate fuel analytics"""
        from fleet_vehicles.models import FleetVehicle

        total_vehicles = FleetVehicle.objects.filter(tenant=request.tenant).count()

        # Budgets
        budgets_with_budget = (
            FleetFuelBudget.objects.filter(tenant=request.tenant).exclude(monthly_budget__isnull=True).count()
        )

        # Indents
        pending_indents = FuelIndentRequest.objects.filter(
            tenant=request.tenant, status=FuelIndentRequest.Status.PENDING
        ).count()
        approved_indents = FuelIndentRequest.objects.filter(
            tenant=request.tenant, status=FuelIndentRequest.Status.APPROVED
        ).count()
        fulfilled_indents = FuelIndentRequest.objects.filter(
            tenant=request.tenant, status=FuelIndentRequest.Status.FULFILLED
        ).count()

        # Wallets
        total_wallets = FuelWallet.objects.filter(tenant=request.tenant, is_active=True).count()
        wallet_balance_total = FuelWallet.objects.filter(tenant=request.tenant, is_active=True).aggregate(
            total=Sum('balance')
        )['total'] or Decimal('0.00')

        # Fuel card transactions
        unmatched_card = FleetFuelCardTransaction.objects.filter(
            tenant=request.tenant, match_status=FleetFuelCardTransaction.MatchStatus.UNMATCHED
        ).count()
        matched_card = FleetFuelCardTransaction.objects.filter(
            tenant=request.tenant, match_status=FleetFuelCardTransaction.MatchStatus.MATCHED
        ).count()

        # FASTag
        unmatched_fastag = FleetFASTagTransaction.objects.filter(
            tenant=request.tenant, match_status=FleetFASTagTransaction.MatchStatus.UNMATCHED
        ).count()
        matched_fastag = FleetFASTagTransaction.objects.filter(
            tenant=request.tenant, match_status=FleetFASTagTransaction.MatchStatus.MATCHED
        ).count()

        # Monthly fuel spend
        month_start = date.today().replace(day=1)
        monthly_spend = FleetFuelCardTransaction.objects.filter(
            tenant=request.tenant, transaction_datetime__gte=month_start
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')

        return Response(
            {
                'total_vehicles': total_vehicles,
                'vehicles_with_budget': budgets_with_budget,
                'indents': {
                    'pending': pending_indents,
                    'approved': approved_indents,
                    'fulfilled': fulfilled_indents,
                },
                'wallets': {
                    'active_wallets': total_wallets,
                    'total_balance': str(wallet_balance_total),
                },
                'fuel_card_transactions': {
                    'matched': matched_card,
                    'unmatched': unmatched_card,
                },
                'fastag_transactions': {
                    'matched': matched_fastag,
                    'unmatched': unmatched_fastag,
                },
                'monthly_fuel_spend': str(monthly_spend),
            }
        )
