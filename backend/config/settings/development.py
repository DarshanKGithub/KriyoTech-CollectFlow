"""
Development settings - extends base.
"""
from .base import *

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0"]

# Disable security headers for local development
SECURITY_CSP = None
SECURITY_HSTS_MAX_AGE = 0
SECURITY_HSTS_INCLUDE_SUBDOMAINS = False
SECURITY_HSTS_PRELOAD = False

# Console logging
LOG_FORMAT = "console"

# Django Debug Toolbar (if installed)
if DEBUG:
    try:
        import debug_toolbar
        INSTALLED_APPS += ["debug_toolbar"]
        MIDDLEWARE = ["debug_toolbar.middleware.DebugToolbarMiddleware"] + MIDDLEWARE
        INTERNAL_IPS = ["127.0.0.1", "localhost"]
    except ImportError:
        pass

# Email to console
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# CORS for local frontend
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
CORS_ALLOW_ALL_ORIGINS = True

# Disable cache
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"},
}