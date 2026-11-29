from django.apps import AppConfig


class DomainsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.tenants.domains'
    label = 'tenants_domains'
    verbose_name = 'Tenants Domains'
