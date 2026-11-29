from django.apps import AppConfig


class SmsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.integrations.sms'
    label = 'integrations_sms'
    verbose_name = 'Integrations Sms'
