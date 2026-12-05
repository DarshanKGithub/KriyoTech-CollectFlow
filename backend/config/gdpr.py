"""
GDPR/DPDP Compliance Workflows
- DSAR (Data Subject Access Request)
- Right to Erasure (Right to be Forgotten)
- Data Portability
- Consent Management
- Data Retention Policies
"""

import json
import logging
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models, transaction
from django.utils import timezone

User = get_user_model()
logger = logging.getLogger(__name__)


@dataclass
class DataSubjectRequest:
    """Represents a GDPR/DPDP data subject request."""

    request_type: str  # 'access', 'erasure', 'portability', 'rectification', 'restriction'
    user_id: str
    tenant_id: str
    requested_at: str
    status: str  # 'pending', 'processing', 'completed', 'rejected'
    completed_at: str | None = None
    notes: str = ''


class DataRetentionPolicy:
    """
    Defines retention periods for different data categories.
    Configured per model/field.
    """

    DEFAULT_POLICIES = {
        # Format: "app.Model.field": (retention_days, action)
        # action: 'anonymize', 'delete', 'archive'
        'accounts.User.email': (2555, 'anonymize'),  # 7 years
        'accounts.User.phone': (2555, 'anonymize'),
        'accounts.User.address': (2555, 'anonymize'),
        'vendors.Vendor.gstin': (2555, 'anonymize'),
        'vendors.Vendor.bank_account': (2555, 'anonymize'),
        'vendors.Vendor.contact_phone': (2555, 'anonymize'),
        'invoices.Invoice.vendor_gstin': (2555, 'anonymize'),
        'fleet.Driver.license_number': (2555, 'anonymize'),
        'fleet.Driver.phone': (2555, 'anonymize'),
        'fleet.Driver.emergency_contact': (2555, 'anonymize'),
        'communications.WhatsAppMessage.content': (1095, 'delete'),  # 3 years
        'audit.AuditLog.metadata': (2555, 'anonymize'),
    }

    def __init__(self):
        self.policies = getattr(settings, 'DATA_RETENTION_POLICIES', self.DEFAULT_POLICIES)

    def get_policy(self, model_field: str) -> tuple[int, str]:
        return self.policies.get(model_field, (2555, 'anonymize'))


class GDPRCompliance:
    """
    Main class for handling GDPR/DPDP compliance operations.
    """

    def __init__(self):
        self.retention = DataRetentionPolicy()

    # ========== DSAR (Data Subject Access Request) ==========

    def export_user_data(self, user_id: str, tenant_id: str) -> dict:
        """
        Export all personal data for a user across all models.
        Returns structured data for portability.
        """
        from django.apps import apps

        user_data = {
            'user_id': user_id,
            'tenant_id': tenant_id,
            'exported_at': timezone.now().isoformat(),
            'data_categories': {},
        }

        # Get all models that might contain user data
        for model in apps.get_models():
            if not hasattr(model, 'tenant'):
                continue

            # Find fields that reference the user
            user_fields = [
                f.name for f in model._meta.get_fields() if isinstance(f, models.ForeignKey) and f.related_model == User
            ]

            for field_name in user_fields:
                queryset = model.objects.filter(tenant_id=tenant_id, **{field_name: user_id})
                if queryset.exists():
                    model_key = f'{model._meta.app_label}.{model.__name__}'
                    user_data['data_categories'][model_key] = [self._serialize_instance(obj) for obj in queryset]

        return user_data

    def _serialize_instance(self, instance) -> dict:
        """Serialize a model instance, excluding sensitive internal fields."""
        data = {}
        for field in instance._meta.fields:
            if field.name in ('password', 'secret', 'token', 'key'):
                continue
            value = getattr(instance, field.name)
            if isinstance(value, (models.Model,)):
                value = str(value.pk)
            elif hasattr(value, 'isoformat'):
                value = value.isoformat()
            data[field.name] = value
        return data

    # ========== Right to Erasure ==========

    def erase_user_data(self, user_id: str, tenant_id: str, dry_run: bool = True) -> dict:
        """
        Erase or anonymize all personal data for a user.
        Returns summary of actions taken.
        """
        from django.apps import apps

        results = {
            'user_id': user_id,
            'tenant_id': tenant_id,
            'processed_at': timezone.now().isoformat(),
            'dry_run': dry_run,
            'actions': [],
            'errors': [],
        }

        with transaction.atomic():
            for model in apps.get_models():
                if not hasattr(model, 'tenant'):
                    continue

                # Find user reference fields
                user_fields = [
                    f.name
                    for f in model._meta.get_fields()
                    if isinstance(f, models.ForeignKey) and f.related_model == User
                ]

                for field_name in user_fields:
                    queryset = model.objects.filter(tenant_id=tenant_id, **{field_name: user_id})
                    count = queryset.count()

                    if count == 0:
                        continue

                    # Determine action based on retention policy
                    model_field = f'{model._meta.app_label}.{model.__name__}.{field_name}'
                    retention_days, action = self.retention.get_policy(model_field)

                    if action == 'delete':
                        action_taken = 'deleted'
                        if not dry_run:
                            queryset.delete()
                    elif action == 'anonymize':
                        action_taken = 'anonymized'
                        if not dry_run:
                            self._anonymize_queryset(queryset, model)
                    elif action == 'archive':
                        action_taken = 'archived'
                        if not dry_run:
                            self._archive_queryset(queryset)
                    else:
                        action_taken = 'skipped'

                    results['actions'].append(
                        {
                            'model': f'{model._meta.app_label}.{model.__name__}',
                            'field': field_name,
                            'count': count,
                            'action': action_taken,
                        }
                    )

            if dry_run:
                transaction.set_rollback(True)

        return results

    def _anonymize_queryset(self, queryset, model):
        """Anonymize personal fields in queryset."""
        # Find fields that look like PII
        pii_fields = []
        for field in model._meta.fields:
            if field.name in ('id', 'created_at', 'updated_at', 'tenant', 'deleted_at'):
                continue
            if isinstance(field, (models.EmailField, models.CharField, models.TextField)) and any(
                keyword in field.name.lower()
                for keyword in [
                    'email',
                    'phone',
                    'name',
                    'address',
                    'gstin',
                    'pan',
                    'aadhaar',
                    'license',
                    'bank',
                    'account',
                    'ssn',
                    'passport',
                    'contact',
                ]
            ):
                pii_fields.append(field.name)

        if pii_fields:
            # Generate anonymized values
            updates = {}
            for field_name in pii_fields:
                if isinstance(queryset.model._meta.get_field(field_name), models.EmailField):
                    updates[field_name] = models.Value(f'anonymized-{timezone.now().timestamp()}@example.com')
                else:
                    updates[field_name] = models.Value('ANONYMIZED')

            queryset.update(**updates)

    def _archive_queryset(self, queryset):
        """Archive queryset (move to archive table or mark as archived)."""
        if hasattr(queryset.model, 'is_archived'):
            queryset.update(is_archived=True, archived_at=timezone.now())
        elif hasattr(queryset.model, 'deleted_at'):
            queryset.update(deleted_at=timezone.now())

    # ========== Data Portability ==========

    def generate_portability_export(self, user_id: str, tenant_id: str, format: str = 'json') -> str:
        """Generate machine-readable export for data portability."""
        data = self.export_user_data(user_id, tenant_id)

        if format == 'json':
            return json.dumps(data, indent=2, default=str)
        elif format == 'csv':
            import csv
            import io

            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(['category', 'field', 'value'])
            for category, records in data['data_categories'].items():
                for record in records:
                    for key, value in record.items():
                        writer.writerow([category, key, value])
            return output.getvalue()
        else:
            raise ValueError(f'Unsupported format: {format}')

    # ========== Consent Management ==========

    def record_consent(
        self, user_id: str, tenant_id: str, purpose: str, granted: bool, legal_basis: str = 'consent'
    ) -> 'ConsentRecord':
        """Record user consent for data processing."""
        from config.models import ConsentRecord

        consent, created = ConsentRecord.objects.update_or_create(
            user_id=user_id,
            tenant_id=tenant_id,
            purpose=purpose,
            defaults={
                'granted': granted,
                'legal_basis': legal_basis,
                'granted_at': timezone.now() if granted else None,
                'revoked_at': timezone.now() if not granted else None,
            },
        )
        return consent

    def get_consent_status(self, user_id: str, tenant_id: str, purpose: str) -> bool | None:
        """Check if user has granted consent for a purpose."""
        from config.models import ConsentRecord

        try:
            consent = ConsentRecord.objects.get(user_id=user_id, tenant_id=tenant_id, purpose=purpose)
            return consent.granted and consent.revoked_at is None
        except ConsentRecord.DoesNotExist:
            return None

    def withdraw_consent(self, user_id: str, tenant_id: str, purpose: str) -> bool:
        """Withdraw consent for a purpose."""
        from config.models import ConsentRecord

        try:
            consent = ConsentRecord.objects.get(user_id=user_id, tenant_id=tenant_id, purpose=purpose)
            consent.granted = False
            consent.revoked_at = timezone.now()
            consent.save(update_fields=['granted', 'revoked_at'])
            return True
        except ConsentRecord.DoesNotExist:
            return False


# ========== Data Retention Cleanup ==========


def run_retention_cleanup(dry_run: bool = True) -> dict:
    """
    Run automated data retention cleanup.
    Should be scheduled as a periodic Celery task.
    """
    from django.apps import apps

    gdpr = GDPRCompliance()
    results = {
        'run_at': timezone.now().isoformat(),
        'dry_run': dry_run,
        'processed': [],
        'errors': [],
    }

    for model in apps.get_models():
        if not hasattr(model, 'tenant') or not hasattr(model, 'created_at'):
            continue

        # Check each field with a retention policy
        for field in model._meta.fields:
            model_field = f'{model._meta.app_label}.{model.__name__}.{field.name}'
            retention_days, action = gdpr.retention.get_policy(model_field)

            if retention_days <= 0:
                continue

            cutoff_date = timezone.now() - timedelta(days=retention_days)

            # Find old records
            queryset = model.objects.filter(created_at__lt=cutoff_date)
            count = queryset.count()

            if count == 0:
                continue

            if action == 'delete':
                if not dry_run:
                    queryset.delete()
                results['processed'].append(
                    {
                        'model': f'{model._meta.app_label}.{model.__name__}',
                        'field': field.name,
                        'action': 'deleted',
                        'count': count,
                    }
                )
            elif action == 'anonymize':
                if not dry_run:
                    gdpr._anonymize_queryset(queryset, model)
                results['processed'].append(
                    {
                        'model': f'{model._meta.app_label}.{model.__name__}',
                        'field': field.name,
                        'action': 'anonymized',
                        'count': count,
                    }
                )

    return results


# Models are defined in config.models
from config.models import ConsentRecord
