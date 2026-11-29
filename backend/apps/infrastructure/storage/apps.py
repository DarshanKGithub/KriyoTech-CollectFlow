from django.apps import AppConfig


class StorageConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.infrastructure.storage'
    label = 'infrastructure_storage'
    verbose_name = 'Infrastructure Storage'
