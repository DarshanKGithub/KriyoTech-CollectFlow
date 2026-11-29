from django.apps import AppConfig


class SettlementsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.finance.settlements'
    label = 'finance_settlements'
    verbose_name = 'Finance Settlements'
