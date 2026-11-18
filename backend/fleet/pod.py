from io import BytesIO
import re
import textwrap

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from .models import TripDeliveryProof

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
