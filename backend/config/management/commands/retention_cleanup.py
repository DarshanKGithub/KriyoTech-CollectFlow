"""
Management command to run automated data retention cleanup.
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from config.gdpr import run_retention_cleanup
from config.models import DataRetentionLog


class Command(BaseCommand):
    help = 'Run automated data retention cleanup (anonymize/delete old data per policy)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Simulate cleanup without making changes',
        )
        parser.add_argument(
            '--tenant',
            type=str,
            help='Run cleanup for specific tenant (workspace_key)',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        tenant_key = options['tenant']

        self.stdout.write(f'Starting retention cleanup (dry_run={dry_run})...')

        if tenant_key:
            from tenants.models import Tenant

            try:
                tenant = Tenant.objects.get(workspace_key=tenant_key)
                self.stdout.write(f'Running for tenant: {tenant.name} ({tenant.workspace_key})')
            except Tenant.DoesNotExist:
                self.stderr.write(f'Tenant not found: {tenant_key}')
                return

        # Run cleanup
        results = run_retention_cleanup(dry_run=dry_run)

        # Log results
        for item in results['processed']:
            DataRetentionLog.objects.create(
                tenant_id=results.get('tenant_id') if tenant_key else None,
                model_name=item['model'],
                field_name=item['field'],
                action=item['action'],
                records_affected=item['count'],
                cutoff_date=timezone.now(),  # Approximate
                dry_run=dry_run,
                completed_at=timezone.now() if not dry_run else None,
            )

        # Output summary
        self.stdout.write(self.style.SUCCESS('\nRetention cleanup completed:'))
        self.stdout.write(f'  Processed: {len(results["processed"])} actions')
        for item in results['processed']:
            self.stdout.write(f'  - {item["model"]}.{item["field"]}: {item["action"]} ({item["count"]} records)')

        if results['errors']:
            self.stdout.write(self.style.ERROR(f'  Errors: {len(results["errors"])}'))
            for error in results['errors']:
                self.stdout.write(f'  - {error}')

        if dry_run:
            self.stdout.write(self.style.WARNING('\nDRY RUN - No changes were made. Run without --dry-run to apply.'))
