from http import HTTPStatus

import pytest
from django.test import Client


@pytest.mark.django_db
def test_liveness_check():
    client = Client()
    response = client.get('/api/v1/health/live')
    assert response.status_code == HTTPStatus.OK
    data = response.json()
    assert data['alive'] is True
    assert data['service'] == 'kriyopay'
    assert 'timestamp' in data


@pytest.mark.django_db
def test_readiness_check():
    client = Client()
    response = client.get('/api/v1/health/ready')
    assert response.status_code == HTTPStatus.OK
    data = response.json()
    assert data['ready'] is True
    assert 'checks' in data
    assert 'database' in data['checks']
    assert 'redis' in data['checks']
    assert data['checks']['database']['status'] == 'healthy'
    assert data['checks']['redis']['status'] == 'healthy'


@pytest.mark.django_db
def test_full_health_check():
    client = Client()
    response = client.get('/api/v1/health/full')
    # Full health check may return 200 (healthy) or 503 (degraded) depending on Celery worker availability
    assert response.status_code in (200, 503)
    data = response.json()
    assert data['service'] == 'kriyopay'
    assert data['api_version'] == 'v1'
    assert 'checks' in data
    assert 'database' in data['checks']
    assert 'redis' in data['checks']
    assert 'celery' in data['checks']
    assert data['checks']['database']['status'] == 'healthy'
    assert data['checks']['redis']['status'] == 'healthy'
    # Celery check may be healthy or unhealthy depending on worker availability
    assert data['checks']['celery']['status'] in ('healthy', 'unhealthy')
