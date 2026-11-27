from io import BytesIO
from decimal import Decimal
import os
import re
import textwrap
import urllib.parse

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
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
from .models import FleetTrip, TripDeliveryProof

POD_TOKEN_MAX_AGE = 48 * 3600  # 48 hours

PAGE = (1240, 1754)
INK = "#18382e"


def read_image(upload, *, signature=False):
    limit = (1 if signature else 5) * 1024 * 1024
    if not upload or upload.size > limit:
        raise ValidationError({"error": "Signature must be under 1 MB; each delivery photo must be under 5 MB."})
    try:
        with Image.open(upload) as raw:
            formats = {"PNG"} if signature else {"JPEG", "PNG"}
            if raw.format not in formats or raw.width * raw.height > 20_000_000:
                raise ValueError()
            image = ImageOps.exif_transpose(raw).convert("RGBA")
            image.thumbnail((1080, 1350), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError({"error": "Use valid JPEG or PNG delivery photos and a PNG signature."}) from exc
    white = Image.new("RGB", image.size, "white")
    white.paste(image, mask=image.getchannel("A"))
    if signature and not ImageChops.difference(white, Image.new("RGB", white.size, "white")).getbbox():
        raise ValidationError({"error": "Draw the receiver signature before finishing delivery."})
    return white


def prepare_proof(request, trip):
    receiver = str(request.data.get("delivery_signature_name", "")).strip()
    shortage = str(request.data.get("shortage", "")).strip()
    damage = str(request.data.get("damage", "")).strip()
    if not receiver or len(receiver) > 160 or max(len(shortage), len(damage)) > 500:
        raise ValidationError({"error": "Enter a receiver name and keep each exception note within 500 characters."})
    uploads = request.FILES.getlist("photos")
    if len(uploads) > 5:
        raise ValidationError({"error": "Attach up to five delivery photos."})
    signature = read_image(request.FILES.get("signature"), signature=True)
    photos = [read_image(upload) for upload in uploads]
    return {
        "receiver_name": receiver, "shortage": shortage, "damage": damage, "photo_count": len(photos),
        "pdf": render_pdf(trip, receiver, shortage, damage, signature, photos), "captured_by": request.user,
    }


def render_pdf(trip, receiver, shortage, damage, signature, photos):
    title = ImageFont.load_default(size=58)
    heading = ImageFont.load_default(size=31)
    body = ImageFont.load_default(size=27)

    def page(label):
        image = Image.new("RGB", PAGE, "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, PAGE[0], 205), fill=INK)
        draw.text((76, 45), "KRIYOPAY  /  DELIVERY EVIDENCE", font=heading, fill="#d1fae5")
        draw.text((76, 93), label, font=title, fill="white")
        draw.text((76, 1664), f"Trip {trip.trip_number}  |  Proof of delivery", font=body, fill=INK)
        return image, draw

    cover, draw = page("Proof of delivery")
    pages = [cover]
    y = 245
    fields = [
        ("Workspace", trip.tenant.name),
        ("Trip", trip.trip_number),
        ("Order", trip.transport_order.order_number if trip.transport_order_id else "Not linked"),
        ("Route", f"{trip.origin} to {trip.destination}"),
        ("Delivered at", timezone.localtime(trip.delivery_at).strftime("%d %b %Y, %H:%M %Z")),
        ("Received by", receiver),
        ("Shortage", shortage or "None reported"),
        ("Damage", damage or "None reported"),
    ]
    for label, value in fields:
        if y > 1510:
            sheet, draw = page("Delivery details")
            pages.append(sheet)
            y = 245
        draw.text((76, y), label, font=heading, fill=INK)
        y += 38
        for line in textwrap.wrap(value or "Not recorded", width=60, replace_whitespace=True):
            if y > 1570:
                sheet, draw = page("Delivery details")
                pages.append(sheet)
                y = 245
            draw.text((76, y), line, font=body, fill="#263b34")
            y += 33
        y += 15
    sheet = pages[-1]
    if y > 1400:
        sheet, draw = page("Receiver signature")
        pages.append(sheet)
        y = 245
    draw.text((76, y), "Receiver signature", font=heading, fill=INK)
    signature.thumbnail((760, 160))
    sheet.paste(signature, (76, y + 45))
    for index, photo in enumerate(photos, start=1):
        image, draw = page(f"Delivery photo {index} of {len(photos)}")
        photo.thumbnail((1080, 1350))
        image.paste(photo, ((PAGE[0] - photo.width) // 2, 245 + (1350 - photo.height) // 2))
        pages.append(image)
    output = BytesIO()
    cover.save(output, "PDF", save_all=True, append_images=pages[1:], resolution=150, quality=85)
    return output.getvalue()


def pod_pdf_response(proof, trip_number):
    filename = re.sub(r"[^a-zA-Z0-9_-]", "-", trip_number)
    return HttpResponse(bytes(proof.pdf), content_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="POD-{filename}.pdf"',
        "Cache-Control": "private, no-store",
    })


class TripPodDownload(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        role = request.membership.role
        allowed = {
            Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE,
            Membership.Role.PURCHASE, Membership.Role.APPROVER, Membership.Role.AUDITOR, Membership.Role.DRIVER,
        }
        if role not in allowed:
            raise PermissionDenied()
        rows = TripDeliveryProof.objects.filter(trip_id=trip_id, trip__tenant=request.tenant).select_related("trip")
        if role == Membership.Role.DRIVER:
            rows = rows.filter(trip__driver__user=request.user)
        proof = get_object_or_404(rows)
        return pod_pdf_response(proof, proof.trip.trip_number)


class TripPodVerification(APIView):
    permission_classes = [HasTenantMembership]

    def get(self, request, trip_id):
        proof = get_object_or_404(
            TripDeliveryProof.objects.filter(trip_id=trip_id, trip__tenant=request.tenant).select_related("trip", "verified_by")
        )
        return Response({
            "id": proof.id,
            "trip_id": str(trip_id),
            "receiver_name": proof.receiver_name,
            "shortage": proof.shortage,
            "damage": proof.damage,
            "photo_count": proof.photo_count,
            "verification_status": proof.verification_status,
            "verified_by": proof.verified_by.email if proof.verified_by else None,
            "verified_at": proof.verified_at.isoformat() if proof.verified_at else None,
            "verification_notes": proof.verification_notes,
            "shortage_claim_amount": str(proof.shortage_claim_amount),
            "damage_claim_amount": str(proof.damage_claim_amount),
            "captured_at": proof.captured_at.isoformat(),
        })

    def post(self, request, trip_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE, Membership.Role.PURCHASE}
        if role not in allowed:
            raise PermissionDenied("Only operations or finance managers can verify PODs.")

        proof = get_object_or_404(
            TripDeliveryProof.objects.filter(trip_id=trip_id, trip__tenant=request.tenant).select_related("trip")
        )

        status_value = str(request.data.get("status", "")).upper()
        if status_value not in {TripDeliveryProof.VerificationStatus.APPROVED, TripDeliveryProof.VerificationStatus.REJECTED}:
            raise ValidationError({"status": "Status must be either APPROVED or REJECTED."})

        notes = str(request.data.get("notes", "")).strip()
        if status_value == TripDeliveryProof.VerificationStatus.REJECTED and not notes:
            raise ValidationError({"notes": "Notes are required when rejecting a POD."})

        try:
            shortage_claim = Decimal(str(request.data.get("shortage_claim_amount", "0")).strip() or "0")
            damage_claim = Decimal(str(request.data.get("damage_claim_amount", "0")).strip() or "0")
            if shortage_claim < 0 or damage_claim < 0:
                raise ValueError()
        except (ValueError, TypeError):
            raise ValidationError({"error": "Claim amounts must be valid non-negative numbers."})

        proof.verification_status = status_value
        proof.verified_by = request.user
        proof.verified_at = timezone.now()
        proof.verification_notes = notes
        proof.shortage_claim_amount = shortage_claim
        proof.damage_claim_amount = damage_claim
        proof.save(update_fields=[
            "verification_status", "verified_by", "verified_at",
            "verification_notes", "shortage_claim_amount", "damage_claim_amount"
        ])

        action_name = "POD_APPROVED" if status_value == TripDeliveryProof.VerificationStatus.APPROVED else "POD_REJECTED"
        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action=action_name,
            object_type="TripDeliveryProof",
            object_id=str(proof.id),
            metadata={
                "trip_id": str(trip_id),
                "trip_number": proof.trip.trip_number,
                "verification_status": status_value,
                "notes": notes,
                "shortage_claim_amount": str(shortage_claim),
                "damage_claim_amount": str(damage_claim),
            }
        )

        return Response({
            "id": proof.id,
            "trip_id": str(trip_id),
            "verification_status": proof.verification_status,
            "verified_by": request.user.email,
            "verified_at": proof.verified_at.isoformat(),
            "verification_notes": proof.verification_notes,
            "shortage_claim_amount": str(proof.shortage_claim_amount),
            "damage_claim_amount": str(proof.damage_claim_amount),
        })


# ---------------------------------------------------------------------------
# Step 4 — Driver POD upload link + WhatsApp dispatch
# ---------------------------------------------------------------------------

def _make_pod_signer():
    return TimestampSigner(salt="driver-pod-upload")


def _get_frontend_url():
    return getattr(settings, "FRONTEND_URL", os.getenv("FRONTEND_URL", "http://localhost:3000")).rstrip("/")


def render_pdf_no_signature(trip, receiver, shortage, damage, photos):
    """Render POD PDF without a physical signature — receiver name is used as text evidence."""
    title = ImageFont.load_default(size=58)
    heading = ImageFont.load_default(size=31)
    body = ImageFont.load_default(size=27)

    def page(label):
        image = Image.new("RGB", PAGE, "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, PAGE[0], 205), fill=INK)
        draw.text((76, 45), "KRIYOPAY  /  DELIVERY EVIDENCE", font=heading, fill="#d1fae5")
        draw.text((76, 93), label, font=title, fill="white")
        draw.text((76, 1664), f"Trip {trip.trip_number}  |  Proof of delivery", font=body, fill=INK)
        return image, draw

    cover, draw = page("Proof of delivery")
    pages = [cover]
    y = 245
    fields = [
        ("Workspace", trip.tenant.name),
        ("Trip", trip.trip_number),
        ("Order", trip.transport_order.order_number if trip.transport_order_id else "Not linked"),
        ("Route", f"{trip.origin} to {trip.destination}"),
        ("Delivered at", timezone.localtime(timezone.now()).strftime("%d %b %Y, %H:%M %Z")),
        ("Received by", receiver),
        ("Shortage", shortage or "None reported"),
        ("Damage", damage or "None reported"),
        ("Submitted via", "Driver mobile POD link"),
    ]
    for label, value in fields:
        if y > 1510:
            sheet, draw = page("Delivery details")
            pages.append(sheet)
            y = 245
        draw.text((76, y), label, font=heading, fill=INK)
        y += 38
        for line in textwrap.wrap(value or "Not recorded", width=60, replace_whitespace=True):
            if y > 1570:
                sheet, draw = page("Delivery details")
                pages.append(sheet)
                y = 245
            draw.text((76, y), line, font=body, fill="#263b34")
            y += 33
        y += 15

    # Text-based signature block instead of image
    sheet = pages[-1]
    if y > 1500:
        sheet, draw = page("Receiver confirmation")
        pages.append(sheet)
        draw = ImageDraw.Draw(sheet)
        y = 245
    else:
        draw = ImageDraw.Draw(sheet)
    draw.text((76, y), "Receiver confirmation", font=heading, fill=INK)
    draw.text((76, y + 45), f"Received and acknowledged by: {receiver}", font=body, fill="#263b34")
    draw.text((76, y + 80), "(Submitted via secure driver link — no ink signature collected)", font=body, fill="#6b7280")

    for index, photo in enumerate(photos, start=1):
        image, draw = page(f"Delivery photo {index} of {len(photos)}")
        photo.thumbnail((1080, 1350))
        image.paste(photo, ((PAGE[0] - photo.width) // 2, 245 + (1350 - photo.height) // 2))
        pages.append(image)

    output = BytesIO()
    cover.save(output, "PDF", save_all=True, append_images=pages[1:], resolution=150, quality=85)
    return output.getvalue()


class PodUploadThrottle(AnonRateThrottle):
    scope = "pod_upload"


class TripPodLinkGenerate(APIView):
    """POST /api/v1/fleet/trips/<trip_id>/pod-link — generate a signed upload link for the driver."""

    permission_classes = [HasTenantMembership]

    def post(self, request, trip_id):
        role = request.membership.role
        allowed = {Membership.Role.OWNER, Membership.Role.FLEET, Membership.Role.FINANCE}
        if role not in allowed:
            raise PermissionDenied("Only fleet managers or finance can generate driver upload links.")

        trip = get_object_or_404(
            FleetTrip.objects.select_related("driver", "vehicle", "tenant"),
            id=trip_id,
            tenant=request.tenant,
        )

        # Check if POD already submitted
        if hasattr(trip, "epod"):
            return Response(
                {"error": "A POD has already been submitted for this trip.", "has_pod": True},
                status=409,
            )

        signer = _make_pod_signer()
        token = signer.sign(str(trip_id))
        frontend_url = _get_frontend_url()
        upload_url = f"{frontend_url}/fleet/pod-upload/{urllib.parse.quote(token, safe='')}"

        driver = trip.driver
        phone = (driver.contact_phone or "").strip().replace(" ", "").replace("-", "")
        message = (
            f"Hi {driver.name}, please submit your delivery proof for trip {trip.trip_number} "
            f"({trip.origin} → {trip.destination}) using this secure link:\n\n{upload_url}\n\n"
            "Link expires in 48 hours. No login required."
        )
        whatsapp_url = None
        if phone:
            # Ensure E.164-like format (strip leading 0, prepend country code if short)
            if phone.startswith("+"):
                wa_phone = phone.lstrip("+")
            elif phone.startswith("0"):
                wa_phone = "91" + phone[1:]  # India default; adjust per tenant config
            else:
                wa_phone = phone
            whatsapp_url = f"https://wa.me/{wa_phone}?text={urllib.parse.quote(message)}"

        AuditLog.objects.create(
            tenant=request.tenant,
            actor=request.user,
            action="POD_LINK_GENERATED",
            object_type="FleetTrip",
            object_id=str(trip_id),
            metadata={
                "trip_number": trip.trip_number,
                "driver_name": driver.name,
                "driver_phone": driver.contact_phone,
            },
        )

        return Response({
            "token": token,
            "url": upload_url,
            "whatsapp_url": whatsapp_url,
            "driver_name": driver.name,
            "driver_phone": driver.contact_phone or None,
            "trip_number": trip.trip_number,
        })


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
        except SignatureExpired:
            raise ValidationError({"error": "This upload link has expired. Ask your fleet manager to send a new one."})
        except BadSignature:
            raise ValidationError({"error": "Invalid or tampered upload link."})
        return get_object_or_404(
            FleetTrip.objects.select_related("driver", "vehicle", "tenant", "transport_order"),
            id=trip_id,
        )

    def get(self, request, token):
        trip = self._resolve_trip(token)
        has_pod = hasattr(trip, "epod")
        return Response({
            "trip_number": trip.trip_number,
            "origin": trip.origin,
            "destination": trip.destination,
            "driver_name": trip.driver.name,
            "vehicle_reg": trip.vehicle.registration_number if trip.vehicle_id else None,
            "tenant_name": trip.tenant.name,
            "has_pod": has_pod,
            "status": trip.status,
        })

    def post(self, request, token):
        trip = self._resolve_trip(token)

        # Idempotency guard
        if hasattr(trip, "epod"):
            return Response(
                {"error": "Proof of delivery has already been submitted for this trip.", "has_pod": True},
                status=409,
            )

        receiver = str(request.data.get("receiver_name", "")).strip()
        shortage = str(request.data.get("shortage", "")).strip()
        damage = str(request.data.get("damage", "")).strip()

        if not receiver or len(receiver) > 160:
            raise ValidationError({"error": "Receiver name is required (max 160 characters)."})
        if len(shortage) > 500 or len(damage) > 500:
            raise ValidationError({"error": "Exception notes must be within 500 characters each."})

        uploads = request.FILES.getlist("photos")
        if len(uploads) > 5:
            raise ValidationError({"error": "You can attach up to 5 delivery photos."})

        photos = []
        for upload in uploads:
            if upload.size > 5 * 1024 * 1024:
                raise ValidationError({"error": "Each photo must be under 5 MB."})
            try:
                with Image.open(upload) as raw:
                    if raw.format not in {"JPEG", "PNG"} or raw.width * raw.height > 20_000_000:
                        raise ValueError()
                    img = ImageOps.exif_transpose(raw).convert("RGBA")
                    img.thumbnail((1080, 1350), Image.Resampling.LANCZOS)
                    white = Image.new("RGB", img.size, "white")
                    white.paste(img, mask=img.getchannel("A"))
                    photos.append(white)
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
                raise ValidationError({"error": "Use valid JPEG or PNG photos."}) from exc

        pdf_bytes = render_pdf_no_signature(trip, receiver, shortage, damage, photos)

        proof = TripDeliveryProof.objects.create(
            trip=trip,
            receiver_name=receiver,
            shortage=shortage,
            damage=damage,
            photo_count=len(photos),
            pdf=pdf_bytes,
            captured_by=None,  # no authenticated user
        )

        # Update trip delivery timestamp if not already set
        if trip.delivery_at is None:
            FleetTrip.objects.filter(pk=trip.pk).update(delivery_at=timezone.now())

        AuditLog.objects.create(
            tenant=trip.tenant,
            actor=None,
            action="POD_SUBMITTED_VIA_DRIVER_LINK",
            object_type="TripDeliveryProof",
            object_id=str(proof.id),
            metadata={
                "trip_id": str(trip.id),
                "trip_number": trip.trip_number,
                "receiver_name": receiver,
                "photo_count": len(photos),
                "shortage": shortage,
                "damage": damage,
            },
        )

        return Response({
            "id": proof.id,
            "trip_number": trip.trip_number,
            "receiver_name": receiver,
            "photo_count": len(photos),
            "shortage": shortage,
            "damage": damage,
            "captured_at": proof.captured_at.isoformat(),
            "message": "Proof of delivery submitted successfully. Thank you!",
        }, status=201)
