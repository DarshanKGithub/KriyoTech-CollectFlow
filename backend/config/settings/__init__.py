"""
Settings package - loads environment-specific settings.
"""

import os

ENV = os.getenv('DJANGO_ENV', 'development').lower()

if ENV == 'production':
    from .production import *
elif ENV == 'staging':
    from .staging import *
else:
    from .development import *

# Validate required settings in production
if ENV == 'production':
    required = [
        'DJANGO_SECRET_KEY',
        'POSTGRES_DB',
        'POSTGRES_USER',
        'POSTGRES_PASSWORD',
        'POSTGRES_HOST',
        'REDIS_URL',
        'CORS_ALLOWED_ORIGINS',
    ]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError(f'Missing required environment variables: {", ".join(missing)}')

__all__ = [k for k in dir() if not k.startswith('_')]
