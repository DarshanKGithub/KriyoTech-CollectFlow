"""
Management command to handle Data Subject Access Requests (DSAR).
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from config.gdpr import GDPRCompliance
from config.models import DataSubjectRequestRecord


class Command(BaseCommand):
    help = 'Handle GDPR/DPDP Data Subject Access Requests'

    def add_arguments(self, parser):
        subparsers = parser.add_subparsers(dest='action', required=True)

        # Create request
        create_parser = subparsers.add_parser('create', help='Create a new DSAR request')
        create_parser.add_argument('--user', required=True, help='User ID (UUID)')
        create_parser.add_argument('--tenant', required=True, help='Tenant workspace_key')
        create_parser.add_argument(
            '--type',
            required=True,
            choices=['access', 'erasure', 'portability', 'rectification', 'restriction', 'objection'],
        )

        # Process request
        process_parser = subparsers.add_parser('process', help='Process a pending DSAR request')
        process_parser.add_argument('--request-id', required=True, help='Request ID (UUID)')
        process_parser.add_argument('--dry-run', action='store_true', help='Simulate without making changes')

        # List requests
        list_parser = subparsers.add_parser('list', help='List DSAR requests')
        list_parser.add_argument('--tenant', help='Filter by tenant workspace_key')
        list_parser.add_argument('--status', choices=['pending', 'processing', 'completed', 'rejected', 'expired'])

        # Consent management
        consent_parser = subparsers.add_parser('consent', help='Manage user consent')
        consent_parser.add_argument('--user', required=True, help='User ID (UUID)')
        consent_parser.add_argument('--tenant', required=True, help='Tenant workspace_key')
        consent_parser.add_argument(
            '--purpose', required=True, choices=['marketing', 'analytics', 'processing', 'third_party', 'legal']
        )
        consent_parser.add_argument('--grant', action='store_true', help='Grant consent')
        consent_parser.add_argument('--revoke', action='store_true', help='Revoke consent')
        consent_parser.add_argument('--status', action='store_true', help='Check consent status')

    def handle(self, *args, **options):
        action = options['action']

        if action == 'create':
            self.handle_create(options)
        elif action == 'process':
            self.handle_process(options)
        elif action == 'list':
            self.handle_list(options)
        elif action == 'consent':
            self.handle_consent(options)

    def handle_create(self, options):
        from django.contrib.auth import get_user_model

        from tenants.models import Tenant

        User = get_user_model()

        try:
            tenant = Tenant.objects.get(workspace_key=options['tenant'])
            user = User.objects.get(pk=options['user'])
        except (Tenant.DoesNotExist, User.DoesNotExist) as e:
            self.stderr.write(f'Error: {e}')
            return

        request = DataSubjectRequestRecord.objects.create(
            tenant=tenant,
            user=user,
            request_type=options['type'],
            status='pending',
        )

        self.stdout.write(self.style.SUCCESS(f'Created DSAR request: {request.id}'))
        self.stdout.write(f'  User: {user.email}')
        self.stdout.write(f'  Tenant: {tenant.name}')
        self.stdout.write(f'  Type: {options["type"]}')

    def handle_process(self, options):
        from config.gdpr import GDPRCompliance

        try:
            request = DataSubjectRequestRecord.objects.get(pk=options['request_id'])
        except DataSubjectRequestRecord.DoesNotExist:
            self.stderr.write(f'Request not found: {options["request_id"]}')
            return

        if request.status != 'pending':
            self.stderr.write(f'Request already processed: {request.status}')
            return

        dry_run = options['dry_run']
        gdpr = GDPRCompliance()

        request.status = 'processing'
        request.save(update_fields=['status'])

        try:
            if request.request_type == 'access':
                result = gdpr.export_user_data(str(request.user_id), str(request.tenant_id))
                self.stdout.write(self.style.SUCCESS(f'Data export generated for user {request.user_id}'))
                if not dry_run:
                    # Save export file
                    import json

                    from django.core.files.base import ContentFile

                    filename = f'dsar_{request.id}_{timezone.now().strftime("%Y%m%d")}.json'
                    request.export_file.save(filename, ContentFile(json.dumps(result, indent=2, default=str)))

            elif request.request_type == 'erasure':
                result = gdpr.erase_user_data(str(request.user_id), str(request.tenant_id), dry_run=dry_run)
                self.stdout.write(
                    self.style.SUCCESS(f'Erasure {"simulated" if dry_run else "completed"} for user {request.user_id}')
                )
                for action in result['actions']:
                    self.stdout.write(
                        f'  - {action["model"]}.{action["field"]}: {action["action"]} ({action["count"]} records)'
                    )

            elif request.request_type == 'portability':
                export_data = gdpr.generate_portability_export(str(request.user_id), str(request.tenant_id), 'json')
                self.stdout.write(self.style.SUCCESS(f'Portability export generated for user {request.user_id}'))
                if not dry_run:
                    from django.core.files.base import ContentFile

                    filename = f'portability_{request.id}_{timezone.now().strftime("%Y%m%d")}.json'
                    request.export_file.save(filename, ContentFile(export_data))

            else:
                self.stderr.write(f"Request type '{request.request_type}' not yet implemented")
                request.status = 'rejected'
                request.save(update_fields=['status'])
                return

            if not dry_run:
                request.status = 'completed'
                request.completed_at = timezone.now()
                request.save(update_fields=['status', 'completed_at'])
                self.stdout.write(self.style.SUCCESS(f'Request {request.id} marked as completed'))

        except Exception as e:
            request.status = 'rejected'
            request.notes = f'Error: {str(e)}'
            request.save(update_fields=['status', 'notes'])
            self.stderr.write(f'Error processing request: {e}')

    def handle_list(self, options):
        queryset = DataSubjectRequestRecord.objects.select_related('tenant', 'user', 'responded_by')

        if options.get('tenant'):
            queryset = queryset.filter(tenant__workspace_key=options['tenant'])
        if options.get('status'):
            queryset = queryset.filter(status=options['status'])

        queryset = queryset.order_by('-requested_at')[:50]

        self.stdout.write(f'{"ID":<36} {"User":<30} {"Tenant":<20} {"Type":<15} {"Status":<12} {"Requested"}')
        self.stdout.write('-' * 130)
        for req in queryset:
            self.stdout.write(
                f'{str(req.id):<36} {req.user.email:<30} {req.tenant.workspace_key:<20} '
                f'{req.request_type:<15} {req.status:<12} {req.requested_at.strftime("%Y-%m-%d %H:%M")}'
            )

    def handle_consent(self, options):
        from django.contrib.auth import get_user_model

        from tenants.models import Tenant

        User = get_user_model()

        try:
            tenant = Tenant.objects.get(workspace_key=options['tenant'])
            user = User.objects.get(pk=options['user'])
        except (Tenant.DoesNotExist, User.DoesNotExist) as e:
            self.stderr.write(f'Error: {e}')
            return

        gdpr = GDPRCompliance()

        if options['status']:
            status = gdpr.get_consent_status(str(user.id), str(tenant.id), options['purpose'])
            self.stdout.write(f'Consent status for {options["purpose"]}: {status}')
        elif options['grant']:
            consent = gdpr.record_consent(str(user.id), str(tenant.id), options['purpose'], True)
            self.stdout.write(self.style.SUCCESS(f'Consent granted: {consent.purpose}'))
        elif options['revoke']:
            success = gdpr.withdraw_consent(str(user.id), str(tenant.id), options['purpose'])
            if success:
                self.stdout.write(self.style.SUCCESS(f'Consent revoked: {options["purpose"]}'))
            else:
                self.stderr.write('Consent record not found')
        else:
            self.stderr.write('Specify --grant, --revoke, or --status')
