"""
Inventory App Configuration
"""
from django.apps import AppConfig


class InventoryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "inventory"
    verbose_name = "Inventory Management"
    
    def ready(self):
        # Import signals if any
        try:
            from . import signals  # noqa
        except ImportError:
            pass
