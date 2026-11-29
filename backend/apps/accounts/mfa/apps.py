from django.apps import AppConfig


class MfaConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.accounts.mfa'
    label = 'accounts_mfa'
    verbose_name = 'Accounts Mfa'
