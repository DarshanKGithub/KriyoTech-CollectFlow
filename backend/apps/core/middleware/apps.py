from django.apps import AppConfig


class MiddlewareConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core.middleware'
    label = 'core_middleware'
    verbose_name = 'Core Middleware'
