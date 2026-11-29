from django.apps import AppConfig


class EvConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.ev'
    label = 'fleet_ev'
    verbose_name = 'Fleet Ev'
