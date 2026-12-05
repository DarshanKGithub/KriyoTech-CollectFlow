#!/usr/bin/env python3
"""Fix legacy apps.py files."""

from pathlib import Path

BASE = Path(r'E:\Companies_Work\GearLogic_Automation\Projects\KriyoTech-CollectFlow\backend\legacy')

for app_dir in BASE.iterdir():
    if not app_dir.is_dir():
        continue
    apps_py = app_dir / 'apps.py'
    if apps_py.exists():
        content = apps_py.read_text()
        # Fix the name to include legacy. prefix
        if 'name = "' in content and 'name = "legacy.' not in content:
            # Replace name = "xxx" with name = "legacy.xxx"
            import re

            content = re.sub(r'name = "([^"]+)"', r'name = "legacy.\1"', content)
            apps_py.write_text(content)
            print(f'Fixed {app_dir.name}')

print('Done fixing legacy apps')
