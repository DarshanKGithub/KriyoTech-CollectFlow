from django.apps import AppConfig


class PlansConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.tenants.plans'
    label = 'tenants_plans'
    verbose_name = 'Tenants Plans'
