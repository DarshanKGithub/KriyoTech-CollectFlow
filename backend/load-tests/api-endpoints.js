import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

const errorRate = new Rate('errors');

export const options = {
  stages: [
    { duration: '1m', target: 5 },   // Ramp up
    { duration: '3m', target: 20 },  // Sustained load
    { duration: '1m', target: 0 },   // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<1000'],
    http_req_failed: ['rate<0.05'],
    errors: ['rate<0.05'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const API_TOKEN = __ENV.API_TOKEN || '';

const headers = {
  'Content-Type': 'application/json',
  'Authorization': `Bearer ${API_TOKEN}`,
  'X-Workspace': __ENV.WORKSPACE_KEY || '',
};

export function setup() {
  // Login and get token if credentials provided
  if (__ENV.TEST_EMAIL && __ENV.TEST_PASSWORD) {
    const loginRes = http.post(`${BASE_URL}/api/v1/auth/login`, JSON.stringify({
      email: __ENV.TEST_EMAIL,
      password: __ENV.TEST_PASSWORD,
    }), {
      headers: { 'Content-Type': 'application/json' },
    });
    if (loginRes.status === 200) {
      return { token: loginRes.json().access };
    }
  }
  return { token: '' };
}

export default function (data) {
  const authHeaders = {
    ...headers,
    'Authorization': `Bearer ${data.token || API_TOKEN}`,
  };

  // Test invoices list
  let res = http.get(`${BASE_URL}/api/v1/invoices/`, { headers: authHeaders, tags: { name: 'ListInvoices' } });
  check(res, {
    'invoices list status 200': (r) => r.status === 200,
    'invoices list has results': (r) => r.status === 200 && r.json().results !== undefined,
  }) || errorRate.add(1);

  sleep(0.5);

  // Test vendors list
  res = http.get(`${BASE_URL}/api/v1/vendors/`, { headers: authHeaders, tags: { name: 'ListVendors' } });
  check(res, {
    'vendors list status 200': (r) => r.status === 200,
  }) || errorRate.add(1);

  sleep(0.5);

  // Test dashboard summary
  res = http.get(`${BASE_URL}/api/v1/dashboard/summary`, { headers: authHeaders, tags: { name: 'DashboardSummary' } });
  check(res, {
    'dashboard summary status 200': (r) => r.status === 200,
  }) || errorRate.add(1);

  sleep(0.5);

  // Test exceptions list
  res = http.get(`${BASE_URL}/api/v1/exceptions`, { headers: authHeaders, tags: { name: 'ListExceptions' } });
  check(res, {
    'exceptions list status 200': (r) => r.status === 200,
  }) || errorRate.add(1);

  sleep(1);
}