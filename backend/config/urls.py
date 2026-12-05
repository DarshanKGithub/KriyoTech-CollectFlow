from urllib.parse import urlencode

from django.conf import settings
from django.contrib import admin
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import include, path
from django.views.decorators.http import require_GET
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView

from accounts.auth import UnifiedLoginSerializer
from accounts.password_reset import PasswordResetConfirm, PasswordResetRequest
from config.health import health_check, liveness_check, readiness_check
from config.onboarding import (
    CompleteOnboardingView,
    ConfigureBranchView,
    CreateWorkspaceView,
    OnboardingStatusView,
    SelectPlanView,
)
from config.whitelabel_views import TenantThemeView
from settlements.urls import platform_patterns


class UnifiedLoginView(TokenObtainPairView):
    serializer_class = UnifiedLoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'admin_login'


def service_identity(request):
    return JsonResponse({'service': 'kriyopay', 'api_version': 'v1', 'status': 'ok'})


@require_GET
def legacy_invitation_page(request):
    """Forward previously emailed backend links to the frontend acceptance page."""
    query = urlencode({'token': request.GET.get('token', '')})
    response = HttpResponseRedirect(f'{settings.FRONTEND_BASE_URL}/invite/accept?{query}')
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response


urlpatterns = [
    path('invite/accept', legacy_invitation_page, name='legacy_invitation_page'),
    path('invite/accept/', legacy_invitation_page),
    path('api/v1/health', service_identity, name='service_identity'),
    path('api/v1/health/live', liveness_check, name='liveness_check'),
    path('api/v1/health/ready', readiness_check, name='readiness_check'),
    path('api/v1/health/full', health_check, name='health_check'),
    # Prometheus metrics
    path('metrics/', include('django_prometheus.urls')),
    # OpenAPI Schema & Docs
    path('api/v1/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/v1/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/v1/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    # White Label
    path('api/v1/whitelabel/theme', TenantThemeView.as_view(), name='whitelabel_theme'),
    # Self-serve onboarding
    path('api/v1/onboarding/workspace', CreateWorkspaceView.as_view(), name='onboarding_create_workspace'),
    path('api/v1/onboarding/plan', SelectPlanView.as_view(), name='onboarding_select_plan'),
    path('api/v1/onboarding/branch', ConfigureBranchView.as_view(), name='onboarding_configure_branch'),
    path('api/v1/onboarding/complete', CompleteOnboardingView.as_view(), name='onboarding_complete'),
    path('api/v1/onboarding/status', OnboardingStatusView.as_view(), name='onboarding_status'),
    path('admin/', admin.site.urls),
    path('api/v1/auth/login', UnifiedLoginView.as_view(), name='token_obtain_pair'),
    path('api/v1/auth/password-reset/request', PasswordResetRequest.as_view(), name='password_reset_request'),
    path('api/v1/auth/password-reset/confirm', PasswordResetConfirm.as_view(), name='password_reset_confirm'),
    path('api/v1/auth/refresh', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/v1/auth/logout', TokenBlacklistView.as_view(), name='token_blacklist'),
    path('api/v1/admin/', include('admin_console.urls')),
    path('api/v1/admin/settlements/', include(platform_patterns)),
    path('api/v1/settlements/', include('settlements.urls')),
    path('api/v1/', include('invoices.urls')),
    path('api/v1/fleet/', include('fleet.urls')),
    path('api/v1/fleet/trips/', include('fleet_trips.urls')),
    path('api/v1/fleet/vehicles/', include('fleet_vehicles.urls')),
]
