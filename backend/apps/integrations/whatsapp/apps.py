from django.apps import AppConfig


class WhatsappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.integrations.whatsapp'
    label = 'integrations_whatsapp'
    verbose_name = 'Integrations Whatsapp'
