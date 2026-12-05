"""
Base Django settings for KriyoPay project.
"""

import logging
import os
from datetime import timedelta
from pathlib import Path

from corsheaders.defaults import default_headers

# Build paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE = BASE_DIR.parent / '.env'

# Load .env file if exists
if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

# Security
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'unsafe-local-development-key')
DEBUG = os.getenv('DJANGO_DEBUG', '0') == '1'
ALLOWED_HOSTS = os.getenv(
    'DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,app.kriyopay.com,api.kriyopay.com,kriyopay.com'
).split(',')

# Application definition
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

THIRD_PARTY_APPS = [
    'corsheaders',
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'django_filters',
    'drf_spectacular',
    'django_prometheus',
    'storages',
    'channels',
    'hvac',
]

# Local apps - organized by domain
LOCAL_APPS = [
    # Core (new structure)
    'config',
    'apps.core.health',
    'apps.core.permissions',
    'apps.core.middleware',
    'apps.core.utils',
    'apps.core.exceptions',
    'apps.core.constants',
    # New domain apps (empty skeletons for now)
    # "apps.accounts.auth",
    # "apps.accounts.users",
    # "apps.accounts.roles",
    # "apps.accounts.invitations",
    # "apps.accounts.mfa",
    # "apps.tenants.workspaces",
    # "apps.tenants.branches",
    # "apps.tenants.domains",
    # "apps.tenants.plans",
    # "apps.tenants.onboarding",
    # New fleet apps (empty skeletons for now)
    # "apps.fleet.trips",
    # "apps.fleet.vehicles",
    # "apps.fleet.drivers",
    # "apps.fleet.tracking",
    # "apps.fleet.compliance",
    # "apps.fleet.billing",
    # "apps.fleet.fuel",
    # "apps.fleet.marketplace",
    # "apps.fleet.ev",
    # "apps.fleet.cold_chain",
    # "apps.fleet.insurance",
    # "apps.fleet.predictive",
    # "apps.fleet.carbon",
    # "apps.fleet.market_truck",
    # Original apps (to be migrated to apps/ structure)
    'partners',
    'accounts',
    'tenants',
    'vendors',
    'procurement',
    'documents',
    'invoices',
    'matching',
    'exceptions_app',
    'approvals',
    'exports_app',
    'audit',
    'notifications',
    'payments',
    'inbound_email',
    'operations',
    'communications',
    'phase3',
    'fleet',
    'fleet_trips',
    'fleet_vehicles',
    'fleet_drivers',
    'fleet_tracking',
    'fleet_compliance',
    'fleet_billing',
    'commercial',
    'fleet_fuel',
    'fleet_marketplace',
    'fleet_ev',
    'fleet_cold_chain',
    'fleet_insurance',
    'fleet_predictive',
    'fleet_market_truck',
    'admin_console',
    'erp',
    'settlements',
    'ledger',
    'inventory',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'django_prometheus.middleware.PrometheusBeforeMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'config.middleware.SecurityHeadersMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'config.middleware.WhiteLabelDomainMiddleware',
    'config.middleware.RequestLoggingMiddleware',
    'config.middleware.RateLimitHeadersMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_prometheus.middleware.PrometheusAfterMiddleware',
]

ROOT_URLCONF = 'config.urls.root'
WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Templates
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# Django Channels
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.RedisChannelLayer',
        'CONFIG': {
            'hosts': [os.getenv('REDIS_URL', 'redis://localhost:6379/0')],
            'capacity': 1500,
            'expiry': 10,
        },
    },
}

# Database
if os.getenv('DJANGO_TEST_SQLITE') == '1':
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'test.sqlite3'}}
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('POSTGRES_DB', 'kriyopay'),
            'USER': os.getenv('POSTGRES_USER', 'kriyopay'),
            'PASSWORD': os.getenv('POSTGRES_PASSWORD', 'kriyopay-local'),
            'HOST': os.getenv('POSTGRES_HOST', 'localhost'),
            'PORT': os.getenv('POSTGRES_PORT', '5432'),
            'CONN_MAX_AGE': 60,
        }
    }
    if os.getenv('POSTGRES_REPLICA_HOST'):
        DATABASES['replica'] = {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('POSTGRES_DB', 'kriyopay'),
            'USER': os.getenv('POSTGRES_REPLICA_USER', os.getenv('POSTGRES_USER', 'kriyopay')),
            'PASSWORD': os.getenv('POSTGRES_REPLICA_PASSWORD', os.getenv('POSTGRES_PASSWORD', 'kriyopay-local')),
            'HOST': os.getenv('POSTGRES_REPLICA_HOST'),
            'PORT': os.getenv('POSTGRES_REPLICA_PORT', '5432'),
            'CONN_MAX_AGE': 60,
        }

AUTH_USER_MODEL = 'accounts.User'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
]
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24

# Internationalization
LANGUAGE_CODE = 'en-in'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

# Static & Media
STATIC_URL = 'static/'
MEDIA_ROOT = BASE_DIR / 'media'
MEDIA_URL = 'media/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Storage Configuration
STORAGE_BACKEND = os.getenv('STORAGE_BACKEND', 'local')
STORAGE_BUCKET_NAME = os.getenv('STORAGE_BUCKET_NAME', '')
STORAGE_REGION = os.getenv('STORAGE_REGION', 'us-east-1')
STORAGE_ENDPOINT_URL = os.getenv('STORAGE_ENDPOINT_URL', '')
STORAGE_ACCESS_KEY = os.getenv('STORAGE_ACCESS_KEY', '')
STORAGE_SECRET_KEY = os.getenv('STORAGE_SECRET_KEY', '')
STORAGE_PUBLIC_URL = os.getenv('STORAGE_PUBLIC_URL', '')
STORAGE_DEFAULT_ACL = os.getenv('STORAGE_DEFAULT_ACL', 'private')
STORAGE_QUERYSTRING_AUTH = os.getenv('STORAGE_QUERYSTRING_AUTH', '1') == '1'
STORAGE_QUERYSTRING_EXPIRE = int(os.getenv('STORAGE_QUERYSTRING_EXPIRE', '3600'))
STORAGE_FILE_OVERWRITE = os.getenv('STORAGE_FILE_OVERWRITE', '0') == '1'
STORAGE_MAX_MEMORY_SIZE = int(os.getenv('STORAGE_MAX_MEMORY_SIZE', '10485760'))

if STORAGE_BACKEND == 's3':
    if not all([STORAGE_BUCKET_NAME, STORAGE_ACCESS_KEY, STORAGE_SECRET_KEY]):
        raise RuntimeError('S3 storage requires STORAGE_BUCKET_NAME, STORAGE_ACCESS_KEY, STORAGE_SECRET_KEY')

    DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    STATICFILES_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'

    AWS_STORAGE_BUCKET_NAME = STORAGE_BUCKET_NAME
    AWS_S3_REGION_NAME = STORAGE_REGION
    AWS_S3_ENDPOINT_URL = STORAGE_ENDPOINT_URL or None
    AWS_ACCESS_KEY_ID = STORAGE_ACCESS_KEY
    AWS_SECRET_ACCESS_KEY = STORAGE_SECRET_KEY
    AWS_DEFAULT_ACL = STORAGE_DEFAULT_ACL
    AWS_QUERYSTRING_AUTH = STORAGE_QUERYSTRING_AUTH
    AWS_QUERYSTRING_EXPIRE = STORAGE_QUERYSTRING_EXPIRE
    AWS_S3_FILE_OVERWRITE = STORAGE_FILE_OVERWRITE
    AWS_S3_MAX_MEMORY_SIZE = STORAGE_MAX_MEMORY_SIZE

    if STORAGE_PUBLIC_URL:
        AWS_S3_CUSTOM_DOMAIN = STORAGE_PUBLIC_URL.replace('https://', '').replace('http://', '')

    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN if STORAGE_PUBLIC_URL else f"{STORAGE_BUCKET_NAME}.s3.{STORAGE_REGION}.amazonaws.com"}/media/'
else:
    DEFAULT_FILE_STORAGE = 'django.core.files.storage.FileSystemStorage'
    STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['partners.authentication.KriyoPayJWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 25,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.UserRateThrottle',
        'rest_framework.throttling.AnonRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'user': os.getenv('API_THROTTLE_USER_RATE', '1000/hour'),
        'anon': os.getenv('API_THROTTLE_ANON_RATE', '100/hour'),
        'mutating': os.getenv('API_THROTTLE_MUTATING_RATE', '200/hour'),
        'mutating_anon': os.getenv('API_THROTTLE_MUTATING_ANON_RATE', '20/hour'),
        'burst': os.getenv('API_THROTTLE_BURST_RATE', '60/minute'),
        'burst_anon': os.getenv('API_THROTTLE_BURST_ANON_RATE', '10/minute'),
        'onboarding': os.getenv('API_THROTTLE_ONBOARDING_RATE', '10/hour'),
        'admin_login': '10/hour',
        'admin_mfa': '30/hour',
        'password_reset': '5/hour',
        'vendor_portal': '60/hour',
        'gmail_oauth_callback': '60/hour',
        'google_signin_start': '60/hour',
        'google_signin_callback': '60/hour',
        'pod_upload': '60/hour',
    },
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

# Simple JWT
SIMPLE_JWT = {
    'TOKEN_REFRESH_SERIALIZER': 'partners.authentication.KriyoPayTokenRefreshSerializer',
    'TOKEN_BLACKLIST_SERIALIZER': 'partners.authentication.KriyoPayTokenBlacklistSerializer',
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(os.getenv('JWT_ACCESS_TOKEN_MINUTES', '30'))),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(os.getenv('JWT_REFRESH_TOKEN_DAYS', '14'))),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
}

# CORS
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv('CORS_ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(',')
    if origin.strip()
]
CORS_ALLOW_HEADERS = (*default_headers, 'x-workspace', 'x-branch')

# Security Headers
SECURITY_CSP = os.getenv('SECURITY_CSP', '') or None
SECURITY_HSTS_MAX_AGE = int(os.getenv('SECURITY_HSTS_MAX_AGE', '31536000'))
SECURITY_HSTS_INCLUDE_SUBDOMAINS = os.getenv('SECURITY_HSTS_INCLUDE_SUBDOMAINS', '1') == '1'
SECURITY_HSTS_PRELOAD = os.getenv('SECURITY_HSTS_PRELOAD', '1') == '1'
SECURITY_X_FRAME_OPTIONS = os.getenv('SECURITY_X_FRAME_OPTIONS', 'DENY')
SECURITY_REFERRER_POLICY = os.getenv('SECURITY_REFERRER_POLICY', 'strict-origin-when-cross-origin')
SECURITY_PERMISSIONS_POLICY = os.getenv('SECURITY_PERMISSIONS_POLICY', '') or None
SECURITY_CROSS_ORIGIN_OPENER_POLICY = os.getenv('SECURITY_CROSS_ORIGIN_OPENER_POLICY', 'same-origin')
SECURITY_CROSS_ORIGIN_RESOURCE_POLICY = os.getenv('SECURITY_CROSS_ORIGIN_RESOURCE_POLICY', 'same-origin')
SECURITY_CROSS_ORIGIN_EMBEDDER_POLICY = os.getenv('SECURITY_CROSS_ORIGIN_EMBEDDER_POLICY', 'require-corp')

# Celery
CELERY_BROKER_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    'fleet-maintenance-work-orders': {'task': 'apps.fleet.tasks.prepare_maintenance_work_orders', 'schedule': 900.0},
    'fleet-invoice-draft-recovery': {'task': 'apps.fleet.tasks.prepare_pending_transport_drafts', 'schedule': 300.0},
    'webhook-delivery': {'task': 'apps.integrations.tasks.deliver_webhooks', 'schedule': 60.0},
}

# Caching
CACHES = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
    'fleet_tracking': (
        {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'fleet-tracking-tests'}
        if os.getenv('DJANGO_TEST_SQLITE') == '1'
        else {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': os.getenv('FLEET_CACHE_URL', CELERY_BROKER_URL),
            'KEY_PREFIX': 'kriyopay-fleet-tracking',
            'OPTIONS': {'socket_connect_timeout': 2, 'socket_timeout': 2},
        }
    ),
}

# Logging
LOG_LEVEL = os.getenv('DJANGO_LOG_LEVEL', 'INFO').upper()
LOG_FORMAT = os.getenv('DJANGO_LOG_FORMAT', 'json' if not DEBUG else 'console')


def _json_formatter():
    return {
        '()': 'pythonjsonlogger.jsonlogger.JsonFormatter',
        'fmt': '%(asctime)s %(levelname)s %(name)s %(message)s',
        'datefmt': '%Y-%m-%dT%H:%M:%S',
    }


def _console_formatter():
    return {
        '()': 'logging.Formatter',
        'fmt': '%(asctime)s %(levelname)s %(name)s %(message)s',
        'datefmt': '%Y-%m-%d %H:%M:%S',
    }


LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': _json_formatter(),
        'console': _console_formatter(),
    },
    'filters': {
        'require_debug_true': {'()': 'django.utils.log.RequireDebugTrue'},
        'require_debug_false': {'()': 'django.utils.log.RequireDebugFalse'},
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'stream': 'ext://sys.stdout',
            'formatter': LOG_FORMAT,
            'filters': ['require_debug_true'] if LOG_FORMAT == 'console' else [],
        },
        'json_console': {
            'class': 'logging.StreamHandler',
            'stream': 'ext://sys.stdout',
            'formatter': 'json',
            'filters': ['require_debug_false'] if LOG_FORMAT == 'json' else [],
        },
    },
    'root': {
        'level': LOG_LEVEL,
        'handlers': ['console', 'json_console'],
    },
    'loggers': {
        'django': {'level': 'WARNING', 'propagate': True},
        'django.request': {'level': 'WARNING', 'propagate': True},
        'django.db.backends': {'level': 'WARNING', 'propagate': True},
        'celery': {'level': 'INFO', 'propagate': True},
    },
}

# Field Encryption
FIELD_ENCRYPTION_KEY = os.getenv('FIELD_ENCRYPTION_KEY', '')
FIELD_ENCRYPTION_CURRENT_VERSION = int(os.getenv('FIELD_ENCRYPTION_CURRENT_VERSION', '1'))

# Backup/Restore
BACKUP_OUTPUT_DIR = os.getenv('BACKUP_OUTPUT_DIR', '/tmp/kriyopay_backups')
BACKUP_S3_BUCKET = os.getenv('BACKUP_S3_BUCKET', '')
BACKUP_S3_PREFIX = os.getenv('BACKUP_S3_PREFIX', 'kriyopay/backups/')
BACKUP_RETENTION_DAYS = int(os.getenv('BACKUP_RETENTION_DAYS', '30'))

# Sentry
SENTRY_DSN = os.getenv('SENTRY_DSN', '')
SENTRY_ENVIRONMENT = os.getenv('SENTRY_ENVIRONMENT', 'development')
SENTRY_TRACES_SAMPLE_RATE = float(os.getenv('SENTRY_TRACES_SAMPLE_RATE', '0.1'))
SENTRY_PROFILES_SAMPLE_RATE = float(os.getenv('SENTRY_PROFILES_SAMPLE_RATE', '0.1'))

if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.logging import LoggingIntegration

    sentry_logging = LoggingIntegration(level=logging.INFO, event_level=logging.ERROR)
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=SENTRY_ENVIRONMENT,
        integrations=[DjangoIntegration(), CeleryIntegration(), sentry_logging],
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        profiles_sample_rate=SENTRY_PROFILES_SAMPLE_RATE,
        send_default_pii=False,
        attach_stacktrace=True,
        max_breadcrumbs=50,
    )

# Email
EMAIL_BACKEND = os.getenv('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.getenv('EMAIL_HOST', '')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', '1') == '1'
EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', '0') == '1'
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_TIMEOUT = int(os.getenv('EMAIL_TIMEOUT', '20'))
PLATFORM_SUPPORT_EMAIL = 'info@kriyotechlabs.com'
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', PLATFORM_SUPPORT_EMAIL)

# Frontend URLs
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000').rstrip('/')
FRONTEND_BASE_URL = os.getenv('FRONTEND_BASE_URL', 'http://localhost:3000').rstrip('/')

# Integrations
DOCUMENT_STORAGE = os.getenv('DOCUMENT_STORAGE', 'local')
EXTRACTION_PROVIDER = os.getenv('EXTRACTION_PROVIDER', 'manual')
WEBHOOK_FERNET_KEY = os.getenv('WEBHOOK_FERNET_KEY', '')
ERP_CREDENTIALS_KEY = os.getenv('ERP_CREDENTIALS_KEY', '')
ERP_TRUSTED_ORIGINS = [
    origin.strip().rstrip('/') for origin in os.getenv('ERP_TRUSTED_ORIGINS', '').split(',') if origin.strip()
]
GOOGLE_GMAIL_CLIENT_FILE = os.getenv('GOOGLE_GMAIL_CLIENT_FILE', '')
GOOGLE_GMAIL_REDIRECT_URI = os.getenv('GOOGLE_GMAIL_REDIRECT_URI', 'http://localhost:3000/integrations/gmail/callback')
GOOGLE_SIGNIN_CLIENT_FILE = os.getenv('GOOGLE_SIGNIN_CLIENT_FILE', '')
GOOGLE_SIGNIN_REDIRECT_URI = os.getenv(
    'GOOGLE_SIGNIN_REDIRECT_URI', 'http://localhost:8000/api/v1/auth/oauth/google/callback/'
)
RAZORPAY_KEY_ID = os.getenv('RAZORPAY_KEY_ID', '')
RAZORPAY_KEY_SECRET = os.getenv('RAZORPAY_KEY_SECRET', '')
RAZORPAY_WEBHOOK_SECRET = os.getenv('RAZORPAY_WEBHOOK_SECRET', '')
RAZORPAY_API_BASE_URL = os.getenv('RAZORPAY_API_BASE_URL', 'https://api.razorpay.com/v1')

# AI Services
NVIDIA_API_KEY = os.getenv('NVIDIA_API_KEY', '')
NVIDIA_MODEL = os.getenv('NVIDIA_MODEL', 'nvidia/nemotron-3-ultra-550b-a55b')
NVIDIA_EXTRACTION_MODEL = os.getenv('NVIDIA_EXTRACTION_MODEL', 'nvidia/nemotron-3-nano-omni-30b-a3b-reasoning')

# DRF Spectacular
SPECTACULAR_SETTINGS = {
    'TITLE': 'KriyoPay API',
    'DESCRIPTION': 'KriyoPay Business Operations API v1',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SCHEMA_PATH_PREFIX': '/api/v1',
    'COMPONENT_SPLIT_REQUEST': True,
    'SORT_OPERATIONS': False,
    'SERVE_PERMISSIONS': ['rest_framework.permissions.IsAuthenticated'],
}

# White Label
KRIYOPAY_CORE_DOMAINS = [
    'api.kriyopay.com',
    'app.kriyopay.com',
    'kriyopay.com',
    'localhost:3000',
    '127.0.0.1:3000',
]
CUSTOM_DOMAIN_TARGET = 'app.kriyopay.com'
