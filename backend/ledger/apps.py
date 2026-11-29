"""
General Ledger App Configuration
"""
from django.apps import AppConfig


class LedgerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ledger"
    verbose_name = "General Ledger"
    
    def ready(self):
        # Import signals if any
        try:
            from . import signals  # noqa
        except ImportError:
            pass
