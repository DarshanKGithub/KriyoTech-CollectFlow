#!/usr/bin/env python3
"""Create industry-standard Django app structure."""

from pathlib import Path

BASE = Path(r'E:\Companies_Work\GearLogic_Automation\Projects\KriyoTech-CollectFlow\backend')

# App structure template
APP_FILES = [
    '__init__.py',
    'apps.py',
    'models.py',
    'views.py',
    'serializers.py',
    'urls.py',
    'services.py',
    'selectors.py',
    'permissions.py',
    'tests.py',
    'migrations/__init__.py',
]

# Fleet sub-apps
FLEET_APPS = [
    'trips',
    'vehicles',
    'drivers',
    'tracking',
    'compliance',
    'billing',
    'fuel',
    'marketplace',
    'ev',
    'cold_chain',
    'insurance',
    'predictive',
    'carbon',
    'market_truck',
]

# Other domain apps
DOMAIN_APPS = {
    'core': ['health', 'permissions', 'middleware', 'utils', 'constants', 'exceptions'],
    'accounts': ['auth', 'users', 'roles', 'invitations', 'mfa'],
    'tenants': ['workspaces', 'branches', 'domains', 'plans', 'onboarding'],
    'finance': ['invoices', 'payments', 'ledger', 'settlements', 'tax', 'budgets'],
    'operations': ['dispatch', 'scheduling', 'routing', 'docks', 'customer_portal'],
    'compliance': ['documents', 'eway_bills', 'einvoice', 'gstr', 'vehicle_docs', 'driver_docs'],
    'integrations': ['erp', 'whatsapp', 'email', 'sms', 'gps_providers', 'fastag', 'fuel_cards', 'banking'],
    'infrastructure': ['celery_app', 'redis_cache', 'storage', 'monitoring', 'logging', 'security'],
}


def create_app_structure(base_path: Path, app_name: str):
    """Create standard Django app structure."""
    app_path = base_path / app_name
    app_path.mkdir(parents=True, exist_ok=True)

    for file in APP_FILES:
        file_path = app_path / file
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if not file_path.exists():
            file_path.write_text(f'# {app_name}.{file}\n')


def create_apps_py(app_path: Path, app_name: str, verbose_name: str):
    """Create apps.py with proper config."""
    content = f"""from django.apps import AppConfig


class {app_name.title().replace('_', '')}Config(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = '{app_path.name}.{app_name}'
    verbose_name = '{verbose_name}'
"""
    (app_path / 'apps.py').write_text(content)


def create_init_py(app_path: Path, app_name: str):
    """Create __init__.py with default_app_config."""
    content = f'default_app_config = "{app_path.name}.{app_name}.apps.{app_name.title().replace("_", "")}Config"\n'
    (app_path / '__init__.py').write_text(content)


# Create fleet sub-apps
fleet_base = BASE / 'apps' / 'fleet'
for app in FLEET_APPS:
    create_app_structure(fleet_base, app)
    create_apps_py(fleet_base, app, f'Fleet {app.title().replace("_", " ")}')
    create_init_py(fleet_base, app)

# Create domain apps
for domain, sub_apps in DOMAIN_APPS.items():
    domain_base = BASE / 'apps' / domain
    for app in sub_apps:
        create_app_structure(domain_base, app)
        create_apps_py(domain_base, app, f'{domain.title()} {app.title().replace("_", " ")}')
        create_init_py(domain_base, app)

# Create config structure
config_base = BASE / 'config'
for subdir in ['settings', 'urls', 'wsgi', 'asgi']:
    (config_base / subdir).mkdir(parents=True, exist_ok=True)
    (config_base / subdir / '__init__.py').write_text(f'# config.{subdir}\n')

print('[OK] Industry-standard Django structure created!')
print(f'[DIR] Base: {BASE}')
print(f'[PKG] Fleet apps: {len(FLEET_APPS)}')
print(f'[PKG] Domain apps: {sum(len(v) for v in DOMAIN_APPS.values())}')
