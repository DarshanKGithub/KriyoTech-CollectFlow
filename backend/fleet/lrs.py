from io import BytesIO
import re
import textwrap
import qrcode
import hashlib
from datetime import datetime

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
from .models import FleetTrip, FleetTripManifestItem, LorryReceipt, LorryReceiptSequence, TransportOrder, LorryReceiptTemplate


EDIT_ROLES = {Membership.Role.OWNER, Membership.Role.FINANCE, Membership.Role.PURCHASE, Membership.Role.FLEET}


class LorryReceiptCreateSerializer(serializers.Serializer):
    order_id = serializers.UUIDField()
    lr_date = serializers.DateField(required=False)
    lr_number_prefix = serializers.CharField(max_length=8, required=False, default="LR")
    
    # Consignor
    consignor_name = serializers.CharField(max_length=180)
    consignor_gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)
    consignor_pan = serializers.CharField(max_length=10, required=False, allow_blank=True)
    consignor_address = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    consignor_city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    consignor_state = serializers.CharField(max_length=2, required=False, allow_blank=True)
    consignor_pincode = serializers.CharField(max_length=10, required=False, allow_blank=True)
    consignor_contact_name = serializers.CharField(max_length=160, required=False, allow_blank=True)
    consignor_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    consignor_email = serializers.EmailField(required=False, allow_blank=True)
    
    # Consignee
    consignee_name = serializers.CharField(max_length=180)
    consignee_gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)
    consignee_pan = serializers.CharField(max_length=10, required=False, allow_blank=True)
    consignee_address = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    consignee_city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    consignee_state = serializers.CharField(max_length=2, required=False, allow_blank=True)
    consignee_pincode = serializers.CharField(max_length=10, required=False, allow_blank=True)
    consignee_contact_name = serializers.CharField(max_length=160, required=False, allow_blank=True)
    consignee_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    consignee_email = serializers.EmailField(required=False, allow_blank=True)
    
    # Goods
    goods_description = serializers.CharField(max_length=500)
    goods_hsn_code = serializers.CharField(max_length=8, required=False, allow_blank=True)
    package_count = serializers.IntegerField(min_value=1, default=1)
    package_type = serializers.CharField(max_length=40, required=False, allow_blank=True)
    weight_kg = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=0, required=False, allow_null=True)
    volume_cbm = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=0, required=False, allow_null=True)
    goods_hsn_code = serializers.CharField(max_length=8, required=False, allow_blank=True)
    declared_value = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, allow_null=True)
    
    # Freight
    freight_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)
    freight_currency = serializers.CharField(max_length=3, default="INR")
    payment_type = serializers.ChoiceField(choices=["TO_PAY", "PAID", "TO_BE_BILLED"], default="TO_BE_BILLED")
    freight_charges = serializers.JSONField(required=False, default=dict)
    additional_charges = serializers.JSONField(required=False, default=dict)
    
    # Tax
    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, required=False, default=0)
    cgst_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, default=0)
    sgst_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, default=0)
    igst_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, default=0)
    cess_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, default=0)
    total_tax = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, default=0)
    
    # References
    eway_bill_number = serializers.CharField(max_length=80, required=False, allow_blank=True)
    eway_bill_date = serializers.DateField(required=False, allow_null=True)
    invoice_reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    purchase_order_reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    delivery_instructions = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    
    # Status
    status = serializers.ChoiceField(choices=["DRAFT", "ISSUED", "CANCELLED", "AMENDED"], default="DRAFT")
    
    # Digital
    qr_code_data = serializers.CharField(required=False, allow_blank=True)
    digital_signature = serializers.JSONField(required=False, default=dict)
    
    # Amendment
    parent_lr = serializers.UUIDField(required=False, allow_null=True)
    amendment_reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        tenant = self.context["tenant"]
        order = TransportOrder.objects.filter(tenant=tenant, id=attrs["order_id"]).select_related("customer", "branch").first()
        if order is None:
            raise serializers.ValidationError({"order_id": "Choose an order in this workspace."})
        if order.status == "CANCELLED":
            raise serializers.ValidationError({"order_id": "A cancelled order cannot receive a lorry receipt."})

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
        
        # Strip strings
        attrs["consignor_name"] = attrs["consignor_name"].strip()
        attrs["consignee_name"] = attrs["consignee_name"].strip()
        attrs["goods_description"] = attrs["goods_description"].strip()
        attrs["order"] = order
        attrs.pop("order_id")
        attrs.setdefault("lr_date", timezone.localdate())
        return attrs


class LorryReceiptAmendmentSerializer(serializers.Serializer):
    lr_id = serializers.UUIDField()
    amendment_reason = serializers.CharField(max_length=500)
    # Fields that can be amended
    freight_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False)
    payment_type = serializers.ChoiceField(choices=["TO_PAY", "PAID", "TO_BE_BILLED"], required=False)
    freight_charges = serializers.JSONField(required=False)
    additional_charges = serializers.JSONField(required=False)
    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, required=False)
    cgst_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False)
    sgst_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False)
    igst_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False)
    cess_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False)
    eway_bill_number = serializers.CharField(max_length=80, required=False, allow_blank=True)
    eway_bill_date = serializers.DateField(required=False, allow_null=True)
    invoice_reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    delivery_instructions = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    goods_description = serializers.CharField(max_length=500, required=False)
    weight_kg = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=0, required=False, allow_null=True)
    vehicle_registration = serializers.CharField(max_length=24, required=False, allow_blank=True)
    driver_name = serializers.CharField(max_length=180, required=False, allow_blank=True)
    driver_license = serializers.CharField(max_length=40, required=False, allow_blank=True)
    driver_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    delivery_instructions = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    consignee_name = serializers.CharField(max_length=180, required=False)
    consignee_address = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    consignee_gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)
    consignee_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    consignee_email = serializers.EmailField(required=False, allow_blank=True)
    consignor_name = serializers.CharField(max_length=180, required=False)
    consignor_address = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    consignor_gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)
    consignor_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    consignor_email = serializers.EmailField(required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=["DRAFT", "ISSUED", "CANCELLED", "AMENDED"], required=False)

    def validate(self, attrs):
        lr_id = attrs["lr_id"]
        try:
            lr = LorryReceipt.objects.get(id=lr_id)
        except LorryReceipt.DoesNotExist:
            raise serializers.ValidationError({"lr_id": "Lorry receipt not found."})
        
        if lr.status == "CANCELLED":
            raise serializers.ValidationError("Cannot amend a cancelled lorry receipt.")
        
        attrs["original_lr"] = lr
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
        # New fields
        "lr_number_prefix": receipt.lr_number_prefix,
        "lr_date": receipt.lr_date.isoformat(),
        "consignor_gstin": receipt.consignor_gstin,
        "consignor_pan": receipt.consignor_pan,
        "consignor_address": receipt.consignor_address,
        "consignor_city": receipt.consignor_city,
        "consignor_state": receipt.consignor_state,
        "consignor_pincode": receipt.consignor_pincode,
        "consignor_contact_name": receipt.consignor_contact_name,
        "consignor_phone": receipt.consignor_phone,
        "consignor_email": receipt.consignor_email,
        "consignee_gstin": receipt.consignee_gstin,
        "consignee_pan": receipt.consignee_pan,
        "consignee_address": receipt.consignee_address,
        "consignee_city": receipt.consignee_city,
        "consignee_state": receipt.consignee_state,
        "consignee_pincode": receipt.consignee_pincode,
        "consignee_contact_name": receipt.consignee_contact_name,
        "consignee_phone": receipt.consignee_phone,
        "consignee_email": receipt.consignee_email,
        "goods_hsn_code": receipt.goods_hsn_code,
        "package_type": receipt.package_type,
        "weight_kg": str(receipt.weight_kg) if receipt.weight_kg is not None else None,
        "volume_cbm": str(receipt.volume_cbm) if receipt.volume_cbm is not None else None,
        "freight_currency": receipt.freight_currency,
        "freight_charges": receipt.freight_charges,
        "additional_charges": receipt.additional_charges,
        "total_amount": str(receipt.total_amount),
        "gst_rate": str(receipt.gst_rate),
        "cgst_amount": str(receipt.cgst_amount),
        "sgst_amount": str(receipt.sgst_amount),
        "igst_amount": str(receipt.igst_amount),
        "cess_amount": str(receipt.cess_amount),
        "total_tax": str(receipt.total_tax),
        "total_amount": str(receipt.total_amount),
        "eway_bill_date": receipt.eway_bill_date.isoformat() if receipt.eway_bill_date else None,
        "invoice_reference": receipt.invoice_reference,
        "purchase_order_reference": receipt.purchase_order_reference,
        "delivery_instructions": receipt.delivery_instructions,
        "status": receipt.status,
        "version": receipt.version,
        "parent_lr": str(receipt.parent_lr_id) if receipt.parent_lr_id else None,
        "amendment_number": receipt.amendment_number,
        "amendment_reason": receipt.amendment_reason,
        "cancellation_reason": receipt.cancellation_reason,
        "cancelled_at": receipt.cancelled_at.isoformat() if receipt.cancelled_at else None,
        "qr_code_data": receipt.qr_code_data,
        "digital_signature": receipt.digital_signature,
        "driver_license": receipt.driver_license,
        "driver_phone": receipt.driver_phone,
        "driver_name": receipt.driver_name,
        "vehicle_registration": receipt.vehicle_registration,
        "driver_phone": receipt.driver_phone,
        "driver_license": receipt.driver_license,
        "goods_hsn_code": receipt.goods_hsn_code,
        "package_type": receipt.package_type,
        "weight_kg": str(receipt.weight_kg) if receipt.weight_kg is not None else None,
        "volume_cbm": str(receipt.volume_cbm) if receipt.volume_cbm is not None else None,
        "declared_value": str(receipt.declared_value) if receipt.declared_value is not None else None,
        "freight_currency": receipt.freight_currency,
        "freight_charges": receipt.freight_charges,
        "additional_charges": receipt.additional_charges,
        "total_amount": str(receipt.total_amount),
        "gst_rate": str(receipt.gst_rate),
        "cgst_amount": str(receipt.cgst_amount),
        "sgst_amount": str(receipt.sgst_amount),
        "igst_amount": str(receipt.igst_amount),
        "cess_amount": str(receipt.cess_amount),
        "total_tax": str(receipt.total_tax),
        "total_amount": str(receipt.total_amount),
        "eway_bill_date": receipt.eway_bill_date.isoformat() if receipt.eway_bill_date else None,
        "invoice_reference": receipt.invoice_reference,
        "purchase_order_reference": receipt.purchase_order_reference,
        "delivery_instructions": receipt.delivery_instructions,
        "version": receipt.version,
        "parent_lr": str(receipt.parent_lr_id) if receipt.parent_lr_id else None,
        "amendment_number": receipt.amendment_number,
        "amendment_reason": receipt.amendment_reason,
        "cancellation_reason": receipt.cancellation_reason,
        "cancelled_at": receipt.cancelled_at.isoformat() if receipt.cancelled_at else None,
        "qr_code_data": receipt.qr_code_data,
        "digital_signature": receipt.digital_signature,
        "driver_license": receipt.driver_license,
        "driver_phone": receipt.driver_phone,
        "driver_name": receipt.driver_name,
        "vehicle_registration": receipt.vehicle_registration,
        "goods_hsn_code": receipt.goods_hsn_code,
        "package_type": receipt.package_type,
        "weight_kg": str(receipt.weight_kg) if receipt.weight_kg is not None else None,
        "volume_cbm": str(receipt.volume_cbm) if receipt.volume_cbm is not None else None,
        "declared_value": str(receipt.declared_value) if receipt.declared_value is not None else None,
        "freight_currency": receipt.freight_currency,
        "freight_charges": receipt.freight_charges,
        "additional_charges": receipt.additional_charges,
        "total_amount": str(receipt.total_amount),
        "gst_rate": str(receipt.gst_rate),
        "cgst_amount": str(receipt.cgst_amount),
        "sgst_amount": str(receipt.sgst_amount),
        "igst_amount": str(receipt.igst_amount),
        "cess_amount": str(receipt.cess_amount),
        "total_tax": str(receipt.total_tax),
        "total_amount": str(receipt.total_amount),
        "eway_bill_date": receipt.eway_bill_date.isoformat() if receipt.eway_bill_date else None,
        "invoice_reference": receipt.invoice_reference,
        "purchase_order_reference": receipt.purchase_order_reference,
        "delivery_instructions": receipt.delivery_instructions,
        "version": receipt.version,
        "parent_lr": str(receipt.parent_lr_id) if receipt.parent_lr_id else None,
        "amendment_number": receipt.amendment_number,
        "amendment_reason": receipt.amendment_reason,
        "cancellation_reason": receipt.cancellation_reason,
        "cancelled_at": receipt.cancelled_at.isoformat() if receipt.cancelled_at else None,
        "qr_code_data": receipt.qr_code_data,
        "digital_signature": receipt.digital_signature,
    }


def generate_qr_code(data):
    """Generate QR code image as base64."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def generate_qr_code_data_dict(lr_number, lr_date, consignor_name, consignee_name, origin, destination):
    """Generate QR code data dict for LR verification."""
    data = {
        "lr_number": lr_number,
        "lr_date": lr_date.isoformat() if hasattr(lr_date, 'isoformat') else str(lr_date),
        "consignor": consignor_name,
        "consignee": consignee_name,
        "origin": origin,
        "destination": destination,
    }
    import json
    return json.dumps(data)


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
    draw.text((60, 68), "CONSIGNMENT NOTE / LORRY RECEIPT (BILTY)", font=title_font, fill="white")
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

    # QR Code
    if receipt.qr_code_data:
        try:
            qr_img = qrcode.make(receipt.qr_code_data)
            qr_img = qr_img.resize((120, 120))
            img.paste(qr_img, (1070, 205))
        except:
            pass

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
    # Consignor details
    if receipt.consignor_gstin:
        draw.text((70, addr_y), f"GSTIN: {receipt.consignor_gstin}", font=small_font, fill=MUTED_TEXT)
        addr_y += 22
    if receipt.consignor_phone:
        draw.text((70, addr_y), f"Phone: {receipt.consignor_phone}", font=small_font, fill=MUTED_TEXT)
        addr_y += 22

    draw.rectangle((635, 460, 1190, 750), fill="white", outline=BORDER, width=1)
    draw.rectangle((635, 460, 1190, 500), fill="#e2e8f0")
    draw.text((655, 470), "CONSIGNEE (RECEIVER / DELIVERY TO)", font=bold_font, fill=PRIMARY)
    draw.text((655, 520), receipt.consignee_name, font=heading_font, fill=DARK_TEXT)
    addr_y = 560
    for line in textwrap.wrap(receipt.consignee_address or "Address on file", width=42):
        draw.text((655, addr_y), line, font=body_font, fill=MUTED_TEXT)
        addr_y += 28
    if receipt.consignee_gstin:
        draw.text((655, addr_y), f"GSTIN: {receipt.consignee_gstin}", font=small_font, fill=MUTED_TEXT)
        addr_y += 22
    if receipt.consignee_phone:
        draw.text((655, addr_y), f"Phone: {receipt.consignee_phone}", font=small_font, fill=MUTED_TEXT)
        addr_y += 22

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

    # 7. Tax & Freight Breakdown
    draw.rectangle((50, 1280, 1190, 1420), fill="white", outline=BORDER, width=1)
    draw.text((70, 1295), "FREIGHT & TAX BREAKDOWN", font=bold_font, fill=PRIMARY)
    tax_y = 1325
    draw.text((70, tax_y), f"Base Freight: INR {receipt.freight_amount:,.2f}", font=body_font, fill=DARK_TEXT)
    tax_y += 24
    if receipt.freight_charges:
        for k, v in receipt.freight_charges.items():
            draw.text((70, tax_y), f"  {k.replace('_', ' ').title()}: INR {v:,.2f}", font=small_font, fill=MUTED_TEXT)
            tax_y += 20
    draw.text((70, tax_y), f"Total Freight: INR {receipt.freight_amount:,.2f}", font=bold_font, fill=DARK_TEXT)
    tax_y += 28
    draw.text((70, tax_y), f"CGST: INR {receipt.cgst_amount:,.2f}  SGST: INR {receipt.sgst_amount:,.2f}  IGST: INR {receipt.igst_amount:,.2f}  Cess: INR {receipt.cess_amount:,.2f}", font=body_font, fill=DARK_TEXT)
    tax_y += 26
    draw.text((70, tax_y), f"Total Tax: INR {receipt.total_tax:,.2f}", font=bold_font, fill=DARK_TEXT)
    tax_y += 26
    draw.text((70, tax_y), f"Total Amount: INR {receipt.total_amount:,.2f}", font=heading_font, fill=ACCENT)

    # 8. Declarations & Signature Zones
    draw.rectangle((50, 1440, 1190, 1750), fill="white", outline=BORDER, width=1)
    draw.text((70, 1455), "TERMS & CONDITIONS & ACKNOWLEDGMENTS", font=bold_font, fill=PRIMARY)
    declaration = "The carrier undertakes to transport the consignment subject to the conditions printed on this receipt. Goods carried at owner's risk unless covered under transit insurance. Demurrage charges applicable after 24 hours of arrival."
    dec_y = 1485
    for line in textwrap.wrap(declaration, width=105):
        draw.text((70, dec_y), line, font=small_font, fill=MUTED_TEXT)
        dec_y += 20

    sig_y = 1630
    draw.line((80, sig_y, 380, sig_y), fill=BORDER, width=2)
    draw.text((80, sig_y + 10), "Consignor / Booking Signature", font=small_font, fill=DARK_TEXT)

    draw.line((470, sig_y, 770, sig_y), fill=BORDER, width=2)
    draw.text((470, sig_y + 10), "Driver / Transporter Signature", font=small_font, fill=DARK_TEXT)

    draw.line((860, sig_y, 1160, sig_y), fill=BORDER, width=2)
    draw.text((860, sig_y + 10), "Consignee Receiving Stamp & Sign", font=small_font, fill=DARK_TEXT)

    # QR Code on PDF
    if receipt.qr_code_data:
        try:
            qr_img = qrcode.make(receipt.qr_code_data)
            qr_img = qr_img.resize((100, 100))
            img.paste(qr_img, (1070, 1630))
        except:
            pass

    # 9. Document Security Footer
    draw.text((50, 1700), f"Generated by KriyoPay Enterprise Platform  |  Document ID: {receipt.id}  |  Secure Verification Hash: {receipt.id.hex[:16].upper()}", font=small_font, fill=MUTED_TEXT)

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
        
        page = int(request.query_params.get("page", 1))
        page_size = min(int(request.query_params.get("page_size", 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = rows.count()
        items = rows[start:end]
        
        return Response({
            "results": [serialize_lorry_receipt(row) for row in items],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size,
        })

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({"error": "Transport operations edit access is required."}, status=403)
        serializer = LorryReceiptCreateSerializer(data=request.data, context={"tenant": request.tenant, "membership": request.membership})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        tenant = Tenant.objects.select_for_update().get(pk=request.tenant.pk)
        year = data["lr_date"].year
        
        # Use branch-specific sequence
        order = data.pop("order")
        branch = order.branch
        prefix = data.get('lr_number_prefix', 'LR')
        
        # Get or create branch-specific sequence
        sequence, _ = LorryReceiptSequence.objects.select_for_update().get_or_create(
            tenant=tenant, branch=branch, year=year,
            defaults={"prefix": prefix, "next_number": 1}
        )
        # Update prefix if provided
        if sequence.prefix != prefix:
            sequence.prefix = prefix
            sequence.save(update_fields=["prefix"])
        
        number = sequence.next_number
        sequence.next_number = number + 1
        sequence.save(update_fields=["next_number"])

        trip = FleetTrip.objects.filter(tenant=tenant, transport_order=order).select_related("vehicle", "driver").first()
        if trip is None:
            manifest = FleetTripManifestItem.objects.filter(tenant=tenant, order=order).exclude(
                status="CANCELLED",
            ).select_related("trip__vehicle", "trip__driver").order_by("created_at").first()
            trip = manifest.trip if manifest else None

        # Generate LR number with branch-specific sequence
        lr_number = f"{prefix}-{year}-{number:06d}"
        qr_data = generate_qr_code_data_dict(
            lr_number=lr_number,
            lr_date=data['lr_date'],
            consignor_name=data['consignor_name'],
            consignee_name=data['consignee_name'],
            origin=data['origin'],
            destination=data['destination'],
        )
        
        receipt = LorryReceipt.objects.create(
            tenant=tenant, branch=branch, order=order, trip=trip, 
            lr_number=lr_number,
            lr_number_prefix=prefix,
            customer_name=order.customer.name, origin=order.origin, destination=order.destination,
            trip_number=trip.trip_number if trip else "",
            vehicle_registration=trip.vehicle.registration_number if trip else "",
            driver_name=trip.driver.name if trip else "",
            created_by=request.user, qr_code_data=qr_data, **data,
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


class LorryReceiptAmend(APIView):
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request, receipt_id):
        if request.membership.role not in EDIT_ROLES:
            return Response({"error": "Transport operations edit access is required."}, status=403)
        
        receipt = get_object_or_404(LorryReceipt.objects.select_for_update(), tenant=request.tenant, id=receipt_id)
        if receipt.status == LorryReceipt.Status.CANCELLED:
            return Response({"error": "Cannot amend a cancelled lorry receipt."}, status=409)
        
        serializer = LorryReceiptAmendmentSerializer(data=request.data, context={"tenant": request.tenant})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        original_lr = data.pop("original_lr")
        
        # Create amendment
        amendment = LorryReceipt.objects.create(
            tenant=request.tenant,
            branch=receipt.branch,
            order=receipt.order,
            trip=receipt.trip,
            lr_number=f"{receipt.lr_number}/A{receipt.amendment_number + 1}",
            lr_date=receipt.lr_date,
            customer_name=receipt.customer_name,
            origin=receipt.origin,
            destination=receipt.destination,
            parent_lr=receipt,
            amendment_number=receipt.amendment_number + 1,
            amendment_reason=data.get("amendment_reason", ""),
            version=receipt.version + 1,
            status=LorryReceipt.Status.AMENDED,
            created_by=request.user,
            # Copy all fields from original, then override with amended data
            consignor_name=receipt.consignor_name,
            consignor_gstin=receipt.consignor_gstin,
            consignor_pan=receipt.consignor_pan,
            consignor_address=receipt.consignor_address,
            consignor_city=receipt.consignor_city,
            consignor_state=receipt.consignor_state,
            consignor_pincode=receipt.consignor_pincode,
            consignor_contact_name=receipt.consignor_contact_name,
            consignor_phone=receipt.consignor_phone,
            consignor_email=receipt.consignor_email,
            consignee_name=receipt.consignee_name,
            consignee_gstin=receipt.consignee_gstin,
            consignee_pan=receipt.consignee_pan,
            consignee_address=receipt.consignee_address,
            consignee_city=receipt.consignee_city,
            consignee_state=receipt.consignee_state,
            consignee_pincode=receipt.consignee_pincode,
            consignee_contact_name=receipt.consignee_contact_name,
            consignee_phone=receipt.consignee_phone,
            consignee_email=receipt.consignee_email,
            goods_description=receipt.goods_description,
            goods_hsn_code=receipt.goods_hsn_code,
            package_count=receipt.package_count,
            package_type=receipt.package_type,
            weight_kg=receipt.weight_kg,
            volume_cbm=receipt.volume_cbm,
            declared_value=receipt.declared_value,
            freight_amount=receipt.freight_amount,
            freight_currency=receipt.freight_currency,
            payment_type=receipt.payment_type,
            freight_charges=receipt.freight_charges,
            additional_charges=receipt.additional_charges,
            total_amount=receipt.total_amount,
            gst_rate=receipt.gst_rate,
            cgst_amount=receipt.cgst_amount,
            sgst_amount=receipt.sgst_amount,
            igst_amount=receipt.igst_amount,
            cess_amount=receipt.cess_amount,
            total_tax=receipt.total_tax,
            eway_bill_number=receipt.eway_bill_number,
            eway_bill_date=receipt.eway_bill_date,
            invoice_reference=receipt.invoice_reference,
            purchase_order_reference=receipt.purchase_order_reference,
            delivery_instructions=receipt.delivery_instructions,
        )
        
        # Override with amended data
        for field, value in data.items():
            if field not in ["lr_id", "amendment_reason"]:
                setattr(amendment, field, value)
        
        amendment.save()
        
        # Mark original as amended
        receipt.status = LorryReceipt.Status.AMENDED
        receipt.amendment_number += 1
        receipt.save(update_fields=["status", "amendment_number", "updated_at"])
        
        AuditLog.objects.create(tenant=request.tenant, actor=request.user, action="LORRY_RECEIPT_AMENDED",
            object_type="LorryReceipt", object_id=str(amendment.id), metadata={
                "original_lr_number": receipt.lr_number,
                "amendment_number": amendment.amendment_number,
                "reason": data.get("amendment_reason", ""),
            })
        
        return Response(serialize_lorry_receipt(amendment), status=201)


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
            receipt.eway_bill_date = timezone.localdate()
            receipt.save(update_fields=["eway_bill_number", "eway_bill_date", "updated_at"])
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


class LorryReceiptBulkCreate(APIView):
    """POST /api/v1/fleet/lorry-receipts/bulk-create — Create multiple LR from order IDs."""
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({"error": "Transport operations edit access is required."}, status=403)
        
        order_ids = request.data.get("order_ids", [])
        if not order_ids:
            return Response({"error": "order_ids array is required."}, status=400)
        
        orders = TransportOrder.objects.filter(
            tenant=request.tenant, id__in=order_ids
        ).select_related("customer", "branch")
        
        if not orders.exists():
            return Response({"error": "No valid orders found."}, status=404)
        
        tenant = Tenant.objects.select_for_update().get(pk=request.tenant.pk)
        year = timezone.now().year
        sequence, _ = LorryReceiptSequence.objects.get_or_create(tenant=tenant, year=year)
        sequence = LorryReceiptSequence.objects.select_for_update().get(pk=sequence.pk)
        
        created = []
        errors = []
        
        for order in orders:
            try:
                number = sequence.next_number
                sequence.next_number = number + 1
                sequence.save(update_fields=["next_number"])
                
                trip = FleetTrip.objects.filter(tenant=request.tenant, transport_order=order).select_related("vehicle", "driver").first()
                if trip is None:
                    manifest = FleetTripManifestItem.objects.filter(tenant=request.tenant, order=order).exclude(
                        status="CANCELLED",
                    ).select_related("trip__vehicle", "trip__driver").order_by("created_at").first()
                    trip = manifest.trip if manifest else None
                
                receipt = LorryReceipt.objects.create(
                    tenant=request.tenant,
                    branch=order.branch,
                    order=order,
                    trip=trip,
                    lr_number=f"LR-{year}-{number:06d}",
                    customer_name=order.customer.name,
                    origin=order.origin,
                    destination=order.destination,
                    trip_number=trip.trip_number if trip else "",
                    vehicle_registration=trip.vehicle.registration_number if trip else "",
                    driver_name=trip.driver.name if trip else "",
                    created_by=request.user,
                    lr_date=timezone.localdate(),
                    consignor_name=order.customer.name,
                    consignee_name=order.customer.name,
                    goods_description=order.cargo_description or "General goods",
                    package_count=1,
weight_kg=order.load_quantity,
                    freight_amount=order.agreed_amount or Decimal("0"),
                    payment_type=LorryReceipt.PaymentType.TO_BE_BILLED,
                )
                created.append({
                    "id": str(receipt.id),
                    "lr_number": receipt.lr_number,
                    "order_number": order.order_number,
                })
            except Exception as e:
                errors.append({
                    "order_id": str(order.id),
                    "order_number": order.order_number,
                    "error": str(e),
                })
        
        return Response({
            "created": created,
            "errors": errors,
            "total_created": len(created),
            "total_errors": len(errors),
        }, status=201)


class LorryReceiptTemplateListCreate(APIView):
    """GET/POST /api/v1/fleet/lr-templates — Manage LR templates."""
    permission_classes = [HasTenantMembership]

    def get(self, request):
        templates = LorryReceiptTemplate.objects.filter(tenant=request.tenant, is_active=True)
        results = []
        for t in templates:
            results.append({
                "id": str(t.id),
                "name": t.name,
                "description": t.description,
                "default_consignor_name": t.default_consignor_name,
                "default_consignor_gstin": t.default_consignor_gstin,
                "default_consignor_address": t.default_consignor_address,
                "default_consignee_name": t.default_consignee_name,
                "default_consignee_gstin": t.default_consignee_gstin,
                "default_consignee_address": t.default_consignee_address,
                "default_goods_description": t.default_goods_description,
                "default_package_type": t.default_package_type,
                "default_freight_charges": t.default_freight_charges,
                "default_payment_type": t.default_payment_type,
                "default_delivery_instructions": t.default_delivery_instructions,
                "is_active": t.is_active,
            })
        return Response({"results": results})

    def post(self, request):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied("Only fleet managers or finance can create LR templates.")

        template = LorryReceiptTemplate.objects.create(
            tenant=request.tenant,
            name=request.data.get("name", "").strip(),
            description=request.data.get("description", "").strip(),
            default_consignor_name=request.data.get("default_consignor_name", "").strip(),
            default_consignor_gstin=request.data.get("default_consignor_gstin", "").strip(),
            default_consignor_address=request.data.get("default_consignor_address", "").strip(),
            default_consignee_name=request.data.get("default_consignee_name", "").strip(),
            default_consignee_gstin=request.data.get("default_consignee_gstin", "").strip(),
            default_consignee_address=request.data.get("default_consignee_address", "").strip(),
            default_goods_description=request.data.get("default_goods_description", "").strip(),
            default_package_type=request.data.get("default_package_type", "").strip(),
            default_freight_charges=request.data.get("default_freight_charges", {}),
            default_payment_type=request.data.get("default_payment_type", "TO_BE_BILLED"),
            default_delivery_instructions=request.data.get("default_delivery_instructions", "").strip(),
            is_active=request.data.get("is_active", True),
            created_by=request.user,
        )
        return Response({"id": str(template.id), "message": "LR template created successfully"}, status=201)


class LorryReceiptTemplateDetail(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, template_id):
        template = get_object_or_404(LorryReceiptTemplate.objects.filter(tenant=request.tenant), id=template_id)
        return Response({
            "id": str(template.id),
            "name": template.name,
            "description": template.description,
            "default_consignor_name": template.default_consignor_name,
            "default_consignor_gstin": template.default_consignor_gstin,
            "default_consignor_address": template.default_consignor_address,
            "default_consignee_name": template.default_consignee_name,
            "default_consignee_gstin": template.default_consignee_gstin,
            "default_consignee_address": template.default_consignee_address,
            "default_goods_description": template.default_goods_description,
            "default_package_type": template.default_package_type,
            "default_freight_charges": template.default_freight_charges,
            "default_payment_type": template.default_payment_type,
            "default_delivery_instructions": template.default_delivery_instructions,
            "is_active": template.is_active,
        })

    def put(self, request, template_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied("Only fleet managers or finance can update LR templates.")

        template = get_object_or_404(LorryReceiptTemplate.objects.filter(tenant=request.tenant), id=template_id)
        
        template.name = request.data.get("name", template.name).strip()
        template.description = request.data.get("description", template.description).strip()
        template.default_consignor_name = request.data.get("default_consignor_name", template.default_consignor_name).strip()
        template.default_consignor_gstin = request.data.get("default_consignor_gstin", template.default_consignor_gstin).strip()
        template.default_consignor_address = request.data.get("default_consignor_address", template.default_consignor_address).strip()
        template.default_consignee_name = request.data.get("default_consignee_name", template.default_consignee_name).strip()
        template.default_consignee_gstin = request.data.get("default_consignee_gstin", template.default_consignee_gstin).strip()
        template.default_consignee_address = request.data.get("default_consignee_address", template.default_consignee_address).strip()
        template.default_goods_description = request.data.get("default_goods_description", template.default_goods_description).strip()
        template.default_package_type = request.data.get("default_package_type", template.default_package_type).strip()
        template.default_freight_charges = request.data.get("default_freight_charges", template.default_freight_charges)
        template.default_payment_type = request.data.get("default_payment_type", template.default_payment_type)
        template.default_delivery_instructions = request.data.get("default_delivery_instructions", template.default_delivery_instructions).strip()
        template.is_active = request.data.get("is_active", template.is_active)
        template.save()
        return Response({"message": "LR template updated successfully"})

    def delete(self, request, template_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied("Only fleet managers or finance can delete LR templates.")
        template = get_object_or_404(LorryReceiptTemplate.objects.filter(tenant=request.tenant), id=template_id)
        template.delete()
        return Response({"message": "LR template deleted successfully"})


class LorryReceiptCreateFromTemplate(APIView):
    """POST /api/v1/fleet/lorry-receipts/from-template — Create LR using a template."""
    permission_classes = [HasTenantMembership]

    @transaction.atomic
    def post(self, request):
        if request.membership.role not in EDIT_ROLES:
            return Response({"error": "Transport operations edit access is required."}, status=403)
        
        template_id = request.data.get("template_id")
        if not template_id:
            raise ValidationError({"template_id": "Template ID is required."})
        
        template = get_object_or_404(LorryReceiptTemplate.objects.filter(tenant=request.tenant, is_active=True), id=template_id)
        
        order_id = request.data.get("order_id")
        if not order_id:
            raise ValidationError({"order_id": "Order ID is required."})
        
        order = get_object_or_404(TransportOrder.objects.filter(tenant=request.tenant), id=order_id)
        
        tenant = Tenant.objects.select_for_update().get(pk=request.tenant.pk)
        year = timezone.now().year
        sequence, _ = LorryReceiptSequence.objects.get_or_create(tenant=tenant, year=timezone.now().year)
        sequence = LorryReceiptSequence.objects.select_for_update().get(pk=sequence.pk)
        number = sequence.next_number
        sequence.next_number = number + 1
        sequence.save(update_fields=["next_number"])
        
        trip = FleetTrip.objects.filter(tenant=request.tenant, transport_order=order).select_related("vehicle", "driver").first()
        if trip is None:
            manifest = FleetTripManifestItem.objects.filter(tenant=request.tenant, order=order).exclude(
                status="CANCELLED",
            ).select_related("trip__vehicle", "trip__driver").order_by("created_at").first()
            trip = manifest.trip if manifest else None
        
        receipt = LorryReceipt.objects.create(
            tenant=request.tenant,
            branch=order.branch,
            order=order,
            trip=trip,
            lr_number=f"LR-{timezone.now().year}-{sequence.next_number - 1:06d}",
            customer_name=order.customer.name,
            origin=order.origin,
            destination=order.destination,
            trip_number=trip.trip_number if trip else "",
            vehicle_registration=trip.vehicle.registration_number if trip else "",
            driver_name=trip.driver.name if trip else "",
            consignor_name=template.default_consignor_name or order.customer.name,
            consignor_gstin=template.default_consignor_gstin,
            consignor_address=template.default_consignor_address,
            consignee_name=template.default_consignee_name or order.customer.name,
            consignee_gstin=template.default_consignee_gstin,
            consignee_address=template.default_consignee_address,
            goods_description=template.default_goods_description or order.cargo_description,
            package_type=template.default_package_type,
            freight_charges=template.default_freight_charges,
            payment_type=template.default_payment_type,
            delivery_instructions=template.default_delivery_instructions,
            lr_date=timezone.localdate(),
            freight_amount=order.agreed_amount or Decimal("0"),
            created_by=request.user,
        )
        
        return Response(serialize_lorry_receipt(receipt), status=201)


from django.db import transaction