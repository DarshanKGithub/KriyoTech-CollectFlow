# KriyoPay pilot acceptance runbook

Status: prepared for a customer sandbox and field pilot. This runbook defines the evidence needed to accept the branch, finance, dispatch, driver, customer-link, ERP and GPS workflows. It is not evidence that a provider has been tested live.

## Before the pilot

- Use a staging workspace with at least two active branches, one unscoped finance owner and one branch-scoped finance/operator per branch.
- Create one customer, one supplier, one PO with a partial receipt, one delivered transport order, and one invoice that is safe to use for negative access checks.
- Run the current migrations and start the Django web process, Celery worker and exactly one Celery Beat scheduler. Confirm workers can reach Redis and the configured database.
- Use synthetic or consistently pseudonymized documents and coordinates. Do not place provider credentials or personal customer data in the repository.
- Record workspace, branch, ERP legal entity, GPS device model/protocol, test date, tester and evidence location in the pilot record.

## Acceptance scenarios

### Branch ownership and finance

1. Create an invoice and PO in Branch North; create another PO/GRN in Branch South.
2. The North-scoped account can list and open North invoices, POs and GRNs. Direct detail, source-file and print URLs for South records return no record or access denied.
3. The North-scoped account cannot select South on create or move an existing invoice to South. A request with a foreign tenant branch ID is rejected.
4. The unscoped finance owner can review both branches and sees branch attribution. Historical invoices without a verified owner remain unassigned until explicitly reviewed.
5. Branch-scoped access to payment registers, bank reconciliation, exports or aggregates must remain denied until those surfaces filter their underlying records by branch. Do not count a denial as branch-filtered support.

### Delivery to customer receivable

1. Assign a multi-stop trip and complete the planned stop sequence. Record a recipient name, signature and delivery photos; include one shortage/damage case.
2. Submit the trip for review. Confirm a draft is created only after delivery evidence, approval, expense review, and required exception/cost-hold resolution.
3. Confirm the draft snapshots the applicable contract/rate and due date. Replaying completion or retrying draft preparation creates no duplicate invoice.
4. Issue the reviewed invoice, record a partial collection, then the remaining collection using a distinct idempotency key. An over-collection and a repeated request key must be rejected or safely replayed.
5. Confirm overdue balance alerts are deduplicated for the same invoice/reminder interval and that alerts link to the correct invoice.

### Driver offline and access revocation

1. Sign in as the assigned driver on a supported phone. Capture trip progress and a small expense/receipt while online; verify the server record and audit history.
2. Go offline, queue another supported update, close/reopen the driver page, and reconnect. Confirm the queue survives reload and retries do not duplicate the operation.
3. Repeat with device storage unavailable or a receipt too large to retain offline. The UI must say what was not saved and allow an online attachment after reconnect.
4. Revoke the driver's membership or trip assignment while offline. On reconnect, confirm the API rejects unauthorized changes and the client retains a clear actionable failure rather than claiming success.
5. Verify location sharing stops when the active trip ends or the driver leaves the tracking page; validate handset permission and foreground/background behavior on the actual pilot device.

### Customer shipment link and revocation

1. Create a customer shipment link with the intended expiry and recipient consent record. Confirm only shipment milestones and authorized delivery evidence are visible.
2. Verify document/POD downloads are private and return no-store/no-referrer headers. Confirm invoice drafts and unrelated customer or driver data are not exposed.
3. Revoke the link, then replay the original URL and any downloaded-resource URL. Both must be unavailable after revocation. Repeat after expiry and workspace suspension.
4. If email/WhatsApp notices are enabled, confirm provider delivery callbacks, duplicate event replay, unsubscribe/consent handling, uncertain send reconciliation and retry authorization.

### AP exception alerts and escalation

1. Create one invoice exception with an SLA, assign it to a reviewer, and leave it unresolved through its deadline.
2. Confirm the scheduled worker creates one escalation per level, notifies the configured role, records an audit event, and advances the next deadline.
3. Replay the scheduler and simulate a delayed worker run. Confirm the same level does not notify twice and that a resolved exception stops escalating.

## ERP sandbox acceptance

Use provider-owned sandbox credentials or a test company only. For each selected connector, record connection health separately from business-data acceptance.

1. Configure a dedicated least-privilege integration identity and verify the requested company/legal entity.
2. Import a supplier, PO, receipt, invoice and posted payment where supported. Review the staged source data, mappings and conflicts; verify imports never bypass local approval or payment allocation checks.
3. Export a reviewed draft/snapshot and inspect it in the provider sandbox. Confirm stable remote references, amounts, tax/withholding treatment, status and line mappings.
4. Simulate timeout/unknown result after an outbound financial POST. Reconcile the provider before any retry; confirm the application does not blindly duplicate the record.
5. Capture request/response IDs with secrets and personal data removed, mapping decisions, expected-versus-actual results, operator sign-off, and rollback/recovery steps.

## GPS tracker sandbox acceptance

1. Use one vendor/model and authorized test device. Record vendor, firmware, event cadence, device ID mapping, signing method, timestamp semantics and retention approval.
2. Replay signed fixtures for normal movement, ignition-on idle, GPS gap, late event, duplicate event, bad accuracy, device deactivation and reassignment to another active trip.
3. Confirm duplicate events are idempotent, late samples enrich history without moving the latest location backwards, invalid fixes do not create false geofences, and deactivated devices cannot submit data.
4. Confirm tracker history, ETA and route exceptions identify source and freshness. Missing provider data stays unknown and does not interrupt driver updates.
5. Validate retention and restore from backup in staging. Record quota/circuit-breaker behavior and provider outage recovery.

## Sign-off record

For each scenario, record **PASS**, **FAIL**, or **BLOCKED**, with environment, date, tester, evidence reference, issue owner and retest date. A sandbox connection test alone does not pass a data-flow scenario. Mark provider integration live only after authorized credentials, sandbox evidence, callback/reachability checks, reconciliation ownership and customer sign-off are recorded.
