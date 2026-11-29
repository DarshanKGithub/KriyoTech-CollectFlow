from django.apps import AppConfig


class DocumentsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.compliance.documents'
    label = 'compliance_documents'
    verbose_name = 'Compliance Documents'
