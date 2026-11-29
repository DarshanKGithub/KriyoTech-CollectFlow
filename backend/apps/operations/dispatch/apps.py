from django.apps import AppConfig


class DispatchConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.operations.dispatch'
    label = 'operations_dispatch'
    verbose_name = 'Operations Dispatch'
