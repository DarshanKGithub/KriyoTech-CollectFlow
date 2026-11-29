from django.apps import AppConfig


class LedgerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.finance.ledger'
    label = 'finance_ledger'
    verbose_name = 'Finance Ledger'
