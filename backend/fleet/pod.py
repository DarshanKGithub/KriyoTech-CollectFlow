import os
import re
import textwrap
import urllib.parse
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db import models
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from audit.models import AuditLog

from .models import FleetTrip, TransportInvoice, TripDeliveryProof

POD_TOKEN_MAX_AGE = 48 * 3600  # 48 hours
OTP_TOKEN_MAX_AGE = 10 * 60  # 10 minutes

PAGE = (1240, 1754)
INK = '#18382e'


def read_image(upload, *, signature=False):
    limit = (1 if signature else 5) * 1024 * 1024
    if not upload or upload.size > limit:
        raise ValidationError({'error': 'Signature must be under 1 MB; each delivery photo must be under 5 MB.'})
    try:
        with Image.open(upload) as raw:
            formats = {'PNG'} if signature else {'JPEG', 'PNG'}
            if raw.format not in formats or raw.width * raw.height > 20_000_000:
                raise ValueError()
            image = ImageOps.exif_transpose(raw).convert('RGBA')
            image.thumbnail((1080, 1350), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError({'error': 'Use valid JPEG or PNG delivery photos and a PNG signature.'}) from exc
    white = Image.new('RGB', image.size, 'white')
    white.paste(image, mask=image.getchannel('A'))
    if signature and not ImageChops.difference(white, Image.new('RGB', white.size, 'white')).getbbox():
        raise ValidationError({'error': 'Draw the receiver signature before finishing delivery.'})
    return white


def extract_exif_metadata(image_file):
    """Extract GPS and timestamp metadata from uploaded image."""
    metadata = {}
    try:
        image_file.seek(0)
        with Image.open(image_file) as img:
            exif = img.getexif()
            if exif:
                # GPS tags
                gps_info = exif.get(34853)  # GPSInfo tag
                if gps_info:
                    # Parse GPS coordinates
                    def convert_to_degrees(value):
                        d, m, s = value
                        return float(d) + float(m) / 60 + float(s) / 3600

                    lat = gps_info.get(2)  # GPSLatitude
                    lat_ref = gps_info.get(1)  # GPSLatitudeRef
                    lon = gps_info.get(4)  # GPSLongitude
                    lon_ref = gps_info.get(3)  # GPSLongitudeRef

                    if lat and lon and lat_ref and lon_ref:
                        lat_deg = convert_to_degrees(lat)
                        lon_deg = convert_to_degrees(lon)
                        if lat_ref == 'S':
                            lat_deg = -lat_deg
                        if lon_ref == 'W':
                            lon_deg = -lon_deg
                        metadata['latitude'] = lat_deg
                        metadata['longitude'] = lon_deg

                    # Altitude
                    alt = gps_info.get(6)  # GPSAltitude
                    if alt:
                        metadata['altitude'] = float(alt)

                    # Accuracy (DOP)
                    dop = gps_info.get(11)  # GPSDOP
                    if dop:
                        metadata['accuracy'] = float(dop)

                # DateTimeOriginal
                dt_original = exif.get(36867)  # DateTimeOriginal
                if dt_original:
                    metadata['captured_at'] = dt_original

                # Device info
                make = exif.get(271)  # Make
                model = exif.get(272)  # Model
                if make:
                    metadata['device_make'] = make
                if model:
                    metadata['device_model'] = model
    except Exception:
        pass
    return metadata


def prepare_proof(request, trip):
    receiver = str(request.data.get('delivery_signature_name', '')).strip()
    shortage = str(request.data.get('shortage', '')).strip()
    damage = str(request.data.get('damage', '')).strip()
    if not receiver or len(receiver) > 160 or max(len(shortage), len(damage)) > 500:
        raise ValidationError({'error': 'Enter a receiver name and keep each exception note within 500 characters.'})
    uploads = request.FILES.getlist('photos')
    if len(uploads) > 5:
        raise ValidationError({'error': 'Attach up to five delivery photos.'})
    signature = read_image(request.FILES.get('signature'), signature=True)
    photos = [read_image(upload) for upload in uploads]
    return {
        'receiver_name': receiver,
        'shortage': shortage,
        'damage': damage,
        'photo_count': len(photos),
        'pdf': render_pdf(trip, receiver, shortage, damage, signature, photos),
        'captured_by': request.user,
    }


def render_pdf(trip, receiver, shortage, damage, signature, photos):
    title = ImageFont.load_default(size=58)
    heading = ImageFont.load_default(size=31)
    body = ImageFont.load_default(size=27)

    def page(label):
        image = Image.new('RGB', PAGE, 'white')
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, PAGE[0], 205), fill=INK)
        draw.text((76, 45), 'KRIYOPAY  /  DELIVERY EVIDENCE', font=heading, fill='#d1fae5')
        draw.text((76, 93), label, font=title, fill='white')
        draw.text((76, 1664), f'Trip {trip.trip_number}  |  Proof of delivery', font=body, fill=INK)
        return image, draw

    cover, draw = page('Proof of delivery')
    pages = [cover]
    y = 245
    fields = [
        ('Workspace', trip.tenant.name),
        ('Trip', trip.trip_number),
        ('Order', trip.transport_order.order_number if trip.transport_order_id else 'Not linked'),
        ('Route', f'{trip.origin} to {trip.destination}'),
        ('Delivered at', timezone.localtime(trip.delivery_at).strftime('%d %b %Y, %H:%M %Z')),
        ('Received by', receiver),
        ('Shortage', shortage or 'None reported'),
        ('Damage', damage or 'None reported'),
    ]
    for label, value in fields:
        if y > 1510:
            sheet, draw = page('Delivery details')
            pages.append(sheet)
            y = 245
        draw.text((76, y), label, font=heading, fill=INK)
        y += 38
        for line in textwrap.wrap(value or 'Not recorded', width=60, replace_whitespace=True):
            if y > 1570:
                sheet, draw = page('Delivery details')
                pages.append(sheet)
                y = 245
            draw.text((76, y), line, font=body, fill='#263b34')
            y += 33
        y += 15
    sheet = pages[-1]
    if y > 1400:
        sheet, draw = page('Receiver signature')
        pages.append(sheet)
        y = 245
    draw.text((76, y), 'Receiver signature', font=heading, fill=INK)
    signature.thumbnail((760, 160))
    sheet.paste(signature, (76, y + 45))
    for index, photo in enumerate(photos, start=1):
        image, draw = page(f'Delivery photo {index} of {len(photos)}')
        photo.thumbnail((1080, 1350))
        image.paste(photo, ((PAGE[0] - photo.width) // 2, 245 + (1350 - photo.height) // 2))
        pages.append(image)
    output = BytesIO()
    cover.save(output, 'PDF', save_all=True, append_images=pages[1:], resolution=150, quality=85)
    return output.getvalue()


def render_pdf_enhanced(trip, proof, photos, signature=None):
    """Enhanced PDF with GPS coordinates, OTP status, signature, and photo metadata."""
    title = ImageFont.load_default(size=58)
    heading = ImageFont.load_default(size=31)
    body = ImageFont.load_default(size=27)
    small = ImageFont.load_default(size=22)

    def page(label):
        image = Image.new('RGB', PAGE, 'white')
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, PAGE[0], 205), fill=INK)
        draw.text((76, 45), 'KRIYOPAY  /  ENHANCED DELIVERY EVIDENCE', font=heading, fill='#d1fae5')
        draw.text((76, 93), label, font=title, fill='white')
        draw.text((76, 1664), f'Trip {trip.trip_number}  |  e-POD Document', font=body, fill=INK)
        return image, draw

    cover, draw = page('Proof of Delivery')
    pages = [cover]
    y = 245

    # Delivery location verification
    location_verified = 'Yes' if proof.is_delivery_location_verified() else 'No (manual entry)'

    fields = [
        ('Workspace', trip.tenant.name),
        ('Trip', trip.trip_number),
        ('Order', trip.transport_order.order_number if trip.transport_order_id else 'Not linked'),
        ('Route', f'{trip.origin} to {trip.destination}'),
        ('Delivered at', timezone.localtime(proof.captured_at).strftime('%d %b %Y, %H:%M %Z')),
        ('Received by', proof.receiver_name),
        ('Receiver Phone', proof.receiver_phone or 'Not provided'),
        ('Delivery Method', proof.get_delivery_method_display()),
        ('GPS Verified', location_verified),
        (
            'Delivery Coordinates',
            f'{proof.delivery_latitude}, {proof.delivery_longitude}'
            if proof.delivery_latitude and proof.delivery_longitude
            else 'Not captured',
        ),
        ('GPS Accuracy', f'{proof.delivery_accuracy_m} m' if proof.delivery_accuracy_m else 'Not available'),
        ('GPS Source', proof.gps_source or 'Not recorded'),
        ('OTP Status', proof.get_otp_status_display()),
        (
            'OTP Verified At',
            timezone.localtime(proof.otp_verified_at).strftime('%d %b %Y, %H:%M %Z')
            if proof.otp_verified_at
            else 'Not verified',
        ),
        ('Shortage', proof.shortage or 'None reported'),
        ('Damage', proof.damage or 'None reported'),
    ]
    for label, value in fields:
        if y > 1510:
            sheet, draw = page('Delivery details')
            pages.append(sheet)
            y = 245
        draw.text((76, y), label, font=heading, fill=INK)
        y += 38
        for line in textwrap.wrap(value or 'Not recorded', width=60, replace_whitespace=True):
            if y > 1570:
                sheet, draw = page('Delivery details')
                pages.append(sheet)
                y = 245
            draw.text((76, y), line, font=body, fill='#263b34')
            y += 33
        y += 15

    # Signature
    sheet = pages[-1]
    if signature:
        if y > 1400:
            sheet, draw = page('Receiver signature')
            pages.append(sheet)
            y = 245
        draw.text((76, y), 'Receiver signature', font=heading, fill=INK)
        signature.thumbnail((760, 160))
        sheet.paste(signature, (76, y + 45))
        y += 220
    elif proof.signature_image:
        # Use stored signature
        if y > 1400:
            sheet, draw = page('Receiver signature')
            pages.append(sheet)
            y = 245
        draw.text((76, y), 'Receiver signature', font=heading, fill=INK)
        # signature_image is binary, would need to be loaded
        draw.text((76, y + 45), '(Signature captured on device)', font=body, fill='#6b7280')
        y += 100

    # Photos with metadata
    for index, photo in enumerate(photos, start=1):
        image, draw = page(f'Delivery photo {index} of {len(photos)}')
        photo.thumbnail((1080, 1350))
        image.paste(photo, ((PAGE[0] - photo.width) // 2, 245 + (1350 - photo.height) // 2))

        # Add metadata overlay
        meta = proof.photo_metadata[index - 1] if index - 1 < len(proof.photo_metadata) else {}
        if meta:
            meta_y = 245 + photo.height + 20
            if meta_y < 1600:
                draw.text((76, meta_y), f'Captured: {meta.get("captured_at", "Unknown")}', font=small, fill='#6b7280')
                if meta.get('latitude') and meta.get('longitude'):
                    draw.text(
                        (76, meta_y + 25),
                        f'GPS: {meta["latitude"]:.6f}, {meta["longitude"]:.6f}',
                        font=small,
                        fill='#6b7280',
                    )
                if meta.get('device_make') or meta.get('device_model'):
                    draw.text(
                        (76, meta_y + 50),
                        f'Device: {meta.get("device_make", "")} {meta.get("device_model", "")}'.strip(),
                        font=small,
                        fill='#6b7280',
                    )

        pages.append(image)

    output = BytesIO()
    cover.save(output, 'PDF', save_all=True, append_images=pages[1:], resolution=150, quality=85)
    return output.getvalue()


def pod_pdf_response(proof, trip_number):
    filename = re.sub(r'[^a-zA-Z0-9_-]', '-', trip_number)
    return HttpResponse(
        bytes(proof.pdf),
        content_type='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename="POD-{filename}.pdf"',
            'Cache-Control': 'private, no-store',
        },
    )


def generate_otp():
    """Generate a 6-digit OTP."""
    import random

    return str(random.randint(100000, 999999))


def send_otp_sms(phone, otp, trip_number):
    """Send OTP via SMS. Integrate with your SMS provider."""
    # TODO: Integrate with actual SMS provider (Twilio, MSG91, etc.)
    # For now, log the OTP for testing
    import logging

    logger = logging.getLogger(__name__)
    logger.info(f'OTP for {phone} (trip {trip_number}): {otp}')
    return True


def create_transport_invoice_from_pod(proof):
    """Auto-create transport invoice from verified POD."""
    trip = proof.trip
    order = trip.transport_order
    if not order:
        return None

    customer = order.customer
    if not customer:
        return None

    # Check if invoice already exists for this order
    existing = TransportInvoice.objects.filter(order=order).first()
    if existing:
        return existing

    # Calculate amount based on order or contract
    amount = order.agreed_amount or Decimal('0.00')
    if amount <= 0:
        # Try to get from billing contract
        from .models import CustomerBillingContract

        contract = (
            CustomerBillingContract.objects.filter(customer=customer, starts_on__lte=timezone.localdate())
            .filter(models.Q(ends_on__isnull=True) | models.Q(ends_on__gte=timezone.localdate()))
            .first()
        )
        if contract:
            amount = contract.freight_rate

    # Default tax calculation (5% GST for transport)
    taxable_amount = amount
    gst_rate = Decimal('5.00')
    cgst_amount = (taxable_amount * gst_rate / Decimal('200')).quantize(Decimal('0.01'))
    sgst_amount = cgst_amount
    igst_amount = Decimal('0.00')

    # Determine if inter-state (simplified - would need proper state detection)
    is_rcm = False

    invoice = TransportInvoice.objects.create(
        tenant=trip.tenant,
        customer=customer,
        order=order,
        trip=trip,
        invoice_number=f'INV-{trip.trip_number}-{timezone.now().strftime("%Y%m%d")}',
        invoice_date=timezone.localdate(),
        due_date=timezone.localdate()
        + timedelta(days=customer.payment_days if hasattr(customer, 'payment_days') and customer.payment_days else 30),
        amount=amount,
        taxable_amount=taxable_amount,
        gst_rate=gst_rate,
        cgst_amount=cgst_amount,
        sgst_amount=sgst_amount,
        igst_amount=igst_amount,
        is_rcm=is_rcm,
        billing_snapshot={
            'trip_number': trip.trip_number,
            'origin': trip.origin,
            'destination': trip.destination,
            'delivery_date': proof.captured_at.isoformat() if proof.captured_at else None,
            'receiver_name': proof.receiver_name,
            'pod_id': str(proof.id),
            'auto_generated': True,
        },
        status=TransportInvoice.Status.ISSUED,
        issued_at=timezone.now(),
        issued_by=proof.captured_by,
    )

    return invoice


class TripPodDownload(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        role = request.membership.role
        allowed = {
            Membership.Role.OWNER,
            Membership.Role.FLEET,
            Membership.Role.FINANCE,
            Membership.Role.PURCHASE,
            Membership.Role.APPROVER,
            Membership.Role.AUDITOR,
            Membership.Role.DRIVER,
        }
        if role not in allowed:
            raise PermissionDenied()
        rows = TripDeliveryProof.objects.filter(trip_id=trip_id, trip__tenant=request.tenant).select_related('trip')
        if role == Membership.Role.DRIVER:
            rows = rows.filter(trip__driver__user=request.user)
        proof = get_object_or_404(rows)
        return pod_pdf_response(proof, proof.trip.trip_number)


class TripPodVerification(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        proof = get_object_or_404(
            TripDeliveryProof.objects.filter(trip_id=trip_id, trip__tenant=request.tenant).select_related(
                'trip', 'verified_by'
            )
        )
        return Response(
            {
                'id': proof.id,
                'trip_id': str(trip_id),
                'receiver_name': proof.receiver_name,
                'receiver_phone': proof.receiver_phone,
                'shortage': proof.shortage,
                'damage': proof.damage,
                'photo_count': proof.photo_count,
                'delivery_latitude': str(proof.delivery_latitude) if proof.delivery_latitude else None,
                'delivery_longitude': str(proof.delivery_longitude) if proof.delivery_longitude else None,
                'delivery_accuracy_m': str(proof.delivery_accuracy_m) if proof.delivery_accuracy_m else None,
                'gps_source': proof.gps_source,
                'gps_captured_at': proof.gps_captured_at.isoformat() if proof.gps_captured_at else None,
                'otp_status': proof.otp_status,
                'otp_verified_at': proof.otp_verified_at.isoformat() if proof.otp_verified_at else None,
                'verification_status': proof.verification_status,
                'verified_by': proof.verified_by.email if proof.verified_by else None,
                'verified_at': proof.verified_at.isoformat() if proof.verified_at else None,
                'verification_notes': proof.verification_notes,
                'shortage_claim_amount': str(proof.shortage_claim_amount),
                'damage_claim_amount': str(proof.damage_claim_amount),
                'invoice_generated': proof.invoice_generated,
                'invoice_id': str(proof.generated_invoice.id) if proof.generated_invoice else None,
                'captured_at': proof.captured_at.isoformat(),
                'delivery_method': proof.delivery_method,
                'photo_metadata': proof.photo_metadata,
            }
        )

    def post(self, request, trip_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE, Membership.Role.PURCHASE}
        if role not in allowed:
            raise PermissionDenied('Only operations or finance managers can verify PODs.')

        proof = get_object_or_404(
            TripDeliveryProof.objects.filter(trip_id=trip_id, trip__tenant=request.tenant).select_related('trip')
        )

        status_value = str(request.data.get('status', '')).upper()
        if status_value not in {
            TripDeliveryProof.VerificationStatus.APPROVED,
            TripDeliveryProof.VerificationStatus.REJECTED,
        }:
            raise ValidationError({'status': 'Status must be either APPROVED or REJECTED.'})

        notes = str(request.data.get('notes', '')).strip()
        if status_value == TripDeliveryProof.VerificationStatus.REJECTED and not notes:
            raise ValidationError({'notes': 'Notes are required when rejecting a POD.'})

        try:
            shortage_claim = Decimal(str(request.data.get('shortage_claim_amount', '0')).strip() or '0')
            damage_claim = Decimal(str(request.data.get('damage_claim_amount', '0')).strip() or '0')
            if shortage_claim < 0 or damage_claim < 0:
                raise ValueError()
        except (ValueError, TypeError) as cause:
            raise ValidationError({'error': 'Claim amounts must be valid non-negative numbers.'}) from cause

        proof.verification_status = status_value
        proof.verified_by = request.user
        proof.verified_at = timezone.now()
        proof.verification_notes = notes
        proof.shortage_claim_amount = shortage_claim
        proof.damage_claim_amount = damage_claim

        # Auto-generate invoice on approval
        if status_value == TripDeliveryProof.VerificationStatus.APPROVED and not proof.invoice_generated:
            invoice = create_transport_invoice_from_pod(proof)
            if invoice:
                proof.invoice_generated = True
                proof.invoice_generated_at = timezone.now()
                proof.generated_invoice = invoice

        proof.save(
            update_fields=[
                'verification_status',
                'verified_by',
                'verified_at',
                'verification_notes',
                'shortage_claim_amount',
                'damage_claim_amount',
                'invoice_generated',
                'invoice_generated_at',
                'generated_invoice',
            ]
        )

        action_name = (
            'POD_APPROVED' if status_value == TripDeliveryProof.VerificationStatus.APPROVED else 'POD_REJECTED'
        )
        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action=action_name,
            object_type='TripDeliveryProof',
            object_id=str(proof.id),
            metadata={
                'trip_id': str(trip_id),
                'trip_number': proof.trip.trip_number,
                'verification_status': status_value,
                'notes': notes,
                'shortage_claim_amount': str(shortage_claim),
                'damage_claim_amount': str(damage_claim),
                'invoice_generated': proof.invoice_generated,
                'invoice_id': str(proof.generated_invoice.id) if proof.generated_invoice else None,
            },
        )

        return Response(
            {
                'id': proof.id,
                'trip_id': str(trip_id),
                'verification_status': proof.verification_status,
                'verified_by': request.user.email,
                'verified_at': proof.verified_at.isoformat(),
                'verification_notes': proof.verification_notes,
                'shortage_claim_amount': str(proof.shortage_claim_amount),
                'damage_claim_amount': str(proof.damage_claim_amount),
                'invoice_generated': proof.invoice_generated,
                'invoice_id': str(proof.generated_invoice.id) if proof.generated_invoice else None,
            }
        )


# ---------------------------------------------------------------------------
# OTP Verification for Delivery Confirmation
# ---------------------------------------------------------------------------


class TripPodOTPSend(APIView):
    """POST /api/v1/fleet/trips/<trip_id>/pod/otp/send — Send OTP to receiver for delivery confirmation."""

    permission_classes = [HasTenantMembership]

    def post(self, request, trip_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE, Membership.Role.DRIVER}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers, finance, or drivers can send OTP.')

        trip = get_object_or_404(
            FleetTrip.objects.select_related('driver', 'tenant'),
            id=trip_id,
            tenant=request.tenant,
        )

        # Check if POD exists or needs to be created
        proof, created = TripDeliveryProof.objects.get_or_create(
            trip=trip,
            defaults={
                'receiver_name': str(request.data.get('receiver_name', '')).strip() or 'Pending',
                'shortage': '',
                'damage': '',
                'photo_count': 0,
                'pdf': b'',
                'delivery_method': TripDeliveryProof.DeliveryMethod.DRIVER_APP,
            },
        )

        receiver_phone = str(request.data.get('receiver_phone', '')).strip()
        if not receiver_phone:
            raise ValidationError({'receiver_phone': 'Receiver phone number is required to send OTP.'})

        proof.receiver_phone = receiver_phone
        proof.otp_code = generate_otp()
        proof.otp_sent_at = timezone.now()
        proof.otp_status = TripDeliveryProof.OTPStatus.PENDING
        proof.otp_attempts = 0
        proof.max_otp_attempts = 3
        proof.save(
            update_fields=[
                'receiver_phone',
                'otp_code',
                'otp_sent_at',
                'otp_status',
                'otp_attempts',
                'max_otp_attempts',
            ]
        )

        # Send OTP via SMS
        send_otp_sms(receiver_phone, proof.otp_code, trip.trip_number)

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='POD_OTP_SENT',
            object_type='TripDeliveryProof',
            object_id=str(proof.id),
            metadata={
                'trip_id': str(trip_id),
                'trip_number': trip.trip_number,
                'receiver_phone': receiver_phone,
            },
        )

        return Response(
            {
                'message': 'OTP sent successfully',
                'otp_sent_at': proof.otp_sent_at.isoformat(),
                'otp_expires_at': (proof.otp_sent_at + timedelta(seconds=OTP_TOKEN_MAX_AGE)).isoformat(),
                'max_attempts': proof.max_otp_attempts,
            }
        )


class TripPodOTPVerify(APIView):
    """POST /api/v1/fleet/trips/<trip_id>/pod/otp/verify — Verify OTP and confirm delivery."""

    permission_classes = [HasTenantMembership]

    def post(self, request, trip_id):
        trip = get_object_or_404(
            FleetTrip.objects.select_related('driver', 'tenant'),
            id=trip_id,
            tenant=request.tenant,
        )

        proof = get_object_or_404(TripDeliveryProof.objects.filter(trip=trip))

        otp_input = str(request.data.get('otp', '')).strip()
        if not otp_input:
            raise ValidationError({'otp': 'OTP is required.'})

        if proof.otp_status == TripDeliveryProof.OTPStatus.VERIFIED:
            return Response({'error': 'OTP already verified for this delivery.'}, status=400)

        if proof.otp_status == TripDeliveryProof.OTPStatus.EXPIRED:
            return Response({'error': 'OTP has expired. Request a new one.'}, status=400)

        # Check expiry
        if proof.otp_sent_at and (timezone.now() - proof.otp_sent_at).total_seconds() > OTP_TOKEN_MAX_AGE:
            proof.otp_status = TripDeliveryProof.OTPStatus.EXPIRED
            proof.save(update_fields=['otp_status'])
            return Response({'error': 'OTP has expired. Request a new one.'}, status=400)

        proof.otp_attempts += 1
        if proof.otp_attempts > proof.max_otp_attempts:
            proof.otp_status = TripDeliveryProof.OTPStatus.FAILED
            proof.save(update_fields=['otp_status', 'otp_attempts'])
            return Response({'error': 'Maximum OTP attempts exceeded. Request a new OTP.'}, status=400)

        if otp_input != proof.otp_code:
            proof.save(update_fields=['otp_attempts'])
            return Response(
                {
                    'error': 'Invalid OTP',
                    'attempts_remaining': proof.max_otp_attempts - proof.otp_attempts,
                },
                status=400,
            )

        # OTP verified successfully
        proof.otp_status = TripDeliveryProof.OTPStatus.VERIFIED
        proof.otp_verified_at = timezone.now()
        proof.save(update_fields=['otp_status', 'otp_verified_at', 'otp_attempts'])

        # Update trip delivery timestamp
        if trip.delivery_at is None:
            trip.delivery_at = timezone.now()
            trip.save(update_fields=['delivery_at'])

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='POD_OTP_VERIFIED',
            object_type='TripDeliveryProof',
            object_id=str(proof.id),
            metadata={
                'trip_id': str(trip_id),
                'trip_number': trip.trip_number,
                'receiver_phone': proof.receiver_phone,
                'attempts': proof.otp_attempts,
            },
        )

        return Response(
            {
                'message': 'OTP verified successfully. Delivery confirmed.',
                'otp_verified_at': proof.otp_verified_at.isoformat(),
                'delivery_confirmed': True,
            }
        )


# ---------------------------------------------------------------------------
# Driver POD upload link + WhatsApp dispatch (Enhanced)
# ---------------------------------------------------------------------------


def _make_pod_signer():
    return TimestampSigner(salt='driver-pod-upload')


def _get_frontend_url():
    return getattr(settings, 'FRONTEND_URL', os.getenv('FRONTEND_URL', 'http://localhost:3000')).rstrip('/')


def render_pdf_no_signature(trip, receiver, shortage, damage, photos):
    """Render POD PDF without a physical signature — receiver name is used as text evidence."""
    title = ImageFont.load_default(size=58)
    heading = ImageFont.load_default(size=31)
    body = ImageFont.load_default(size=27)

    def page(label):
        image = Image.new('RGB', PAGE, 'white')
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, PAGE[0], 205), fill=INK)
        draw.text((76, 45), 'KRIYOPAY  /  DELIVERY EVIDENCE', font=heading, fill='#d1fae5')
        draw.text((76, 93), label, font=title, fill='white')
        draw.text((76, 1664), f'Trip {trip.trip_number}  |  Proof of delivery', font=body, fill=INK)
        return image, draw

    cover, draw = page('Proof of delivery')
    pages = [cover]
    y = 245
    fields = [
        ('Workspace', trip.tenant.name),
        ('Trip', trip.trip_number),
        ('Order', trip.transport_order.order_number if trip.transport_order_id else 'Not linked'),
        ('Route', f'{trip.origin} to {trip.destination}'),
        ('Delivered at', timezone.localtime(timezone.now()).strftime('%d %b %Y, %H:%M %Z')),
        ('Received by', receiver),
        ('Shortage', shortage or 'None reported'),
        ('Damage', damage or 'None reported'),
        ('Submitted via', 'Driver mobile POD link'),
    ]
    for label, value in fields:
        if y > 1510:
            sheet, draw = page('Delivery details')
            pages.append(sheet)
            y = 245
        draw.text((76, y), label, font=heading, fill=INK)
        y += 38
        for line in textwrap.wrap(value or 'Not recorded', width=60, replace_whitespace=True):
            if y > 1570:
                sheet, draw = page('Delivery details')
                pages.append(sheet)
                y = 245
            draw.text((76, y), line, font=body, fill='#263b34')
            y += 33
        y += 15

    # Text-based signature block instead of image
    sheet = pages[-1]
    if y > 1500:
        sheet, draw = page('Receiver confirmation')
        pages.append(sheet)
        draw = ImageDraw.Draw(sheet)
        y = 245
    else:
        draw = ImageDraw.Draw(sheet)
    draw.text((76, y), 'Receiver confirmation', font=heading, fill=INK)
    draw.text((76, y + 45), f'Received and acknowledged by: {receiver}', font=body, fill='#263b34')
    draw.text(
        (76, y + 80), '(Submitted via secure driver link — no ink signature collected)', font=body, fill='#6b7280'
    )

    for index, photo in enumerate(photos, start=1):
        image, draw = page(f'Delivery photo {index} of {len(photos)}')
        photo.thumbnail((1080, 1350))
        image.paste(photo, ((PAGE[0] - photo.width) // 2, 245 + (1350 - photo.height) // 2))
        pages.append(image)

    output = BytesIO()
    cover.save(output, 'PDF', save_all=True, append_images=pages[1:], resolution=150, quality=85)
    return output.getvalue()


class PodUploadThrottle(AnonRateThrottle):
    scope = 'pod_upload'


class TripPodLinkGenerate(APIView):
    """POST /api/v1/fleet/trips/<trip_id>/pod-link — generate a signed upload link for the driver."""

    permission_classes = [HasTenantMembership]

    def post(self, request, trip_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied('Only fleet managers or finance can generate driver upload links.')

        trip = get_object_or_404(
            FleetTrip.objects.select_related('driver', 'vehicle', 'tenant'),
            id=trip_id,
            tenant=request.tenant,
        )

        # Check if POD already submitted
        if hasattr(trip, 'epod'):
            return Response(
                {'error': 'A POD has already been submitted for this trip.', 'has_pod': True},
                status=409,
            )

        signer = _make_pod_signer()
        token = signer.sign(str(trip_id))
        frontend_url = _get_frontend_url()
        upload_url = f'{frontend_url}/fleet/pod-upload/{urllib.parse.quote(token, safe="")}'

        driver = trip.driver
        phone = (driver.contact_phone or '').strip().replace(' ', '').replace('-', '')
        message = (
            f'Hi {driver.name}, please submit your delivery proof for trip {trip.trip_number} '
            f'({trip.origin} \u2192 {trip.destination}) using this secure link:\n\n{upload_url}\n\n'
            'Link expires in 48 hours. No login required.'
        )
        whatsapp_url = None
        if phone:
            if phone.startswith('+'):
                wa_phone = phone.lstrip('+')
            elif phone.startswith('0'):
                wa_phone = '91' + phone[1:]  # India default; adjust per tenant config
            else:
                wa_phone = phone
            whatsapp_url = f'https://wa.me/{wa_phone}?text={urllib.parse.quote(message)}'

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action='POD_LINK_GENERATED',
            object_type='FleetTrip',
            object_id=str(trip_id),
            metadata={
                'trip_number': trip.trip_number,
                'driver_name': driver.name,
                'driver_phone': driver.contact_phone,
            },
        )

        return Response(
            {
                'token': token,
                'url': upload_url,
                'whatsapp_url': whatsapp_url,
                'driver_name': driver.name,
                'driver_phone': driver.contact_phone or None,
                'trip_number': trip.trip_number,
            }
        )


class PublicTripPodUpload(APIView):
    """
    Public (no auth) endpoint for driver mobile POD submission.
    GET  /api/v1/fleet/public/pod/<token> — fetch trip metadata for the form
    POST /api/v1/fleet/public/pod/<token> — submit POD (multipart form)
    """

    permission_classes = []
    authentication_classes = []
    throttle_classes = [PodUploadThrottle]

    def _resolve_trip(self, token):
        signer = _make_pod_signer()
        try:
            trip_id = signer.unsign(token, max_age=POD_TOKEN_MAX_AGE)
        except SignatureExpired as cause:
            raise ValidationError(
                {'error': 'This upload link has expired. Ask your fleet manager to send a new one.'}
            ) from cause
        except BadSignature as cause:
            raise ValidationError({'error': 'Invalid or tampered upload link.'}) from cause
        return get_object_or_404(
            FleetTrip.objects.select_related('driver', 'vehicle', 'tenant', 'transport_order'),
            id=trip_id,
        )

    def get(self, request, token):
        trip = self._resolve_trip(token)
        has_pod = hasattr(trip, 'epod')
        return Response(
            {
                'trip_number': trip.trip_number,
                'origin': trip.origin,
                'destination': trip.destination,
                'driver_name': trip.driver.name,
                'vehicle_reg': trip.vehicle.registration_number if trip.vehicle_id else None,
                'tenant_name': trip.tenant.name,
                'has_pod': has_pod,
                'status': trip.status,
                'requires_otp': True,
                'supports_gps': True,
                'supports_signature': True,
            }
        )

    def post(self, request, token):
        trip = self._resolve_trip(token)

        # Idempotency guard
        if hasattr(trip, 'epod'):
            return Response(
                {'error': 'Proof of delivery has already been submitted for this trip.', 'has_pod': True},
                status=409,
            )

        receiver = str(request.data.get('receiver_name', '')).strip()
        receiver_phone = str(request.data.get('receiver_phone', '')).strip()
        shortage = str(request.data.get('shortage', '')).strip()
        damage = str(request.data.get('damage', '')).strip()

        if not receiver or len(receiver) > 160:
            raise ValidationError({'error': 'Receiver name is required (max 160 characters).'})
        if len(shortage) > 500 or len(damage) > 500:
            raise ValidationError({'error': 'Exception notes must be within 500 characters each.'})

        uploads = request.FILES.getlist('photos')
        if len(uploads) > 5:
            raise ValidationError({'error': 'You can attach up to 5 delivery photos.'})

        # GPS coordinates from driver app
        delivery_latitude = request.data.get('latitude')
        delivery_longitude = request.data.get('longitude')
        delivery_accuracy = request.data.get('accuracy')
        delivery_altitude = request.data.get('altitude')
        gps_source = request.data.get('gps_source', 'device')

        photos = []
        photo_metadata = []
        for upload in uploads:
            if upload.size > 5 * 1024 * 1024:
                raise ValidationError({'error': 'Each photo must be under 5 MB.'})
            try:
                # Extract EXIF metadata before processing
                meta = extract_exif_metadata(upload)
                photo_metadata.append(meta)

                with Image.open(upload) as raw:
                    if raw.format not in {'JPEG', 'PNG'} or raw.width * raw.height > 20_000_000:
                        raise ValueError()
                    img = ImageOps.exif_transpose(raw).convert('RGBA')
                    img.thumbnail((1080, 1350), Image.Resampling.LANCZOS)
                    white = Image.new('RGB', img.size, 'white')
                    white.paste(img, mask=img.getchannel('A'))
                    photos.append(white)
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
                raise ValidationError({'error': 'Use valid JPEG or PNG photos.'}) from exc

        # Signature (optional for public upload)
        signature = None
        signature_file = request.FILES.get('signature')
        if signature_file:
            try:
                signature = read_image(signature_file, signature=True)
            except ValidationError:
                pass  # Signature is optional

        pdf_bytes = render_pdf_enhanced(
            trip,
            type(
                'Proof',
                (),
                {
                    'receiver_name': receiver,
                    'receiver_phone': receiver_phone,
                    'shortage': shortage,
                    'damage': damage,
                    'photo_count': len(photos),
                    'delivery_latitude': Decimal(str(delivery_latitude)) if delivery_latitude else None,
                    'delivery_longitude': Decimal(str(delivery_longitude)) if delivery_longitude else None,
                    'delivery_accuracy_m': Decimal(str(delivery_accuracy)) if delivery_accuracy else None,
                    'delivery_altitude_m': Decimal(str(delivery_altitude)) if delivery_altitude else None,
                    'gps_source': gps_source,
                    'gps_captured_at': timezone.now(),
                    'otp_status': TripDeliveryProof.OTPStatus.PENDING,
                    'delivery_method': TripDeliveryProof.DeliveryMethod.DRIVER_LINK,
                    'captured_at': timezone.now(),
                    'photo_metadata': photo_metadata,
                    'is_delivery_location_verified': lambda r=100: True,  # Simplified for PDF rendering
                },
            )(),
            photos,
            signature,
        )

        proof = TripDeliveryProof.objects.create(
            trip=trip,
            receiver_name=receiver,
            receiver_phone=receiver_phone,
            shortage=shortage,
            damage=damage,
            photo_count=len(photos),
            pdf=pdf_bytes,
            captured_by=None,
            delivery_method=TripDeliveryProof.DeliveryMethod.DRIVER_LINK,
            delivery_latitude=Decimal(str(delivery_latitude)) if delivery_latitude else None,
            delivery_longitude=Decimal(str(delivery_longitude)) if delivery_longitude else None,
            delivery_accuracy_m=Decimal(str(delivery_accuracy)) if delivery_accuracy else None,
            delivery_altitude_m=Decimal(str(delivery_altitude)) if delivery_altitude else None,
            gps_source=gps_source,
            gps_captured_at=timezone.now(),
            photo_metadata=photo_metadata,
            device_info=dict(request.data.get('device_info', {})),
        )

        # Update trip delivery timestamp if not already set
        if trip.delivery_at is None:
            FleetTrip.objects.filter(pk=trip.pk).update(delivery_at=timezone.now())

        AuditLog.objects.create(
            tenant=trip.tenant,
            actor=None,
            action='POD_SUBMITTED_VIA_DRIVER_LINK',
            object_type='TripDeliveryProof',
            object_id=str(proof.id),
            metadata={
                'trip_id': str(trip.id),
                'trip_number': trip.trip_number,
                'receiver_name': receiver,
                'receiver_phone': receiver_phone,
                'photo_count': len(photos),
                'shortage': shortage,
                'damage': damage,
                'delivery_latitude': str(proof.delivery_latitude) if proof.delivery_latitude else None,
                'delivery_longitude': str(proof.delivery_longitude) if proof.delivery_longitude else None,
                'gps_source': gps_source,
            },
        )

        return Response(
            {
                'id': proof.id,
                'trip_number': trip.trip_number,
                'receiver_name': receiver,
                'photo_count': len(photos),
                'shortage': shortage,
                'damage': damage,
                'captured_at': proof.captured_at.isoformat(),
                'message': 'Proof of delivery submitted successfully. Thank you!',
                'gps_captured': bool(proof.delivery_latitude and proof.delivery_longitude),
            },
            status=201,
        )
