from django.apps import AppConfig


class CustomerPortalConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.operations.customer_portal'
    label = 'operations_customer_portal'
    verbose_name = 'Operations Customer Portal'
