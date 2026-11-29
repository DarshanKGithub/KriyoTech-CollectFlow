from django.apps import AppConfig


class RolesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.accounts.roles'
    label = 'accounts_roles'
    verbose_name = 'Accounts Roles'
