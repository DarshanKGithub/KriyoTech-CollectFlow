from django.apps import AppConfig


class EinvoiceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.compliance.einvoice'
    label = 'compliance_einvoice'
    verbose_name = 'Compliance Einvoice'
