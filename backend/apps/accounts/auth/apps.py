from django.apps import AppConfig


class AuthConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.accounts.auth'
    label = 'accounts_auth'
    verbose_name = 'Accounts Auth'
