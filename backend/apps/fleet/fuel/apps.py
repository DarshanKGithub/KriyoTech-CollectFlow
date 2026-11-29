from django.apps import AppConfig


class FuelConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.fuel'
    label = 'fleet_fuel'
    verbose_name = 'Fleet Fuel'
