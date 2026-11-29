from django.apps import AppConfig


class BankingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.integrations.banking'
    label = 'integrations_banking'
    verbose_name = 'Integrations Banking'
