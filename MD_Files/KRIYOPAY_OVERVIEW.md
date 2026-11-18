# KriyoPay by KriyoTech

![KriyoTech logo](../Frontend/public/kriyotech-logistics-wordmark.png)

> **Bring invoices, approvals, and payment records under control.**

KriyoPay is a finance operations platform from **KriyoTech** for Indian businesses. It helps teams collect supplier invoices, check them against purchasing and receipt records, resolve discrepancies, record approvals, and prepare accounting exports—with a connected set of transport and fleet workflows for logistics operators.

## The problem we solve

Many growing businesses manage invoices, purchase orders, delivery receipts, approvals, and payment records across email, spreadsheets, paper, and separate systems. That makes it harder to spot duplicate bills, price or quantity differences, missing approvals, and overdue work before an invoice is ready for payment.

Transport operators face a related visibility problem: order, trip, delivery, driver-cost, customer-billing, and collection information can be scattered across teams and records. KriyoPay brings these workflows into a shared, permission-controlled workspace and keeps important decisions and evidence traceable.

## Who KriyoPay is for

- **Small and mid-sized Indian businesses** that need a reliable accounts-payable process without replacing their accounting system.
- **Finance and accounts teams** handling supplier invoices, approvals, payment allocation, reconciliation, and month-end review.
- **Purchase and procurement teams** managing suppliers, purchase orders, and price or quantity exceptions.
- **Stores and receiving teams** recording goods receipts and resolving receipt discrepancies.
- **Business owners, approvers, and auditors** who need clear controls, accountability, and a view of outstanding work.
- **Transport and fleet businesses** coordinating customer orders, dispatch, trips, proof of delivery, driver costs, customer invoices, and collections.

## What KriyoPay does

### Invoice-to-payment controls

- Accept invoice records through upload and manual entry, with supported email, Gmail, WhatsApp, vendor portal, and API workflows depending on configuration.
- Extract invoice information with an optional AI provider, show confidence for review, and allow people to correct the result. AI suggestions do not approve or pay an invoice.
- Detect duplicate candidates and route uncertain or incomplete records for review.
- Match invoices against purchase orders and goods-received notes using configured supplier, item, quantity, rate, tax, and tolerance rules.
- Surface mismatches in an exception queue with supporting invoice, PO, and receipt evidence.
- Route eligible invoices through configurable approvals, including maker-checker controls and an auditable decision history.
- Track payment allocations and outstanding balances. KriyoPay records payment information; it does not itself transfer funds to suppliers.

### Procurement and supplier workflows

- Maintain supplier records and import or create purchase orders and goods receipts.
- Support multi-line and revised purchase orders, partial goods receipts, and configurable over-receipt limits.
- Give suppliers a portal workflow for invoice submission, status visibility, questions, and replies where enabled.
- Keep supplier follow-ups and related actions visible to the finance team.

### Reconciliation, reporting, and accounting

- Review bank-statement reconciliation candidates from supported CSV and XLSX files; users confirm the matches.
- Review invoice tax arithmetic and supporting data as operational checks. These checks are not government GST verification or statutory filing.
- Produce reviewed Tally-ready CSV exports and support accounting integration workflows for TallyPrime, Dynamics 365 Finance, ERPNext, and Zoho Books, subject to customer configuration and provider-specific readiness.
- Provide operational reports, month-end review aids, and audit history for important actions.

### Transport and fleet operations

For transport workspaces, KriyoPay also supports workflows such as customer and transport orders, dispatch and trip milestones, lorry receipts, delivery proof, fleet records, trip costs, driver pay and advances, customer invoices, collections, and operational reports. Availability of specific tracking, integrations, or automation depends on setup and the maturity of that workflow.

### Workspace administration

- Keep company workspaces and their business records separated, with role-based access for finance, purchase, stores, approvers, owners, and auditors.
- Support company onboarding, subscriptions, feature entitlements, and internal administration through a separate staff control plane.
- Record significant workflow and administration actions for accountability.

## How it works

1. **Capture** supplier invoices and supporting purchasing or receipt records.
2. **Review** invoice details, including any optional AI-extracted fields.
3. **Match** the invoice against the purchase order and goods receipt.
4. **Resolve** exceptions with the responsible finance, purchase, or stores user.
5. **Approve** the reviewed invoice through the configured approval process.
6. **Record and export** payment allocations and accounting data for downstream finance operations.

The workflow helps teams make better-supported decisions. It does not independently move money or replace the customer’s accountant, bank, or ERP.

## The value for teams

- **Fewer surprises before payment:** mismatches and duplicate candidates are visible for review.
- **Clear ownership:** exceptions and approvals have a defined workflow and history.
- **Evidence alongside decisions:** invoice, PO, receipt, and review information stay connected.
- **Less re-keying:** reviewed records can flow into accounting exports and configured integrations.
- **One operational view:** finance teams and, where applicable, transport teams can follow work in a shared workspace.

## Product boundaries

KriyoPay is a control and workflow layer around business records, not a replacement ERP, bank, or statutory tax service. AI extraction is assistive and reviewable. Bank reconciliation requires user confirmation. Accounting connections require customer credentials, mappings, and verification in the relevant environment. Capabilities vary by workspace configuration and integration readiness.

## In-depth product analysis

### Product position

KriyoPay sits between a company's operational evidence and its accounting or payment process. It gives finance and operations a place to gather source records, apply repeatable checks, assign unresolved work, collect decisions, and prepare reviewed outputs. The product is designed to complement an ERP or accounting package rather than replace the accounting ledger, bank, procurement organization, or statutory filing process.

Its central product idea is **evidence-backed workflow**: an invoice should move forward because its source information has been checked, its exceptions have been addressed, and the right person has approved it. Automation can reduce repetitive data entry and checking, while permission checks and human decisions govern financially meaningful steps.

### Users, responsibilities, and product value

| User | Typical work in KriyoPay | Value they need |
|---|---|---|
| Owner / workspace administrator | Manage users, roles, settings, and workspace configuration | Oversight, controlled access, and a clear view of operational exposure |
| Finance / accounts payable | Review invoices, matching results, exceptions, approvals, payment allocations, reconciliation, and exports | Fewer manual checks, reliable payable status, and supportable accounting handoff |
| Purchase | Maintain supplier and PO data; investigate rate, supplier, and order differences | Early visibility when a bill does not reflect agreed purchasing terms |
| Stores / receiving | Record receipts and investigate quantity, quality, or service acceptance issues | A practical way to connect what arrived with what was ordered and billed |
| Approver | Review submitted invoice versions and make recorded decisions | Context and evidence at decision time, with separation from the invoice creator where policy requires it |
| Auditor / read-only reviewer | Inspect permitted records, decisions, and audit history | Traceability without permission to change the underlying workflow |
| Fleet operations and transport finance | Coordinate customer orders, dispatch, trips, proof, driver costs, billing, and collections | Shared operational records from freight execution through commercial follow-up |
| KriyoTech internal staff | Onboard companies and administer plans, access, and platform operations | A separate, audited control plane for customer lifecycle management |

Role names and available actions are enforced in the application. Specific capabilities can also depend on workspace feature entitlements and configuration.

### Detailed accounts-payable lifecycle

1. **Build the reference data.** The workspace maintains suppliers and purchasing records. Purchase orders may be created or imported with line details; receiving teams record goods receipts, including partial deliveries where applicable.
2. **Capture an invoice.** Finance can upload a document or enter an invoice manually. Depending on workspace setup, an invoice may also arrive through inbound email, Gmail sync, WhatsApp, a supplier portal, or an API. Each channel has its own configuration and operational prerequisites.
3. **Extract and verify fields.** If an AI extraction provider and background worker are configured, the system can suggest invoice headers and line items. People review the extracted values against the source document and correct them. Manual entry remains available if extraction is unavailable or uncertain.
4. **Check duplicates.** Repeated document files and invoice-level similarities can be flagged. A duplicate candidate stays in review until an authorized user records the decision; it is not silently cleared to reach payment readiness.
5. **Run matching.** Deterministic rules compare supplier, PO, receipt, line quantities, rates, taxes, and configured tolerances. A complete match is required for a clean matched outcome. Missing evidence or out-of-policy values create visible exceptions.
6. **Resolve exceptions.** The work is assigned to the appropriate function—often Finance, Purchase, or Stores. Reviewers can add resolution notes; any permitted override needs a reason and is recorded. SLA escalation exists, but some escalation actions are operator- or user-triggered and depend on scheduled jobs for automation.
7. **Submit for approval.** Eligible invoice versions enter the configured approval chain. The system records which version was submitted and who acted. Maker-checker rules can prevent the creator from approving their own invoice. Rejected invoices return for correction and resubmission.
8. **Prepare payment and accounting records.** Once approved and otherwise eligible, invoice data can become payment-ready. Finance records payment allocations and can reconcile imported bank evidence. The application does not initiate supplier bank transfers.
9. **Export and retain history.** Finance reviews mappings and a balanced export before handing data to accounting software. The export and important state transitions remain auditable.

### Matching and exception model

The matching engine is intended to make policy checks consistent and explainable. It compares an invoice with purchasing and receiving evidence, applies workspace tolerances, and exposes the reason a record cannot proceed. Typical issues include an unknown or unapproved supplier, a missing PO or receipt, a price or quantity variance, a tax arithmetic issue, duplicate risk, or a service acceptance requirement that has not been met.

This gives a company a controlled work queue instead of relying on an inbox or spreadsheet to remember why a bill is on hold. Matching does not establish that a transaction is legitimate by itself; it tests recorded data against configured rules. Users remain responsible for validating the source documents, reference data, and any exception decision.

### Approval, payment, and audit controls

- Approval workflows can contain multiple steps, criteria, delegation windows, and recorded outcomes, subject to workspace configuration.
- Maker-checker controls separate invoice preparation from approval where policy requires it.
- Guarded auto-approval is opt-in and policy-bound; it is not driven by AI confidence. Eligibility depends on configured safeguards such as supplier status, duplicate state, match outcome, tax checks, and amount limits.
- Payment allocations represent recorded payment against an invoice balance. They preserve financial history and do not send money.
- Credit/debit note workflows connect adjustments to their source invoice or receipt and can require review.
- Audit history supports accountability for material state changes, approvals, overrides, and administrative actions.

These controls reduce process risk when configured and operated correctly. They do not replace segregation-of-duties design, access reviews, accounting review, or company financial policies.

### Transport and fleet workflow analysis

The fleet capability extends the product's record-and-control approach into transport operations. A customer order can be connected to dispatch planning, a vehicle and driver assignment, trip milestones, delivery evidence, reviewed trip costs, customer billing, and collection follow-up. Related workflows include lorry receipts, dock appointments, fuel and maintenance records, driver pay policies, salary settlements, and advances.

The operational benefit is continuity: teams can relate freight execution to the financial result instead of reconstructing it from separate trip sheets and ledgers. The extent of live GPS, geofence, provider, or driver-facing functionality depends on configured devices, providers, permissions, and deployment. Fleet features should be understood as product workflows with varying integration readiness, not as a guarantee of universal real-time tracking or a substitute for a dedicated transport ERP in every operation.

### Integrations and data handoff

| Integration area | What the product supports | What the customer or implementer must validate |
|---|---|---|
| TallyPrime | Reviewed CSV exports and integration workflows, including accounting voucher XML capabilities | Company and ledger setup, endpoint access, mappings, and accountant review in a test company; not every inventory operation is supported |
| Dynamics 365 Finance | Configurable connection, import review, mapping, export preparation, and supported outbound operations | Legal entity, metadata, dimensions, tax and journal mappings, permissions, and sandbox behavior |
| ERPNext | Reviewed imports and supported outbound documents, with draft handling for relevant records | Company, item, account, tax, supplier, receipt-line, and integration-user configuration |
| Zoho Books / Zoho Inventory | Reviewed accounting imports and exports, with a separate Inventory connection for receipt workflows | OAuth scopes, organization IDs, accounts, tax setup, and purchase-order line mappings |
| Gmail, inbound email, WhatsApp, vendor portal, API | Configurable invoice intake routes and related review workflows | Provider credentials, callbacks, consent, entitlement, endpoint setup, and operational monitoring |
| Bank statements | CSV/XLSX import and candidate matching | Correct statement format and human confirmation; matching behavior is limited to supported evidence and rules |
| AI extraction | Optional provider-assisted suggestions | Provider credentials, consent/settings, worker availability, and human verification of extracted values |

ERP connections provide a framework for staging, review, mappings, synchronization history, and supported exports. They are **not certified for every customer configuration**. Credentials and setup vary by provider. Imported records do not automatically receive local approval, and uncertain outbound financial writes require reconciliation rather than blind retry.

### Platform and operating model

The repository implements a Next.js and TypeScript web application with a Django REST backend, PostgreSQL for business records, and Redis/Celery for background work. This supports asynchronous extraction and integration tasks while keeping the web interface focused on review and operations. Tenant and role boundaries scope access to company data; the internal staff administration area is separate from customer workspace permissions.

Successful operation depends on more than application code. Production deployments need correctly configured secrets, database and private file storage, HTTPS, background workers and scheduled jobs, backups, monitoring, provider credentials, and a tested recovery process. If a worker or scheduler is unavailable, some queued, retry, polling, or escalation workflows may be delayed. The operations guide should be used when deploying and supporting a live workspace.

### Current limitations and readiness considerations

- **AI is assistive.** Extraction can fail, be incomplete, or misread a document. A person must review extracted values; AI does not approve invoices or initiate payments.
- **No supplier bank transfer.** KriyoPay records payable and payment information but does not execute a bank disbursement.
- **Reconciliation requires sign-off.** Bank-statement imports produce candidate evidence; users confirm matches. Supported file formats and matching behavior are bounded.
- **Tax checks are operational.** Arithmetic and field checks do not verify government registrations, file returns, or certify statutory compliance.
- **Integrations need customer validation.** Provider metadata, tax treatment, IDs, ledgers, permissions, company configuration, and network access must be checked in the customer's environment. Two-way integration does not mean silent synchronization of every change.
- **Automation depends on infrastructure.** Email polling, extraction, webhook delivery, retry, and escalation behavior may require workers, schedulers, provider configuration, or manual operator action.
- **Feature availability varies.** Subscription entitlements, workspace configuration, provider setup, and unfinished items affect what a company can use. Internal administration is distinct from customer-facing business workflows.
- **Branch-level controls have limits.** Branch directories and assignments exist, but branch filtering for some business records is still in progress; confirm scope before relying on branches as a complete data-separation boundary.
- **Fleet integrations vary.** Tracking and external logistics connectivity depend on provider and device setup and should be validated for the target operation.

### Outcomes to measure

KriyoPay's impact should be measured with the customer's baseline and operating volume rather than generic savings claims. Useful measures include:

- Time from invoice receipt to completed review and approval.
- Share of invoices matched without a manual exception, and the reasons for exceptions.
- Duplicate candidates identified and the time required to resolve them.
- Approval aging and invoices waiting on each team.
- Rework caused by missing or incorrect supplier, PO, receipt, or ledger data.
- Time to prepare and validate accounting exports or period-end evidence.
- For fleet teams: trip completion with delivery proof, time from completed trip to customer billing, outstanding collections, and completeness of trip cost records.

These are measurement suggestions, not promised performance results. Baselines, definitions, and data quality should be agreed before comparing periods.

### Recommended customer rollout

1. Select one entity, finance team, and invoice category for a controlled pilot.
2. Clean supplier, PO, receipt, approval, and accounting mapping data before importing live volume.
3. Configure roles, tolerances, approval limits, duplicate handling, and escalation ownership with the customer's process owners.
4. Validate document intake and extraction on representative invoices; keep human review enabled.
5. Reconcile a sample of matching outcomes and exceptions with Finance, Purchase, and Stores.
6. Test exports and ERP connections in a non-production company or sandbox, then have the customer's accountant approve mappings.
7. Train users on exception ownership and payment-record boundaries; run a parallel period if business risk warrants it.
8. Monitor queue health, integration failures, data quality, and agreed outcome measures before expanding to more teams or fleet workflows.

## Summary

KriyoPay helps Indian businesses connect invoice intake, purchasing and receiving evidence, exception handling, approvals, payment records, and accounting handoff. For transport operators, it also connects freight execution with trip evidence and commercial workflows. Its strongest fit is a business that wants clearer controls and shared workflow visibility while continuing to use its accounting system and human financial review. The product's effectiveness depends on clean source data, deliberate policy setup, user adoption, reliable operations, and customer-specific integration validation.

---

**KriyoPay**  ·  A KriyoTech product  ·  Built for clearer business finance operations
