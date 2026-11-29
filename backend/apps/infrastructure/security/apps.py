from django.apps import AppConfig


class SecurityConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.infrastructure.security'
    label = 'infrastructure_security'
    verbose_name = 'Infrastructure Security'
