from django.apps import AppConfig


class BranchesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.tenants.branches'
    label = 'tenants_branches'
    verbose_name = 'Tenants Branches'
