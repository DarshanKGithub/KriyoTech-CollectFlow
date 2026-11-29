from django.apps import AppConfig


class EmailConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.integrations.email'
    label = 'integrations_email'
    verbose_name = 'Integrations Email'
