"""
Config app models for GDPR/DPDP compliance and system configuration.
"""
import uuid
from django.db import models
from django.conf import settings


class ConsentRecord(models.Model):
    """Record of user consent for data processing."""
    PURPOSE_CHOICES = [
        ("marketing", "Marketing Communications"),
        ("analytics", "Analytics & Tracking"),
        ("processing", "Data Processing for Services"),
        ("third_party", "Third Party Sharing"),
        ("legal", "Legal Compliance"),
    ]

    LEGAL_BASIS_CHOICES = [
        ("consent", "Consent"),
        ("contract", "Contractual Necessity"),
        ("legal_obligation", "Legal Obligation"),
        ("vital_interests", "Vital Interests"),
        ("public_task", "Public Task"),
        ("legitimate_interests", "Legitimate Interests"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    purpose = models.CharField(max_length=50, choices=PURPOSE_CHOICES)
    legal_basis = models.CharField(max_length=30, choices=LEGAL_BASIS_CHOICES, default="consent")
    granted = models.BooleanField(default=False)
    granted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["tenant", "user", "purpose"]
        indexes = [
            models.Index(fields=["tenant", "user", "purpose"]),
            models.Index(fields=["tenant", "granted", "revoked_at"]),
        ]

    def __str__(self):
        return f"{self.user} - {self.purpose} - {'Granted' if self.granted else 'Revoked'}"


class DataSubjectRequestRecord(models.Model):
    """Track DSAR requests for audit trail."""
    REQUEST_TYPES = [
        ("access", "Right of Access"),
        ("erasure", "Right to Erasure"),
        ("portability", "Right to Data Portability"),
        ("rectification", "Right to Rectification"),
        ("restriction", "Right to Restriction of Processing"),
        ("objection", "Right to Object"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("rejected", "Rejected"),
        ("expired", "Expired"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    request_type = models.CharField(max_length=20, choices=REQUEST_TYPES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    requested_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="dsar_responses"
    )
    notes = models.TextField(blank=True)
    export_file = models.FileField(upload_to="dsar_exports/", null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "user", "request_type"]),
            models.Index(fields=["tenant", "status", "requested_at"]),
        ]

    def __str__(self):
        return f"{self.user} - {self.request_type} - {self.status}"


class DataRetentionLog(models.Model):
    """Log of automated data retention cleanup runs."""
    ACTION_CHOICES = [
        ("deleted", "Deleted"),
        ("anonymized", "Anonymized"),
        ("archived", "Archived"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE)
    model_name = models.CharField(max_length=100)
    field_name = models.CharField(max_length=100)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    records_affected = models.PositiveIntegerField()
    cutoff_date = models.DateTimeField()
    dry_run = models.BooleanField(default=False)
    run_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "run_at"]),
            models.Index(fields=["model_name", "action"]),
        ]

    def __str__(self):
        return f"{self.model_name}.{self.field_name} - {self.action} - {self.records_affected} records"


class WhiteLabelConfig(models.Model):
    """Per-tenant white label configuration"""
    tenant = models.OneToOneField("tenants.Tenant", on_delete=models.CASCADE, related_name="whitelabel")
    
    # Branding
    primary_color = models.CharField(max_length=7, default="#1F3D2B")
    secondary_color = models.CharField(max_length=7, default="#4A6B3D")
    logo_light = models.FileField(upload_to="whitelabel/logos/", null=True, blank=True)
    logo_dark = models.FileField(upload_to="whitelabel/logos/", null=True, blank=True)
    favicon = models.FileField(upload_to="whitelabel/favicons/", null=True, blank=True)
    company_name = models.CharField(max_length=200, default="KriyoPay")
    login_background = models.FileField(upload_to="whitelabel/backgrounds/", null=True, blank=True)
    
    # Domain
    custom_domain = models.CharField(max_length=255, unique=True, null=True, blank=True)
    domain_verified = models.BooleanField(default=False)
    domain_verified_at = models.DateTimeField(null=True, blank=True)
    
    # Email
    email_from_name = models.CharField(max_length=100, default="KriyoPay")
    email_from_address = models.EmailField(default="noreply@kriyopay.com")
    email_reply_to = models.EmailField(null=True, blank=True)
    smtp_host = models.CharField(max_length=255, null=True, blank=True)
    smtp_port = models.IntegerField(default=587)
    smtp_user = models.CharField(max_length=255, null=True, blank=True)
    smtp_password_encrypted = models.TextField(null=True, blank=True)
    smtp_use_tls = models.BooleanField(default=True)
    
    # Features
    enabled_modules = models.JSONField(default=list)
    hidden_modules = models.JSONField(default=list)
    
    # Legal
    terms_url = models.URLField(null=True, blank=True)
    privacy_url = models.URLField(null=True, blank=True)
    support_email = models.EmailField(null=True, blank=True)
    support_phone = models.CharField(max_length=20, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"WhiteLabelConfig for {self.tenant.name}"


class DomainVerification(models.Model):
    """Track CNAME/DNS verification for custom domains"""
    whitelabel = models.ForeignKey(WhiteLabelConfig, on_delete=models.CASCADE, related_name="verifications")
    domain = models.CharField(max_length=255)
    verification_type = models.CharField(choices=[("CNAME", "CNAME"), ("TXT", "TXT")], max_length=10)
    expected_value = models.CharField(max_length=500)
    verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    attempts = models.IntegerField(default=0)
    last_checked = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"DomainVerification for {self.domain} - {'Verified' if self.verified else 'Pending'}"