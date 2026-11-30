"""
Root URL configuration for KriyoPay project.
"""
from django.contrib import admin
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.urls import include, path
from config.workspace_registers import AccountingAccounts, AccountingJournal, WarehouseBalances, WarehouseItems, WarehouseLocations
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView
from rest_framework.throttling import ScopedRateThrottle
from urllib.parse import urlencode

from accounts.auth import UnifiedLoginSerializer
from config.health import health_check, readiness_check, liveness_check
from config.onboarding import (
    CreateWorkspaceView, SelectPlanView, ConfigureBranchView,
    CompleteOnboardingView, OnboardingStatusView
)
from config.whitelabel_views import TenantThemeView
from accounts.password_reset import PasswordResetRequest, PasswordResetConfirm
from settlements.urls import platform_patterns
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from config.urls.legacy import legacy_invitation_page


class UnifiedLoginView(TokenObtainPairView):
    serializer_class = UnifiedLoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "admin_login"


@require_GET
def service_identity(request):
    return JsonResponse({"service": "kriyopay", "api_version": "v1", "status": "ok"})


urlpatterns = [
    # Legacy
    path("invite/accept", legacy_invitation_page, name="legacy_invitation_page"),
    path("invite/accept/", legacy_invitation_page),
    
    # Health checks
    path("api/v1/health", service_identity, name="service_identity"),
    path("api/v1/health/live", liveness_check, name="liveness_check"),
    path("api/v1/health/ready", readiness_check, name="readiness_check"),
    path("api/v1/health/full", health_check, name="health_check"),
    
    # Prometheus metrics
    path("metrics/", include("django_prometheus.urls")),
    
    # OpenAPI Schema & Docs
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/v1/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    
    # White Label
    path("api/v1/whitelabel/theme", TenantThemeView.as_view(), name="whitelabel_theme"),
    
    # Self-serve onboarding
    path("api/v1/onboarding/workspace", CreateWorkspaceView.as_view(), name="onboarding_create_workspace"),
    path("api/v1/onboarding/plan", SelectPlanView.as_view(), name="onboarding_select_plan"),
    path("api/v1/onboarding/branch", ConfigureBranchView.as_view(), name="onboarding_configure_branch"),
    path("api/v1/onboarding/complete", CompleteOnboardingView.as_view(), name="onboarding_complete"),
    path("api/v1/onboarding/status", OnboardingStatusView.as_view(), name="onboarding_status"),
    
    # Admin
    path("admin/", admin.site.urls),
    
    # Auth
    path("api/v1/auth/login", UnifiedLoginView.as_view(), name="token_obtain_pair"),
    path("api/v1/auth/password-reset/request", PasswordResetRequest.as_view(), name="password_reset_request"),
    path("api/v1/auth/password-reset/confirm", PasswordResetConfirm.as_view(), name="password_reset_confirm"),
    path("api/v1/auth/refresh", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/v1/auth/logout", TokenBlacklistView.as_view(), name="token_blacklist"),
    
    # API v1 - Domain routes (new structure - uncomment as apps are migrated)
    # path("api/v1/admin/", include("apps.admin_console.urls")),
    # path("api/v1/admin/settlements/", include("apps.settlements.urls.platform_patterns")),
    # path("api/v1/settlements/", include("apps.settlements.urls")),
    # path("api/v1/invoices/", include("apps.invoices.urls")),
    
    # Fleet domain (new structure - uncomment as apps are migrated)
    # path("api/v1/fleet/trips/", include("apps.fleet.trips.urls")),
    # path("api/v1/fleet/vehicles/", include("apps.fleet.vehicles.urls")),
    # path("api/v1/fleet/drivers/", include("apps.fleet.drivers.urls")),
    # path("api/v1/fleet/tracking/", include("apps.fleet.tracking.urls")),
    # path("api/v1/fleet/compliance/", include("apps.fleet.compliance.urls")),
    # path("api/v1/fleet/billing/", include("apps.fleet.billing.urls")),
    # path("api/v1/fleet/fuel/", include("apps.fleet.fuel.urls")),
    # path("api/v1/fleet/marketplace/", include("apps.fleet.marketplace.urls")),
    # path("api/v1/fleet/ev/", include("apps.fleet.ev.urls")),
    # path("api/v1/fleet/cold-chain/", include("apps.fleet.cold_chain.urls")),
    # path("api/v1/fleet/insurance/", include("apps.fleet.insurance.urls")),
    # path("api/v1/fleet/predictive/", include("apps.fleet.predictive.urls")),
    # path("api/v1/fleet/carbon/", include("apps.fleet.carbon.urls")),
    # path("api/v1/fleet/market-truck/", include("apps.fleet.market_truck.urls")),
    
    # Finance domain (new structure)
    # path("api/v1/finance/invoices/", include("apps.finance.invoices.urls")),
    # path("api/v1/finance/payments/", include("apps.finance.payments.urls")),
    # path("api/v1/finance/ledger/", include("apps.finance.ledger.urls")),
    # path("api/v1/finance/settlements/", include("apps.finance.settlements.urls")),
    # path("api/v1/finance/tax/", include("apps.finance.tax.urls")),
    # path("api/v1/finance/budgets/", include("apps.finance.budgets.urls")),
    
    # Operations domain (new structure)
    # path("api/v1/operations/dispatch/", include("apps.operations.dispatch.urls")),
    # path("api/v1/operations/scheduling/", include("apps.operations.scheduling.urls")),
    # path("api/v1/operations/routing/", include("apps.operations.routing.urls")),
    # path("api/v1/operations/docks/", include("apps.operations.docks.urls")),
    # path("api/v1/operations/customer-portal/", include("apps.operations.customer_portal.urls")),
    
    # Compliance domain (new structure)
    # path("api/v1/compliance/documents/", include("apps.compliance.documents.urls")),
    # path("api/v1/compliance/eway-bills/", include("apps.compliance.eway_bills.urls")),
    # path("api/v1/compliance/einvoice/", include("apps.compliance.einvoice.urls")),
    # path("api/v1/compliance/gstr/", include("apps.compliance.gstr.urls")),
    # path("api/v1/compliance/vehicle-docs/", include("apps.compliance.vehicle_docs.urls")),
    # path("api/v1/compliance/driver-docs/", include("apps.compliance.driver_docs.urls")),
    
    # Integrations domain (new structure)
    # path("api/v1/integrations/erp/", include("apps.integrations.erp.urls")),
    # path("api/v1/integrations/whatsapp/", include("apps.integrations.whatsapp.urls")),
    # path("api/v1/integrations/email/", include("apps.integrations.email.urls")),
    # path("api/v1/integrations/sms/", include("apps.integrations.sms.urls")),
    # path("api/v1/integrations/gps/", include("apps.integrations.gps_providers.urls")),
    # path("api/v1/integrations/fastag/", include("apps.integrations.fastag.urls")),
    # path("api/v1/integrations/fuel-cards/", include("apps.integrations.fuel_cards.urls")),
    # path("api/v1/integrations/banking/", include("apps.integrations.banking.urls")),
    
    # Legacy fleet URLs (current)
    path("api/v1/fleet/", include("fleet.urls")),
    path("api/v1/warehouse/items", WarehouseItems.as_view()),
    path("api/v1/commercial/", include("commercial.urls")),
    path("api/v1/warehouse/locations", WarehouseLocations.as_view()),
    path("api/v1/warehouse/balances", WarehouseBalances.as_view()),
    path("api/v1/accounting/accounts", AccountingAccounts.as_view()),
    path("api/v1/accounting/journal", AccountingJournal.as_view()),
    path("api/v1/fleet/trips/", include("fleet_trips.urls")),
    path("api/v1/fleet/vehicles/", include("fleet_vehicles.urls")),
    path("api/v1/fleet/drivers/", include("fleet_drivers.urls")),
    path("api/v1/fleet/tracking/", include("fleet_tracking.urls")),
    path("api/v1/fleet/compliance/", include("fleet_compliance.urls")),
    path("api/v1/fleet/billing/", include("fleet_billing.urls")),
    path("api/v1/fleet/fuel/", include("fleet_fuel.urls")),
    path("api/v1/fleet/marketplace/", include("fleet_marketplace.urls")),
    path("api/v1/fleet/ev/", include("fleet_ev.urls")),
    path("api/v1/fleet/cold-chain/", include("fleet_cold_chain.urls")),
    path("api/v1/fleet/insurance/", include("fleet_insurance.urls")),
    path("api/v1/fleet/predictive/", include("fleet_predictive.urls")),
    path("api/v1/fleet/market-truck/", include("fleet_market_truck.urls")),
    
    # Legacy API v1
    path("api/v1/admin/", include("admin_console.urls")),
    path("api/v1/admin/settlements/", include(platform_patterns)),
    path("api/v1/settlements/", include("settlements.urls")),
    path("api/v1/", include("invoices.urls")),
]

# Debug toolbar
if settings.DEBUG:
    try:
        import debug_toolbar
        urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns
    except ImportError:
        pass
