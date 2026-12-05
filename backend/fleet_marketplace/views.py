from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from tenants.models import Branch

from .models import (
    FreightLoad,
    LoadBid,
    LoadContract,
    LoadPayment,
    LoadReview,
    MarketplaceDispute,
    Shipper,
    Transporter,
)
from .serializers import (
    FreightLoadSerializer,
    LoadBidSerializer,
    LoadContractSerializer,
    LoadPaymentSerializer,
    LoadReviewSerializer,
    MarketplaceDisputeSerializer,
    ShipperSerializer,
    TransporterSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# SHIPPERS
# =============================================================================


class ShipperCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        shippers = Shipper.objects.filter(tenant=request.tenant).order_by('-created_at')

        status_filter = request.query_params.get('status')
        if status_filter:
            shippers = shippers.filter(status=status_filter)

        is_verified = request.query_params.get('is_verified')
        if is_verified is not None:
            shippers = shippers.filter(is_verified=is_verified == 'true')

        return Response(ShipperSerializer(shippers, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = ShipperSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class ShipperDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, shipper_id):
        shipper = get_object_or_404(Shipper, tenant=request.tenant, id=shipper_id)
        return Response(ShipperSerializer(shipper).data)

    @transaction.atomic
    def patch(self, request, shipper_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        shipper = get_object_or_404(Shipper.objects.select_for_update(), tenant=request.tenant, id=shipper_id)
        serializer = ShipperSerializer(shipper, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ShipperVerifyView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, shipper_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        shipper = get_object_or_404(Shipper.objects.select_for_update(), tenant=request.tenant, id=shipper_id)

        if action == 'verify':
            shipper.is_verified = True
            shipper.verified_at = timezone.now()
            shipper.verified_by = request.user
            shipper.status = Shipper.Status.VERIFIED
            shipper.save(update_fields=['is_verified', 'verified_at', 'verified_by', 'status', 'updated_at'])

        elif action == 'suspend':
            shipper.status = Shipper.Status.SUSPENDED
            shipper.save(update_fields=['status', 'updated_at'])

        elif action == 'activate':
            shipper.status = Shipper.Status.ACTIVE
            shipper.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(ShipperSerializer(shipper).data)


# =============================================================================
# TRANSPORTERS
# =============================================================================


class TransporterCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        transporters = Transporter.objects.filter(tenant=request.tenant).order_by('-created_at')

        status_filter = request.query_params.get('status')
        if status_filter:
            transporters = transporters.filter(status=status_filter)

        is_verified = request.query_params.get('is_verified')
        if is_verified is not None:
            transporters = transporters.filter(is_verified=is_verified == 'true')

        return Response(TransporterSerializer(transporters, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TransporterSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class TransporterDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, transporter_id):
        transporter = get_object_or_404(Transporter, tenant=request.tenant, id=transporter_id)
        return Response(TransporterSerializer(transporter).data)

    @transaction.atomic
    def patch(self, request, transporter_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        transporter = get_object_or_404(
            Transporter.objects.select_for_update(), tenant=request.tenant, id=transporter_id
        )
        serializer = TransporterSerializer(
            transporter, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class TransporterVerifyView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, transporter_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        transporter = get_object_or_404(
            Transporter.objects.select_for_update(), tenant=request.tenant, id=transporter_id
        )

        if action == 'verify':
            transporter.is_verified = True
            transporter.verified_at = timezone.now()
            transporter.verified_by = request.user
            transporter.status = Transporter.Status.VERIFIED
            transporter.save(update_fields=['is_verified', 'verified_at', 'verified_by', 'status', 'updated_at'])

        elif action == 'suspend':
            transporter.status = Transporter.Status.SUSPENDED
            transporter.save(update_fields=['status', 'updated_at'])

        elif action == 'activate':
            transporter.status = Transporter.Status.ACTIVE
            transporter.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(TransporterSerializer(transporter).data)


# =============================================================================
# FREIGHT LOADS
# =============================================================================


class FreightLoadCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        loads = (
            FreightLoad.objects.filter(tenant=request.tenant)
            .select_related('shipper', 'awarded_transporter', 'awarded_bid')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            loads = loads.filter(status=status_filter)

        shipper_id = request.query_params.get('shipper_id')
        if shipper_id:
            loads = loads.filter(shipper_id=shipper_id)

        required_vehicle_type = request.query_params.get('required_vehicle_type')
        if required_vehicle_type:
            loads = loads.filter(required_vehicle_type=required_vehicle_type)

        origin = request.query_params.get('origin')
        if origin:
            loads = loads.filter(origin__icontains=origin)

        destination = request.query_params.get('destination')
        if destination:
            loads = loads.filter(destination__icontains=destination)

        return Response(FreightLoadSerializer(loads, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = FreightLoadSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class FreightLoadDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, load_id):
        load = get_object_or_404(
            FreightLoad.objects.select_related('shipper', 'awarded_transporter', 'awarded_bid', 'linked_trip'),
            tenant=request.tenant,
            id=load_id,
        )
        return Response(FreightLoadSerializer(load).data)

    @transaction.atomic
    def patch(self, request, load_id):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        load = get_object_or_404(FreightLoad.objects.select_for_update(), tenant=request.tenant, id=load_id)
        serializer = FreightLoadSerializer(load, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, load_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete loads'}, status=403)

        load = get_object_or_404(FreightLoad, tenant=request.tenant, id=load_id)
        if load.status not in [FreightLoad.Status.DRAFT, FreightLoad.Status.CANCELLED]:
            return Response({'error': 'Only draft or cancelled loads can be deleted'}, status=409)

        load.delete()
        return Response(status=204)


class FreightLoadActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, load_id, action):
        if request.membership.role not in {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.DISPATCHER,
        }:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        load = get_object_or_404(FreightLoad.objects.select_for_update(), tenant=request.tenant, id=load_id)

        if action == 'publish':
            if load.status != FreightLoad.Status.DRAFT:
                return Response({'error': 'Only draft loads can be published'}, status=409)
            load.status = FreightLoad.Status.PUBLISHED
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'start_bidding':
            if load.status != FreightLoad.Status.PUBLISHED:
                return Response({'error': 'Only published loads can start bidding'}, status=409)
            load.status = FreightLoad.Status.BIDDING
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'award':
            bid_id = request.data.get('bid_id')
            if not bid_id:
                return Response({'error': 'bid_id required'}, status=400)

            bid = get_object_or_404(LoadBid, tenant=request.tenant, id=bid_id, load=load)
            if bid.status != LoadBid.Status.SUBMITTED:
                return Response({'error': 'Only submitted bids can be awarded'}, status=409)

            load.status = FreightLoad.Status.AWARDED
            load.awarded_transporter = bid.transporter
            load.awarded_bid = bid
            load.awarded_at = timezone.now()
            load.save(update_fields=['status', 'awarded_transporter', 'awarded_bid', 'awarded_at', 'updated_at'])

            # Update bid status
            bid.status = LoadBid.Status.ACCEPTED
            bid.responded_at = timezone.now()
            bid.responded_by = request.user
            bid.save(update_fields=['status', 'responded_at', 'responded_by', 'updated_at'])

            # Create contract
            LoadContract.objects.create(
                tenant=request.tenant,
                contract_number=f'LC-{timezone.now().year}-{LoadContract.objects.filter(tenant=request.tenant).count() + 1:05d}',
                load=load,
                shipper=load.shipper,
                transporter=bid.transporter,
                bid=bid,
                agreed_freight=bid.bid_amount,
                payment_terms_days=bid.payment_terms_days or 30,
                advance_percentage=bid.advance_percentage,
                advance_amount=bid.advance_amount,
                created_by=request.user,
            )

        elif action == 'confirm':
            if load.status != FreightLoad.Status.AWARDED:
                return Response({'error': 'Only awarded loads can be confirmed'}, status=409)
            load.status = FreightLoad.Status.CONFIRMED
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'start_transit':
            if load.status != FreightLoad.Status.CONFIRMED:
                return Response({'error': 'Only confirmed loads can start transit'}, status=409)
            load.status = FreightLoad.Status.IN_TRANSIT
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'deliver':
            if load.status != FreightLoad.Status.IN_TRANSIT:
                return Response({'error': 'Only in-transit loads can be delivered'}, status=409)
            load.status = FreightLoad.Status.DELIVERED
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'complete':
            if load.status != FreightLoad.Status.DELIVERED:
                return Response({'error': 'Only delivered loads can be completed'}, status=409)
            load.status = FreightLoad.Status.COMPLETED
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'cancel':
            if load.status in [FreightLoad.Status.COMPLETED, FreightLoad.Status.CANCELLED]:
                return Response({'error': 'Cannot cancel completed or already cancelled load'}, status=409)
            load.status = FreightLoad.Status.CANCELLED
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'expire':
            if load.status not in [FreightLoad.Status.PUBLISHED, FreightLoad.Status.BIDDING]:
                return Response({'error': 'Only published or bidding loads can be expired'}, status=409)
            load.status = FreightLoad.Status.EXPIRED
            load.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        load.save(update_fields=['status', 'updated_at'])
        return Response(FreightLoadSerializer(load).data)


# =============================================================================
# LOAD BIDS
# =============================================================================


class LoadBidView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, load_id):
        bids = (
            LoadBid.objects.filter(tenant=request.tenant, load_id=load_id)
            .select_related('transporter')
            .order_by('bid_amount')
        )
        return Response(LoadBidSerializer(bids, many=True).data)

    @transaction.atomic
    def post(self, request, load_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        load = get_object_or_404(FreightLoad, tenant=request.tenant, id=load_id)
        if load.status not in [FreightLoad.Status.PUBLISHED, FreightLoad.Status.BIDDING]:
            return Response({'error': 'Load is not open for bidding'}, status=409)

        serializer = LoadBidSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, load=load)
        load.bid_count += 1
        load.save(update_fields=['bid_count', 'updated_at'])
        return Response(serializer.data, status=201)


class LoadBidActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, load_id, bid_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        bid = get_object_or_404(LoadBid.objects.select_for_update(), tenant=request.tenant, load_id=load_id, id=bid_id)

        if action == 'withdraw':
            if bid.status != LoadBid.Status.SUBMITTED:
                return Response({'error': 'Only submitted bids can be withdrawn'}, status=409)
            bid.status = LoadBid.Status.WITHDRAWN
            bid.save(update_fields=['status', 'updated_at'])

        elif action == 'reject':
            if bid.status != LoadBid.Status.SUBMITTED:
                return Response({'error': 'Only submitted bids can be rejected'}, status=409)
            bid.status = LoadBid.Status.REJECTED
            bid.responded_at = timezone.now()
            bid.responded_by = request.user
            bid.response_notes = request.data.get('notes', '')
            bid.save(update_fields=['status', 'responded_at', 'responded_by', 'response_notes', 'updated_at'])

        elif action == 'counter':
            if bid.status != LoadBid.Status.SUBMITTED:
                return Response({'error': 'Only submitted bids can be countered'}, status=409)
            bid.counter_amount = request.data.get('counter_amount')
            bid.counter_notes = request.data.get('counter_notes', '')
            bid.counter_at = timezone.now()
            bid.counter_by = request.user
            bid.status = LoadBid.Status.COUNTERED
            bid.save(
                update_fields=['counter_amount', 'counter_notes', 'counter_at', 'counter_by', 'status', 'updated_at']
            )

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(LoadBidSerializer(bid).data)


# =============================================================================
# LOAD CONTRACTS
# =============================================================================


class LoadContractView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        contracts = (
            LoadContract.objects.filter(tenant=request.tenant)
            .select_related('load', 'shipper', 'transporter', 'bid')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            contracts = contracts.filter(status=status_filter)

        return Response(LoadContractSerializer(contracts, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = LoadContractSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class LoadContractDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, contract_id):
        contract = get_object_or_404(
            LoadContract.objects.select_related('load', 'shipper', 'transporter', 'bid'),
            tenant=request.tenant,
            id=contract_id,
        )
        return Response(LoadContractSerializer(contract).data)

    @transaction.atomic
    def patch(self, request, contract_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        contract = get_object_or_404(LoadContract.objects.select_for_update(), tenant=request.tenant, id=contract_id)
        serializer = LoadContractSerializer(
            contract, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class LoadContractActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, contract_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        contract = get_object_or_404(LoadContract.objects.select_for_update(), tenant=request.tenant, id=contract_id)

        if action == 'activate':
            if contract.status != LoadContract.Status.DRAFT:
                return Response({'error': 'Only draft contracts can be activated'}, status=409)
            contract.status = LoadContract.Status.ACTIVE
            contract.activated_at = timezone.now()
            contract.save(update_fields=['status', 'activated_at', 'updated_at'])

        elif action == 'complete':
            if contract.status != LoadContract.Status.ACTIVE:
                return Response({'error': 'Only active contracts can be completed'}, status=409)
            contract.status = LoadContract.Status.COMPLETED
            contract.completed_at = timezone.now()
            contract.save(update_fields=['status', 'completed_at', 'updated_at'])

            # Update load status
            load = contract.load
            load.status = FreightLoad.Status.COMPLETED
            load.save(update_fields=['status', 'updated_at'])

        elif action == 'dispute':
            contract.status = LoadContract.Status.DISPUTED
            contract.dispute_notes = request.data.get('notes', '')
            contract.save(update_fields=['status', 'dispute_notes', 'updated_at'])

        elif action == 'terminate':
            if contract.status in [LoadContract.Status.COMPLETED, LoadContract.Status.TERMINATED]:
                return Response({'error': 'Cannot terminate completed or already terminated contract'}, status=409)
            contract.status = LoadContract.Status.TERMINATED
            contract.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        contract.save(update_fields=['status', 'updated_at'])
        return Response(LoadContractSerializer(contract).data)


# =============================================================================
# LOAD PAYMENTS
# =============================================================================


class LoadPaymentView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        payments = (
            LoadPayment.objects.filter(tenant=request.tenant)
            .select_related('contract', 'load', 'triggered_by', 'released_by')
            .order_by('-created_at')
        )

        contract_id = request.query_params.get('contract_id')
        if contract_id:
            payments = payments.filter(contract_id=contract_id)

        status_filter = request.query_params.get('status')
        if status_filter:
            payments = payments.filter(status=status_filter)

        return Response(LoadPaymentSerializer(payments, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = LoadPaymentSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, triggered_by=request.user)
        return Response(serializer.data, status=201)


class LoadPaymentActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, payment_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        payment = get_object_or_404(LoadPayment.objects.select_for_update(), tenant=request.tenant, id=payment_id)

        if action == 'hold_escrow':
            payment.held_in_escrow = True
            payment.save(update_fields=['held_in_escrow', 'updated_at'])

        elif action == 'release':
            if payment.status not in [
                LoadPayment.Status.HELD,
                LoadPayment.Status.PENDING,
                LoadPayment.Status.PROCESSING,
            ]:
                return Response({'error': 'Payment cannot be released in current state'}, status=409)
            payment.status = LoadPayment.Status.RELEASED
            payment.held_in_escrow = False
            payment.escrow_released_at = timezone.now()
            payment.escrow_released_by = request.user
            payment.save(
                update_fields=['status', 'held_in_escrow', 'escrow_released_at', 'escrow_released_by', 'updated_at']
            )

        elif action == 'refund':
            if payment.status not in [LoadPayment.Status.RELEASED, LoadPayment.Status.PENDING]:
                return Response({'error': 'Payment cannot be refunded in current state'}, status=409)
            payment.status = LoadPayment.Status.REFUNDED
            payment.released_at = timezone.now()
            payment.released_by = request.user
            payment.save(update_fields=['status', 'released_at', 'released_by', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(LoadPaymentSerializer(payment).data)


# =============================================================================
# LOAD REVIEWS
# =============================================================================


class LoadReviewView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        reviews = (
            LoadReview.objects.filter(tenant=request.tenant).select_related('load', 'contract').order_by('-created_at')
        )

        load_id = request.query_params.get('load_id')
        if load_id:
            reviews = reviews.filter(load_id=load_id)

        return Response(LoadReviewSerializer(reviews, many=True).data)

    @transaction.atomic
    def post(self, request, load_id):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        load = get_object_or_404(FreightLoad, tenant=request.tenant, id=load_id)
        contract = LoadContract.objects.filter(tenant=request.tenant, load=load).first()
        if not contract:
            return Response({'error': 'Load has no contract'}, status=409)

        serializer = LoadReviewSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, load=load, contract=contract)
        return Response(serializer.data, status=201)


# =============================================================================
# MARKETPLACE DISPUTES
# =============================================================================


class MarketplaceDisputeView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        disputes = (
            MarketplaceDispute.objects.filter(tenant=request.tenant)
            .select_related('load', 'contract', 'raised_by', 'assigned_mediator', 'resolved_by')
            .order_by('-created_at')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            disputes = disputes.filter(status=status_filter)

        load_id = request.query_params.get('load_id')
        if load_id:
            disputes = disputes.filter(load_id=load_id)

        return Response(MarketplaceDisputeSerializer(disputes, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = MarketplaceDisputeSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, raised_by=request.user)
        return Response(serializer.data, status=201)


class MarketplaceDisputeActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, dispute_id, action):
        if request.membership.role not in {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        dispute = get_object_or_404(
            MarketplaceDispute.objects.select_for_update(), tenant=request.tenant, id=dispute_id
        )

        if action == 'review':
            if dispute.status != MarketplaceDispute.Status.OPEN:
                return Response({'error': 'Only open disputes can be reviewed'}, status=409)
            dispute.status = MarketplaceDispute.Status.UNDER_REVIEW
            dispute.assigned_mediator = request.user
            dispute.save(update_fields=['status', 'assigned_mediator', 'updated_at'])

        elif action == 'mediate':
            if dispute.status not in [MarketplaceDispute.Status.OPEN, MarketplaceDispute.Status.UNDER_REVIEW]:
                return Response({'error': 'Dispute cannot be mediated in current state'}, status=409)
            dispute.status = MarketplaceDispute.Status.MEDIATION
            dispute.save(update_fields=['status', 'updated_at'])

        elif action == 'resolve':
            if dispute.status not in [
                MarketplaceDispute.Status.OPEN,
                MarketplaceDispute.Status.UNDER_REVIEW,
                MarketplaceDispute.Status.MEDIATION,
            ]:
                return Response({'error': 'Dispute cannot be resolved in current state'}, status=409)
            dispute.status = MarketplaceDispute.Status.RESOLVED
            dispute.resolution = request.data.get('resolution')
            dispute.resolution_amount = request.data.get('resolution_amount')
            dispute.resolution_notes = request.data.get('notes', '')
            dispute.resolved_at = timezone.now()
            dispute.resolved_by = request.user
            dispute.save(
                update_fields=[
                    'status',
                    'resolution',
                    'resolution_amount',
                    'resolution_notes',
                    'resolved_at',
                    'resolved_by',
                    'updated_at',
                ]
            )

        elif action == 'escalate':
            dispute.status = MarketplaceDispute.Status.ESCALATED
            dispute.save(update_fields=['status', 'updated_at'])

        elif action == 'dismiss':
            if dispute.status not in [MarketplaceDispute.Status.OPEN, MarketplaceDispute.Status.UNDER_REVIEW]:
                return Response({'error': 'Only open or under review disputes can be dismissed'}, status=409)
            dispute.status = MarketplaceDispute.Status.CLOSED
            dispute.resolution = MarketplaceDispute.Resolution.DISMISSED
            dispute.resolved_at = timezone.now()
            dispute.resolved_by = request.user
            dispute.save(update_fields=['status', 'resolution', 'resolved_at', 'resolved_by', 'updated_at'])

        elif action == 'settle':
            dispute.status = MarketplaceDispute.Status.CLOSED
            dispute.resolution = MarketplaceDispute.Resolution.SETTLED
            dispute.resolution_amount = request.data.get('resolution_amount')
            dispute.resolution_notes = request.data.get('notes', '')
            dispute.resolved_at = timezone.now()
            dispute.resolved_by = request.user
            dispute.save(
                update_fields=[
                    'status',
                    'resolution',
                    'resolution_amount',
                    'resolution_notes',
                    'resolved_at',
                    'resolved_by',
                    'updated_at',
                ]
            )

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(MarketplaceDisputeSerializer(dispute).data)


class MarketplaceDashboardView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate marketplace analytics"""
        total_shippers = Shipper.objects.filter(tenant=request.tenant).count()
        active_shippers = Shipper.objects.filter(
            tenant=request.tenant, status=Shipper.Status.ACTIVE, is_verified=True
        ).count()

        total_transporters = Transporter.objects.filter(tenant=request.tenant).count()
        active_transporters = Transporter.objects.filter(
            tenant=request.tenant, status=Transporter.Status.ACTIVE, is_verified=True
        ).count()

        total_loads = FreightLoad.objects.filter(tenant=request.tenant).count()
        published_loads = FreightLoad.objects.filter(tenant=request.tenant, status=FreightLoad.Status.PUBLISHED).count()
        bidding_loads = FreightLoad.objects.filter(tenant=request.tenant, status=FreightLoad.Status.BIDDING).count()
        awarded_loads = FreightLoad.objects.filter(tenant=request.tenant, status=FreightLoad.Status.AWARDED).count()
        in_transit_loads = FreightLoad.objects.filter(
            tenant=request.tenant, status=FreightLoad.Status.IN_TRANSIT
        ).count()
        completed_loads = FreightLoad.objects.filter(tenant=request.tenant, status=FreightLoad.Status.COMPLETED).count()

        total_bids = LoadBid.objects.filter(tenant=request.tenant).count()
        accepted_bids = LoadBid.objects.filter(tenant=request.tenant, status=LoadBid.Status.ACCEPTED).count()

        active_contracts = LoadContract.objects.filter(tenant=request.tenant, status=LoadContract.Status.ACTIVE).count()

        pending_payments = LoadPayment.objects.filter(tenant=request.tenant, status=LoadPayment.Status.PENDING).count()
        held_escrow = LoadPayment.objects.filter(tenant=request.tenant, held_in_escrow=True).count()

        open_disputes = MarketplaceDispute.objects.filter(
            tenant=request.tenant, status=MarketplaceDispute.Status.OPEN
        ).count()

        return Response(
            {
                'shippers': {'total': total_shippers, 'active_verified': active_shippers},
                'transporters': {'total': total_transporters, 'active_verified': active_transporters},
                'loads': {
                    'total': total_loads,
                    'published': published_loads,
                    'bidding': bidding_loads,
                    'awarded': awarded_loads,
                    'in_transit': in_transit_loads,
                    'completed': completed_loads,
                },
                'bids': {'total': total_bids, 'accepted': accepted_bids},
                'contracts': {'active': active_contracts},
                'payments': {'pending': pending_payments, 'held_in_escrow': held_escrow},
                'disputes': {'open': open_disputes},
            }
        )
