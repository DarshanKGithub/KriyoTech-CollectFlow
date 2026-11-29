from django.apps import AppConfig


class TripsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.trips'
    label = 'fleet_trips'
    verbose_name = 'Fleet Trips'
