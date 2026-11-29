from django.apps import AppConfig


class PredictiveConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.predictive'
    label = 'fleet_predictive'
    verbose_name = 'Fleet Predictive'
