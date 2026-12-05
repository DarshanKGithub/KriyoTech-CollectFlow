from importlib import import_module
from io import StringIO
from types import SimpleNamespace

import pytest
from django.apps import apps
from django.core.management import call_command
from django.db import connection

from tenants.models import Tenant

from .launch_pricing import PLAN_PRICES
from .models import AdminAuditLog, Feature, Plan, PlanFeature, Subscription, TenantFeatureOverride
from .services import entitlements_for


@pytest.mark.django_db
def test_solution_package_prices_and_access_are_explicit_and_replay_safe():
    Feature.objects.get_or_create(key='payment_tracking', defaults={'name': 'Payment tracking'})
    call_command('seed_solution_plans', stdout=StringIO())
    for slug in ('reconcile', 'settleview', 'transport', 'driverfinance'):
        plan = Plan.objects.get(slug=slug)
        assert (plan.monthly_price, plan.quarterly_price, plan.annual_price) == PLAN_PRICES[slug]
        assert plan.user_limit == 5 and plan.invoice_limit == 0
    enabled = lambda slug: set(
        PlanFeature.objects.filter(plan__slug=slug, enabled=True).values_list('feature__key', flat=True)
    )
    assert enabled('reconcile') == {'payment_tracking', 'bank_reconciliation', 'payments', 'settlements'}
    assert enabled('settleview') == {'payment_tracking', 'settlement_review', 'bank_reconciliation'}
    assert {'fleet_fuel', 'ai_copilot'} <= enabled('transport') and 'fleet_driver_finance' not in enabled('transport')
    assert enabled('driverfinance') == {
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
    assert AdminAuditLog.objects.filter(action='SOLUTION_PLAN_CREATED').count() == 4
    plan = Plan.objects.get(slug='transport')
    plan.monthly_price = 123400
    plan.save(update_fields=['monthly_price'])
    PlanFeature.objects.filter(plan=plan, feature__key='fleet_fuel').update(enabled=False)
    call_command('seed_solution_plans', stdout=StringIO())
    plan.refresh_from_db()
    assert plan.monthly_price == 123400
    assert not PlanFeature.objects.get(plan=plan, feature__key='fleet_fuel').enabled
    assert AdminAuditLog.objects.filter(action='SOLUTION_PLAN_CREATED').count() == 4


@pytest.mark.django_db
def test_chatbot_rollout_updates_named_plans_and_preserves_company_overrides():
    call_command('seed_admin_catalog', stdout=StringIO())
    feature = Feature.objects.get(key='ai_copilot')
    starter = Plan.objects.get(slug='starter')
    starter_row = PlanFeature.objects.get(plan=starter, feature=feature)
    assert starter_row.enabled
    assert PlanFeature.objects.get(plan__slug='standard', feature=feature).enabled
    assert not PlanFeature.objects.get(plan__slug='trial', feature=feature).enabled
    PlanFeature.objects.filter(pk=starter_row.pk).update(enabled=False, limit_value=50, limit_period='month')
    Feature.objects.filter(pk=feature.pk).update(monthly_price=23400)

    tenant = Tenant.objects.create(name='Chat plan test', workspace_key='chat-plan-test')
    Subscription.objects.create(tenant=tenant, plan=starter, status=Subscription.Status.ACTIVE)
    TenantFeatureOverride.objects.create(
        tenant=tenant, feature=feature, enabled=False, reason='Keep explicit company preference'
    )
    initial_audits = AdminAuditLog.objects.filter(action='PLAN_FEATURE_UPDATED', object_id=starter.pk).count()
    migration = import_module('admin_console.migrations.0016_chatbot_plan_access')
    for _ in range(2):
        migration.update_chatbot_plan_access(apps, SimpleNamespace(connection=connection))

    starter_row.refresh_from_db()
    feature.refresh_from_db()
    starter.refresh_from_db()
    assert starter_row.enabled and (starter_row.limit_value, starter_row.limit_period) == (50, 'month')
    assert feature.name == 'AI Operations Copilot & Chatbot' and feature.monthly_price == 23400
    assert (starter.monthly_price, starter.quarterly_price, starter.annual_price) == PLAN_PRICES['starter']
    assert entitlements_for(tenant)['features']['ai_copilot']['enabled'] is False
    assert (
        AdminAuditLog.objects.filter(action='PLAN_FEATURE_UPDATED', object_id=starter.pk).count() == initial_audits + 1
    )
