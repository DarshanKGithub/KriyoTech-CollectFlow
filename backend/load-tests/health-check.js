import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

const errorRate = new Rate('errors');

export const options = {
  stages: [
    { duration: '30s', target: 10 },  // Ramp up to 10 VUs
    { duration: '1m', target: 50 },   // Ramp up to 50 VUs
    { duration: '2m', target: 50 },   // Stay at 50 VUs
    { duration: '30s', target: 100 }, // Spike to 100 VUs
    { duration: '1m', target: 100 },  // Stay at 100 VUs
    { duration: '30s', target: 0 },   // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<500'], // 95% of requests under 500ms
    http_req_failed: ['rate<0.01'],   // Error rate under 1%
    errors: ['rate<0.01'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  // Test liveness endpoint
  let res = http.get(`${BASE_URL}/api/v1/health/live`, {
    tags: { name: 'LivenessCheck' },
  });
  check(res, {
    'liveness status is 200': (r) => r.status === 200,
    'liveness response has alive=true': (r) => r.json().alive === true,
  }) || errorRate.add(1);

  // Test readiness endpoint
  res = http.get(`${BASE_URL}/api/v1/health/ready`, {
    tags: { name: 'ReadinessCheck' },
  });
  check(res, {
    'readiness status is 200': (r) => r.status === 200,
    'readiness response has ready=true': (r) => r.json().ready === true,
  }) || errorRate.add(1);

  // Test full health endpoint
  res = http.get(`${BASE_URL}/api/v1/health/full`, {
    tags: { name: 'FullHealthCheck' },
  });
  check(res, {
    'full health status is 200 or 503': (r) => r.status === 200 || r.status === 503,
    'full health has checks': (r) => {
      const body = r.json();
      return body.checks && body.checks.database && body.checks.redis;
    },
  }) || errorRate.add(1);

  sleep(1);
}