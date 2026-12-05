import uuid

from django.db import models

from accounts.models import User
from tenants.models import Branch, Tenant, default_branch_for


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.PROTECT, related_name='audit_logs')
    actor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    object_type = models.CharField(max_length=80)
    object_id = models.CharField(max_length=80)
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=['tenant', 'branch', 'created_at'])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError('Audit records are immutable')
        if self.branch_id and self.tenant_id:
            branch_tenant_id = Branch.objects.filter(pk=self.branch_id).values_list('tenant_id', flat=True).first()
            if branch_tenant_id != self.tenant_id:
                raise ValueError('Branch must belong to the same tenant as the audit log.')
        elif not self.branch_id and self.tenant_id:
            self.branch = default_branch_for(self.tenant_id)
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'branch'}
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError('Audit records are immutable')
