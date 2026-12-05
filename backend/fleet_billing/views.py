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
from config.branch_scope import scope_to_selected_branch
from documents.models import Document
from fleet_trips.models import FleetTrip
from tenants.models import Branch

from .models import (
    CustomerBillingContract,
    CustomerServiceRate,
    LorryReceipt,
    LorryReceiptTemplate,
    TransportCollection,
    TransportCreditNote,
    TransportInvoice,
    TransportOrder,
    TripBillableService,
    TripCostCenter,
    TripDeliveryProof,
    TripExpenseLine,
    TripProfitabilitySummary,
    TripRevenueLine,
)
from .serializers import (
    CustomerBillingContractSerializer,
    CustomerServiceRateSerializer,
    LorryReceiptSerializer,
    LorryReceiptTemplateSerializer,
    TransportCollectionSerializer,
    TransportCreditNoteSerializer,
    TransportInvoiceSerializer,
    TransportOrderSerializer,
    TripBillableServiceSerializer,
    TripCostCenterSerializer,
    TripDeliveryProofSerializer,
    TripExpenseLineSerializer,
    TripProfitabilitySummarySerializer,
    TripRevenueLineSerializer,
)

EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.APPROVER, Membership.Role.FINANCE}
REVIEW_ROLES = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}


def audit(request, action, obj, meta=None):
    pass


def default_branch_for(tenant):
    return Branch.objects.filter(tenant=tenant, is_active=True).first()


# =============================================================================
# TRANSPORT ORDERS
# =============================================================================


class TransportOrderCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        orders = scope_to_selected_branch(TransportOrder.objects.filter(tenant=request.tenant), request)
        orders = orders.select_related('customer', 'branch').order_by('-created_at')

        status_filter = request.query_params.get('status')
        if status_filter:
            orders = orders.filter(status=status_filter)

        customer_id = request.query_params.get('customer_id')
        if customer_id:
            orders = orders.filter(customer_id=customer_id)

        return Response(TransportOrderSerializer(orders, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TransportOrderSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class TransportOrderDetail(APIView):
    permission_classes = [HasTenantMembership]

    def orders(self, request):
        return scope_to_selected_branch(TransportOrder.objects.filter(tenant=request.tenant), request)

    def get(self, request, order_id):
        order = get_object_or_404(self.orders(request).select_related('customer', 'branch'), id=order_id)
        return Response(TransportOrderSerializer(order).data)

    @transaction.atomic
    def patch(self, request, order_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        order = get_object_or_404(self.orders(request).select_for_update(), id=order_id)
        if order.quotation_id:
            return Response({'error': 'Manage this quotation order through the transport workflow.'}, status=409)
        serializer = TransportOrderSerializer(
            order, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, order_id):
        if request.membership.role != Membership.Role.OWNER:
            return Response({'error': 'Only workspace owner can delete orders'}, status=403)

        order = get_object_or_404(self.orders(request).select_for_update(), id=order_id)
        if order.quotation_id:
            return Response({'error': 'This order is linked to an accepted quotation.'}, status=409)
        if order.status != TransportOrder.Status.OPEN:
            return Response({'error': 'Only open orders can be deleted'}, status=409)

        order.delete()
        return Response(status=204)


# =============================================================================
# LORRY RECEIPTS
# =============================================================================


class LorryReceiptCollection(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        receipts = (
            LorryReceipt.objects.filter(tenant=request.tenant)
            .select_related('order', 'branch', 'trip', 'cancelled_by')
            .order_by('-lr_date')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            receipts = receipts.filter(status=status_filter)

        branch_id = request.query_params.get('branch_id')
        if branch_id:
            receipts = receipts.filter(branch_id=branch_id)

        return Response(LorryReceiptSerializer(receipts, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = LorryReceiptSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class LorryReceiptDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, lr_id):
        lr = get_object_or_404(
            LorryReceipt.objects.select_related('order', 'branch', 'trip', 'parent_lr', 'cancelled_by'),
            tenant=request.tenant,
            id=lr_id,
        )
        return Response(LorryReceiptSerializer(lr).data)

    @transaction.atomic
    def patch(self, request, lr_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        lr = get_object_or_404(LorryReceipt.objects.select_for_update(), tenant=request.tenant, id=lr_id)
        serializer = LorryReceiptSerializer(lr, data=request.data, partial=True, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        lr = serializer.save()
        return Response(LorryReceiptSerializer(lr).data)


class LorryReceiptActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, lr_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        lr = get_object_or_404(LorryReceipt.objects.select_for_update(), tenant=request.tenant, id=lr_id)

        if action == 'issue':
            if lr.status != LorryReceipt.Status.DRAFT:
                return Response({'error': 'Only draft LRs can be issued'}, status=409)
            lr.status = LorryReceipt.Status.ISSUED
            lr.save(update_fields=['status', 'updated_at'])

        elif action == 'cancel':
            if lr.status in [LorryReceipt.Status.CANCELLED, LorryReceipt.Status.ISSUED]:
                return Response({'error': 'Issued or cancelled LRs cannot be cancelled'}, status=409)
            lr.status = LorryReceipt.Status.CANCELLED
            lr.cancellation_reason = request.data.get('reason', '')
            lr.cancelled_at = timezone.now()
            lr.cancelled_by = request.user
            lr.save(update_fields=['status', 'cancellation_reason', 'cancelled_at', 'cancelled_by', 'updated_at'])

        elif action == 'amend':
            if lr.status != LorryReceipt.Status.ISSUED:
                return Response({'error': 'Only issued LRs can be amended'}, status=409)

            # Create new amended LR
            new_lr = LorryReceipt.objects.create(
                tenant=lr.tenant,
                branch=lr.branch,
                lr_number=lr.lr_number,
                lr_number_prefix=lr.lr_number_prefix,
                lr_date=lr.lr_date,
                order=lr.order,
                trip=lr.trip,
                customer_name=lr.customer_name,
                origin=lr.origin,
                destination=lr.destination,
                trip_number=lr.trip_number,
                vehicle_registration=lr.vehicle_registration,
                driver_name=lr.driver_name,
                driver_license=lr.driver_license,
                driver_phone=lr.driver_phone,
                consignor_name=lr.consignor_name,
                consignor_gstin=lr.consignor_gstin,
                consignor_pan=lr.consignor_pan,
                consignor_address=lr.consignor_address,
                consignor_city=lr.consignor_city,
                consignor_state=lr.consignor_state,
                consignor_pincode=lr.consignor_pincode,
                consignor_contact_name=lr.consignor_contact_name,
                consignor_phone=lr.consignor_phone,
                consignor_email=lr.consignor_email,
                consignee_name=lr.consignee_name,
                consignee_gstin=lr.consignee_gstin,
                consignee_pan=lr.consignee_pan,
                consignee_address=lr.consignee_address,
                consignee_city=lr.consignee_city,
                consignee_state=lr.consignee_state,
                consignee_pincode=lr.consignee_pincode,
                consignee_contact_name=lr.consignee_contact_name,
                consignee_phone=lr.consignee_phone,
                consignee_email=lr.consignee_email,
                goods_description=lr.goods_description,
                goods_hsn_code=lr.goods_hsn_code,
                package_count=lr.package_count,
                package_type=lr.package_type,
                weight_kg=lr.weight_kg,
                volume_cbm=lr.volume_cbm,
                declared_value=lr.declared_value,
                freight_amount=lr.freight_amount,
                freight_currency=lr.freight_currency,
                payment_type=lr.payment_type,
                freight_charges=lr.freight_charges,
                additional_charges=lr.additional_charges,
                total_amount=lr.total_amount,
                gst_rate=lr.gst_rate,
                cgst_amount=lr.cgst_amount,
                sgst_amount=lr.sgst_amount,
                igst_amount=lr.igst_amount,
                cess_amount=lr.cess_amount,
                total_tax=lr.total_tax,
                eway_bill_number=lr.eway_bill_number,
                eway_bill_date=lr.eway_bill_date,
                invoice_reference=lr.invoice_reference,
                purchase_order_reference=lr.purchase_order_reference,
                delivery_instructions=lr.delivery_instructions,
                status=LorryReceipt.Status.AMENDED,
                version=lr.version + 1,
                parent_lr=lr,
                amendment_number=lr.amendment_number + 1,
                amendment_reason=request.data.get('reason', ''),
            )
            lr.status = LorryReceipt.Status.AMENDED
            lr.save(update_fields=['status', 'updated_at'])
            return Response(LorryReceiptSerializer(new_lr).data, status=201)

        else:
            return Response({'error': 'Unknown action'}, status=404)

        lr.save(update_fields=['status', 'updated_at'])
        return Response(LorryReceiptSerializer(lr).data)


# =============================================================================
# LORRY RECEIPT TEMPLATES
# =============================================================================


class LorryReceiptTemplateView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        templates = LorryReceiptTemplate.objects.filter(tenant=request.tenant, is_active=True).order_by('name')
        return Response(LorryReceiptTemplateSerializer(templates, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = LorryReceiptTemplateSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# TRIP REVENUE & EXPENSE LINES
# =============================================================================


class TripRevenueLineView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        lines = TripRevenueLine.objects.filter(tenant=request.tenant, trip_id=trip_id).order_by('created_at')
        return Response(TripRevenueLineSerializer(lines, many=True).data)

    @transaction.atomic
    def post(self, request, trip_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)
        serializer = TripRevenueLineSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, trip=trip)
        return Response(serializer.data, status=201)


class TripExpenseLineView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        lines = TripExpenseLine.objects.filter(tenant=request.tenant, trip_id=trip_id).order_by('incurred_at')
        return Response(TripExpenseLineSerializer(lines, many=True).data)

    @transaction.atomic
    def post(self, request, trip_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)
        serializer = TripExpenseLineSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, trip=trip, created_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# TRIP PROFITABILITY
# =============================================================================


class TripProfitabilityView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        summary = get_object_or_404(
            TripProfitabilitySummary.objects.select_related('vehicle', 'driver', 'customer'),
            tenant=request.tenant,
            trip_id=trip_id,
        )
        return Response(TripProfitabilitySummarySerializer(summary).data)

    @transaction.atomic
    def post(self, request, trip_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)
        serializer = TripProfitabilitySummarySerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, trip=trip)
        return Response(serializer.data, status=201)


class TripProfitabilityActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, trip_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        summary = get_object_or_404(
            TripProfitabilitySummary.objects.select_for_update(), tenant=request.tenant, trip_id=trip_id
        )

        if action == 'finalize':
            if summary.is_finalized:
                return Response({'error': 'Already finalized'}, status=409)
            summary.is_finalized = True
            summary.finalized_at = timezone.now()
            summary.finalized_by = request.user
            summary.save(update_fields=['is_finalized', 'finalized_at', 'finalized_by', 'updated_at'])
            summary.calculate_margin()

        elif action == 'calculate':
            summary.calculate_margin()
            summary.save(
                update_fields=[
                    'gross_margin',
                    'margin_percentage',
                    'revenue_per_km',
                    'expense_per_km',
                    'margin_per_km',
                    'fuel_efficiency_kmpl',
                    'updated_at',
                ]
            )

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(TripProfitabilitySummarySerializer(summary).data)


class TripCostCenterView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        centers = TripCostCenter.objects.filter(tenant=request.tenant).order_by('-period_start')

        cost_center_type = request.query_params.get('cost_center_type')
        if cost_center_type:
            centers = centers.filter(cost_center_type=cost_center_type)

        return Response(TripCostCenterSerializer(centers, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TripCostCenterSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


# =============================================================================
# CUSTOMER BILLING CONTRACTS
# =============================================================================


class CustomerBillingContractView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        contracts = (
            CustomerBillingContract.objects.filter(tenant=request.tenant)
            .select_related('customer')
            .order_by('-starts_on')
        )

        customer_id = request.query_params.get('customer_id')
        if customer_id:
            contracts = contracts.filter(customer_id=customer_id)

        return Response(CustomerBillingContractSerializer(contracts, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = CustomerBillingContractSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


class CustomerServiceRateView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        rates = (
            CustomerServiceRate.objects.filter(tenant=request.tenant)
            .select_related('contract__customer')
            .order_by('code')
        )

        contract_id = request.query_params.get('contract_id')
        if contract_id:
            rates = rates.filter(contract_id=contract_id)

        return Response(CustomerServiceRateSerializer(rates, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = CustomerServiceRateSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant)
        return Response(serializer.data, status=201)


# =============================================================================
# TRIP BILLABLE SERVICES
# =============================================================================


class TripBillableServiceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        services = (
            TripBillableService.objects.filter(tenant=request.tenant, trip_id=trip_id)
            .select_related('order', 'rate__contract__customer')
            .order_by('recorded_at')
        )
        return Response(TripBillableServiceSerializer(services, many=True).data)

    @transaction.atomic
    def post(self, request, trip_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        trip = get_object_or_404(FleetTrip, tenant=request.tenant, id=trip_id)
        serializer = TripBillableServiceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, trip=trip, recorded_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# TRANSPORT INVOICES
# =============================================================================


class TransportInvoiceView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        invoices = (
            TransportInvoice.objects.filter(tenant=request.tenant)
            .select_related('customer', 'order', 'trip', 'issued_by', 'created_by')
            .order_by('-invoice_date')
        )

        status_filter = request.query_params.get('status')
        if status_filter:
            invoices = invoices.filter(status=status_filter)

        customer_id = request.query_params.get('customer_id')
        if customer_id:
            invoices = invoices.filter(customer_id=customer_id)

        return Response(TransportInvoiceSerializer(invoices, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TransportInvoiceSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


class TransportInvoiceDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, invoice_id):
        invoice = get_object_or_404(
            TransportInvoice.objects.select_related('customer', 'order', 'trip', 'issued_by', 'created_by'),
            tenant=request.tenant,
            id=invoice_id,
        )
        return Response(TransportInvoiceSerializer(invoice).data)

    @transaction.atomic
    def patch(self, request, invoice_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        invoice = get_object_or_404(TransportInvoice.objects.select_for_update(), tenant=request.tenant, id=invoice_id)
        serializer = TransportInvoiceSerializer(
            invoice, data=request.data, partial=True, context={'tenant': request.tenant}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class TransportInvoiceActionView(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, invoice_id, action):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        invoice = get_object_or_404(TransportInvoice.objects.select_for_update(), tenant=request.tenant, id=invoice_id)

        if action == 'issue':
            if invoice.status != TransportInvoice.Status.DRAFT:
                return Response({'error': 'Only draft invoices can be issued'}, status=409)
            invoice.status = TransportInvoice.Status.ISSUED
            invoice.issued_at = timezone.now()
            invoice.issued_by = request.user
            invoice.save(update_fields=['status', 'issued_at', 'issued_by', 'updated_at'])

        elif action == 'cancel':
            if invoice.status in [TransportInvoice.Status.PAID, TransportInvoice.Status.CANCELLED]:
                return Response({'error': 'Paid or cancelled invoices cannot be cancelled'}, status=409)
            invoice.status = TransportInvoice.Status.CANCELLED
            invoice.save(update_fields=['status', 'updated_at'])

        else:
            return Response({'error': 'Unknown action'}, status=404)

        return Response(TransportInvoiceSerializer(invoice).data)


# =============================================================================
# TRANSPORT COLLECTIONS
# =============================================================================


class TransportCollectionView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        collections = (
            TransportCollection.objects.filter(tenant=request.tenant)
            .select_related('invoice', 'invoice__customer', 'created_by')
            .order_by('-received_date')
        )

        customer_id = request.query_params.get('customer_id')
        if customer_id:
            collections = collections.filter(invoice__customer_id=customer_id)

        return Response(TransportCollectionSerializer(collections, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TransportCollectionSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# TRANSPORT CREDIT NOTES
# =============================================================================


class TransportCreditNoteView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        notes = (
            TransportCreditNote.objects.filter(tenant=request.tenant)
            .select_related('invoice', 'created_by')
            .order_by('-credit_note_date')
        )

        invoice_id = request.query_params.get('invoice_id')
        if invoice_id:
            notes = notes.filter(invoice_id=invoice_id)

        return Response(TransportCreditNoteSerializer(notes, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TransportCreditNoteSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=request.tenant, created_by=request.user)
        return Response(serializer.data, status=201)


# =============================================================================
# TRIP DELIVERY PROOF
# =============================================================================


class TripDeliveryProofView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        proofs = TripDeliveryProof.objects.filter(trip__tenant=request.tenant).order_by('-captured_at')

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            proofs = proofs.filter(trip_id=trip_id)

        return Response(TripDeliveryProofSerializer(proofs, many=True).data)

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({'error': 'Fleet edit permission required'}, status=403)

        serializer = TripDeliveryProofSerializer(data=request.data, context={'tenant': request.tenant})
        serializer.is_valid(raise_exception=True)
        trip = get_object_or_404(
            FleetTrip.objects.select_for_update(), tenant=request.tenant, pk=serializer.validated_data['trip_id']
        )
        document = get_object_or_404(Document, tenant=request.tenant, pk=serializer.validated_data['document_id'])
        if TripDeliveryProof.objects.filter(trip=trip).exists():
            return Response({'error': 'A proof of delivery already exists for this trip.'}, status=409)

        from fleet.pod import render_pdf_no_signature

        proof = serializer.validated_data
        pdf = render_pdf_no_signature(
            trip, proof.get('receiver_name', ''), proof.get('shortage', ''), proof.get('damage', ''), []
        )
        serializer.save(
            trip_id=trip.pk,
            document_id=document.pk,
            captured_by=request.user,
            pdf=pdf,
            delivery_method=TripDeliveryProof.DeliveryMethod.MANUAL,
        )
        return Response(serializer.data, status=201)


# =============================================================================
# BILLING ANALYTICS
# =============================================================================


class BillingAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        """Aggregate billing analytics"""
        total_invoices = TransportInvoice.objects.filter(tenant=request.tenant).count()
        draft_invoices = TransportInvoice.objects.filter(
            tenant=request.tenant, status=TransportInvoice.Status.DRAFT
        ).count()
        issued_invoices = TransportInvoice.objects.filter(
            tenant=request.tenant, status=TransportInvoice.Status.ISSUED
        ).count()
        paid_invoices = TransportInvoice.objects.filter(
            tenant=request.tenant, status=TransportInvoice.Status.PAID
        ).count()
        overdue_invoices = TransportInvoice.objects.filter(
            tenant=request.tenant, status=TransportInvoice.Status.ISSUED, due_date__lt=date.today()
        ).count()

        # Amounts
        total_invoiced = TransportInvoice.objects.filter(tenant=request.tenant).aggregate(total=Sum('amount'))[
            'total'
        ] or Decimal('0.00')
        total_paid = TransportCollection.objects.filter(tenant=request.tenant).aggregate(total=Sum('amount'))[
            'total'
        ] or Decimal('0.00')
        outstanding = total_invoiced - total_paid

        # Collections this month
        month_start = date.today().replace(day=1)
        collections_this_month = TransportCollection.objects.filter(
            tenant=request.tenant, received_date__gte=month_start
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        # Credit notes
        total_credit_notes = TransportCreditNote.objects.filter(
            tenant=request.tenant, status=TransportCreditNote.Status.ISSUED
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        # Orders
        open_orders = TransportOrder.objects.filter(tenant=request.tenant, status=TransportOrder.Status.OPEN).count()

        return Response(
            {
                'total_invoices': total_invoices,
                'draft_invoices': draft_invoices,
                'issued_invoices': issued_invoices,
                'paid_invoices': paid_invoices,
                'overdue_invoices': overdue_invoices,
                'total_invoiced_amount': str(total_invoiced),
                'total_paid_amount': str(total_paid),
                'outstanding_amount': str(outstanding),
                'collections_this_month': str(collections_this_month),
                'total_credit_notes': str(total_credit_notes),
                'open_orders': open_orders,
            }
        )
