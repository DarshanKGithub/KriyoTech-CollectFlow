from django.apps import AppConfig


class MarketplaceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.marketplace'
    label = 'fleet_marketplace'
    verbose_name = 'Fleet Marketplace'
