from django.apps import AppConfig


class TaxConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.finance.tax'
    label = 'finance_tax'
    verbose_name = 'Finance Tax'
