from django.apps import AppConfig


class PermissionsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core.permissions'
    label = 'core_permissions'
    verbose_name = 'Core Permissions'
