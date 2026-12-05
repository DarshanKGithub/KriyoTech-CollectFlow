import logging
import time

from celery import current_app
from celery.app.control import Inspect
from django.db import connections
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


def check_database():
    """Check database connectivity."""
    start = time.monotonic()
    try:
        with connections['default'].cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        latency_ms = round((time.monotonic() - start) * 1000, 2)
        return {'status': 'healthy', 'latency_ms': latency_ms}
    except Exception as e:
        logger.exception('Database health check failed')
        return {'status': 'unhealthy', 'error': str(e)}


def check_redis():
    """Check Redis connectivity."""
    start = time.monotonic()
    try:
        from django.core.cache import cache

        test_key = 'health_check_test'
        cache.set(test_key, 'ok', 10)
        result = cache.get(test_key)
        cache.delete(test_key)
        if result != 'ok':
            raise ValueError('Cache read/write verification failed')
        latency_ms = round((time.monotonic() - start) * 1000, 2)
        return {'status': 'healthy', 'latency_ms': latency_ms}
    except Exception as e:
        logger.exception('Redis health check failed')
        return {'status': 'unhealthy', 'error': str(e)}


def check_celery():
    """Check Celery worker connectivity."""
    start = time.monotonic()
    try:
        inspect: Inspect = current_app.control.inspect(timeout=2.0)
        ping = inspect.ping()
        if not ping:
            raise ValueError('No Celery workers responded to ping')
        active_workers = list(ping.keys())
        latency_ms = round((time.monotonic() - start) * 1000, 2)
        return {
            'status': 'healthy',
            'latency_ms': latency_ms,
            'active_workers': active_workers,
            'worker_count': len(active_workers),
        }
    except Exception as e:
        logger.exception('Celery health check failed')
        return {'status': 'unhealthy', 'error': str(e)}


@require_GET
def health_check(request):
    """
    Comprehensive health check endpoint.
    Checks: Database, Redis, Celery workers.
    Returns 200 if all healthy, 503 if any unhealthy.
    """
    checks = {
        'database': check_database(),
        'redis': check_redis(),
        'celery': check_celery(),
    }

    all_healthy = all(check.get('status') == 'healthy' for check in checks.values())
    status_code = 200 if all_healthy else 503

    response = {
        'status': 'healthy' if all_healthy else 'degraded',
        'timestamp': timezone.now().isoformat(),
        'service': 'kriyopay',
        'api_version': 'v1',
        'checks': checks,
    }

    return JsonResponse(response, status=status_code)


@require_GET
def readiness_check(request):
    """
    Kubernetes readiness probe endpoint.
    Returns 200 only if the service can handle requests.
    """
    db_check = check_database()
    redis_check = check_redis()

    ready = db_check.get('status') == 'healthy' and redis_check.get('status') == 'healthy'
    status_code = 200 if ready else 503

    return JsonResponse(
        {
            'ready': ready,
            'timestamp': timezone.now().isoformat(),
            'checks': {'database': db_check, 'redis': redis_check},
        },
        status=status_code,
    )


@require_GET
def liveness_check(request):
    """
    Kubernetes liveness probe endpoint.
    Returns 200 if the process is alive (no dependency checks).
    """
    return JsonResponse(
        {
            'alive': True,
            'timestamp': timezone.now().isoformat(),
            'service': 'kriyopay',
        },
        status=200,
    )
