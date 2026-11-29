from django.apps import AppConfig


class GpsProvidersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.integrations.gps_providers'
    label = 'integrations_gps_providers'
    verbose_name = 'Integrations Gps Providers'
