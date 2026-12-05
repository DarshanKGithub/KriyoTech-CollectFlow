#!/usr/bin/env python3
"""Fix legacy apps.py files - correct double prefix."""

import re
from pathlib import Path

BASE = Path(r'E:\Companies_Work\GearLogic_Automation\Projects\KriyoTech-CollectFlow\backend\legacy')

for app_dir in BASE.iterdir():
    if not app_dir.is_dir():
        continue
    apps_py = app_dir / 'apps.py'
    if apps_py.exists():
        content = apps_py.read_text()
        # Fix double prefix: legacy.legacy.xxx -> legacy.xxx
        content = re.sub(r'name\s*=\s*["\']legacy\.legacy\.([^"\']+)["\']', r'name = "legacy.\1"', content)
        # Fix any remaining single prefix that's wrong
        content = re.sub(
            r'name\s*=\s*["\']([^"\']+)["\']',
            lambda m: f'name = "legacy.{m.group(1)}"' if not m.group(1).startswith('legacy.') else m.group(0),
            content,
        )
        apps_py.write_text(content)
        print(f'Fixed {app_dir.name}')

print('Done fixing legacy apps')
