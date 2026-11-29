from django.apps import AppConfig


class TrackingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.tracking'
    label = 'fleet_tracking'
    verbose_name = 'Fleet Tracking'
