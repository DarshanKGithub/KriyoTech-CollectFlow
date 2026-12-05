import uuid

from django.db import models

from invoices.models import Invoice
from tenants.models import Branch, Tenant, default_branch_for


class MatchingSetting(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name='matching_settings')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='matching_settings'
    )
    rate_tolerance_percent = models.DecimalField(max_digits=7, decimal_places=3, default=0)
    rate_tolerance_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    quantity_tolerance_percent = models.DecimalField(max_digits=7, decimal_places=3, default=0)
    quantity_tolerance_amount = models.DecimalField(max_digits=18, decimal_places=6, default=0)
    over_receipt_tolerance_percent = models.DecimalField(max_digits=7, decimal_places=3, default=0)
    tax_tolerance_percent = models.DecimalField(max_digits=7, decimal_places=3, default=0)
    matching_priority = models.JSONField(default=list)
    allow_partial_grn = models.BooleanField(default=True)
    require_service_acceptance = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the matching setting.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class MatchResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='match_results')
    invoice = models.ForeignKey(Invoice, related_name='match_results', on_delete=models.CASCADE)
    run_number = models.PositiveIntegerField()
    outcome = models.CharField(max_length=20)
    details = models.JSONField(default=dict)
    rules_version = models.CharField(max_length=30, default='1')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['tenant', 'invoice', 'run_number'], name='uniq_match_run')]
        indexes = [models.Index(fields=['tenant', 'branch', 'invoice'])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the match result.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)
