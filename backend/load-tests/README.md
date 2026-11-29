# CollectFlow mixed-workload capacity test

Run `collectflow-mixed.js` against an isolated deployment on the same **8 GB / 2 vCPU Lightsail** bundle as production. Run k6 from a separate machine, preferably in the same region. Leave the frontend, PostgreSQL, Redis, Celery worker and scheduler running with the production process counts. Use a fresh database and media directory or restore the same empty baseline between tiers. Keep the benchmark origin private or allowlist the generator, and disable customer integrations, outbound notifications and live payment credentials.

Use the Compose worker configuration from this checkout, or include the `celery` queue if your worker specifies `-Q` explicitly. It receives the app's unqualified webhook and reconciliation jobs.

Each client is a separate workspace with two staff identities, 250 historical invoices and 500 historical bank transactions by default. Each tier sustains this workload for 30 minutes:

| Workflow | Peak workload |
| --- | --- |
| Dashboards | 12 visits per client per minute. Each visit loads analytics and the workspace profile concurrently. Half also open the first invoice page. |
| Invoice intake | Two unique, valid 128 KiB PDFs per client per minute. |
| Payment webhooks | One signed Razorpay capture per five clients per minute, rounded up. Every tenth event is immediately redelivered using the same event ID. The worker processes matching synthetic subscription orders without calling Razorpay. |
| Reconciliation | One 200-row bank CSV per client per ten minutes, followed by a reconciliation list read. The worker calculates suggestions for each new row and should auto-link one seeded, exact-reference vendor payment per statement. |

Adjust `--history-invoices`, `--history-bank-rows`, and `--bank-rows` to match your clients. The script exercises API traffic behind the dashboard. Browser rendering and live GPS are outside this profile. Manual extraction is the default. For an AI-enabled capacity estimate, repeat using `EXTRACTION_PROVIDER=gemini` on the benchmark API **and** worker with a staging credential, a quota that covers the selected rate, and synthetic PDFs only. This mode invokes the real provider and can incur charges. Record the extraction mode with each result.

## Run a tier

Set a dedicated `RAZORPAY_WEBHOOK_SECRET` in the benchmark backend and in the generator shell. Use a fresh secret starting with `loadtest-` and at least 32 characters long. Leave `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` empty. The authenticated fixture check must pass before k6 sends any load. Use HTTPS for the remote target and verify the benchmark origin, Postgres connection, Redis connection, and webhook secret on the backend before seeding.

The examples use a Bash shell. On the **benchmark server**, from the repo root, seed a one-minute smoke tier. Run the management command in the deployed backend's runtime with its existing database and settings. For Docker Compose, run:

```bash
umask 077
export TARGET_URL=https://collectflow-bench.example.net
docker compose exec -T -e COLLECTFLOW_LOAD_TEST=1 backend \
  python manage.py collectflow_load_test seed --run-id smoke --clients 1 \
  --minutes 1 --bank-rows 20 --target-url "$TARGET_URL" > backend/load-tests/smoke-fixtures.local.json
```

Copy the manifest securely to the generator's `backend/load-tests` directory. It contains short-lived bearer tokens and should be kept out of version control, shared reports, and logs. On the **generator**, from the repo root, run:

```bash
export TARGET_URL=https://collectflow-bench.example.net
export COLLECTFLOW_LOAD_TEST=1
export FIXTURES_FILE=./smoke-fixtures.local.json
k6 run --summary-export=backend/load-tests/smoke-k6.local.json backend/load-tests/collectflow-mixed.js
```

After traffic stops, allow up to five minutes for accepted jobs to finish. Then verify on the **server**, using the same tier arguments:

```bash
docker compose exec -T -e COLLECTFLOW_LOAD_TEST=1 backend \
  python manage.py collectflow_load_test verify --run-id smoke --clients 1 \
  --minutes 1 --bank-rows 20
```

After the smoke tier works, repeat with **5, 10, 15, 20 and 30 clients**, using unique run IDs, `--minutes 30`, and `--bank-rows 200`. Verify with the same arguments used to seed each tier. The manifest controls the k6 client count and duration. Use a fresh manifest for every run and generate it within 25 minutes of starting a 90-minute soak, since its tokens expire after two hours. Save the k6 and verifier outputs together.

## Decide which tier passes

- k6 must exit successfully. It checks for zero dropped arrivals and under 1% HTTP or response-validation failures per operation. The timed capacity tiers also require p95 below 500 ms for routine reads and webhook acknowledgments, 2 s for invoice uploads, and 10 s for bank imports. The one-minute smoke test checks functionality with too few samples to set HTTP latency gates.
- The verifier must exit successfully. It checks expected upload, webhook, and statement counts, paid synthetic orders, reviewed rows, and exact-reference matches. The p95 completion targets are 30 s for webhooks, 300 s for statement reconciliation and, in Gemini mode, 120 s for extraction.
- Record the minimum remaining Lightsail CPU burst capacity, available RAM, swap activity and disk headroom during every tier. Use the Lightsail CPU graphs with `vmstat 5`, `df -h`, and `docker stats` on the server. Repeat the highest passing tier with a 60–90 minute soak and report whether burst credits stabilize or keep trending down. A short pass that drains credits does not establish sustained capacity.
- Check `throttled_requests` for HTTP `429` responses. DRF's default anonymous limit can throttle synthetic Razorpay traffic from one generator IP before the server saturates. If that happens, keep the default-rate result and repeat on the isolated backend with `API_THROTTLE_ANON_RATE` set above the planned webhook requests per hour, including retries. Record the change. Confirm generator CPU and networking have headroom before attributing dropped arrivals to Lightsail.

Use the highest tier that passes both checks and sustains resource headroom as the tested capacity for this workload. If background jobs miss their targets while the host has CPU and memory headroom, test separate Celery workers before buying a larger VM.
