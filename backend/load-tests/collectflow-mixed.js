import { check } from 'k6';
import crypto from 'k6/crypto';
import exec from 'k6/execution';
import http from 'k6/http';
import { Counter } from 'k6/metrics';

const manifest = JSON.parse(open(__ENV.FIXTURES_FILE || './collectflow-fixtures.local.json').replace(/^\uFEFF/, ''));
const clients = manifest.clients.length;
const target = __ENV.TARGET_URL;
const secret = __ENV.RAZORPAY_WEBHOOK_SECRET || '';
const throttled = new Counter('throttled_requests');

const workloads = {
  dashboard: { rate: 12 * clients, timeUnit: '1m', vus: 16 },
  invoice: { rate: 2 * clients, timeUnit: '1m', vus: 8 },
  webhook: { rate: Math.ceil(clients / 5), timeUnit: '1m', vus: 4 },
  reconciliation: { rate: clients, timeUnit: '10m', vus: 8 },
};

const expectedIterations = { ...manifest.expected, dashboard: workloads.dashboard.rate * manifest.minutes };

const latency = {
  dashboard_summary: 500,
  workspace_profile: 500,
  invoice_list: 500,
  invoice_upload: 2000,
  webhook_accept: 500,
  webhook_retry: 500,
  bank_import: 10000,
  bank_list: 500,
};

export const options = {
  discardResponseBodies: true,
  maxRedirects: 0,
  setupTimeout: '2m',
  systemTags: ['status', 'method', 'name', 'scenario', 'expected_response', 'error_code'],
  scenarios: Object.fromEntries(Object.entries(workloads).map(([name, load]) => [name, {
    executor: 'constant-arrival-rate',
    exec: name,
    rate: load.rate,
    timeUnit: load.timeUnit,
    duration: `${manifest.minutes}m`,
    preAllocatedVUs: load.vus,
    maxVUs: load.vus * 4,
    gracefulStop: '35s',
  }])),
  thresholds: {
    dropped_iterations: ['count==0'],
    'iterations{scenario:dashboard}': [`count>=${expectedIterations.dashboard}`],
    'iterations{scenario:invoice}': [`count>=${expectedIterations.invoices}`],
    'iterations{scenario:webhook}': [`count>=${expectedIterations.webhooks}`],
    'iterations{scenario:reconciliation}': [`count>=${expectedIterations.statements}`],
    ...Object.fromEntries(Object.entries(latency).flatMap(([name, limit]) => [
      ...(manifest.minutes > 1 ? [[`http_req_duration{name:${name}}`, [`p(95)<${limit}`]]] : []),
      [`http_req_failed{name:${name}}`, ['rate<0.01']],
      [`checks{name:${name}}`, ['rate>0.99']],
    ])),
  },
};

function params(name, expected, client, staff = 0) {
  return {
    headers: client ? { Authorization: `Bearer ${client.tokens[staff]}`, 'X-Workspace': client.workspace } : {},
    tags: { name },
    responseType: 'text',
    responseCallback: http.expectedStatuses(expected),
    timeout: name === 'bank_import' ? '30s' : '10s',
  };
}

function body(response) {
  try {
    return response.json();
  } catch (_) {
    return null;
  }
}

function valid(response, name, status, predicate) {
  throttled.add(Number(response.status === 429), { name });
  return check(response, { [name]: (res) => res.status === status && predicate(body(res) || {}) }, { name });
}

function clientFor(iteration) {
  return manifest.clients[iteration % clients];
}

export function setup() {
  if (__ENV.COLLECTFLOW_LOAD_TEST !== '1' || !target || target !== manifest.target
      || crypto.sha256(secret, 'hex') !== manifest.hookSecretHash) {
    exec.test.abort('Use the seeded benchmark origin, explicit load-test opt-in and matching test webhook secret.');
  }

  for (const client of manifest.clients) {
    const response = http.get(`${target}/api/v1/auth/me`, params('verify_fixture', 200, client));
    if (response.status !== 200 || body(response)?.workspace_key !== client.workspace) {
      exec.test.abort(`Fixture authentication failed for ${client.workspace} (HTTP ${response.status}).`);
    }
  }
  console.log(`Run ${manifest.runId}: ${clients} workspaces for ${manifest.minutes} minutes`);
}

export function dashboard() {
  const iteration = exec.scenario.iterationInTest;
  if (iteration >= expectedIterations.dashboard) return;
  const client = clientFor(iteration);
  const visit = Math.floor(iteration / clients);
  const staff = visit % 2;
  const results = http.batch([
    ['GET', `${target}/api/v1/dashboard/summary?analytics=1&days=30&include_recent=0`, null, params('dashboard_summary', 200, client, staff)],
    ['GET', `${target}/api/v1/auth/me`, null, params('workspace_profile', 200, client, staff)],
  ]);
  valid(results[0], 'dashboard_summary', 200, (data) => Number.isInteger(data.total_invoices) && Boolean(data.analytics));
  valid(results[1], 'workspace_profile', 200, (data) => data.workspace_key === client.workspace);
  if (visit % 4 < 2) {
    const list = http.get(`${target}/api/v1/invoices/?page=1`, params('invoice_list', 200, client, staff));
    valid(list, 'invoice_list', 200, (data) => Array.isArray(data.results) || Array.isArray(data));
  }
}

function invoicePdf(id) {
  const text = `BT /F1 14 Tf 72 740 Td (Synthetic supplier invoice ${id}) Tj 0 -24 Td (Total INR 118.00) Tj ET`;
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    `<< /Length ${text.length} >>\nstream\n${text}\nendstream`,
  ];
  let pdf = '%PDF-1.4\n' + ('%' + ' '.repeat(126) + '\n').repeat(1024);
  const offsets = [];
  for (const [index, object] of objects.entries()) {
    offsets.push(pdf.length);
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`;
  }
  const xref = pdf.length;
  const entries = offsets.map((offset) => `${String(offset).padStart(10, '0')} 00000 n \n`).join('');
  return pdf + `xref\n0 6\n0000000000 65535 f \n${entries}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
}

export function invoice() {
  const iteration = exec.scenario.iterationInTest;
  if (iteration >= expectedIterations.invoices) return;
  const id = `${manifest.prefix}${iteration}`;
  const response = http.post(`${target}/api/v1/invoices/`, {
    file: http.file(invoicePdf(id), `${id}.pdf`, 'application/pdf'),
  }, params('invoice_upload', 201, clientFor(iteration), Math.floor(iteration / clients) % 2));
  valid(response, 'invoice_upload', 201, (data) => Boolean(data.id));
}

export function webhook() {
  const iteration = exec.scenario.iterationInTest;
  if (iteration >= expectedIterations.webhooks) return;
  const id = `${manifest.prefix}${iteration}`;
  const payload = JSON.stringify({ event: 'payment.captured', payload: { payment: { entity: {
    id: `pay_${id}`, order_id: `order_${id}`, currency: 'INR', amount: 10000, status: 'captured',
  } } } });
  const headers = {
    'Content-Type': 'application/json',
    'X-Razorpay-Event-Id': `evt_${id}`,
    'X-Razorpay-Signature': crypto.hmac('sha256', secret, payload, 'hex'),
  };
  const url = `${target}/api/v1/billing/razorpay/webhook`;
  const response = http.post(url, payload, { ...params('webhook_accept', 202), headers });
  const accepted = valid(response, 'webhook_accept', 202, (data) => data.status === 'accepted');
  if (accepted && iteration % 10 === 0) {
    const retry = http.post(url, payload, { ...params('webhook_retry', 200), headers });
    valid(retry, 'webhook_retry', 200, (data) => data.status === 'already queued or processed');
  }
}

export function reconciliation() {
  const iteration = exec.scenario.iterationInTest;
  if (iteration >= expectedIterations.statements) return;
  const client = clientFor(iteration);
  const id = `${manifest.prefix}${iteration}`;
  const rows = ['date,description,amount,reference'];
  for (let index = 0; index < manifest.bankRows; index++) {
    const amount = index === 0 ? 10000 + iteration : 200 + index;
    rows.push(`${manifest.date},Synthetic supplier transfer,-${amount}.00,${id}-${index}`);
  }
  const response = http.post(`${target}/api/v1/bank-reconciliation`, {
    file: http.file(rows.join('\n') + '\n', `${id}.csv`, 'text/csv'), account_id: client.bankAccount, currency: 'INR',
  }, params('bank_import', 201, client));
  valid(response, 'bank_import', 201, (data) => Boolean(data.id) && data.imported_rows === manifest.bankRows);
  const list = http.get(`${target}/api/v1/bank-reconciliation?account_id=${client.bankAccount}&page=1`, params('bank_list', 200, client));
  valid(list, 'bank_list', 200, (data) => Array.isArray(data.transactions));
}
