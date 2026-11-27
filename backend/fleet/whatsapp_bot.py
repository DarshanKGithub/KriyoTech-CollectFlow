"""
WhatsApp Bot for Drivers, Vendors & Customers.

Features:
- Driver commands: START TRIP, fuel bills, toll receipts, location sharing, POD upload
- Vendor commands: Invoice status, payment tracking
- Customer commands: LR tracking, shipment status
- Media handling: Photos, documents, location
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from audit.models import AuditLog
from .models import (
    FleetDriver, FleetVehicle, FleetTrip, FleetTripStop,
    FleetCustomer, TransportOrder, LorryReceipt,
    DriverSafetyEvent, DriverSafetyEventType,
    Incident, IncidentType, IncidentSeverity, IncidentStatus,
    TripExpenseLine,
)
from tenants.models import Tenant
from accounts.models import User

logger = logging.getLogger("fleet.whatsapp_bot")


# =============================================================================
# Configuration
# =============================================================================

@dataclass
class WhatsAppConfig:
    phone_number_id: str
    access_token: str
    verify_token: str
    app_secret: str
    base_url: str = "https://graph.facebook.com/v18.0"

    @classmethod
    def from_env(cls) -> "WhatsAppConfig | None":
        phone_id = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "").strip()
        access_token = os.environ.get("WHATSAPP_ACCESS_TOKEN", "").strip()
        verify_token = os.environ.get("WHATSAPP_VERIFY_TOKEN", "").strip()
        app_secret = os.environ.get("WHATSAPP_APP_SECRET", "").strip()
        if not all([phone_id, access_token, verify_token, app_secret]):
            return None
        return cls(
            phone_number_id=phone_id,
            access_token=access_token,
            verify_token=verify_token,
            app_secret=app_secret,
            base_url=os.environ.get("WHATSAPP_BASE_URL", "https://graph.facebook.com/v18.0").rstrip("/"),
        )


class WhatsAppClient:
    """WhatsApp Business API client."""

    def __init__(self, config: WhatsAppConfig):
        self._cfg = config

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._cfg.access_token}",
            "Content-Type": "application/json",
        }

    def send_text(self, to: str, text: str) -> dict[str, Any]:
        """Send a text message."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": text},
        }
        return self._post(f"/{self._cfg.phone_number_id}/messages", payload)

    def send_template(self, to: str, template_name: str, language: str = "en",
                      components: list = None) -> dict[str, Any]:
        """Send a template message."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language},
            },
        }
        if components:
            payload["template"]["components"] = components
        return self._post(f"/{self._cfg.phone_number_id}/messages", payload)

    def send_media(self, to: str, media_type: str, media_id: str,
                   caption: str = "") -> dict[str, Any]:
        """Send media (image, document, video)."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": media_type,
            media_type: {"id": media_id, "caption": caption},
        }
        return self._post(f"/{self._cfg.phone_number_id}/messages", payload)

    def send_location(self, to: str, latitude: float, longitude: float,
                      name: str = "", address: str = "") -> dict[str, Any]:
        """Send location."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "location",
            "location": {
                "latitude": latitude,
                "longitude": longitude,
                "name": name,
                "address": address,
            },
        }
        return self._post(f"/{self._cfg.phone_number_id}/messages", payload)

    def get_media_url(self, media_id: str) -> dict[str, Any]:
        """Get media URL for download."""
        return self._get(f"/{media_id}")

    def download_media(self, media_url: str) -> bytes:
        """Download media content."""
        req = urllib.request.Request(media_url, headers={"Authorization": f"Bearer {self._cfg.access_token}"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()

    def _post(self, endpoint: str, payload: dict) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self._cfg.base_url}{endpoint}",
            data=data,
            headers=self._headers(),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return json.loads(exc.read().decode("utf-8"))
            except Exception:
                return {"error": f"HTTP {exc.code}: {exc.reason}"}
        except Exception as exc:
            return {"error": str(exc)}

    def _get(self, endpoint: str) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{self._cfg.base_url}{endpoint}",
            headers=self._headers(),
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            return {"error": str(exc)}


# =============================================================================
# Driver Commands
# =============================================================================

class DriverCommandProcessor:
    """Process driver WhatsApp commands."""

    COMMAND_PATTERNS = {
        "start_trip": re.compile(r"^START\s+TRIP\s+(\S+)", re.IGNORECASE),
        "end_trip": re.compile(r"^END\s+TRIP\s+(\S*)", re.IGNORECASE),
        "fuel_bill": re.compile(r"^FUEL\s+BILL", re.IGNORECASE),
        "toll_receipt": re.compile(r"^TOLL\s+RECEIPT", re.IGNORECASE),
        "location": re.compile(r"^LOCATION", re.IGNORECASE),
        "pod": re.compile(r"^POD\s+(\S+)", re.IGNORECASE),
        "status": re.compile(r"^STATUS", re.IGNORECASE),
        "help": re.compile(r"^HELP", re.IGNORECASE),
    }

    def __init__(self, tenant: Tenant, driver: FleetDriver, client: WhatsAppClient):
        self.tenant = tenant
        self.driver = driver
        self.client = client
        self.phone = driver.contact_phone or ""

    def process(self, message: str, media: dict = None) -> str:
        """Process incoming message and return response."""
        message = message.strip()

        # Check for commands
        for cmd, pattern in self.COMMAND_PATTERNS.items():
            match = pattern.match(message)
            if match:
                handler = getattr(self, f"handle_{cmd}")
                return handler(match, media)

        # If media without command, check context
        if media:
            return self.handle_media(media, message)

        # Default response
        return self.get_help_text()

    def handle_start_trip(self, match: re.Match, media: dict = None) -> str:
        """Handle START TRIP command."""
        trip_id = match.group(1).strip()
        try:
            trip = FleetTrip.objects.get(tenant=self.tenant, id=trip_id)
        except FleetTrip.DoesNotExist:
            return "❌ Trip not found. Please check the Trip ID."

        if trip.driver_id != self.driver.id:
            return "❌ You are not assigned to this trip."

        if trip.status != "DRAFT":
            return f"❌ Trip is already {trip.status}. Cannot start."

        # Check for odometer photo in media
        odometer_reading = None
        if media and media.get("type") == "image":
            # In production, use OCR to extract odometer reading
            # For now, prompt for manual entry
            return ("📸 Odometer photo received! Please reply with the odometer reading "
                    "(e.g., 'ODOMETER 123456') to start the trip.")

        # Update trip
        trip.status = "IN_PROGRESS"
        trip.starts_at = timezone.now()
        trip.start_odometer = odometer_reading
        trip.save(update_fields=["status", "starts_at", "start_odometer", "updated_at"])

        # Create trip stops if planned
        if not trip.stops.exists():
            self._create_trip_stops(trip)

        AuditLog.objects.create(
            tenant=self.tenant,
            actor=self.driver.user if self.driver.user else None,
            action="TRIP_STARTED_VIA_WHATSAPP",
            object_type="FleetTrip",
            object_id=str(trip.id),
            metadata={"driver": self.driver.name, "trip_number": trip.trip_number},
        )

        return (f"✅ Trip {trip.trip_number} started!\n"
                f"📍 Origin: {trip.origin}\n"
                f"🎯 Destination: {trip.destination}\n"
                f"🕐 Started: {timezone.now().strftime('%Y-%m-%d %H:%M')}\n\n"
                f"Commands available:\n"
                f"• FUEL BILL - Upload fuel receipt\n"
                f"• TOLL RECEIPT - Upload toll receipt\n"
                f"• LOCATION - Share current location\n"
                f"• POD <stop_id> - Upload proof of delivery")

    def _create_trip_stops(self, trip: FleetTrip):
        """Create stops from order."""
        order = trip.order
        if order and hasattr(order, 'stops'):
            for i, stop in enumerate(order.stops.all(), 1):
                FleetTripStop.objects.get_or_create(
                    tenant=self.tenant,
                    trip=trip,
                    sequence=i,
                    defaults={
                        "kind": stop.kind,
                        "address": stop.address,
                        "latitude": stop.latitude,
                        "longitude": stop.longitude,
                        "order_number": stop.order_number,
                        "status": "PLANNED",
                    }
                )

    def handle_end_trip(self, match: re.Match, media: dict = None) -> str:
        """Handle END TRIP command."""
        trip = FleetTrip.objects.filter(
            tenant=self.tenant, driver=self.driver, status="IN_PROGRESS"
        ).first()

        if not trip:
            return "❌ No active trip found."

        # Require POD photo for last stop
        last_stop = trip.stops.filter(status__in=["PLANNED", "ARRIVED"]).order_by("-sequence").first()
        if last_stop and last_stop.status != "COMPLETED":
            return (f"❌ Please complete stop {last_stop.sequence} ({last_stop.kind}) first.\n"
                    f"Use: POD {last_stop.id}")

        # Check for odometer photo
        if media and media.get("type") == "image":
            # Process end odometer
            pass

        trip.status = "COMPLETED"
        trip.ends_at = timezone.now()
        trip.end_odometer = None  # Would be extracted from photo
        trip.save(update_fields=["status", "ends_at", "end_odometer", "updated_at"])

        AuditLog.objects.create(
            tenant=self.tenant,
            actor=self.driver.user if self.driver.user else None,
            action="TRIP_COMPLETED_VIA_WHATSAPP",
            object_type="FleetTrip",
            object_id=str(trip.id),
            metadata={"driver": self.driver.name, "trip_number": trip.trip_number},
        )

        return (f"✅ Trip {trip.trip_number} completed!\n"
                f"🕐 Ended: {timezone.now().strftime('%Y-%m-%d %H:%M')}\n"
                f"📊 Summary will be available shortly.")

    def handle_fuel_bill(self, match: re.Match, media: dict = None) -> str:
        """Handle FUEL BILL command."""
        trip = FleetTrip.objects.filter(
            tenant=self.tenant, driver=self.driver, status="IN_PROGRESS"
        ).first()

        if not trip:
            return "❌ No active trip found."

        if not media or media.get("type") not in ["image", "document"]:
            return ("📸 Please send a photo of the fuel receipt.\n"
                    "Make sure the following are visible:\n"
                    "• Station name\n"
                    "• Date & time\n"
                    "• Litres filled\n"
                    "• Amount paid\n"
                    "• Vehicle number")

        # In production, use OCR to extract data
        # For now, create expense line with pending review
        expense = TripExpenseLine.objects.create(
            tenant=self.tenant,
            trip=trip,
            category=TripExpenseLine.Category.FUEL,
            description="Fuel bill uploaded via WhatsApp",
            amount=Decimal("0.00"),  # Will be updated after review
            quantity_litres=None,
            incurred_at=timezone.now().date(),
            payee="Fuel Station",
            status=TripExpenseLine.ReviewStatus.PENDING,
            created_by=self.driver.user,
        )

        # Attach media reference
        expense.metadata = {"whatsapp_media_id": media.get("id")}
        expense.save(update_fields=["metadata"])

        return (f"✅ Fuel bill uploaded for Trip {trip.trip_number}.\n"
                f"📋 Expense ID: {expense.id}\n"
                f"⏳ Pending review by finance team.\n"
                f"Please reply with amount and litres if OCR fails:\n"
                f"FUEL <amount> <litres> <station>")

    def handle_toll_receipt(self, match: re.Match, media: dict = None) -> str:
        """Handle TOLL RECEIPT command."""
        trip = FleetTrip.objects.filter(
            tenant=self.tenant, driver=self.driver, status="IN_PROGRESS"
        ).first()

        if not trip:
            return "❌ No active trip found."

        if not media or media.get("type") not in ["image", "document"]:
            return ("📸 Please send a photo of the toll receipt.\n"
                    "Make sure the following are visible:\n"
                    "• Toll plaza name\n"
                    "• Date & time\n"
                    "• Amount paid\n"
                    "• Vehicle number")

        expense = TripExpenseLine.objects.create(
            tenant=self.tenant,
            trip=trip,
            category=TripExpenseLine.Category.TOLL,
            description="Toll receipt uploaded via WhatsApp",
            amount=Decimal("0.00"),
            incurred_at=timezone.now().date(),
            payee="Toll Plaza",
            status=TripExpenseLine.ReviewStatus.PENDING,
            created_by=self.driver.user,
        )

        expense.metadata = {"whatsapp_media_id": media.get("id")}
        expense.save(update_fields=["metadata"])

        return (f"✅ Toll receipt uploaded for Trip {trip.trip_number}.\n"
                f"📋 Expense ID: {expense.id}\n"
                f"⏳ Pending review by finance team.")

    def handle_location(self, match: re.Match, media: dict = None) -> str:
        """Handle LOCATION command."""
        if not media or media.get("type") != "location":
            return ("📍 Please share your live location using WhatsApp's location sharing feature.\n"
                    "Tap the 📎 attachment icon → Location → Share Live Location.")

        lat = media.get("latitude")
        lng = media.get("longitude")

        trip = FleetTrip.objects.filter(
            tenant=self.tenant, driver=self.driver, status="IN_PROGRESS"
        ).first()

        if trip:
            # Update trip location
            FleetTripStop.objects.filter(trip=trip, status="IN_PROGRESS").update(
                actual_latitude=lat,
                actual_longitude=lng,
            )

            # Log location for tracking
            DriverSafetyEvent.objects.create(
                tenant=self.tenant,
                driver=self.driver,
                trip=trip,
                vehicle=trip.vehicle,
                event_type=DriverSafetyEventType.DISTRACTED_DRIVING,  # Reuse for location
                severity="LOW",
                latitude=Decimal(str(lat)),
                longitude=Decimal(str(lng)),
                occurred_at=timezone.now(),
                source="WHATSAPP",
                metadata={"source": "location_share"},
            )

        return "✅ Location shared successfully! Your trip progress is being tracked."

    def handle_pod(self, match: re.Match, media: dict = None) -> str:
        """Handle POD (Proof of Delivery) command."""
        stop_id = match.group(1).strip()

        try:
            stop = FleetTripStop.objects.get(tenant=self.tenant, id=stop_id)
        except FleetTripStop.DoesNotExist:
            return "❌ Stop not found."

        if stop.trip.driver_id != self.driver.id:
            return "❌ You are not assigned to this trip."

        if not media or media.get("type") not in ["image", "document"]:
            return ("📸 Please send a photo of the signed POD (Proof of Delivery).\n"
                    "Make sure the following are visible:\n"
                    "• Consignee signature\n"
                    "• Date & time\n"
                    "• Consignee name/stamp\n"
                    "• GR number / Invoice reference")

        # Update stop
        stop.status = "COMPLETED"
        stop.completed_at = timezone.now()
        stop.pod_received = True
        stop.pod_media_id = media.get("id")
        stop.save(update_fields=["status", "completed_at", "pod_received", "pod_media_id", "updated_at"])

        # Check if all stops completed
        pending_stops = stop.trip.stops.exclude(status="COMPLETED").count()
        if pending_stops == 0:
            stop.trip.status = "COMPLETED"
            stop.trip.save(update_fields=["status", "updated_at"])

        AuditLog.objects.create(
            tenant=self.tenant,
            actor=self.driver.user if self.driver.user else None,
            action="POD_UPLOADED_VIA_WHATSAPP",
            object_type="FleetTripStop",
            object_id=str(stop.id),
            metadata={"trip": stop.trip.trip_number, "stop": stop.sequence},
        )

        return (f"✅ POD uploaded for Stop {stop.sequence} ({stop.kind}).\n"
                f"📋 Trip: {stop.trip.trip_number}\n"
                f"{'🎉 All stops completed!' if pending_stops == 0 else f'⏳ {pending_stops} stops remaining.'}")

    def handle_status(self, match: re.Match, media: dict = None) -> str:
        """Handle STATUS command."""
        trip = FleetTrip.objects.filter(
            tenant=self.tenant, driver=self.driver, status="IN_PROGRESS"
        ).first()

        if not trip:
            return "ℹ️ No active trip. Use 'START TRIP <trip_id>' to begin."

        stops = trip.stops.all().order_by("sequence")
        stop_status = []
        for stop in stops:
            icon = "✅" if stop.status == "COMPLETED" else "🔄" if stop.status == "IN_PROGRESS" else "⏳"
            stop_status.append(f"{icon} Stop {stop.sequence}: {stop.kind} - {stop.status}")

        return (f"📊 Trip {trip.trip_number} Status\n"
                f"🚛 Vehicle: {trip.vehicle.registration_number if trip.vehicle else 'N/A'}\n"
                f"📍 Route: {trip.origin} → {trip.destination}\n"
                f"📋 Stops:\n" + "\n".join(stop_status))

    def handle_help(self, match: re.Match, media: dict = None) -> str:
        return self.get_help_text()

    def handle_media(self, media: dict, caption: str = "") -> str:
        """Handle media without explicit command."""
        caption_lower = caption.lower().strip()

        if caption_lower.startswith("fuel"):
            return self.handle_fuel_bill(None, media)
        elif caption_lower.startswith("toll"):
            return self.handle_toll_receipt(None, media)
        elif caption_lower.startswith("pod"):
            # Extract stop ID from caption
            match = re.search(r"POD\s+(\S+)", caption, re.IGNORECASE)
            if match:
                return self.handle_pod(match, media)
            return "❌ Please specify stop ID: POD <stop_id>"
        elif media.get("type") == "location":
            return self.handle_location(None, media)
        else:
            return ("📸 Media received. Please specify what this is for:\n"
                    "• FUEL - Fuel receipt\n"
                    "• TOLL - Toll receipt\n"
                    "• POD <stop_id> - Proof of Delivery\n"
                    "• LOCATION - Share live location")

    def get_help_text(self) -> str:
        return ("🤖 *KriyoPay Driver Bot*\n\n"
                "*Commands:*\n"
                "• `START TRIP <trip_id>` - Start a trip (send odometer photo)\n"
                "• `END TRIP` - Complete current trip\n"
                "• `FUEL BILL` - Upload fuel receipt (send photo)\n"
                "• `TOLL RECEIPT` - Upload toll receipt (send photo)\n"
                "• `LOCATION` - Share live location\n"
                "• `POD <stop_id>` - Upload Proof of Delivery (send photo)\n"
                "• `STATUS` - Check trip status\n"
                "• `HELP` - Show this help\n\n"
                "*Quick actions:* Send photo with caption:\n"
                "• `FUEL` + photo = Fuel receipt\n"
                "• `TOLL` + photo = Toll receipt\n"
                "• `POD 123` + photo = Delivery proof\n\n"
                "Need help? Contact your fleet manager.")


# =============================================================================
# Vendor Commands
# =============================================================================

class VendorCommandProcessor:
    """Process vendor WhatsApp commands."""

    def __init__(self, tenant: Tenant, vendor, client: WhatsAppClient):
        self.tenant = tenant
        self.vendor = vendor
        self.client = client

    def process(self, message: str) -> str:
        message = message.strip().upper()

        if message.startswith("INVOICE "):
            return self.handle_invoice_status(message[8:].strip())
        elif message.startswith("PAYMENT "):
            return self.handle_payment_status(message[8:].strip())
        elif message == "INVOICES":
            return self.handle_pending_invoices()
        elif message == "HELP":
            return self.get_help_text()
        else:
            return self.get_help_text()

    def handle_invoice_status(self, invoice_ref: str) -> str:
        from invoices.models import Invoice
        try:
            invoice = Invoice.objects.get(tenant=self.tenant, vendor=self.vendor, invoice_number=invoice_ref)
        except Invoice.DoesNotExist:
            return f"❌ Invoice {invoice_ref} not found."

        return (f"📄 *Invoice {invoice.invoice_number}*\n"
                f"📅 Date: {invoice.invoice_date}\n"
                f"💰 Amount: ₹{invoice.invoice_total:,.2f}\n"
                f"📊 Status: {invoice.status}\n"
                f"💳 Paid: ₹{invoice.paid_amount or 0:,.2f}\n"
                f"⏳ Balance: ₹{(invoice.invoice_total - (invoice.paid_amount or 0)):,.2f}")

    def handle_payment_status(self, reference: str) -> str:
        from payments.models import Payment
        payments = Payment.objects.filter(
            tenant=self.tenant, vendor=self.vendor, reference_number=reference
        )
        if not payments.exists():
            return f"❌ No payment found with reference {reference}."

        payment = payments.first()
        return (f"💳 *Payment {payment.reference_number}*\n"
                f"💰 Amount: ₹{payment.amount:,.2f}\n"
                f"📅 Date: {payment.paid_at}\n"
                f"🏦 Method: {payment.mode}\n"
                f"✅ Status: {payment.status}")

    def handle_pending_invoices(self) -> str:
        from invoices.models import Invoice
        invoices = Invoice.objects.filter(
            tenant=self.tenant, vendor=self.vendor,
            status__in=["ISSUED", "PARTIALLY_PAID"]
        ).order_by("-invoice_date")[:10]

        if not invoices:
            return "✅ No pending invoices."

        lines = ["📋 *Pending Invoices:*\n"]
        for inv in invoices:
            balance = inv.invoice_total - (inv.paid_amount or Decimal("0"))
            lines.append(f"• {inv.invoice_number} - ₹{inv.invoice_total:,.2f} (Balance: ₹{balance:,.2f}) - {inv.due_date}")

        return "\n".join(lines)

    def get_help_text(self) -> str:
        return ("🤖 *KriyoPay Vendor Bot*\n\n"
                "*Commands:*\n"
                "• `INVOICE <number>` - Check invoice status\n"
                "• `PAYMENT <reference>` - Check payment status\n"
                "• `INVOICES` - List all pending invoices\n"
                "• `HELP` - Show this help")


# =============================================================================
# Customer Commands
# =============================================================================

class CustomerCommandProcessor:
    """Process customer WhatsApp commands."""

    def __init__(self, tenant: Tenant, customer: FleetCustomer, client: WhatsAppClient):
        self.tenant = tenant
        self.customer = customer
        self.client = client

    def process(self, message: str) -> str:
        message = message.strip().upper()

        if message.startswith("LR "):
            return self.handle_lr_tracking(message[3:].strip())
        elif message.startswith("TRIP "):
            return self.handle_trip_tracking(message[5:].strip())
        elif message == "SHIPMENTS":
            return self.handle_shipments()
        elif message == "HELP":
            return self.get_help_text()
        else:
            return self.get_help_text()

    def handle_lr_tracking(self, lr_number: str) -> str:
        try:
            lr = LorryReceipt.objects.get(tenant=self.tenant, lr_number=lr_number)
        except LorryReceipt.DoesNotExist:
            return f"❌ LR {lr_number} not found."

        trip = lr.trip
        if not trip:
            return f"📋 LR {lr_number} created but no trip assigned yet."

        stops = trip.stops.all().order_by("sequence")
        stop_info = []
        for stop in stops:
            icon = "✅" if stop.status == "COMPLETED" else "🔄" if stop.status in ["IN_PROGRESS", "ARRIVED"] else "⏳"
            stop_info.append(f"{icon} {stop.sequence}. {stop.kind} - {stop.status}")

        return (f"🚛 *LR {lr_number} Tracking*\n"
                f"📦 Trip: {trip.trip_number}\n"
                f"🚛 Vehicle: {trip.vehicle.registration_number if trip.vehicle else 'N/A'}\n"
                f"📍 Route: {trip.origin} → {trip.destination}\n"
                f"📋 Stops:\n" + "\n".join(stop_info))

    def handle_trip_tracking(self, trip_id: str) -> str:
        try:
            trip = FleetTrip.objects.get(tenant=self.tenant, id=trip_id)
        except FleetTrip.DoesNotExist:
            return f"❌ Trip not found."

        stops = trip.stops.all().order_by("sequence")
        stop_info = []
        for stop in stops:
            icon = "✅" if stop.status == "COMPLETED" else "🔄" if stop.status in ["IN_PROGRESS", "ARRIVED"] else "⏳"
            stop_info.append(f"{icon} {stop.sequence}. {stop.kind} - {stop.status}")

        return (f"🚛 *Trip {trip.trip_number} Tracking*\n"
                f"🚛 Vehicle: {trip.vehicle.registration_number if trip.vehicle else 'N/A'}\n"
                f"📍 Route: {trip.origin} → {trip.destination}\n"
                f"📋 Stops:\n" + "\n".join(stop_info))

    def handle_shipments(self) -> str:
        lrs = LorryReceipt.objects.filter(
            tenant=self.tenant, customer_name=self.customer.name
        ).order_by("-lr_date")[:10]

        if not lrs:
            return "📭 No recent shipments."

        lines = ["📦 *Recent Shipments:*\n"]
        for lr in lrs:
            trip_status = lr.trip.status if lr.trip else "NO TRIP"
            lines.append(f"• LR {lr.lr_number} - {lr.lr_date} - {trip_status}")

        return "\n".join(lines)

    def get_help_text(self) -> str:
        return ("🤖 *KriyoPay Customer Bot*\n\n"
                "*Commands:*\n"
                "• `LR <number>` - Track lorry receipt\n"
                "• `TRIP <trip_id>` - Track trip\n"
                "• `SHIPMENTS` - List recent shipments\n"
                "• `HELP` - Show this help")


# =============================================================================
# Webhook Handler
# =============================================================================

class WhatsAppWebhookHandler:
    """Main webhook handler for WhatsApp messages."""

    def __init__(self):
        self.config = WhatsAppConfig.from_env()
        self.client = WhatsAppClient(self.config) if self.config else None

    def verify_webhook(self, mode: str, token: str, challenge: str) -> str | None:
        """Verify webhook subscription."""
        if mode == "subscribe" and token == self.config.verify_token:
            return challenge
        return None

    def handle_message(self, payload: dict) -> dict:
        """Process incoming WhatsApp message."""
        if not self.client:
            return {"status": "error", "message": "WhatsApp not configured"}

        try:
            entry = payload.get("entry", [])[0]
            changes = entry.get("changes", [])[0]
            value = changes.get("value", {})
            messages = value.get("messages", [])

            if not messages:
                return {"status": "ok"}

            for message in messages:
                self._process_message(message, value.get("contacts", [{}])[0])

            return {"status": "ok"}

        except Exception as exc:
            logger.error("WhatsApp message processing failed: %s", exc)
            return {"status": "error", "message": str(exc)}

    def _process_message(self, message: dict, contact: dict):
        """Process individual message."""
        from_number = message.get("from")
        message_type = message.get("type")
        timestamp = message.get("timestamp")

        # Find tenant from phone number (would need mapping in production)
        # For now, assume single tenant or extract from context
        tenant = self._get_tenant_from_phone(from_number)
        if not tenant:
            logger.warning("No tenant found for phone: %s", from_number)
            return

        # Identify user type
        driver = FleetDriver.objects.filter(
            tenant=tenant, contact_phone=from_number
        ).first()

        vendor = None
        customer = None

        if not driver:
            from vendors.models import Vendor
            vendor = Vendor.objects.filter(
                tenant=tenant, phone=from_number
            ).first()

        if not driver and not vendor:
            customer = FleetCustomer.objects.filter(
                tenant=tenant, phone=from_number
            ).first()

        if not driver and not vendor and not customer:
            # Unknown number - send welcome message
            self.client.send_text(from_number, "Welcome to KriyoPay! Please contact your administrator to register your WhatsApp number.")
            return

        # Process based on user type
        text = ""
        media = None

        if message_type == "text":
            text = message.get("text", {}).get("body", "")
        elif message_type in ["image", "document", "video"]:
            media = {
                "type": message_type,
                "id": message.get(message_type, {}).get("id"),
                "caption": message.get(message_type, {}).get("caption", ""),
                "mime_type": message.get(message_type, {}).get("mime_type"),
            }
            text = media.get("caption", "")
        elif message_type == "location":
            media = {
                "type": "location",
                "latitude": message.get("location", {}).get("latitude"),
                "longitude": message.get("location", {}).get("longitude"),
                "name": message.get("location", {}).get("name"),
                "address": message.get("location", {}).get("address"),
            }

        # Route to appropriate processor
        if driver:
            processor = DriverCommandProcessor(tenant, driver, self.client)
            response = processor.process(text, media)
            self.client.send_text(from_number, response)
        elif vendor:
            processor = VendorCommandProcessor(tenant, vendor, self.client)
            response = processor.process(text)
            self.client.send_text(from_number, response)
        elif customer:
            processor = CustomerCommandProcessor(tenant, customer, self.client)
            response = processor.process(text)
            self.client.send_text(from_number, response)

    def _get_tenant_from_phone(self, phone: str) -> Tenant | None:
        """Map phone number to tenant. In production, use a dedicated mapping table."""
        # For now, check all tenant types
        driver = FleetDriver.objects.filter(contact_phone=phone).first()
        if driver:
            return driver.tenant

        from vendors.models import Vendor
        vendor = Vendor.objects.filter(phone=phone).first()
        if vendor:
            return vendor.tenant

        customer = FleetCustomer.objects.filter(phone=phone).first()
        if customer:
            return customer.tenant

        return None


# Singleton instance
whatsapp_webhook_handler = WhatsAppWebhookHandler()