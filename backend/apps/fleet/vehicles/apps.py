from django.apps import AppConfig


class VehiclesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.vehicles'
    label = 'fleet_vehicles'
    verbose_name = 'Fleet Vehicles'
