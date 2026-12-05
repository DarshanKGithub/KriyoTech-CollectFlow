from rest_framework import serializers

from config.models import DomainVerification, WhiteLabelConfig
from partners.models import Partner
from tenants.models import Tenant

from .models import (
    AdminAuditLog,
    BillingInvoice,
    Feature,
    Payment,
    PaymentRefund,
    Plan,
    Subscription,
    TenantUsage,
)


class TenantSerializer(serializers.ModelSerializer):
    owner_email = serializers.SerializerMethodField()
    subscription_status = serializers.SerializerMethodField()

    def get_subscription_status(self, tenant):
        return tenant.admin_subscriptions.order_by('-created_at').values_list('status', flat=True).first()

    def get_owner_email(self, tenant):
        owner = tenant.memberships.filter(role='OWNER').select_related('user').first()
        return owner.user.email if owner else None

    class Meta:
        model = Tenant
        fields = ['id', 'name', 'workspace_key', 'created_at', 'owner_email', 'subscription_status']


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at']


class FeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feature
        fields = '__all__'


class FeaturePricingSerializer(serializers.ModelSerializer):
    from .solution_catalog import SOLUTIONS

    solution_name = serializers.ChoiceField(choices=SOLUTIONS, allow_blank=True, required=False)
    price_basis = serializers.ChoiceField(choices=['COMPANY'], required=False)
    monthly_price = serializers.IntegerField(min_value=0, max_value=999999999999, allow_null=True, required=False)
    reason = serializers.CharField(min_length=8, max_length=500, write_only=True)

    class Meta:
        model = Feature
        fields = ['solution_name', 'monthly_price', 'price_basis', 'reason']

    def validate(self, attrs):
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError('Only solution_name, monthly_price, price_basis and reason are accepted.')
        raw_price = self.initial_data.get('monthly_price')
        if raw_price is not None and (isinstance(raw_price, bool) or not isinstance(raw_price, int)):
            raise serializers.ValidationError({'monthly_price': 'Send an integer amount in paise or null.'})
        if len(attrs) == 1:
            raise serializers.ValidationError('Provide at least one catalog field to update.')
        return attrs


class SubscriptionSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)
    plan_name = serializers.CharField(source='plan.name', read_only=True)

    class Meta:
        model = Subscription
        fields = '__all__'


class UsageSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)

    class Meta:
        model = TenantUsage
        fields = '__all__'


class PaymentSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)

    class Meta:
        model = Payment
        exclude = ['failure_reason', 'raw_webhook_payload', 'razorpay_signature']


class RefundSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)
    payment_order_id = serializers.CharField(source='payment.razorpay_order_id', read_only=True)
    payment_id = serializers.CharField(source='payment.razorpay_payment_id', read_only=True)

    class Meta:
        model = PaymentRefund
        exclude = ['raw_gateway_payload']


class BillingInvoiceSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)

    class Meta:
        model = BillingInvoice
        fields = '__all__'


class AuditSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source='actor.email', read_only=True)
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)

    class Meta:
        model = AdminAuditLog
        fields = '__all__'


class DomainVerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = DomainVerification
        fields = '__all__'
        read_only_fields = ['id', 'whitelabel', 'verified', 'verified_at', 'attempts', 'last_checked', 'created_at']


class WhiteLabelConfigSerializer(serializers.ModelSerializer):
    logo_light_url = serializers.SerializerMethodField()
    logo_dark_url = serializers.SerializerMethodField()
    favicon_url = serializers.SerializerMethodField()
    login_background_url = serializers.SerializerMethodField()
    domain_verifications = DomainVerificationSerializer(source='verifications', many=True, read_only=True)
    smtp_password = serializers.CharField(write_only=True, required=False, allow_blank=True, trim_whitespace=False)

    class Meta:
        model = WhiteLabelConfig
        exclude = ('smtp_password_encrypted',)
        read_only_fields = ['id', 'tenant', 'created_at', 'updated_at', 'domain_verified', 'domain_verified_at']

    def get_logo_light_url(self, obj):
        if obj.logo_light:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.logo_light.url)
            return obj.logo_light.url
        return None

    def get_logo_dark_url(self, obj):
        if obj.logo_dark:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.logo_dark.url)
            return obj.logo_dark.url
        return None

    def get_favicon_url(self, obj):
        if obj.favicon:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.favicon.url)
            return obj.favicon.url
        return None

    def get_login_background_url(self, obj):
        if obj.login_background:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.login_background.url)
            return obj.login_background.url
        return None

    def update(self, instance, validated_data):
        # Handle file uploads
        file_fields = ['logo_light', 'logo_dark', 'favicon', 'login_background']
        for field in file_fields:
            if field in self.initial_data and self.initial_data[field] is None:
                # Explicit null means delete the file
                getattr(instance, field).delete(save=False)
                setattr(instance, field, None)
            elif field in self.initial_data and hasattr(self.initial_data[field], 'content_type'):
                # New file upload
                setattr(instance, field, self.initial_data[field])

        # Handle SMTP password encryption
        if 'smtp_password' in validated_data:
            from config.encryption import field_encryption

            password = validated_data.pop('smtp_password')
            validated_data['smtp_password_encrypted'] = field_encryption.encrypt(password) if password else None

        if 'custom_domain' in validated_data and validated_data['custom_domain'] != instance.custom_domain:
            validated_data['domain_verified'] = False
            validated_data['domain_verified_at'] = None

        return super().update(instance, validated_data)


class PartnerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Partner
        fields = '__all__'
        read_only_fields = ['id', 'schema_name', 'created_at', 'provisioned_at']


class PartnerCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Partner
        fields = ['name', 'slug', 'product_name', 'primary_color', 'support_email', 'domain']
        read_only_fields = ['schema_name', 'status', 'created_at', 'provisioned_at']

    def validate_slug(self, value):
        if Partner.objects.filter(slug=value).exists():
            raise serializers.ValidationError('A partner with this slug already exists.')
        return value

    def validate_domain(self, value):
        if value and Partner.objects.filter(domain__iexact=value).exists():
            raise serializers.ValidationError('A partner with this domain already exists.')
        return value


class PartnerProvisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Partner
        fields = ['domain']
