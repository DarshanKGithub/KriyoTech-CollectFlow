from django.apps import AppConfig


class CeleryAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.infrastructure.celery_app'
    label = 'infrastructure_celery_app'
    verbose_name = 'Infrastructure Celery App'
