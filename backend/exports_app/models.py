import uuid

from django.db import models

from accounts.models import User
from tenants.models import Branch, Tenant, default_branch_for


class ExportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='export_jobs')
    requested_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, default='PENDING')
    format = models.CharField(max_length=20, default='TALLY_CSV')
    row_count = models.PositiveIntegerField(default=0)
    debit_total = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    credit_total = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['tenant', 'branch', 'status'])]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the export job.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)


class TallyLedgerMapping(models.Model):
    class Dimension(models.TextChoices):
        VENDOR_LEDGER = 'VENDOR_LEDGER'
        PURCHASE_LEDGER = 'PURCHASE_LEDGER'
        GST_LEDGER = 'GST_LEDGER'
        TDS_LEDGER = 'TDS_LEDGER'
        COST_CENTER = 'COST_CENTER'
        VOUCHER_TYPE = 'VOUCHER_TYPE'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tally_ledger_mappings')
    branch = models.ForeignKey(
        Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='tally_ledger_mappings'
    )
    dimension = models.CharField(max_length=24, choices=Dimension.choices)
    source_key = models.CharField(max_length=120)
    ledger_name = models.CharField(max_length=120)
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='created_tally_mappings')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'dimension', 'source_key'], name='uniq_tally_mapping_source')
        ]
        indexes = [
            models.Index(fields=['tenant', 'dimension', 'active']),
            models.Index(fields=['tenant', 'branch', 'dimension']),
        ]

    def save(self, *args, **kwargs):
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the tally ledger mapping.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        super().save(*args, **kwargs)
