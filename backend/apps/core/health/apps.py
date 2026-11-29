from django.apps import AppConfig


class HealthConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core.health'
    label = 'core_health'
    verbose_name = 'Core Health'
