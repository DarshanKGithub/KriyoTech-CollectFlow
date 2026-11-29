from django.apps import AppConfig


class InvoicesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.finance.invoices'
    label = 'finance_invoices'
    verbose_name = 'Finance Invoices'
