from django.apps import AppConfig


class LoggingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.infrastructure.logging'
    label = 'infrastructure_logging'
    verbose_name = 'Infrastructure Logging'
