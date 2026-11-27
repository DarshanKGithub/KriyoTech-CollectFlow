from io import BytesIO
import re
import textwrap

from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog
from tenants.models import Branch, Tenant
from .models import FleetTrip, FleetTripManifestItem, LorryReceipt, LorryReceiptSequence, TransportOrder


EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FINANCE, Membership.Role.PURCHASE, Membership.Role.FLEET}


class LorryReceiptCreateSerializer(serializers.Serializer):
    order_id = serializers.UUIDField()
    lr_date = serializers.DateField(required=False)
    consignor_name = serializers.CharField(max_length=180)
    consignor_address = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    consignee_name = serializers.CharField(max_length=180)
    consignee_address = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    goods_description = serializers.CharField(max_length=500)
    package_count = serializers.IntegerField(min_value=1, default=1)
    weight_kg = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=0, required=False, allow_null=True)
    freight_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)
    payment_type = serializers.ChoiceField(choices=LorryReceipt.PaymentType.choices, default=LorryReceipt.PaymentType.TO_BE_BILLED)
    eway_bill_number = serializers.CharField(max_length=80, required=False, allow_blank=True)
    invoice_reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    delivery_instructions = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    def validate(self, attrs):
        tenant = self.context["tenant"]
        order = TransportOrder.objects.filter(tenant=tenant, id=attrs["order_id"]).select_related("customer", "branch").first()
        if order is None:
            raise serializers.ValidationError({"order_id": "Choose an order in this workspace."})
        if order.status == TransportOrder.Status.CANCELLED:
            raise serializers.ValidationError({"order_id": "A cancelled order cannot receive a lorry receipt."})

        # Validate branch scope if user has branch-level scoping enabled
        membership = self.context.get("membership")
        if membership and membership.branch_scope_enabled:
            assigned = set(membership.branch_assignments.filter(
                is_active=True, branch__active=True
            ).values_list("branch_id", flat=True))
            if order.branch_id and order.branch_id not in assigned:
                raise serializers.ValidationError({"order_id": "You do not have access to orders from this branch."})

        if not attrs["consignor_name"].strip() or not attrs["consignee_name"].strip():
            raise serializers.ValidationError("Consignor and consignee names are required.")
        if not attrs["goods_description"].strip():
            raise serializers.ValidationError({"goods_description": "Enter a description of the goods."})
        attrs["consignor_name"] = attrs["consignor_name"].strip()
        attrs["consignee_name"] = attrs["consignee_name"].strip()
        attrs["goods_description"] = attrs["goods_description"].strip()
        attrs["order"] = order
        attrs.pop("order_id")
        attrs.setdefault("lr_date", timezone.localdate())
        return attrs


def serialize_lorry_receipt(receipt):
    trip = receipt.trip
    return {
        "id": str(receipt.id), "lr_number": receipt.lr_number, "lr_date": receipt.lr_date.isoformat(),
        "status": receipt.status, "order_id": str(receipt.order_id), "order_number": receipt.order.order_number,
        "customer": receipt.customer_name, "origin": receipt.origin, "destination": receipt.destination,
        "trip_id": str(trip.id) if trip else None, "trip_number": receipt.trip_number or None,
        "vehicle": receipt.vehicle_registration or None, "driver": receipt.driver_name or None,
        "consignor_name": receipt.consignor_name, "consignor_address": receipt.consignor_address,
        "consignee_name": receipt.consignee_name, "consignee_address": receipt.consignee_address,
        "goods_description": receipt.goods_description, "package_count": receipt.package_count,
        "weight_kg": str(receipt.weight_kg) if receipt.weight_kg is not None else None,
        "freight_amount": str(receipt.freight_amount), "payment_type": receipt.payment_type,
        "eway_bill_number": receipt.eway_bill_number, "invoice_reference": receipt.invoice_reference,
        "delivery_instructions": receipt.delivery_instructions, "cancellation_reason": receipt.cancellation_reason,
        "branch": {
            "id": str(receipt.branch_id),
            "name": receipt.branch.name,
            "code": receipt.branch.code,
        } if receipt.branch else None,
        "created_at": receipt.created_at.isoformat(),
    }


def render_lorry_receipt_pdf(receipt):
    PAGE = (1240, 1754)
    PRIMARY = "#18382e"
    ACCENT = "#059669"
    BORDER = "#94a3b8"
    LIGHT_BG = "#f8fafc"
    DARK_TEXT = "#0f172a"
    MUTED_TEXT = "#475569"

    title_font = ImageFont.load_default(size=44)
    subtitle_font = ImageFont.load_default(size=22)
    heading_font = ImageFont.load_default(size=26)
    bold_font = ImageFont.load_default(size=22)
    body_font = ImageFont.load_default(size=20)
    small_font = ImageFont.load_default(size=16)

    img = Image.new("RGB", PAGE, "white")
    draw = ImageDraw.Draw(img)

    # 1. Header Banner
    draw.rectangle((0, 0, 1240, 180), fill=PRIMARY)
    company_name = (receipt.tenant.name if receipt.tenant else "KRIYOPAY LOGISTICS").upper()
    draw.text((60, 32), company_name, font=subtitle_font, fill="#a7f3d0")
    draw.text((60, 68), "CONSIGNMENT NOTE / LORRY RECEIPT", font=title_font, fill="white")
    draw.text((60, 128), "CARRIAGE BY ROAD ACT, 2007 COMPLIANT  |  OFFICIAL CONSIGNMENT RECORD", font=small_font, fill="#94a3b8")

    # 2. Key Details Bar
    draw.rectangle((50, 205, 1190, 340), fill=LIGHT_BG, outline=BORDER, width=2)
    draw.text((70, 220), "LR NUMBER:", font=small_font, fill=MUTED_TEXT)
    draw.text((70, 245), receipt.lr_number, font=heading_font, fill=ACCENT)
    draw.text((70, 290), f"DATE: {receipt.lr_date.strftime('%d-%b-%Y')}", font=bold_font, fill=DARK_TEXT)

    draw.text((450, 220), "ORDER / REF NO:", font=small_font, fill=MUTED_TEXT)
    draw.text((450, 245), receipt.order.order_number if receipt.order else "N/A", font=bold_font, fill=DARK_TEXT)
    draw.text((450, 290), f"E-WAY BILL: {receipt.eway_bill_number or 'NOT APPLICABLE'}", font=body_font, fill=DARK_TEXT)

    draw.text((850, 220), "PAYMENT BASIS:", font=small_font, fill=MUTED_TEXT)
    draw.text((850, 245), receipt.get_payment_type_display().upper(), font=heading_font, fill="#b45309" if receipt.payment_type == "TO_PAY" else "#047857")
    draw.text((850, 290), f"STATUS: {receipt.status}", font=bold_font, fill="#b91c1c" if receipt.status == "CANCELLED" else "#047857")

    # 3. Transit & Route Banner
    draw.rectangle((50, 355, 1190, 445), fill="#f1f5f9", outline=BORDER, width=1)
    draw.text((70, 370), "ORIGIN:", font=small_font, fill=MUTED_TEXT)
    draw.text((70, 395), receipt.origin.upper(), font=bold_font, fill=DARK_TEXT)
    draw.text((450, 370), "DESTINATION:", font=small_font, fill=MUTED_TEXT)
    draw.text((450, 395), receipt.destination.upper(), font=bold_font, fill=DARK_TEXT)
    draw.text((850, 370), "VEHICLE & DRIVER:", font=small_font, fill=MUTED_TEXT)
    vehicle_info = f"{receipt.vehicle_registration or 'UNASSIGNED'} / {receipt.driver_name or 'UNASSIGNED'}"
    draw.text((850, 395), vehicle_info, font=bold_font, fill=DARK_TEXT)

    # 4. Consignor & Consignee Columns
    draw.rectangle((50, 460, 605, 750), fill="white", outline=BORDER, width=1)
    draw.rectangle((50, 460, 605, 500), fill="#e2e8f0")
    draw.text((70, 470), "CONSIGNOR (SENDER / DISPATCHER)", font=bold_font, fill=PRIMARY)
    draw.text((70, 520), receipt.consignor_name, font=heading_font, fill=DARK_TEXT)
    addr_y = 560
    for line in textwrap.wrap(receipt.consignor_address or "Address on file", width=42):
        draw.text((70, addr_y), line, font=body_font, fill=MUTED_TEXT)
        addr_y += 28

    draw.rectangle((635, 460, 1190, 750), fill="white", outline=BORDER, width=1)
    draw.rectangle((635, 460, 1190, 500), fill="#e2e8f0")
    draw.text((655, 470), "CONSIGNEE (RECEIVER / DELIVERY TO)", font=bold_font, fill=PRIMARY)
    draw.text((655, 520), receipt.consignee_name, font=heading_font, fill=DARK_TEXT)
    addr_y = 560
    for line in textwrap.wrap(receipt.consignee_address or "Address on file", width=42):
        draw.text((655, addr_y), line, font=body_font, fill=MUTED_TEXT)
        addr_y += 28

    # 5. Goods & Freight Table
    draw.rectangle((50, 770, 1190, 1070), fill="white", outline=BORDER, width=1)
    draw.rectangle((50, 770, 1190, 815), fill=PRIMARY)
    draw.text((70, 782), "PACKAGES", font=bold_font, fill="white")
    draw.text((250, 782), "DESCRIPTION OF GOODS (SAID TO CONTAIN)", font=bold_font, fill="white")
    draw.text((750, 782), "WEIGHT (KG)", font=bold_font, fill="white")
    draw.text((980, 782), "FREIGHT (INR)", font=bold_font, fill="white")

    draw.text((70, 840), str(receipt.package_count), font=heading_font, fill=DARK_TEXT)
    desc_y = 840
    for line in textwrap.wrap(receipt.goods_description, width=44):
        draw.text((250, desc_y), line, font=body_font, fill=DARK_TEXT)
        desc_y += 26
    weight_str = f"{receipt.weight_kg} Kg" if receipt.weight_kg is not None else "Not weighed"
    draw.text((750, 840), weight_str, font=body_font, fill=DARK_TEXT)
    draw.text((980, 840), f"INR {receipt.freight_amount:,.2f}", font=heading_font, fill=ACCENT)

    draw.line((220, 770, 220, 1070), fill=BORDER, width=1)
    draw.line((720, 770, 720, 1070), fill=BORDER, width=1)
    draw.line((950, 770, 950, 1070), fill=BORDER, width=1)

    # 6. Delivery Instructions & Notes Box
    draw.rectangle((50, 1090, 1190, 1260), fill=LIGHT_BG, outline=BORDER, width=1)
    draw.text((70, 1105), "SPECIAL DELIVERY INSTRUCTIONS & REMARKS:", font=bold_font, fill=PRIMARY)
    inst_y = 1140
    instructions = receipt.delivery_instructions or "Standard carrier terms apply. Goods inspected and received in good condition."
    for line in textwrap.wrap(instructions, width=95):
        draw.text((70, inst_y), line, font=body_font, fill=MUTED_TEXT)
        inst_y += 26

    # 7. Declarations & Signature Zones
    draw.rectangle((50, 1280, 1190, 1630), fill="white", outline=BORDER, width=1)
    draw.text((70, 1295), "TERMS & CONDITIONS & ACKNOWLEDGMENTS", font=bold_font, fill=PRIMARY)
    declaration = "The carrier undertakes to transport the consignment subject to the conditions printed on this receipt. Goods carried at owner's risk unless covered under transit insurance. Demurrage charges applicable after 24 hours of arrival."
    dec_y = 1325
    for line in textwrap.wrap(declaration, width=105):
        draw.text((70, dec_y), line, font=small_font, fill=MUTED_TEXT)
        dec_y += 20

    sig_y = 1530
    draw.line((80, sig_y, 380, sig_y), fill=BORDER, width=2)
    draw.text((80, sig_y + 10), "Consignor / Booking Signature", font=small_font, fill=DARK_TEXT)

    draw.line((470, sig_y, 770, sig_y), fill=BORDER, width=2)
    draw.text((470, sig_y + 10), "Driver / Transporter Signature", font=small_font, fill=DARK_TEXT)

    draw.line((860, sig_y, 1160, sig_y), fill=BORDER, width=2)
    draw.text((860, sig_y + 10), "Consignee Receiving Stamp & Sign", font=small_font, fill=DARK_TEXT)

    # 8. Document Security Footer
    draw.text((50, 1680), f"Generated by KriyoPay Enterprise Platform  |  Document ID: {receipt.id}  |  Secure Verification Hash: {receipt.id.hex[:16].upper()}", font=small_font, fill=MUTED_TEXT)

    output = BytesIO()
    img.save(output, "PDF", resolution=150, quality=90)
    return output.getvalue()


class LorryReceipts(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request):
        if request.membership.role == Membership.Role.DRIVER:
            return Response({"error": "Lorry receipt access requires workspace operations access."}, status=403)
        rows = LorryReceipt.objects.filter(tenant=request.tenant).select_related(
            "order__customer", "trip__vehicle", "trip__driver", "branch",
        ).order_by("-lr_date", "-created_at")

        if request.membership.branch_scope_enabled:
            assigned = request.membership.branch_assignments.filter(
                is_active=True, branch__active=True
            ).values_list("branch_id", flat=True)
            rows = rows.filter(branch_id__in=assigned)

        query = request.query_params.get("search", "").strip()
        if query:
            from django.db.models import Q
            rows = rows.filter(Q(lr_number__icontains=query) | Q(order__order_number__icontains=query)
                | Q(order__customer__name__icontains=query) | Q(consignee_name__icontains=query)
                | Q(consignor_name__icontains=query) | Q(eway_bill_number__icontains=query))
        status = request.query_params.get("status")
        if status in LorryReceipt.Status.values:
            rows = rows.filter(status=status)
        return Response([serialize_lorry_receipt(row) for row in rows[:500]])

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({"error": "Transport operations edit access is required."}, status=403)
        serializer = LorryReceiptCreateSerializer(data=request.data, context={"tenant": request.tenant, "membership": request.membership})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        # Serialize number allocation per tenant so concurrent issue requests cannot reuse a number.
        tenant = Tenant.objects.select_for_update().get(pk=request.tenant.pk)
        year = data["lr_date"].year
        sequence, _ = LorryReceiptSequence.objects.get_or_create(tenant=tenant, year=year)
        sequence = LorryReceiptSequence.objects.select_for_update().get(pk=sequence.pk)
        number = sequence.next_number
        sequence.next_number = number + 1
        sequence.save(update_fields=["next_number"])

        order = data.pop("order")
        trip = FleetTrip.objects.filter(tenant=tenant, transport_order=order).select_related("vehicle", "driver").first()
        if trip is None:
            manifest = FleetTripManifestItem.objects.filter(tenant=tenant, order=order).exclude(
                status=FleetTripManifestItem.Status.CANCELLED,
            ).select_related("trip__vehicle", "trip__driver").order_by("created_at").first()
            trip = manifest.trip if manifest else None

        receipt = LorryReceipt.objects.create(
            tenant=tenant, branch=order.branch, order=order, trip=trip, lr_number=f"LR-{year}-{number:06d}",
            customer_name=order.customer.name, origin=order.origin, destination=order.destination,
            trip_number=trip.trip_number if trip else "",
            vehicle_registration=trip.vehicle.registration_number if trip else "",
            driver_name=trip.driver.name if trip else "",
            created_by=request.user, **data,
        )
        AuditLog.objects.create(tenant=tenant, actor=request.user, action="LORRY_RECEIPT_ISSUED",
            object_type="LorryReceipt", object_id=str(receipt.id), metadata={"lr_number": receipt.lr_number, "order_id": str(order.id)})
        receipt = LorryReceipt.objects.select_related("order__customer", "trip__vehicle", "trip__driver", "branch").get(pk=receipt.pk)
        return Response(serialize_lorry_receipt(receipt), status=201)


class LorryReceiptCancel(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, receipt_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({"error": "Transport operations edit access is required."}, status=403)
        receipt = get_object_or_404(LorryReceipt.objects.select_for_update(), tenant=request.tenant, id=receipt_id)
        if receipt.status == LorryReceipt.Status.CANCELLED:
            return Response({"error": "This lorry receipt is already cancelled."}, status=409)
        reason = str(request.data.get("reason", "")).strip()
        if len(reason) < 3:
            return Response({"error": "Enter a cancellation reason (at least 3 characters)."}, status=400)
        receipt.status = LorryReceipt.Status.CANCELLED
        receipt.cancellation_reason = reason[:300]
        receipt.cancelled_at = timezone.now()
        receipt.cancelled_by = request.user
        receipt.save(update_fields=["status", "cancellation_reason", "cancelled_at", "cancelled_by", "updated_at"])
        AuditLog.objects.create(tenant=request.tenant, actor=request.user, action="LORRY_RECEIPT_CANCELLED",
            object_type="LorryReceipt", object_id=str(receipt.id), metadata={"lr_number": receipt.lr_number, "reason": reason[:300]})
        return Response({"id": str(receipt.id), "status": receipt.status, "cancellation_reason": receipt.cancellation_reason})


class LorryReceiptPdfDownload(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, receipt_id):
        if request.membership.role == Membership.Role.DRIVER:
            return Response({"error": "Lorry receipt download requires operations access."}, status=403)

        receipt = get_object_or_404(
            LorryReceipt.objects.filter(tenant=request.tenant).select_related(
                "tenant", "branch", "order", "trip", "trip__vehicle", "trip__driver"
            ),
            id=receipt_id
        )

        if request.membership.branch_scope_enabled:
            assigned = set(request.membership.branch_assignments.filter(
                is_active=True, branch__active=True
            ).values_list("branch_id", flat=True))
            if receipt.branch_id and receipt.branch_id not in assigned:
                return Response({"error": "You do not have access to receipts from this branch."}, status=403)

        pdf_bytes = render_lorry_receipt_pdf(receipt)
        filename = re.sub(r"[^a-zA-Z0-9_-]", "-", receipt.lr_number)
        return HttpResponse(
            pdf_bytes,
            content_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="LR-{filename}.pdf"',
                "Cache-Control": "private, no-store",
            }
        )


class LorryReceiptGenerateEWayBill(APIView):
    permission_classes = [HasTenantMembership]

    def post(self, request, receipt_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({"error": "Transport operations edit access is required."}, status=403)

        receipt = get_object_or_404(
            LorryReceipt.objects.filter(tenant=request.tenant).select_related(
                "tenant", "branch", "order", "trip", "trip__vehicle", "trip__driver"
            ),
            id=receipt_id
        )

        if receipt.status == LorryReceipt.Status.CANCELLED:
            return Response({"error": "Cannot generate E-Way bill for a cancelled lorry receipt."}, status=409)

        if request.membership.branch_scope_enabled:
            assigned = set(request.membership.branch_assignments.filter(
                is_active=True, branch__active=True
            ).values_list("branch_id", flat=True))
            if receipt.branch_id and receipt.branch_id not in assigned:
                return Response({"error": "You do not have access to receipts from this branch."}, status=403)

        from fleet.eway_bill import generate_eway_bill_for_receipt
        result = generate_eway_bill_for_receipt(receipt, tenant=request.tenant)

        if result.get("status") == "ok":
            ewb_no = result.get("eway_bill_number")
            receipt.eway_bill_number = ewb_no
            receipt.save(update_fields=["eway_bill_number", "updated_at"])
            AuditLog.objects.create(
                tenant=request.tenant, actor=request.user, action="LORRY_RECEIPT_EWAY_BILL_GENERATED",
                object_type="LorryReceipt", object_id=str(receipt.id),
                metadata={"lr_number": receipt.lr_number, "eway_bill_number": ewb_no}
            )
            return Response({
                "status": "ok",
                "eway_bill_number": ewb_no,
                "valid_until": result.get("valid_until"),
                "message": "E-Way bill generated successfully."
            })
        elif result.get("status") == "not_configured":
            return Response(result, status=200)
        else:
            return Response(result, status=400)

