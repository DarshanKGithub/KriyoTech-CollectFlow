#!/usr/bin/env python3
"""Fix all apps.py files with proper labels."""

import os
from pathlib import Path

BASE = Path(r"E:\Companies_Work\GearLogic_Automation\Projects\KriyoTech-CollectFlow\backend\apps")

def get_label(app_path: Path, domain: str, app: str) -> str:
    """Generate unique label."""
    return f"{domain}_{app}".replace("-", "_")

def fix_apps_py(app_path: Path, domain: str, app: str):
    """Create proper apps.py with unique label."""
    class_name = "".join([p.title() for p in app.split("_")]) + "Config"
    label = get_label(app_path, domain, app)
    verbose = " ".join([domain.title(), app.replace("_", " ").title()])
    
    content = f'''from django.apps import AppConfig


class {class_name}(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = '{app_path.relative_to(BASE.parent).as_posix().replace("/", ".")}'
    label = '{label}'
    verbose_name = '{verbose}'
'''
    (app_path / "apps.py").write_text(content)

# Fix all apps
for domain in BASE.iterdir():
    if not domain.is_dir():
        continue
    for app in domain.iterdir():
        if not app.is_dir() or app.name == "migrations":
            continue
        if (app / "apps.py").exists():
            fix_apps_py(app, domain.name, app.name)

print("Fixed all apps.py files")