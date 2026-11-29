from django.apps import AppConfig


class CarbonConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.carbon'
    label = 'fleet_carbon'
    verbose_name = 'Fleet Carbon'
