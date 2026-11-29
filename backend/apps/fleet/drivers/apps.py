from django.apps import AppConfig


class DriversConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.drivers'
    label = 'fleet_drivers'
    verbose_name = 'Fleet Drivers'
