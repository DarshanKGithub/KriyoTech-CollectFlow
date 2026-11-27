from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from tenants.models import Tenant
from config.models import WhiteLabelConfig


class TenantThemeView(APIView):
    """Public endpoint for frontend to fetch theme variables"""
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]

    def get(self, request):
        host = request.get_host().split(':')[0]
        tenant = self._resolve_tenant(request, host)

        if not tenant or not hasattr(tenant, 'whitelabel'):
            return Response(self._default_theme())

        wl = tenant.whitelabel
        return Response({
            "primaryColor": wl.primary_color,
            "secondaryColor": wl.secondary_color,
            "companyName": wl.company_name,
            "logoLight": wl.logo_light.url if wl.logo_light else None,
            "logoDark": wl.logo_dark.url if wl.logo_dark else None,
            "favicon": wl.favicon.url if wl.favicon else None,
            "loginBackground": wl.login_background.url if wl.login_background else None,
            "companyName": wl.company_name,
            "supportEmail": wl.support_email,
            "termsUrl": wl.terms_url,
            "privacyUrl": wl.privacy_url,
        })

    def _resolve_tenant(self, request, host):
        # Check custom domain first
        wl = WhiteLabelConfig.objects.filter(
            custom_domain=host,
            domain_verified=True
        ).select_related('tenant').first()
        if wl:
            return wl.tenant

        # Fallback to X-Workspace header
        workspace_key = request.headers.get('X-Workspace')
        if workspace_key:
            return Tenant.objects.filter(workspace_key=workspace_key).first()

        return None

    def _default_theme(self):
        return {
            "primaryColor": "#1F3D2B",
            "secondaryColor": "#4A6B3D",
            "companyName": "KriyoPay",
            "logoLight": None,
            "logoDark": None,
            "favicon": None,
            "loginBackground": None,
            "supportEmail": "support@kriyopay.com",
            "termsUrl": "/terms",
            "privacyUrl": "/privacy",
        }