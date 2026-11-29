from django.apps import AppConfig


class WorkspacesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.tenants.workspaces'
    label = 'tenants_workspaces'
    verbose_name = 'Tenants Workspaces'
