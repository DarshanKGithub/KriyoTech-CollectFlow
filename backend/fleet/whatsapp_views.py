"""
WhatsApp Webhook Views for Driver, Vendor, Customer bots.
"""

from __future__ import annotations

import logging
from django.http import HttpResponse, JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from .whatsapp_bot import whatsapp_webhook_handler

logger = logging.getLogger("fleet.whatsapp_views")


@method_decorator(csrf_exempt, name="dispatch")
class WhatsAppWebhookView(View):
    """Handle WhatsApp webhook verification and messages."""

    def get(self, request):
        """Verify webhook subscription."""
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if not all([mode, token, challenge]):
            return HttpResponse("Missing parameters", status=400)

        result = whatsapp_webhook_handler.verify_webhook(mode, token, challenge)
        if result:
            return HttpResponse(result, status=200)
        return HttpResponse("Verification failed", status=403)

    def post(self, request):
        """Handle incoming messages."""
        try:
            payload = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"status": "error", "message": "Invalid JSON"}, status=400)

        result = whatsapp_webhook_handler.handle_message(payload)
        return JsonResponse(result)


# For function-based view alternative
@csrf_exempt
def whatsapp_webhook(request):
    """Function-based WhatsApp webhook handler."""
    if request.method == "GET":
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if not all([mode, token, challenge]):
            return HttpResponse("Missing parameters", status=400)

        from .whatsapp_bot import whatsapp_webhook_handler
        result = whatsapp_webhook_handler.verify_webhook(mode, token, challenge)
        if result:
            return HttpResponse(result, status=200)
        return HttpResponse("Verification failed", status=403)

    elif request.method == "POST":
        try:
            payload = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"status": "error", "message": "Invalid JSON"}, status=400)

        from .whatsapp_bot import whatsapp_webhook_handler
        result = whatsapp_webhook_handler.handle_message(payload)
        return JsonResponse(result)

    return HttpResponse("Method not allowed", status=405)


# =============================================================================
# WhatsApp Template Management
# =============================================================================

class WhatsAppTemplateView(View):
    """Manage WhatsApp message templates."""

    def get(self, request):
        """List available templates."""
        templates = [
            {
                "name": "trip_started",
                "language": "en",
                "components": [
                    {"type": "header", "format": "TEXT", "text": "Trip Started"},
                    {"type": "body", "text": "Trip {{1}} has started. Vehicle: {{2}}. Driver: {{3}}."},
                    {"type": "footer", "text": "KriyoPay Fleet Management"},
                ],
            },
            {
                "name": "trip_completed",
                "language": "en",
                "components": [
                    {"type": "header", "format": "TEXT", "text": "Trip Completed"},
                    {"type": "body", "text": "Trip {{1}} completed successfully. Distance: {{2}} km."},
                    {"type": "footer", "text": "KriyoPay Fleet Management"},
                ],
            },
            {
                "name": "fuel_receipt_received",
                "language": "en",
                "components": [
                    {"type": "header", "format": "TEXT", "text": "Fuel Receipt Received"},
                    {"type": "body", "text": "Fuel receipt for trip {{1}} uploaded. Amount: {{2}}. Litres: {{3}}."},
                    {"type": "footer", "text": "Pending finance review."},
                ],
            },
            {
                "name": "pod_received",
                "language": "en",
                "components": [
                    {"type": "header", "format": "TEXT", "text": "Proof of Delivery"},
                    {"type": "body", "text": "POD received for {{1}} - {{2}}. Stop: {{3}}."},
                    {"type": "footer", "text": "KriyoPay Fleet Management"},
                ],
            },
            {
                "name": "incident_alert",
                "language": "en",
                "components": [
                    {"type": "header", "format": "TEXT", "text": "⚠️ Incident Alert"},
                    {"type": "body", "text": "Incident reported: {{1}} for vehicle {{2}}. Severity: {{3}}."},
                    {"type": "footer", "text": "KriyoPay Fleet Management"},
                ],
            },
            {
                "name": "payment_received",
                "language": "en",
                "components": [
                    {"type": "header", "format": "TEXT", "text": "Payment Received"},
                    {"type": "body", "text": "Payment of ₹{{1}} received for invoice {{2}}."},
                    {"type": "footer", "text": "KriyoPay Finance"},
                ],
            },
            {
                "name": "invoice_due",
                "language": "en",
                "components": [
                    {"type": "header", "format": "TEXT", "text": "Invoice Due Reminder"},
                    {"type": "body", "text": "Invoice {{1}} for ₹{{2}} is due on {{3}}."},
                    {"type": "footer", "text": "KriyoPay Finance"},
                ],
            },
        ]
        return JsonResponse({"templates": templates})


# =============================================================================
# Send Notification Helpers
# =============================================================================

def send_whatsapp_notification(phone: str, template_name: str, params: list, tenant=None):
    """Send WhatsApp template notification."""
    from .whatsapp_bot import WhatsAppConfig, WhatsAppClient

    config = WhatsAppConfig.from_env()
    if not config:
        logger.warning("WhatsApp not configured for tenant %s", tenant)
        return False

    client = WhatsAppClient(config)
    components = [{"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}]
    result = client.send_template(phone, template_name, components=components)

    if "error" in result:
        logger.error("WhatsApp template send failed: %s", result)
        return False

    return True


def notify_driver_trip_started(driver_phone: str, trip_number: str, vehicle_reg: str, driver_name: str):
    """Notify driver that trip has started."""
    return send_whatsapp_notification(
        driver_phone, "trip_started", [trip_number, vehicle_reg, driver_name]
    )


def notify_driver_trip_completed(driver_phone: str, trip_number: str, distance_km: str):
    """Notify driver that trip completed."""
    return send_whatsapp_notification(
        driver_phone, "trip_completed", [trip_number, distance_km]
    )


def notify_finance_fuel_receipt(trip_number: str, amount: str, litres: str):
    """Notify finance team of fuel receipt."""
    # Would send to finance team group
    pass


def notify_incident(phone: str, incident_type: str, vehicle_reg: str, severity: str):
    """Notify about incident."""
    return send_whatsapp_notification(
        phone, "incident_alert", [incident_type, vehicle_reg, severity]
    )


def notify_payment_received(vendor_phone: str, amount: str, invoice_number: str):
    """Notify vendor of payment received."""
    return send_whatsapp_notification(
        vendor_phone, "payment_received", [amount, invoice_number]
    )


def notify_invoice_due(customer_phone: str, invoice_number: str, amount: str, due_date: str):
    """Notify customer of invoice due."""
    return send_whatsapp_notification(
        customer_phone, "invoice_due", [invoice_number, amount, due_date]
    )