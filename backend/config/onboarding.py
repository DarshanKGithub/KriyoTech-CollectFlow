"""
Self-serve onboarding API endpoints.
Handles workspace creation, plan selection, branch setup, and initial configuration.
"""

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from accounts.models import BranchMembership, Membership, User
from admin_console.models import Plan, PlanFeature, Subscription
from tenants.models import Branch, Tenant


class OnboardingThrottle(AnonRateThrottle):
    scope = 'onboarding'
    rate = '10/hour'


class CreateWorkspaceView(APIView):
    """
    Step 1: Create a new workspace (tenant).
    Public endpoint - no authentication required.
    """

    permission_classes = [AllowAny]
    throttle_classes = [OnboardingThrottle]

    def post(self, request):
        data = request.data
        required_fields = ['company_name', 'admin_email', 'admin_name', 'admin_password']
        for field in required_fields:
            if not data.get(field):
                return Response({'error': f'Missing required field: {field}'}, status=status.HTTP_400_BAD_REQUEST)

        company_name = data['company_name'].strip()
        admin_email = data['admin_email'].strip().lower()
        admin_name = data['admin_name'].strip()
        admin_password = data['admin_password']

        # Validate email format
        if '@' not in admin_email:
            return Response({'error': 'Invalid email format'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if email already exists
        if User.objects.filter(email=admin_email).exists():
            return Response({'error': 'An account with this email already exists'}, status=status.HTTP_409_CONFLICT)

        # Generate workspace key from company name
        import re

        base_key = re.sub(r'[^a-z0-9]+', '-', company_name.lower()).strip('-')
        workspace_key = base_key[:60]
        counter = 1
        while Tenant.objects.filter(workspace_key=workspace_key).exists():
            workspace_key = f'{base_key[: 60 - len(str(counter)) - 1]}-{counter}'
            counter += 1

        try:
            with transaction.atomic():
                # Create tenant
                tenant = Tenant.objects.create(
                    name=company_name,
                    workspace_key=workspace_key,
                    settings={
                        'onboarding_completed': False,
                        'onboarding_step': 1,
                        'created_via': 'self_serve',
                    },
                )

                # Create admin user
                user = User.objects.create_user(
                    username=admin_email,
                    email=admin_email,
                    password=admin_password,
                    first_name=admin_name.split()[0] if admin_name else '',
                    last_name=' '.join(admin_name.split()[1:]) if len(admin_name.split()) > 1 else '',
                )

                # Create default branch
                branch = Branch.objects.create(
                    tenant=tenant,
                    name='Main Branch',
                    code='main',
                    is_default=True,
                    active=True,
                )

                # Create membership (OWNER role)
                membership = Membership.objects.create(
                    tenant=tenant,
                    user=user,
                    role=Membership.Role.OWNER,
                    is_active=True,
                    branch_scope_enabled=False,
                )

                # Assign to default branch
                BranchMembership.objects.create(
                    membership=membership,
                    branch=branch,
                    is_active=True,
                )

                # Create trial subscription (default to first active plan)
                plan = Plan.objects.filter(is_active=True, is_public=True).order_by('sort_order').first()
                if plan:
                    trial_days = plan.trial_days or 14
                    subscription = Subscription.objects.create(
                        tenant=tenant,
                        plan=plan,
                        status=Subscription.Status.TRIAL,
                        billing_cycle=Subscription.Cycle.MONTHLY,
                        starts_at=timezone.now(),
                        trial_ends_at=timezone.now() + timezone.timedelta(days=trial_days),
                        auto_renew=False,
                    )

                # Update tenant settings
                tenant.settings.update(
                    {
                        'onboarding_step': 2,
                        'admin_user_id': str(user.id),
                        'default_branch_id': str(branch.id),
                    }
                )
                tenant.save(update_fields=['settings'])

                return Response(
                    {
                        'success': True,
                        'workspace_key': tenant.workspace_key,
                        'tenant_id': str(tenant.id),
                        'user_id': str(user.id),
                        'branch_id': str(branch.id),
                        'next_step': 'select_plan',
                        'message': 'Workspace created successfully. Please select a plan.',
                    },
                    status=status.HTTP_201_CREATED,
                )

        except Exception as e:
            return Response(
                {'error': f'Failed to create workspace: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SelectPlanView(APIView):
    """
    Step 2: Select a subscription plan.
    Requires workspace_key from step 1.
    """

    permission_classes = [AllowAny]
    throttle_classes = [OnboardingThrottle]

    def get(self, request):
        """List available public plans."""
        workspace_key = request.query_params.get('workspace_key')
        if not workspace_key:
            return Response({'error': 'workspace_key required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            tenant = Tenant.objects.get(workspace_key=workspace_key)
        except Tenant.DoesNotExist:
            return Response({'error': 'Workspace not found'}, status=status.HTTP_404_NOT_FOUND)

        plans = Plan.objects.filter(is_active=True, is_public=True).order_by('sort_order')
        plans_data = []
        for plan in plans:
            features = PlanFeature.objects.filter(plan=plan, enabled=True).select_related('feature')
            plans_data.append(
                {
                    'id': str(plan.id),
                    'name': plan.name,
                    'slug': plan.slug,
                    'description': plan.description,
                    'monthly_price': plan.monthly_price,
                    'quarterly_price': plan.quarterly_price,
                    'annual_price': plan.annual_price,
                    'currency': plan.currency,
                    'invoice_limit': plan.invoice_limit,
                    'user_limit': plan.user_limit,
                    'storage_limit_mb': plan.storage_limit_mb,
                    'ai_extraction_limit': plan.ai_extraction_limit,
                    'trial_days': plan.trial_days,
                    'features': [
                        {
                            'key': pf.feature.key,
                            'name': pf.feature.name,
                            'description': pf.feature.description,
                            'limit_value': pf.limit_value,
                            'limit_period': pf.limit_period,
                        }
                        for pf in features
                    ],
                }
            )

        return Response(
            {
                'workspace_key': tenant.workspace_key,
                'plans': plans_data,
            }
        )

    def post(self, request):
        """Select a plan for the workspace."""
        data = request.data
        workspace_key = data.get('workspace_key')
        plan_id = data.get('plan_id')
        billing_cycle = data.get('billing_cycle', 'MONTHLY')

        if not workspace_key or not plan_id:
            return Response({'error': 'workspace_key and plan_id required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            tenant = Tenant.objects.get(workspace_key=workspace_key)
            plan = Plan.objects.get(id=plan_id, is_active=True, is_public=True)
        except (Tenant.DoesNotExist, Plan.DoesNotExist):
            return Response({'error': 'Workspace or plan not found'}, status=status.HTTP_404_NOT_FOUND)

        # Update or create subscription
        with transaction.atomic():
            subscription = Subscription.objects.filter(tenant=tenant).first()
            trial_days = plan.trial_days or 14

            if subscription:
                subscription.plan = plan
                subscription.billing_cycle = billing_cycle
                subscription.status = Subscription.Status.TRIAL
                subscription.trial_ends_at = timezone.now() + timezone.timedelta(days=trial_days)
                subscription.starts_at = timezone.now()
                subscription.save(
                    update_fields=['plan', 'billing_cycle', 'status', 'trial_ends_at', 'starts_at', 'updated_at']
                )
            else:
                subscription = Subscription.objects.create(
                    tenant=tenant,
                    plan=plan,
                    status=Subscription.Status.TRIAL,
                    billing_cycle=billing_cycle,
                    starts_at=timezone.now(),
                    trial_ends_at=timezone.now() + timezone.timedelta(days=trial_days),
                    auto_renew=False,
                )

            tenant.settings['onboarding_step'] = 3
            tenant.settings['selected_plan_id'] = str(plan.id)
            tenant.settings['billing_cycle'] = billing_cycle
            tenant.save(update_fields=['settings'])

        return Response(
            {
                'success': True,
                'subscription_id': str(subscription.id),
                'plan': plan.name,
                'billing_cycle': billing_cycle,
                'trial_ends_at': subscription.trial_ends_at.isoformat(),
                'next_step': 'configure_branch',
                'message': 'Plan selected. Trial started.',
            }
        )


class ConfigureBranchView(APIView):
    """
    Step 3: Configure branches (optional - can add more branches).
    """

    permission_classes = [AllowAny]
    throttle_classes = [OnboardingThrottle]

    def get(self, request):
        """Get current branches for workspace."""
        workspace_key = request.query_params.get('workspace_key')
        if not workspace_key:
            return Response({'error': 'workspace_key required'}, status=400)

        try:
            tenant = Tenant.objects.get(workspace_key=workspace_key)
        except Tenant.DoesNotExist:
            return Response({'error': 'Workspace not found'}, status=404)

        branches = Branch.objects.filter(tenant=tenant, active=True).values('id', 'name', 'code', 'is_default')
        return Response(
            {
                'workspace_key': tenant.workspace_key,
                'branches': list(branches),
            }
        )

    def post(self, request):
        """Add a new branch."""
        data = request.data
        workspace_key = data.get('workspace_key')
        name = data.get('name')
        code = data.get('code')

        if not all([workspace_key, name, code]):
            return Response({'error': 'workspace_key, name, and code required'}, status=400)

        try:
            tenant = Tenant.objects.get(workspace_key=workspace_key)
        except Tenant.DoesNotExist:
            return Response({'error': 'Workspace not found'}, status=404)

        # Check code uniqueness
        if Branch.objects.filter(tenant=tenant, code=code).exists():
            return Response({'error': 'Branch code already exists'}, status=400)

        branch = Branch.objects.create(
            tenant=tenant,
            name=name,
            code=code.lower(),
            active=True,
            is_default=False,
        )

        return Response(
            {
                'success': True,
                'branch_id': str(branch.id),
                'name': branch.name,
                'code': branch.code,
            },
            status=201,
        )


class CompleteOnboardingView(APIView):
    """
    Step 4: Complete onboarding - optional settings, first invoice upload guide.
    """

    permission_classes = [AllowAny]
    throttle_classes = [OnboardingThrottle]

    def post(self, request):
        data = request.data
        workspace_key = data.get('workspace_key')

        if not workspace_key:
            return Response({'error': 'workspace_key required'}, status=400)

        try:
            tenant = Tenant.objects.get(workspace_key=workspace_key)
        except Tenant.DoesNotExist:
            return Response({'error': 'Workspace not found'}, status=404)

        # Update optional settings
        settings = tenant.settings
        settings['onboarding_completed'] = True
        settings['onboarding_step'] = 5
        settings['completed_at'] = timezone.now().isoformat()

        if data.get('timezone'):
            settings['timezone'] = data['timezone']
        if data.get('currency'):
            settings['currency'] = data['currency']
        if data.get('gstin'):
            settings['gstin'] = data['gstin']
        if data.get('address'):
            settings['address'] = data['address']

        tenant.save(update_fields=['settings'])

        # Get admin user for response
        from accounts.models import User

        admin_user_id = settings.get('admin_user_id')
        admin_user = User.objects.filter(id=admin_user_id).first()

        return Response(
            {
                'success': True,
                'message': 'Onboarding completed! Welcome to KriyoPay.',
                'workspace_key': tenant.workspace_key,
                'admin_email': admin_user.email if admin_user else None,
                'login_url': '/login',
                'next_steps': [
                    'Upload your first invoice at /invoices/upload',
                    'Invite team members at /users/invite',
                    'Configure approval rules at /approval-rules',
                    'Set up email intake at /email-intake',
                ],
            }
        )


class OnboardingStatusView(APIView):
    """Get current onboarding status for a workspace."""

    permission_classes = [AllowAny]
    throttle_classes = [OnboardingThrottle]

    def get(self, request):
        workspace_key = request.query_params.get('workspace_key')
        if not workspace_key:
            return Response({'error': 'workspace_key required'}, status=400)

        try:
            tenant = Tenant.objects.get(workspace_key=workspace_key)
        except Tenant.DoesNotExist:
            return Response({'error': 'Workspace not found'}, status=404)

        settings = tenant.settings
        return Response(
            {
                'workspace_key': tenant.workspace_key,
                'company_name': tenant.name,
                'onboarding_completed': settings.get('onboarding_completed', False),
                'onboarding_step': settings.get('onboarding_step', 1),
                'admin_user_id': settings.get('admin_user_id'),
                'default_branch_id': settings.get('default_branch_id'),
                'selected_plan_id': settings.get('selected_plan_id'),
                'billing_cycle': settings.get('billing_cycle'),
                'trial_ends_at': tenant.admin_subscriptions.first().trial_ends_at.isoformat()
                if tenant.admin_subscriptions.exists()
                else None,
            }
        )
