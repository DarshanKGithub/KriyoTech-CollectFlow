import logging
import os
import sys
from datetime import timedelta
from pathlib import Path

from celery.schedules import crontab
from corsheaders.defaults import default_headers

# Initialize secret manager early
from config.secrets import init_secrets

init_secrets()

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR.parent / '.env'
if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'unsafe-local-development-key')
DEBUG = os.getenv('DJANGO_DEBUG', '0') == '1'
ALLOWED_HOSTS = os.getenv(
    'DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,app.kriyopay.com,api.kriyopay.com,kriyopay.com'
).split(',')
INSTALLED_APPS = [
    'partners',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'django_filters',
    'drf_spectacular',
    'storages',
    'channels',
    'django_prometheus',
    'config',
    'tenants',
    'accounts',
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
    'admin_console',
    'erp',
    'settlements',
    'ledger',
    'inventory',
    'commercial',
]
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
ROOT_URLCONF = 'config.urls'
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
            ]
        },
    }
]
WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Django Channels Configuration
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
    # Add read replica if configured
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

# Database Router for Read Replicas
DATABASE_ROUTERS = ['config.db_router.ReadReplicaRouter']
LANGUAGE_CODE = 'en-in'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    'fleet-maintenance-work-orders': {'task': 'fleet.tasks.prepare_maintenance_work_orders', 'schedule': 900.0},
    'fleet-invoice-draft-recovery': {'task': 'fleet.tasks.prepare_pending_transport_drafts', 'schedule': 300.0},
    'invoice-workflow-maintenance': {'task': 'invoices.tasks.maintain_invoice_workflows', 'schedule': 60.0},
    'invoice-exception-sla-escalation': {
        'task': 'invoices.tasks.escalate_overdue_invoice_exceptions',
        'schedule': 300.0,
    },
    'gmail-invoice-intake-poll': {'task': 'phase3.tasks.sync_gmail_mailboxes', 'schedule': 300.0},
    'daily-operations-digest': {
        'task': 'phase3.tasks.send_daily_operations_digest',
        'schedule': crontab(hour=8, minute=0),
    },
    'billing-webhook-recovery': {'task': 'admin_console.tasks.maintain_billing_webhooks', 'schedule': 60.0},
    'invitation-delivery-recovery': {'task': 'admin_console.tasks.maintain_invitation_deliveries', 'schedule': 60.0},
    'extraction-queue-maintenance': {
        'task': 'invoices.tasks.maintain_extraction_queue',
        'schedule': 60.0,
    },
    'fleet-daily-reminders': {
        'task': 'fleet.tasks.send_fleet_reminders',
        'schedule': crontab(minute=0),
    },
    'fleet-eta-risk-monitor': {
        'task': 'fleet.tasks.notify_fleet_eta_risks',
        'schedule': 300.0,
    },
    'fleet-exception-monitor': {'task': 'fleet.tasks.maintain_fleet_exceptions', 'schedule': 300.0},
    'fleet-google-route-monitor': {'task': 'fleet.tasks.refresh_fleet_routes', 'schedule': 300.0},
    'fleet-customer-notices': {'task': 'fleet.tasks.maintain_customer_notices', 'schedule': 60.0},
    'fleet-location-history-retention': {
        'task': 'fleet.tasks.prune_fleet_location_history',
        'schedule': crontab(minute=35, hour=2),
    },
    # Webhook Delivery
    'webhook-delivery': {
        'task': 'phase3.tasks.deliver_webhooks',
        'schedule': 60.0,
    },
    # Compliance Automation Tasks
    'compliance-eway-bill-expiry-alerts': {
        'task': 'fleet.compliance_tasks.check_eway_bill_expiry_alerts',
        'schedule': 1800.0,  # Every 30 minutes
    },
    'compliance-gstr2b-monthly-fetch': {
        'task': 'fleet.compliance_tasks.fetch_monthly_gstr2b',
        'schedule': crontab(day_of_month=14, hour=2, minute=0),  # 14th of every month at 2 AM
    },
    'compliance-vehicle-doc-verification': {
        'task': 'fleet.compliance_tasks.verify_vehicle_documents',
        'schedule': crontab(hour=3, minute=0),  # Daily at 3 AM
    },
    'compliance-driver-license-verification': {
        'task': 'fleet.compliance_tasks.verify_driver_licenses',
        'schedule': crontab(hour=4, minute=0),  # Daily at 4 AM
    },
    'compliance-irn-generation': {
        'task': 'fleet.compliance_tasks.generate_irn_for_pending_invoices',
        'schedule': 900.0,  # Every 15 minutes
    },
    # Banking Automation Tasks
    'banking-process-pending-payouts': {
        'task': 'payments.banking_tasks.process_pending_payouts',
        'schedule': 300.0,  # Every 5 minutes
    },
    'banking-sync-fastag-accounts': {
        'task': 'payments.banking_tasks.sync_all_fastag_accounts',
        'schedule': 1800.0,  # Every 30 minutes
    },
    'banking-recheck-unmatched-fastag': {
        'task': 'payments.banking_tasks.recheck_unmatched_fastag',
        'schedule': crontab(hour=5, minute=0),  # Daily at 5 AM
    },
    'banking-sync-fuel-cards': {
        'task': 'payments.banking_tasks.sync_all_fuel_cards',
        'schedule': 21600.0,  # Every 6 hours
    },
    'banking-create-upi-accounts': {
        'task': 'payments.banking_tasks.create_upi_accounts_for_pending_invoices',
        'schedule': 900.0,  # Every 15 minutes
    },
    'banking-expire-old-upi-accounts': {
        'task': 'payments.banking_tasks.expire_old_upi_accounts',
        'schedule': crontab(hour=1, minute=0),  # Daily at 1 AM
    },
    'banking-reconcile-upi-payments': {
        'task': 'payments.banking_tasks.reconcile_upi_payments',
        'schedule': 600.0,  # Every 10 minutes
    },
    'banking-check-payout-statuses': {
        'task': 'payments.banking_tasks.check_payout_statuses',
        'schedule': 1800.0,  # Every 30 minutes
    },
    # Backup Automation
    'database-backup-daily': {
        'task': 'config.tasks.backup_database',
        'schedule': crontab(hour=2, minute=30),  # Daily at 2:30 AM
    },
}
STATIC_URL = 'static/'
MEDIA_ROOT = BASE_DIR / 'media'
MEDIA_URL = 'media/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Storage Configuration (S3-compatible or local)
STORAGE_BACKEND = os.getenv('STORAGE_BACKEND', 'local')  # local, s3
STORAGE_BUCKET_NAME = os.getenv('STORAGE_BUCKET_NAME', '')
STORAGE_REGION = os.getenv('STORAGE_REGION', 'us-east-1')
STORAGE_ENDPOINT_URL = os.getenv('STORAGE_ENDPOINT_URL', '')  # For S3-compatible (MinIO, DO Spaces, etc.)
STORAGE_ACCESS_KEY = os.getenv('STORAGE_ACCESS_KEY', '')
STORAGE_SECRET_KEY = os.getenv('STORAGE_SECRET_KEY', '')
STORAGE_PUBLIC_URL = os.getenv('STORAGE_PUBLIC_URL', '')  # CDN/public URL for signed URLs
STORAGE_DEFAULT_ACL = os.getenv('STORAGE_DEFAULT_ACL', 'private')
STORAGE_QUERYSTRING_AUTH = os.getenv('STORAGE_QUERYSTRING_AUTH', '1') == '1'
STORAGE_QUERYSTRING_EXPIRE = int(os.getenv('STORAGE_QUERYSTRING_EXPIRE', '3600'))  # 1 hour default
STORAGE_FILE_OVERWRITE = os.getenv('STORAGE_FILE_OVERWRITE', '0') == '1'
STORAGE_MAX_MEMORY_SIZE = int(os.getenv('STORAGE_MAX_MEMORY_SIZE', '10485760'))  # 10MB

# Configure storage based on backend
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
    # Local storage (default)
    DEFAULT_FILE_STORAGE = 'django.core.files.storage.FileSystemStorage'
    STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'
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
    },
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}
SIMPLE_JWT = {
    'TOKEN_REFRESH_SERIALIZER': 'partners.authentication.KriyoPayTokenRefreshSerializer',
    'TOKEN_BLACKLIST_SERIALIZER': 'partners.authentication.KriyoPayTokenBlacklistSerializer',
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(os.getenv('JWT_ACCESS_TOKEN_MINUTES', '30'))),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(os.getenv('JWT_REFRESH_TOKEN_DAYS', '14'))),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
}
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv('CORS_ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(',')
    if origin.strip()
]
CORS_ALLOW_HEADERS = (*default_headers, 'x-workspace')
CORS_ALLOW_HEADERS = (*CORS_ALLOW_HEADERS, 'x-branch')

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

# API Rate Limiting
API_THROTTLE_USER_RATE = os.getenv('API_THROTTLE_USER_RATE', '1000/hour')
API_THROTTLE_ANON_RATE = os.getenv('API_THROTTLE_ANON_RATE', '100/hour')
API_THROTTLE_MUTATING_RATE = os.getenv('API_THROTTLE_MUTATING_RATE', '200/hour')
API_THROTTLE_MUTATING_ANON_RATE = os.getenv('API_THROTTLE_MUTATING_ANON_RATE', '20/hour')
API_THROTTLE_BURST_RATE = os.getenv('API_THROTTLE_BURST_RATE', '60/minute')
API_THROTTLE_BURST_ANON_RATE = os.getenv('API_THROTTLE_BURST_ANON_RATE', '10/minute')
API_THROTTLE_ONBOARDING_RATE = os.getenv('API_THROTTLE_ONBOARDING_RATE', '10/hour')

CELERY_BROKER_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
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

LOG_LEVEL = os.getenv('DJANGO_LOG_LEVEL', 'INFO').upper()
LOG_FORMAT = os.getenv('DJANGO_LOG_FORMAT', 'json' if not DEBUG else 'console')

# Field Encryption (for PII)
FIELD_ENCRYPTION_KEY = os.getenv('FIELD_ENCRYPTION_KEY', '')
FIELD_ENCRYPTION_CURRENT_VERSION = int(os.getenv('FIELD_ENCRYPTION_CURRENT_VERSION', '1'))
# Additional key versions for rotation: FIELD_ENCRYPTION_KEY_V2, FIELD_ENCRYPTION_KEY_V3, etc.

# Backup/Restore
BACKUP_OUTPUT_DIR = os.getenv('BACKUP_OUTPUT_DIR', '/tmp/kriyopay_backups')
BACKUP_S3_BUCKET = os.getenv('BACKUP_S3_BUCKET', '')
BACKUP_S3_PREFIX = os.getenv('BACKUP_S3_PREFIX', 'kriyopay/backups/')
BACKUP_RETENTION_DAYS = int(os.getenv('BACKUP_RETENTION_DAYS', '30'))

# HA/DR - Read Replicas
DATABASES_REPLICA = {}
if os.getenv('POSTGRES_REPLICA_HOST'):
    DATABASES_REPLICA = {
        'replica': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('POSTGRES_DB', 'kriyopay'),
            'USER': os.getenv('POSTGRES_REPLICA_USER', os.getenv('POSTGRES_USER', 'kriyopay')),
            'PASSWORD': os.getenv('POSTGRES_REPLICA_PASSWORD', os.getenv('POSTGRES_PASSWORD', 'kriyopay-local')),
            'HOST': os.getenv('POSTGRES_REPLICA_HOST'),
            'PORT': os.getenv('POSTGRES_REPLICA_PORT', '5432'),
            'CONN_MAX_AGE': 60,
        }
    }

# Failover settings
FAILOVER_ENABLED = os.getenv('FAILOVER_ENABLED', '0') == '1'
FAILOVER_CHECK_INTERVAL = int(os.getenv('FAILOVER_CHECK_INTERVAL', '30'))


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
            'stream': sys.stdout,
            'formatter': LOG_FORMAT,
            'filters': ['require_debug_true'] if LOG_FORMAT == 'console' else [],
        },
        'json_console': {
            'class': 'logging.StreamHandler',
            'stream': sys.stdout,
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
        'invoices': {'level': LOG_LEVEL, 'propagate': True},
        'fleet': {'level': LOG_LEVEL, 'propagate': True},
        'phase3': {'level': LOG_LEVEL, 'propagate': True},
        'admin_console': {'level': LOG_LEVEL, 'propagate': True},
        'audit': {'level': LOG_LEVEL, 'propagate': True},
    },
}

EXTRACTION_STALE_SECONDS = int(os.getenv('EXTRACTION_STALE_SECONDS', '900'))
INVOICE_AUTO_MATCH_CONFIDENCE_THRESHOLD = float(os.getenv('INVOICE_AUTO_MATCH_CONFIDENCE_THRESHOLD', '0.90'))

SENTRY_DSN = os.getenv('SENTRY_DSN', '')
SENTRY_ENVIRONMENT = os.getenv('SENTRY_ENVIRONMENT', 'development')
SENTRY_TRACES_SAMPLE_RATE = float(os.getenv('SENTRY_TRACES_SAMPLE_RATE', '0.1'))
SENTRY_PROFILES_SAMPLE_RATE = float(os.getenv('SENTRY_PROFILES_SAMPLE_RATE', '0.1'))

if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.logging import LoggingIntegration

    sentry_logging = LoggingIntegration(
        level=logging.INFO,
        event_level=logging.ERROR,
    )
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=SENTRY_ENVIRONMENT,
        integrations=[
            DjangoIntegration(),
            CeleryIntegration(),
            sentry_logging,
        ],
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        profiles_sample_rate=SENTRY_PROFILES_SAMPLE_RATE,
        send_default_pii=False,
        attach_stacktrace=True,
        max_breadcrumbs=50,
    )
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
ZOHO_SMTP_HOST = os.getenv('ZOHO_SMTP_HOST', '').strip()
ZOHO_SMTP_APP_PASSWORD = os.getenv('ZOHO_SMTP_APP_PASSWORD', '').strip()
if ZOHO_SMTP_HOST and ZOHO_SMTP_APP_PASSWORD:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = ZOHO_SMTP_HOST
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_USE_SSL = False
    EMAIL_HOST_USER = DEFAULT_FROM_EMAIL = PLATFORM_SUPPORT_EMAIL
    EMAIL_HOST_PASSWORD = ZOHO_SMTP_APP_PASSWORD
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000').rstrip('/')
DOCUMENT_STORAGE = os.getenv('DOCUMENT_STORAGE', 'local')
EXTRACTION_PROVIDER = os.getenv('EXTRACTION_PROVIDER', 'manual')
FRONTEND_BASE_URL = os.getenv('FRONTEND_BASE_URL', 'http://localhost:3000').rstrip('/')
NVIDIA_API_KEY = os.getenv('NVIDIA_API_KEY', '')
NVIDIA_MODEL = os.getenv('NVIDIA_MODEL', 'nvidia/nemotron-3-ultra-550b-a55b')
NVIDIA_EXTRACTION_MODEL = os.getenv('NVIDIA_EXTRACTION_MODEL', 'nvidia/nemotron-3-nano-omni-30b-a3b-reasoning')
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

# Merge additional throttle rates with existing DEFAULT_THROTTLE_RATES
REST_FRAMEWORK.setdefault('DEFAULT_THROTTLE_RATES', {}).update(
    {
        'vendor_portal': '60/hour',
        'gmail_oauth_callback': '60/hour',
        'google_signin_start': '60/hour',
        'google_signin_callback': '60/hour',
        'admin_login': '10/hour',
        'password_reset': '5/hour',
        'admin_mfa': '30/hour',
        'pod_upload': '60/hour',
    }
)

# DRF Spectacular (OpenAPI) Settings
SPECTACULAR_SETTINGS = {
    'TITLE': 'KriyoPay API',
    'DESCRIPTION': 'KriyoPay Business Operations API v1',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SCHEMA_PATH_PREFIX': '/api/v1',
    'COMPONENT_SPLIT_REQUEST': True,
    'SORT_OPERATIONS': False,
    'TAGS': [
        {'name': 'Authentication', 'description': 'Login, token refresh, password reset'},
        {'name': 'Invoices', 'description': 'Invoice management, exceptions, matching, approvals'},
        {'name': 'Vendors', 'description': 'Vendor management, POs, GRNs'},
        {'name': 'Payments', 'description': 'Payment register, payouts, Razorpay integration'},
        {'name': 'Fleet', 'description': 'Vehicle tracking, trips, maintenance, dispatch'},
        {'name': 'Admin Console', 'description': 'Plans, subscriptions, billing, companies'},
        {'name': 'Onboarding', 'description': 'Self-serve workspace creation and plan selection'},
        {'name': 'Billing Operations', 'description': 'Proration, invoices, Tally export, dunning'},
        {'name': 'Webhooks', 'description': 'Webhook subscriptions and delivery management'},
        {'name': 'Integrations', 'description': 'Gmail, ERP, WhatsApp, vendor portal'},
        {'name': 'Health', 'description': 'Health checks and system status'},
        {'name': 'White Label', 'description': 'White label configuration and domain management'},
    ],
    'SERVE_PERMISSIONS': ['rest_framework.permissions.IsAuthenticated'],
    'POSTPROCESSING_HOOKS': ['drf_spectacular.hooks.postprocess_schema_enums'],
}

# White Label Settings
KRIYOPAY_CORE_DOMAINS = [
    'api.kriyopay.com',
    'app.kriyopay.com',
    'kriyopay.com',
    'localhost:3000',
    '127.0.0.1:3000',
]

CUSTOM_DOMAIN_TARGET = 'app.kriyopay.com'  # CNAME target for white label partners

# E-Way Bill (NIC GSP) Settings
EWAY_NIC_USERNAME = os.getenv('EWAY_NIC_USERNAME', '')
EWAY_NIC_PASSWORD = os.getenv('EWAY_NIC_PASSWORD', '')
EWAY_NIC_GSTIN = os.getenv('EWAY_NIC_GSTIN', '')
EWAY_NIC_CLIENT_ID = os.getenv('EWAY_NIC_CLIENT_ID', '')
EWAY_NIC_CLIENT_SECRET = os.getenv('EWAY_NIC_CLIENT_SECRET', '')
EWAY_NIC_BASE_URL = os.getenv('EWAY_NIC_BASE_URL', 'https://sandboxeinvoiceapi.nic.in/ewayapi')

# E-Invoice (IRP) Settings
EINVOICE_NIC_USERNAME = os.getenv('EINVOICE_NIC_USERNAME', '')
EINVOICE_NIC_PASSWORD = os.getenv('EINVOICE_NIC_PASSWORD', '')
EINVOICE_NIC_GSTIN = os.getenv('EINVOICE_NIC_GSTIN', '')
EINVOICE_NIC_CLIENT_ID = os.getenv('EINVOICE_NIC_CLIENT_ID', '')
EINVOICE_NIC_CLIENT_SECRET = os.getenv('EINVOICE_NIC_CLIENT_SECRET', '')
EINVOICE_NIC_BASE_URL = os.getenv('EINVOICE_NIC_BASE_URL', 'https://sandboxeinvoiceapi.nic.in')

# GSTR-2B (GSP) Settings
GSTR_GSP_USERNAME = os.getenv('GSTR_GSP_USERNAME', '')
GSTR_GSP_PASSWORD = os.getenv('GSTR_GSP_PASSWORD', '')
GSTR_GSP_CLIENT_ID = os.getenv('GSTR_GSP_CLIENT_ID', '')
GSTR_GSP_CLIENT_SECRET = os.getenv('GSTR_GSP_CLIENT_SECRET', '')
GSTR_GSP_GSTIN = os.getenv('GSTR_GSP_GSTIN', '')
GSTR_GSP_BASE_URL = os.getenv('GSTR_GSP_BASE_URL', 'https://gsp.karvygst.com')

# VAHAN API Settings
VAHAN_API_KEY = os.getenv('VAHAN_API_KEY', '')
VAHAN_API_SECRET = os.getenv('VAHAN_API_SECRET', '')
VAHAN_BASE_URL = os.getenv('VAHAN_BASE_URL', 'https://vahan.parivahan.gov.in/vahan')

# SARATHI API Settings
SARATHI_API_KEY = os.getenv('SARATHI_API_KEY', '')
SARATHI_API_SECRET = os.getenv('SARATHI_API_SECRET', '')
SARATHI_BASE_URL = os.getenv('SARATHI_BASE_URL', 'https://sarathi.parivahan.gov.in/sarathi')

# Compliance Automation Settings
COMPLIANCE_EWAY_EXPIRY_ALERT_HOURS = int(os.getenv('COMPLIANCE_EWAY_EXPIRY_ALERT_HOURS', '4'))
COMPLIANCE_GSTR2B_AUTO_FETCH = os.getenv('COMPLIANCE_GSTR2B_AUTO_FETCH', 'true').lower() == 'true'
COMPLIANCE_GSTR2B_FETCH_DAY = int(os.getenv('COMPLIANCE_GSTR2B_FETCH_DAY', '14'))  # Day of month to fetch

# RazorpayX Payouts Settings
RAZORPAYX_KEY_ID = os.getenv('RAZORPAYX_KEY_ID', '')
RAZORPAYX_KEY_SECRET = os.getenv('RAZORPAYX_KEY_SECRET', '')
RAZORPAYX_CONTACT_ID = os.getenv('RAZORPAYX_CONTACT_ID', '')
RAZORPAYX_FUND_ACCOUNT_ID = os.getenv('RAZORPAYX_FUND_ACCOUNT_ID', '')
RAZORPAYX_BASE_URL = os.getenv('RAZORPAYX_BASE_URL', 'https://api.razorpay.com/v1')

# ICICI Corporate Internet Banking (CIB) Settings
ICICI_CIB_CLIENT_ID = os.getenv('ICICI_CIB_CLIENT_ID', '')
ICICI_CIB_CLIENT_SECRET = os.getenv('ICICI_CIB_CLIENT_SECRET', '')
ICICI_CIB_CORPORATE_ID = os.getenv('ICICI_CIB_CORPORATE_ID', '')
ICICI_CIB_USER_ID = os.getenv('ICICI_CIB_USER_ID', '')
ICICI_CIB_BASE_URL = os.getenv('ICICI_CIB_BASE_URL', 'https://api.icicibank.com/cib')

# ICICI UPI Virtual Accounts Settings
ICICI_UPI_CLIENT_ID = os.getenv('ICICI_UPI_CLIENT_ID', '')
ICICI_UPI_CLIENT_SECRET = os.getenv('ICICI_UPI_CLIENT_SECRET', '')
ICICI_UPI_CORPORATE_ID = os.getenv('ICICI_UPI_CORPORATE_ID', '')
ICICI_UPI_MERCHANT_ID = os.getenv('ICICI_UPI_MERCHANT_ID', '')
ICICI_UPI_BASE_URL = os.getenv('ICICI_UPI_BASE_URL', 'https://api.icicibank.com/upi')

# FASTag API Settings
FASTAG_ICICI_CLIENT_ID = os.getenv('FASTAG_ICICI_CLIENT_ID', '')
FASTAG_ICICI_CLIENT_SECRET = os.getenv('FASTAG_ICICI_CLIENT_SECRET', '')
FASTAG_ICICI_CORPORATE_ID = os.getenv('FASTAG_ICICI_CORPORATE_ID', '')
FASTAG_ICICI_USER_ID = os.getenv('FASTAG_ICICI_USER_ID', '')
FASTAG_ICICI_BASE_URL = os.getenv('FASTAG_ICICI_BASE_URL', 'https://api.icicibank.com/fastag')

FASTAG_IDFC_API_KEY = os.getenv('FASTAG_IDFC_API_KEY', '')
FASTAG_IDFC_CLIENT_ID = os.getenv('FASTAG_IDFC_CLIENT_ID', '')
FASTAG_IDFC_BASE_URL = os.getenv('FASTAG_IDFC_BASE_URL', 'https://api.idfcbank.com/fastag')

FASTAG_PAYTM_MERCHANT_ID = os.getenv('FASTAG_PAYTM_MERCHANT_ID', '')
FASTAG_PAYTM_MERCHANT_KEY = os.getenv('FASTAG_PAYTM_MERCHANT_KEY', '')
FASTAG_PAYTM_BASE_URL = os.getenv('FASTAG_PAYTM_BASE_URL', 'https://api.paytm.com/fastag')

# Fuel Card API Settings
FUELCARD_HPCL_CLIENT_ID = os.getenv('FUELCARD_HPCL_CLIENT_ID', '')
FUELCARD_HPCL_CLIENT_SECRET = os.getenv('FUELCARD_HPCL_CLIENT_SECRET', '')
FUELCARD_HPCL_DEALER_CODE = os.getenv('FUELCARD_HPCL_DEALER_CODE', '')
FUELCARD_HPCL_BASE_URL = os.getenv('FUELCARD_HPCL_BASE_URL', 'https://api.hpcl.co.in/drivetrack')

FUELCARD_IOCL_API_KEY = os.getenv('FUELCARD_IOCL_API_KEY', '')
FUELCARD_IOCL_API_SECRET = os.getenv('FUELCARD_IOCL_API_SECRET', '')
FUELCARD_IOCL_CUSTOMER_ID = os.getenv('FUELCARD_IOCL_CUSTOMER_ID', '')
FUELCARD_IOCL_BASE_URL = os.getenv('FUELCARD_IOCL_BASE_URL', 'https://api.iocl.com/xtrapower')

FUELCARD_BPCL_USERNAME = os.getenv('FUELCARD_BPCL_USERNAME', '')
FUELCARD_BPCL_PASSWORD = os.getenv('FUELCARD_BPCL_PASSWORD', '')
FUELCARD_BPCL_FLEET_ID = os.getenv('FUELCARD_BPCL_FLEET_ID', '')
FUELCARD_BPCL_BASE_URL = os.getenv('FUELCARD_BPCL_BASE_URL', 'https://api.bpcl.in/smartfleet')

# Axis UPI Settings
AXIS_UPI_API_KEY = os.getenv('AXIS_UPI_API_KEY', '')
AXIS_UPI_MERCHANT_ID = os.getenv('AXIS_UPI_MERCHANT_ID', '')
AXIS_UPI_BASE_URL = os.getenv('AXIS_UPI_BASE_URL', 'https://api.axisbank.com/upi')

# HDFC UPI Settings
HDFC_UPI_API_KEY = os.getenv('HDFC_UPI_API_KEY', '')
HDFC_UPI_API_SECRET = os.getenv('HDFC_UPI_API_SECRET', '')
HDFC_UPI_MERCHANT_ID = os.getenv('HDFC_UPI_MERCHANT_ID', '')
HDFC_UPI_BASE_URL = os.getenv('HDFC_UPI_BASE_URL', 'https://api.hdfcbank.com/upi')

# Banking Automation Settings
BANKING_AUTO_PAYOUT_ENABLED = os.getenv('BANKING_AUTO_PAYOUT_ENABLED', 'true').lower() == 'true'
BANKING_DEFAULT_PAYOUT_PROVIDER = os.getenv('BANKING_DEFAULT_PAYOUT_PROVIDER', 'RAZORPAYX')
BANKING_PAYOUT_MODE = os.getenv('BANKING_PAYOUT_MODE', 'NEFT')  # NEFT, RTGS, IMPS, UPI

FASTAG_AUTO_SYNC_ENABLED = os.getenv('FASTAG_AUTO_SYNC_ENABLED', 'true').lower() == 'true'
FASTAG_SYNC_INTERVAL_MINUTES = int(os.getenv('FASTAG_SYNC_INTERVAL_MINUTES', '30'))

FUELCARD_AUTO_SYNC_ENABLED = os.getenv('FUELCARD_AUTO_SYNC_ENABLED', 'true').lower() == 'true'
FUELCARD_SYNC_INTERVAL_HOURS = int(os.getenv('FUELCARD_SYNC_INTERVAL_HOURS', '6'))

UPI_AUTO_CREATE_ENABLED = os.getenv('UPI_AUTO_CREATE_ENABLED', 'true').lower() == 'true'
UPI_DEFAULT_EXPIRY_DAYS = int(os.getenv('UPI_DEFAULT_EXPIRY_DAYS', '7'))

# AI Services Settings
AI_NVIDIA_API_KEY = os.getenv('NVIDIA_API_KEY', '')
AI_NVIDIA_MODEL = os.getenv('NVIDIA_MODEL', 'nvidia/nemotron-3-ultra-550b-a55b')
AI_USE_LOCAL_LLM = os.getenv('AI_USE_LOCAL_LLM', 'false').lower() == 'true'
AI_LOCAL_LLM_URL = os.getenv('AI_LOCAL_LLM_URL', 'http://localhost:11434')

# WhatsApp Bot Settings
WHATSAPP_PHONE_NUMBER_ID = os.getenv('WHATSAPP_PHONE_NUMBER_ID', '')
WHATSAPP_ACCESS_TOKEN = os.getenv('WHATSAPP_ACCESS_TOKEN', '')
WHATSAPP_VERIFY_TOKEN = os.getenv('WHATSAPP_VERIFY_TOKEN', '')
WHATSAPP_APP_SECRET = os.getenv('WHATSAPP_APP_SECRET', '')
WHATSAPP_BASE_URL = os.getenv('WHATSAPP_BASE_URL', 'https://graph.facebook.com/v18.0')

# AI Feature Flags
AI_ROUTE_COST_ENABLED = os.getenv('AI_ROUTE_COST_ENABLED', 'true').lower() == 'true'
AI_FUEL_ANOMALY_ENABLED = os.getenv('AI_FUEL_ANOMALY_ENABLED', 'true').lower() == 'true'
AI_COPILOT_ENABLED = os.getenv('AI_COPILOT_ENABLED', 'true').lower() == 'true'
