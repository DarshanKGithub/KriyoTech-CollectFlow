"""
Staging settings - extends production with some debug features.
"""

import os
from importlib.util import find_spec

from .production import *

DEBUG = os.getenv('DJANGO_DEBUG', '0') == '1'

# Allow staging hosts
ALLOWED_HOSTS = os.getenv('DJANGO_ALLOWED_HOSTS', 'staging.kriyopay.com,api-staging.kriyopay.com').split(',')

# Less aggressive caching
CACHES['default']['KEY_PREFIX'] = 'kriyopay-staging'
CACHES['fleet_tracking']['KEY_PREFIX'] = 'kriyopay-staging-fleet'

# Email to file/console for testing
EMAIL_BACKEND = 'django.core.mail.backends.filebased.EmailBackend'
EMAIL_FILE_PATH = BASE_DIR / 'staging_emails'

# Enable Django Debug Toolbar for staging (restricted)
if DEBUG and find_spec('debug_toolbar') is not None:
    INSTALLED_APPS = [*INSTALLED_APPS, 'debug_toolbar']
    MIDDLEWARE = ['debug_toolbar.middleware.DebugToolbarMiddleware', *MIDDLEWARE]
    INTERNAL_IPS = os.getenv('INTERNAL_IPS', '127.0.0.1').split(',')

# Reduced logging verbosity
LOG_LEVEL = 'DEBUG'
