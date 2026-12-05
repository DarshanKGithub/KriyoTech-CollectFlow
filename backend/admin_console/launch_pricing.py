"""Recommended India SME launch rates, reviewed 28 November 2026.

Monthly/quarterly/annual amounts are in paise. Annual billing costs ten monthly
payments. Usage limits and entitlements are configured separately.

Market positioning (10-vehicle fleet, first year):
- Simply Fleet Essential: ~₹62,000 (software + GPS hardware)
- Simply Fleet Advanced: ~₹82,400
- SuperProcure Starter: ~₹86,400
- Our Starter: ₹17,988 | Standard: ₹41,988 | Enterprise: ₹83,988
"""

PLAN_PRICES = {
    'trial': (0, 0, 0),
    'starter': (249900, 749700, 2499000),
    'standard': (499900, 1499700, 4999000),
    'enterprise': (899900, 2699700, 8999000),
    'reconcile': (49900, 149700, 499000),
    'settleview': (49900, 149700, 499000),
    'transport': (249900, 749700, 2499000),
    'driverfinance': (79900, 239700, 799000),
}

TRANSPORT_FEATURES = {
    'fleet_management',
    'control_tower',
    'fleet_tracking',
    'fleet_geofencing',
    'fleet_dispatch',
    'fleet_trips',
    'fleet_assets',
    'fleet_fuel',
    'fleet_maintenance',
    'fleet_documents',
    'fleet_orders',
    'fleet_return_loads',
    'fleet_docks',
    'fleet_exceptions',
    'fleet_portal',
    'fleet_notifications',
    'fleet_reports',
    'fleet_driver_app',
    'fleet_fastag',
    'tyre_management',
    'tyre_rotation',
    'tyre_retread',
    'tyre_analytics',
    'workshop_management',
    'spare_parts_inventory',
    'stock_alerts',
    'stock_movements',
    'incident_management',
    'roadside_assistance',
    'incident_timeline',
    'whatsapp_bot_driver',
    'whatsapp_bot_vendor',
    'whatsapp_bot_customer',
    'ai_route_estimator',
    'ai_fuel_anomaly',
    'ai_copilot',
    'eway_bill',
    'einvoice',
    'gstr2b_matcher',
    'vahan_sarathi',
    'fastag_reconciliation',
    'fuel_card_integration',
}

DRIVER_FINANCE_FEATURES = {
    'fleet_management',
    'fleet_driver_finance',
    'fleet_customer_billing',
    'fleet_freight_reconciliation',
    'driver_scorecards',
    'driver_safety_events',
    'driver_bonuses',
    'driver_analytics',
    'bank_payouts',
    'upi_virtual_accounts',
    'settlements',
}

SOLUTION_PLANS = {
    'reconcile': {
        'name': 'Reconcile',
        'description': 'Bank reconciliation and payment tracking. Settlement report review is a separate package.',
        'features': {'payment_tracking', 'bank_reconciliation', 'payments', 'settlements'},
    },
    'settleview': {
        'name': 'SettleView',
        'description': 'Settlement report review, including the shared payment workspace required for reconciliation evidence.',
        'features': {'payment_tracking', 'settlement_review', 'bank_reconciliation'},
    },
    'transport': {
        'name': 'Transport',
        'description': 'Transport operations package with tracking, dispatch, trips, fuel, maintenance, workshop, tyre management, incidents, AI tools, compliance and customer shipment tools. DriverFinance is separate.',
        'features': TRANSPORT_FEATURES,
    },
    'driverfinance': {
        'name': 'DriverFinance',
        'description': 'Driver salaries, advances and settlements, customer invoicing/collections, freight expense reconciliation, driver scorecards, banking integrations. Uses shared fleet records; transport execution is a separate package.',
        'features': DRIVER_FINANCE_FEATURES,
    },
}
REVIEW_DATE = '2026-11-06'
REASON = 'India SME launch pricing reviewed against official Zoho Books, Zoho Expense, Fleetio, Simply Fleet and SuperProcure pricing pages.'
