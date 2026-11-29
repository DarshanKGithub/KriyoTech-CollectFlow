from django.apps import AppConfig


class BillingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.fleet.billing'
    label = 'fleet_billing'
    verbose_name = 'Fleet Billing'
