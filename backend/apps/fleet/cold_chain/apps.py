from django.apps import AppConfig


class ColdChainConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.cold_chain'
    label = 'fleet_cold_chain'
    verbose_name = 'Fleet Cold Chain'
