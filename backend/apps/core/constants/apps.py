from django.apps import AppConfig


class ConstantsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.core.constants'
    label = 'core_constants'
    verbose_name = 'Core Constants'
