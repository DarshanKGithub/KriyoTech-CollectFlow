"""Prepare fixtures and check async completion for the mixed k6 workload."""

import hashlib
import json
import math
import os
import re
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count, Max
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import Membership, User
from admin_console.models import Feature, Plan, PlanFeature, RazorpayWebhookEvent, Subscription
from admin_console.models import Payment as BillingPayment
from documents.models import Document
from invoices.models import ExtractionResult, Invoice
from payments.models import Payment
from phase3.models import BankStatement, BankTransaction, ReconciliationRun
from settlements.models import SourceAccount
from tenants.models import Tenant, default_branch_for
from vendors.models import Vendor


def percentile_95(samples):
    samples = sorted(samples)
    return round(samples[math.ceil(0.95 * len(samples)) - 1], 3) if samples else None


class Command(BaseCommand):
    help = 'Seed a disposable CollectFlow load-test database or verify completion for a k6 run.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=('seed', 'verify'))
        parser.add_argument('--run-id', required=True)
        parser.add_argument('--clients', type=int, required=True)
        parser.add_argument('--minutes', type=int, default=30)
        parser.add_argument('--bank-rows', type=int, default=200)
        parser.add_argument('--history-invoices', type=int, default=250)
        parser.add_argument('--history-bank-rows', type=int, default=500)
        parser.add_argument('--target-url', default='')

    def handle(self, *args, **options):
        if os.environ.get('COLLECTFLOW_LOAD_TEST') != '1':
            raise CommandError('Set COLLECTFLOW_LOAD_TEST=1 on the disposable benchmark environment.')
        if Tenant.objects.count() != Tenant.objects.filter(settings__collectflow_load_test=True).count():
            raise CommandError('The database contains workspaces outside this load test. Use an isolated database.')
        run_id, clients, minutes = (options[key] for key in ('run_id', 'clients', 'minutes'))
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,23}', run_id):
            raise CommandError('Use a unique run ID of up to 24 lowercase letters, numbers and hyphens.')
        if not (1 <= clients <= 100 and 1 <= minutes <= 90 and 1 <= options['bank_rows'] <= 2000):
            raise CommandError('Use 1–100 clients, 1–90 minutes and 1–2,000 rows per bank statement.')
        for key in ('history_invoices', 'history_bank_rows'):
            if not 1 <= options[key] <= 10000:
                raise CommandError('Historical volume must be between 1 and 10,000 rows per client.')

        prefix = f'loadtest-{run_id}-'
        keys = [f'{prefix}{index:03d}' for index in range(clients)]
        tenants = Tenant.objects.filter(workspace_key__in=keys)
        expected = {
            'invoices': 2 * clients * minutes,
            'webhooks': math.ceil(clients / 5) * minutes,
            'statements': math.ceil(clients * minutes / 10),
        }
        if options['action'] == 'seed':
            if Tenant.objects.filter(settings__load_test_run=run_id).exists():
                raise CommandError(
                    'This run ID already exists. Use a fresh run ID and restore the baseline between tiers.'
                )
            self.seed(options, keys, prefix, expected)
        else:
            if tenants.count() != clients or Tenant.objects.filter(settings__load_test_run=run_id).count() != clients:
                raise CommandError('Verification must use the run ID and client tier that were seeded.')
            self.verify(options, tenants, prefix, expected)

    @transaction.atomic
    def seed(self, options, keys, prefix, expected):
        target = options['target_url'].rstrip('/')
        try:
            url = urlsplit(target)
            local = url.hostname in {'localhost', '127.0.0.1', '::1'}
        except ValueError as error:
            raise CommandError('Invalid benchmark origin.') from error
        if (
            not url.hostname
            or url.path
            or url.query
            or url.fragment
            or url.username
            or url.password
            or not (url.scheme == 'https' or (local and url.scheme == 'http'))
        ):
            raise CommandError('Set --target-url to the isolated HTTPS origin or a loopback HTTP origin.')
        hook_secret = settings.RAZORPAY_WEBHOOK_SECRET
        if not (hook_secret.startswith('loadtest-') and len(hook_secret) >= 32):
            raise CommandError(
                'Set a dedicated RAZORPAY_WEBHOOK_SECRET starting with loadtest- (at least 32 characters).'
            )
        if settings.RAZORPAY_KEY_ID or settings.RAZORPAY_KEY_SECRET:
            raise CommandError('Leave Razorpay API credentials empty on the benchmark environment.')
        if settings.EXTRACTION_PROVIDER not in {'manual', 'nvidia'}:
            raise CommandError('Use manual or NVIDIA extraction on the benchmark environment.')

        plan, _ = Plan.objects.get_or_create(
            slug='collectflow-load-test',
            defaults={
                'name': 'CollectFlow Load Test',
                'monthly_price': 10000,
                'invoice_limit': 10000,
                'is_public': False,
            },
        )
        for feature_key in ('invoice_upload', 'payment_tracking', 'ai_extraction'):
            feature, _ = Feature.objects.get_or_create(
                key=feature_key, defaults={'name': feature_key.replace('_', ' ').title()}
            )
            PlanFeature.objects.update_or_create(plan=plan, feature=feature, defaults={'enabled': True})

        today = timezone.localdate()
        clients = []
        for index, key in enumerate(keys):
            tenant = Tenant.objects.create(
                workspace_key=key,
                name=f'Synthetic benchmark {key}',
                settings={
                    'synthetic_data': True,
                    'collectflow_load_test': True,
                    'load_test_run': options['run_id'],
                    'load_test_minutes': options['minutes'],
                    'load_test_bank_rows': options['bank_rows'],
                    'load_test_extraction': settings.EXTRACTION_PROVIDER,
                },
            )
            branch = default_branch_for(tenant.pk)
            tokens = []
            for staff_index in range(2):
                email = f'{key}-{staff_index}@example.invalid'
                user = User.objects.create_user(username=email, email=email)
                Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.FINANCE)
                token = AccessToken.for_user(user)
                token.set_exp(lifetime=timedelta(hours=2))
                tokens.append(str(token))
            subscription = Subscription.objects.create(tenant=tenant, plan=plan, status=Subscription.Status.ACTIVE)
            account = SourceAccount.objects.create(
                scope='TENANT',
                tenant=tenant,
                kind='BANK',
                provider='BANK',
                name='Synthetic benchmark bank',
                external_reference=key,
                currency='INR',
            )
            vendor = Vendor.objects.create(tenant=tenant, name='Synthetic benchmark supplier', approved=True)
            self.seed_history(tenant, branch, account, vendor, today, options)
            BillingPayment.objects.bulk_create(
                [
                    BillingPayment(
                        tenant=tenant,
                        subscription=subscription,
                        requested_plan=plan,
                        razorpay_order_id=f'order_{prefix}{number}',
                        amount=10000,
                        currency='INR',
                    )
                    for number in range(index, expected['webhooks'], len(keys))
                ]
            )
            Payment.objects.bulk_create(
                [
                    Payment(
                        tenant=tenant,
                        branch=branch,
                        vendor=vendor,
                        source_account=account,
                        currency='INR',
                        amount=10000 + number,
                        paid_at=today,
                        reference_number=f'{prefix}{number}-0',
                    )
                    for number in range(index, expected['statements'], len(keys))
                ]
            )
            clients.append({'workspace': key, 'tokens': tokens, 'bankAccount': str(account.pk)})

        self.stdout.write(
            json.dumps(
                {
                    'target': target,
                    'runId': options['run_id'],
                    'prefix': prefix,
                    'clients': clients,
                    'minutes': options['minutes'],
                    'bankRows': options['bank_rows'],
                    'date': today.isoformat(),
                    'expected': expected,
                    'hookSecretHash': hashlib.sha256(hook_secret.encode()).hexdigest(),
                }
            )
        )

    @staticmethod
    def seed_history(tenant, branch, account, vendor, today, options):
        history = [
            Invoice(
                tenant=tenant,
                branch=branch,
                vendor=vendor,
                invoice_number=f'HIST-{index}',
                invoice_date=today - timedelta(days=index % 90),
                invoice_total=118 + index % 1000,
                status=(Invoice.Status.REVIEW_REQUIRED, Invoice.Status.APPROVAL_PENDING, Invoice.Status.PAYMENT_READY)[
                    index % 3
                ],
            )
            for index in range(options['history_invoices'])
        ]
        Invoice.objects.bulk_create(history, batch_size=500)
        for index, invoice in enumerate(history):
            invoice.created_at -= timedelta(days=index % 90)
        Invoice.objects.bulk_update(history, ['created_at'], batch_size=500)
        statement = BankStatement.objects.create(
            tenant=tenant,
            branch=branch,
            source_account=account,
            currency='INR',
            is_test_data=True,
            filename='historical-fixtures.csv',
            content_hash='benchmark-history',
        )
        BankTransaction.objects.bulk_create(
            [
                BankTransaction(
                    tenant=tenant,
                    branch=branch,
                    statement=statement,
                    transaction_date=today - timedelta(days=index % 90),
                    amount=-100 - index,
                    description='Synthetic historic transfer',
                    reference=f'HIST-{index}',
                    fingerprint=f'history-{index}',
                )
                for index in range(options['history_bank_rows'])
            ],
            batch_size=500,
        )
        Payment.objects.bulk_create(
            [
                Payment(
                    tenant=tenant,
                    branch=branch,
                    vendor=vendor,
                    source_account=account,
                    currency='INR',
                    amount=201 + index % 1000,
                    paid_at=today - timedelta(days=index % 14),
                    reference_number=f'HIST-PAY-{index}',
                )
                for index in range(min(options['history_bank_rows'], 2000) // 2)
            ],
            batch_size=500,
        )

    def verify(self, options, tenants, prefix, expected):
        fixture = tenants.first().settings
        if (fixture['load_test_minutes'], fixture['load_test_bank_rows']) != (options['minutes'], options['bank_rows']):
            raise CommandError('Verification must use the same --minutes and --bank-rows as seeding.')

        documents = Document.objects.filter(tenant__in=tenants, filename__startswith=prefix)
        event_prefix = re.escape(f'evt_{prefix}')
        events = RazorpayWebhookEvent.objects.filter(event_id__regex=rf'^{event_prefix}[0-9]+$')
        processed = events.filter(status=RazorpayWebhookEvent.Status.PROCESSED, processed_at__isnull=False)
        webhook_times = [
            (done - start).total_seconds() for start, done in processed.values_list('received_at', 'processed_at')
        ]
        paid_orders = BillingPayment.objects.filter(
            tenant__in=tenants, razorpay_order_id__startswith=f'order_{prefix}', status=BillingPayment.Status.PAID
        ).count()

        statements = BankStatement.objects.filter(tenant__in=tenants, filename__startswith=prefix)
        rows = BankTransaction.objects.filter(statement__in=statements)
        imported_rows = rows.count()
        matched = rows.filter(status=BankTransaction.Status.MATCHED, payment__isnull=False).count()
        runs = ReconciliationRun.objects.filter(transaction__statement__in=statements)
        completed = runs.values('transaction__statement_id', 'transaction__statement__imported_at').annotate(
            rows_reviewed=Count('transaction_id', distinct=True), finished=Max('created_at')
        )
        bank_times = [
            (row['finished'] - row['transaction__statement__imported_at']).total_seconds()
            for row in completed
            if row['rows_reviewed'] == options['bank_rows']
        ]

        extraction_mode = fixture['load_test_extraction']
        extraction_times = []
        if extraction_mode != 'manual':
            extracted = ExtractionResult.objects.filter(invoice__document__in=documents, status='COMPLETED')
            extraction_times = [
                (done - start).total_seconds() for start, done in extracted.values_list('created_at', 'updated_at')
            ]

        counts = {'invoices': documents.count(), 'webhooks': events.count(), 'statements': statements.count()}
        latency = {
            'webhooks': percentile_95(webhook_times),
            'reconciliation': percentile_95(bank_times),
            'extraction': percentile_95(extraction_times),
        }
        passed = (
            counts == expected
            and paid_orders == expected['webhooks'] == len(webhook_times)
            and expected['statements'] == len(bank_times) == matched
            and imported_rows == expected['statements'] * options['bank_rows']
            and latency['webhooks'] <= 30
            and latency['reconciliation'] <= 300
            and (
                extraction_mode == 'manual'
                or (len(extraction_times) == expected['invoices'] and latency['extraction'] <= 120)
            )
        )
        self.stdout.write(
            json.dumps(
                {
                    'run': options['run_id'],
                    'passed': passed,
                    'expected': expected,
                    'observed': counts,
                    'processed_webhooks': len(webhook_times),
                    'paid_orders': paid_orders,
                    'fully_reviewed_statements': len(bank_times),
                    'auto_linked_rows': matched,
                    'bank_rows_imported': imported_rows,
                    'extraction_mode': extraction_mode,
                    'completed_extractions': len(extraction_times),
                    'job_p95_seconds': latency,
                },
                indent=2,
            )
        )
        if not passed:
            raise CommandError(
                'The tier has incomplete or slow background work. Review the counts and latencies above.'
            )
