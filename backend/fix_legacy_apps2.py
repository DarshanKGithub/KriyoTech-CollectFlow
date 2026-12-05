#!/usr/bin/env python3
"""Fix legacy apps.py files properly."""

import re
from pathlib import Path

BASE = Path(r'E:\Companies_Work\GearLogic_Automation\Projects\KriyoTech-CollectFlow\backend\legacy')

for app_dir in BASE.iterdir():
    if not app_dir.is_dir():
        continue
    apps_py = app_dir / 'apps.py'
    if apps_py.exists():
        content = apps_py.read_text()
        # Fix the name to include legacy. prefix
        # Match various formats: name = "xxx" or name = 'xxx'
        old_content = content
        content = re.sub(r"name\s*=\s*['\"]([^'\"]+)['\"]", r'name = "legacy.\1"', content)
        if content != old_content:
            apps_py.write_text(content)
            print(f'Fixed {app_dir.name}')

print('Done fixing legacy apps')
