from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from config.models import DomainVerification, WhiteLabelConfig
from tenants.models import Tenant

from .permissions import IsAdminStaff, IsBillingAdmin, IsSuperAdmin
from .serializers import DomainVerificationSerializer, WhiteLabelConfigSerializer
from .tasks import verify_domain_dns


class WhiteLabelCompanyListView(APIView):
    permission_classes = [IsAdminStaff, IsSuperAdmin | IsBillingAdmin]

    def get(self, request):
        companies = Tenant.objects.filter(is_deleted=False).order_by('name', 'id')
        return Response({'results': list(companies.values('id', 'name'))})


class WhiteLabelConfigView(APIView):
    """
    Admin API for managing white label configuration per tenant.
    """

    permission_classes = [IsAdminStaff, IsSuperAdmin | IsBillingAdmin]

    def get(self, request, tenant_id):
        tenant = self._get_tenant(tenant_id)
        wl, _ = WhiteLabelConfig.objects.get_or_create(tenant=tenant)
        serializer = WhiteLabelConfigSerializer(wl, context={'request': request})
        return Response(serializer.data)

    @transaction.atomic
    def patch(self, request, tenant_id):
        tenant = self._get_tenant(tenant_id)
        wl, _ = WhiteLabelConfig.objects.get_or_create(tenant=tenant)

        serializer = WhiteLabelConfigSerializer(wl, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()

            # Audit log
            from .models import AdminAuditLog

            AdminAuditLog.objects.create(
                actor=request.user,
                actor_role=request.admin_staff.role,
                action='WHITELABEL_CONFIG_UPDATED',
                tenant=tenant,
                object_type='WhiteLabelConfig',
                object_id=str(wl.pk),
                metadata={'updated_fields': list(serializer.validated_data.keys())},
            )
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def _get_tenant(self, tenant_id):
        try:
            return Tenant.objects.get(id=tenant_id, is_deleted=False)
        except Tenant.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Tenant not found') from cause


class DomainVerificationView(APIView):
    """
    Admin API for managing custom domain verification.
    """

    permission_classes = [IsAdminStaff, IsSuperAdmin]

    def post(self, request, tenant_id):
        """Initiate domain verification for a custom domain."""
        tenant = self._get_tenant(tenant_id)
        wl = WhiteLabelConfig.objects.get_or_create(tenant=tenant)[0]
        domain = request.data.get('domain', '').strip().lower()

        if not domain:
            return Response({'error': 'domain is required'}, status=status.HTTP_400_BAD_REQUEST)

        # Validate domain format
        import re

        if not re.match(r'^[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z]{2,})+$', domain):
            return Response({'error': 'Invalid domain format'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if domain is already in use
        existing = WhiteLabelConfig.objects.filter(custom_domain__iexact=domain).exclude(tenant=tenant).first()
        if existing:
            return Response(
                {'error': 'This domain is already configured for another tenant'}, status=status.HTTP_409_CONFLICT
            )

        # Create verification record
        from django.conf import settings

        verification = DomainVerification.objects.create(
            whitelabel=wl,
            domain=domain,
            verification_type='CNAME',
            expected_value=settings.CUSTOM_DOMAIN_TARGET,
        )

        # Trigger async DNS verification
        verify_domain_dns.delay(verification.id)

        # Update whitelabel config
        wl.custom_domain = domain
        wl.domain_verified = False
        wl.domain_verified_at = None
        wl.save(update_fields=['custom_domain', 'domain_verified', 'domain_verified_at'])

        # Audit log
        from .models import AdminAuditLog

        AdminAuditLog.objects.create(
            actor=request.user,
            actor_role=request.admin_staff.role,
            action='DOMAIN_VERIFICATION_INITIATED',
            tenant=tenant,
            object_type='DomainVerification',
            object_id=str(verification.pk),
            metadata={'domain': domain, 'verification_type': 'CNAME'},
        )

        return Response(
            {
                'verification_id': str(verification.id),
                'domain': domain,
                'cname_target': settings.CUSTOM_DOMAIN_TARGET,
                'message': 'CNAME verification initiated. Add a CNAME record pointing to the target.',
            },
            status=status.HTTP_201_CREATED,
        )

    def get(self, request, tenant_id):
        """Get all domain verification records for a tenant."""
        tenant = self._get_tenant(tenant_id)
        wl = WhiteLabelConfig.objects.get_or_create(tenant=tenant)[0]
        verifications = wl.verifications.all().order_by('-created_at')
        serializer = DomainVerificationSerializer(verifications, many=True)
        return Response(serializer.data)

    def _get_tenant(self, tenant_id):
        try:
            return Tenant.objects.get(id=tenant_id, is_deleted=False)
        except Tenant.DoesNotExist as cause:
            from rest_framework.exceptions import NotFound

            raise NotFound('Tenant not found') from cause


class WhiteLabelDomainConfigView(APIView):
    """
    Get domain-specific white label config for custom domains.
    """

    permission_classes = []

    def get(self, request):
        """Get white label config for the current custom domain."""
        host = request.get_host().split(':')[0]

        # Skip core domains
        from django.conf import settings

        if host in settings.KRIYOPAY_CORE_DOMAINS:
            return Response({'error': 'Not a custom domain'}, status=400)

        wl = WhiteLabelConfig.objects.filter(custom_domain=host, domain_verified=True).select_related('tenant').first()

        if not wl:
            return Response({'error': 'Domain not found or not verified'}, status=404)

        serializer = WhiteLabelConfigSerializer(wl, context={'request': request})
        public_fields = (
            'company_name',
            'primary_color',
            'secondary_color',
            'custom_domain',
            'logo_light_url',
            'logo_dark_url',
            'favicon_url',
            'login_background_url',
            'terms_url',
            'privacy_url',
            'support_email',
            'support_phone',
        )
        return Response({field: serializer.data[field] for field in public_fields})
