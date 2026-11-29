from django.apps import AppConfig


class SchedulingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.operations.scheduling'
    label = 'operations_scheduling'
    verbose_name = 'Operations Scheduling'
