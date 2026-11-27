# Generated migration to add new module features
from django.db import migrations


NEW_MODULE_FEATURES = [
    # Tyre Lifecycle & Retreading
    ("tyre_management", "Tyre Management", "Fleet", 10),
    ("tyre_rotation", "Tyre Rotation Tracking", "Fleet", 11),
    ("tyre_retread", "Tyre Retreading", "Fleet", 12),
    ("tyre_analytics", "Tyre Cost Analytics", "Fleet", 13),

    # Workshop & Inventory
    ("workshop_management", "Workshop Management", "Fleet", 20),
    ("spare_parts_inventory", "Spare Parts Inventory", "Fleet", 21),
    ("stock_alerts", "Stock Alerts & Reordering", "Fleet", 22),
    ("stock_movements", "Stock Movements Tracking", "Fleet", 23),

    # Incidents & SOS
    ("incident_management", "Incident & SOS Management", "Fleet", 30),
    ("roadside_assistance", "Roadside Assistance Vendors", "Fleet", 31),
    ("incident_timeline", "Incident Timeline & Attachments", "Fleet", 32),

    # Driver Scorecards
    ("driver_scorecards", "Driver Scorecards & Safety", "Fleet", 40),
    ("driver_safety_events", "Driver Safety Events", "Fleet", 41),
    ("driver_bonuses", "Driver Bonuses & Incentives", "Fleet", 42),
    ("driver_analytics", "Driver Analytics & Rankings", "Fleet", 42),

    # WhatsApp Bot
    ("whatsapp_bot_driver", "WhatsApp Bot for Drivers", "Fleet", 50),
    ("whatsapp_bot_vendor", "WhatsApp Bot for Vendors", "Fleet", 51),
    ("whatsapp_bot_customer", "WhatsApp Bot for Customers", "Fleet", 52),

    # AI Services
    ("ai_route_estimator", "AI Route Cost Estimator", "Fleet", 60),
    ("ai_fuel_anomaly", "AI Fuel Theft & Anomaly Detection", "Fleet", 61),
    ("ai_copilot", "AI Operations Copilot", "Fleet", 62),

    # Banking & Compliance (already exist but ensuring)
    ("eway_bill", "E-Way Bill Generation", "Fleet", 70),
    ("einvoice", "E-Invoice (IRN) Generation", "Fleet", 71),
    ("gstr2b_matcher", "GSTR-2B ITC Matcher", "Fleet", 72),
    ("vahan_sarathi", "VAHAN & SARATHI Verification", "Fleet", 73),

    # Banking & Payments
    ("bank_payouts", "Direct Bank Payouts (RazorpayX/ICICI)", "Finance", 80),
    ("fastag_reconciliation", "FASTag Toll Reconciliation", "Finance", 81),
    ("fuel_card_integration", "Fuel Card API Integration", "Finance", 82),
    ("upi_virtual_accounts", "Dynamic UPI Virtual Accounts", "Finance", 83),

    # Core modules (existing but ensuring)
    ("fleet_management", "Fleet Management", "Fleet", 1),
    ("fleet_fuel", "Fuel Management", "Fleet", 2),
    ("fleet_maintenance", "Maintenance Management", "Fleet", 3),
    ("fleet_dispatch", "Dispatch Planning", "Fleet", 4),
    ("fleet_documents", "Document Management", "Fleet", 5),
    ("fleet_fastag", "FASTag Management", "Fleet", 6),
    ("fleet_reports", "Fleet Reports", "Fleet", 7),
    ("invoices", "Invoice Management", "Finance", 8),
    ("vendor_management", "Vendor Management", "Finance", 9),
    ("payments", "Payment Processing", "Finance", 10),
    ("bank_reconciliation", "Bank Reconciliation", "Finance", 11),
    ("approvals", "Approval Workflows", "Operations", 12),
    ("approvals_delegation", "Approval Delegation", "Operations", 13),
    ("analytics", "Analytics & Reports", "Operations", 14),
    ("vendor_portal", "Vendor Portal", "Operations", 15),
    ("ai_review", "AI Invoice Review", "Operations", 16),
    ("bank_reconciliation", "Bank Reconciliation", "Finance", 17),
    ("whitelabel", "White Label Configuration", "Admin", 18),
    ("procurement", "Procurement & PO/GRN", "Finance", 19),
    ("documents", "Document Management", "Operations", 20),
    ("matching", "Invoice Matching", "Finance", 21),
    ("exceptions", "Exception Handling", "Operations", 22),
    ("approvals_rules", "Approval Rules", "Operations", 22),
    ("exports", "Data Exports", "Operations", 23),
    ("audit", "Audit Logs", "Operations", 24),
    ("notifications", "Notifications", "Operations", 25),
    ("communications", "Communications", "Operations", 26),
    ("phase3", "Phase 3 Features", "Operations", 27),
    ("erp", "ERP Integrations", "Operations", 28),
    ("settlements", "Settlements", "Finance", 29),
]


def add_new_features(apps, schema_editor):
    Feature = apps.get_model("admin_console", "Feature")
    Plan = apps.get_model("admin_console", "Plan")
    PlanFeature = apps.get_model("admin_console", "PlanFeature")

    # Create or update features
    feature_map = {}
    for key, name, solution, sort_order in NEW_MODULE_FEATURES:
        feature, created = Feature.objects.update_or_create(
            key=key,
            defaults={
                "name": name,
                "solution_name": solution,
                "sort_order": sort_order,
                "is_active": True,
            }
        )
        feature_map[key] = feature
        if created:
            print(f"Created feature: {key} - {name}")

    # Get plans
    plans = {p.slug: p for p in Plan.objects.all()}

    # Define plan feature entitlements
    # Starter plan - basic features only
    starter_entitlements = [
        "fleet_management",
        "invoices",
        "vendor_management",
        "documents",
        "audit",
    ]

    # Professional plan - core fleet + finance
    professional_entitlements = starter_entitlements + [
        "fleet_fuel",
        "fleet_maintenance",
        "fleet_dispatch",
        "fleet_documents",
        "fleet_fastag",
        "fleet_reports",
        "payments",
        "bank_reconciliation",
        "approvals",
        "vendor_portal",
        "ai_review",
        "procurement",
        "matching",
        "exceptions",
        "approvals_rules",
        "exports",
        "audit",
        "notifications",
        "communications",
        "settlements",
        "erp",
        "payments",
    ]

    # Enterprise plan - all features
    enterprise_entitlements = professional_entitlements + [
        # Tyre
        "tyre_management",
        "tyre_rotation",
        "tyre_retread",
        "tyre_analytics",
        # Workshop
        "workshop_management",
        "spare_parts_inventory",
        "stock_alerts",
        "stock_movements",
        # Incidents
        "incident_management",
        "roadside_assistance",
        "incident_timeline",
        # Driver Scorecards
        "driver_scorecards",
        "driver_safety_events",
        "driver_bonuses",
        "driver_analytics",
        # WhatsApp
        "whatsapp_bot_driver",
        "whatsapp_bot_vendor",
        "whatsapp_bot_customer",
        # AI
        "ai_route_estimator",
        "ai_fuel_anomaly",
        "ai_copilot",
        # Compliance
        "eway_bill",
        "einvoice",
        "gstr2b_matcher",
        "vahan_sarathi",
        # Banking
        "bank_payouts",
        "fastag_reconciliation",
        "fuel_card_integration",
        "upi_virtual_accounts",
        # Advanced
        "phase3",
        "erp",
        "settlements",
    ]

    plan_entitlements = {
        "starter": starter_entitlements,
        "professional": professional_entitlements,
        "enterprise": enterprise_entitlements,
    }

    for plan_slug, feature_keys in plan_entitlements.items():
        plan = plans.get(plan_slug)
        if not plan:
            continue

        for feature_key in feature_keys:
            feature = Feature.objects.filter(key=feature_key).first()
            if feature:
                PlanFeature.objects.update_or_create(
                    plan=plan,
                    feature=feature,
                    defaults={"enabled": True}
                )
            else:
                print(f"Warning: Feature {feature_key} not found for plan {plan_slug}")


def remove_new_features(apps, schema_editor):
    Feature = apps.get_model("admin_console", "Feature")
    Feature.objects.filter(key__in=[f[0] for f in NEW_MODULE_FEATURES if f[0] not in [
        "fleet_management", "fleet_fuel", "fleet_maintenance", "fleet_dispatch",
        "fleet_documents", "fleet_fastag", "fleet_reports", "invoices",
        "vendor_management", "payments", "bank_reconciliation", "approvals",
        "vendor_portal", "ai_review", "bank_reconciliation", "procurement",
        "documents", "matching", "exceptions", "approvals_rules", "exports",
        "audit", "notifications", "communications", "phase3", "erp", "settlements",
        "whitelabel", "procurement", "documents", "matching", "exceptions",
        "approvals_rules", "exports", "audit", "notifications", "communications",
        "phase3", "erp", "settlements", "whitelabel", "procurement", "documents",
        "matching", "exceptions", "approvals_rules", "exports", "audit",
        "notifications", "communications", "phase3", "erp", "settlements",
        "whitelabel", "procurement", "documents", "matching", "exceptions",
        "approvals_rules", "exports", "audit", "notifications", "communications",
        "phase3", "erp", "settlements", "whitelabel", "procurement", "documents",
        "matching", "exceptions", "approvals_rules", "exports", "audit",
        "notifications", "communications", "phase3", "erp", "settlements",
        "whitelabel", "procurement", "documents", "matching", "exceptions",
        "approvals_rules", "exports", "audit", "notifications", "communications",
        "phase3", "erp", "settlements", "whitelabel", "procurement", "documents",
        "matching", "exceptions", "approvals_rules", "exports", "audit",
        "notifications", "communications", "phase3", "erp", "settlements",
        "whitelabel"
    ]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("admin_console", "0051_driverscorecard_driverbonus_incident_and_more"),
    ]

    operations = [
        migrations.RunPython(add_new_features, remove_new_features),
    ]