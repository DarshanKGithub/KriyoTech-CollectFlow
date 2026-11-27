"""
Billing Operations API Views
"""
from decimal import Decimal
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.http import HttpResponse
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from admin_console.models import Plan, Subscription, Payment, BillingInvoice, TenantUsage, AdminStaff
from tenants.models import Tenant
from accounts.models import Membership
from admin_console.billing_operations import (
    ProrationCalculator,
    DunningManager,
    GSTInvoiceGenerator,
    TallyExporter,
)
from admin_console.permissions import IsAdminStaff


class IsSuperAdmin(IsAdminStaff):
    allowed_roles = [AdminStaff.Role.SUPER_ADMIN]


class IsBillingAdmin(IsAdminStaff):
    allowed_roles = [AdminStaff.Role.SUPER_ADMIN, AdminStaff.Role.BILLING_ADMIN]


class ProrationPreviewView(APIView):
    """Preview proration for plan change."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        tenant = request.tenant
        new_plan_id = request.data.get("new_plan_id")
        billing_cycle = request.data.get("billing_cycle", "MONTHLY")

        if not new_plan_id:
            return Response({"error": "new_plan_id required"}, status=400)

        try:
            current_subscription = tenant.admin_subscriptions.first()
            if not current_subscription:
                return Response({"error": "No active subscription"}, status=400)

            new_plan = Plan.objects.get(id=new_plan_id, is_active=True, is_public=True)

            result = ProrationCalculator.calculate_proration(
                current_plan=current_subscription.plan,
                new_plan=new_plan,
                current_period_start=current_subscription.starts_at,
                current_period_end=current_subscription.current_period_end or timezone.now() + timedelta(days=30),
                billing_cycle=billing_cycle,
            )

            return Response({"proration": result})

        except Plan.DoesNotExist:
            return Response({"error": "Plan not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=500)


class ChangePlanView(APIView):
    """Change subscription plan with proration."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        tenant = request.tenant
        new_plan_id = request.data.get("new_plan_id")
        billing_cycle = request.data.get("billing_cycle", "MONTHLY")
        apply_proration = request.data.get("apply_proration", True)

        if not new_plan_id:
            return Response({"error": "new_plan_id required"}, status=400)

        try:
            with transaction.atomic():
                current_subscription = tenant.admin_subscriptions.select_for_update().first()
                if not current_subscription:
                    return Response({"error": "No active subscription"}, status=400)

                new_plan = Plan.objects.get(id=new_plan_id, is_active=True, is_public=True)

                proration = ProrationCalculator.calculate_proration(
                    current_plan=current_subscription.plan,
                    new_plan=new_plan,
                    current_period_start=current_subscription.starts_at,
                    current_period_end=current_subscription.current_period_end or timezone.now() + timedelta(days=30),
                    billing_cycle=billing_cycle,
                )

                if apply_proration and proration.get("net_amount", 0) > 0:
                    # Create payment for proration charge
                    payment = Payment.objects.create(
                        tenant=tenant,
                        subscription=current_subscription,
                        requested_plan=new_plan,
                        billing_cycle=billing_cycle,
                        amount=int(proration["net_amount"] * 100),  # paise
                        currency="INR",
                        status=Payment.Status.PENDING,
                        payment_method="proration",
                    )
                    # TODO: Integrate with Razorpay for actual payment
                    # For now, mark as pending
                    pass

                # Update subscription
                current_subscription.plan = new_plan
                current_subscription.billing_cycle = billing_cycle
                current_subscription.status = Subscription.Status.ACTIVE
                current_subscription.save(update_fields=["plan", "billing_cycle", "status", "updated_at"])

                # Update tenant settings
                tenant.settings["current_plan_id"] = str(new_plan.id)
                tenant.settings["billing_cycle"] = billing_cycle
                tenant.save(update_fields=["settings"])

                return Response({
                    "success": True,
                    "subscription_id": str(current_subscription.id),
                    "proration": proration,
                    "payment_required": apply_proration and proration.get("net_amount", 0) > 0,
                })

        except Plan.DoesNotExist:
            return Response({"error": "Plan not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=500)


class BillingInvoicePDFView(APIView):
    """Generate and download GST-compliant invoice PDF."""
    permission_classes = [IsAuthenticated]

    def get(self, request, invoice_id):
        try:
            billing_invoice = BillingInvoice.objects.get(id=invoice_id, tenant=request.tenant)
        except BillingInvoice.DoesNotExist:
            return Response({"error": "Invoice not found"}, status=404)

        invoice_data = GSTInvoiceGenerator.generate_invoice_data(billing_invoice)
        pdf_bytes = GSTInvoiceGenerator.generate_pdf(invoice_data)

        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="invoice_{billing_invoice.invoice_number}.pdf"'
        return response


class TallyExportView(APIView):
    """Export invoices/payments to Tally XML."""
    permission_classes = [IsAuthenticated, IsBillingAdmin | IsSuperAdmin]

    def get(self, request):
        export_type = request.query_params.get("type", "invoices")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        if not start_date or not end_date:
            return Response({"error": "start_date and end_date required"}, status=400)

        try:
            start = timezone.datetime.fromisoformat(start_date).date()
            end = timezone.datetime.fromisoformat(end_date).date()
        except ValueError:
            return Response({"error": "Invalid date format. Use YYYY-MM-DD"}, status=400)

        tenant = request.tenant

        if export_type == "invoices":
            xml_content = TallyExporter.export_invoices(tenant, start, end)
            filename = f"tally_invoices_{start}_to_{end}.xml"
        elif export_type == "payments":
            xml_content = TallyExporter.export_payments(tenant, start, end)
            filename = f"tally_payments_{start}_to_{end}.xml"
        else:
            return Response({"error": "Invalid export type. Use 'invoices' or 'payments'"}, status=400)

        response = HttpResponse(xml_content, content_type='application/xml')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


class DunningProcessView(APIView):
    """Manually trigger dunning process (Super Admin only)."""
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request):
        results = DunningManager.process_dunning()
        return Response({"success": True, "results": results})


class UsageMetricsView(APIView):
    """Get current usage metrics for tenant."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant = request.tenant
        subscription = tenant.admin_subscriptions.first()

        if not subscription:
            return Response({"error": "No active subscription"}, status=400)

        # Current period
        period_start = subscription.starts_at.date()
        period_end = (subscription.current_period_end or timezone.now()).date()

        usage = TenantUsage.objects.filter(
            tenant=tenant,
            period_start__gte=period_start,
            period_end__lte=period_end,
        )

        metrics = {}
        for u in usage:
            metrics[u.metric] = {
                "used": u.used_count,
                "limit": u.limit_value,
                "percentage": (u.used_count / u.limit_value * 100) if u.limit_value else 0,
            }

        # Add subscription limits
        plan = subscription.plan
        metrics["plan_limits"] = {
            "invoice_limit": plan.invoice_limit,
            "user_limit": plan.user_limit,
            "storage_limit_mb": plan.storage_limit_mb,
            "ai_extraction_limit": plan.ai_extraction_limit,
        }

        return Response({
            "tenant": tenant.name,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "metrics": metrics,
        })


from datetime import timedelta