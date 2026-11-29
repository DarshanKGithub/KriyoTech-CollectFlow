from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.finance.payments'
    label = 'finance_payments'
    verbose_name = 'Finance Payments'
