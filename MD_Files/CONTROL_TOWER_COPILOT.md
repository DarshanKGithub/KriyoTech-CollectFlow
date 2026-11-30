# KriyoPay Control Tower Copilot — Implementation Specification

> **Goal:** Add an AI-assisted decision-support layer that prepares work, explains exceptions, proposes next actions, and waits for human approval. Keeps all existing controls, maker-checker, and audit trails intact.

---

## 1. High-Level Architecture

| Layer | Responsibility | Implementation Notes |
|-------|----------------|----------------------|
| **Data Layer** | Tenant-scoped invoices, POs, GRNs, vendors, payments, audit logs, extraction results, matching outcomes | Existing Django models; add read-only analytical views/materialized views for scoring |
| **Copilot Engine** | Stateless, async workers (Celery) that compute scores, generate explanations, detect anomalies, draft notes | New `copilot` Django app; tasks triggered on invoice events (upload, confirm, match, approve) and on schedule (daily planner) |
| **Explanation Service** | Turns structured exception/match data into plain-language “Why is this blocked?” text | Template-based + LLM-assisted (opt-in) for natural phrasing; deterministic fallback always available |
| **API Surface** | `/api/v1/copilot/` endpoints for scores, explanations, proposals, planner, export preview | JWT + `X-Workspace`; read-only for most endpoints; write only for “accept suggestion” actions |
| **UI Components** | Score badges, timeline, blocker drawer, payment-run builder, planner calendar, export preview modal | Next.js components under `Frontend/src/components/copilot/` |
| **Audit & Governance** | Every suggestion logged with model/provider, prompt version, inputs, confidence, reviewer, decision | Extend existing append-only audit log; new `copilot_suggestion` object type |

**AI Boundary (non-negotiable):**
- AI extracts, classifies, summarizes, detects anomalies, suggests matches, drafts explanations.
- AI **never** approves, changes vendor bank details, releases payment, or overwrites a matched result.
- Every suggestion shows confidence, evidence, and **Accept / Reject / Edit**.
- All AI metadata (model, prompt version, inputs, confidence, reviewer, decision) persisted.

---

## 2. Features & Acceptance Criteria

### 2.1 Payment Readiness Score (PRS)
**Endpoint:** `GET /api/v1/copilot/invoices/{id}/readiness-score`
**UI:** Badge on invoice list/row/detail: `Ready (92)` / `Needs Review (58)` / `Blocked (12)`

**Scoring Factors (weights configurable per tenant):**
| Factor | Weight | Data Source |
|--------|--------|-------------|
| Duplicate risk (checksum + near-duplicate + cross-channel) | 20% | `duplicate_checks` |
| 3-way match (PO + GRN line-level, within tolerance) | 25% | `matching` outcome |
| Vendor status (approved, GSTIN verified, bank-detail stability) | 15% | `vendors` + `vendor_trust_profile` |
| Tax arithmetic sanity (GST/TDS calculations, HSN/SAC) | 10% | `compliance` checks |
| Approval state (pending/approved/rejected, maker-checker) | 15% | `approvals` |
| Document completeness (POD, GRN, invoice PDF, extraction confidence) | 15% | `documents` + `extraction` |

**Output Schema:**
```json
{
  "score": 74,
  "band": "NEEDS_REVIEW",
  "factors": [
    {"name": "duplicate_risk", "score": 90, "weight": 0.20, "detail": "No duplicate found"},
    {"name": "three_way_match", "score": 40, "weight": 0.25, "detail": "GRN missing for 2 lines"},
    ...
  ],
  "blockers": ["GRN missing for line 3, 5", "Vendor GSTIN unverified"],
  "next_actions": ["Record GRN for PO-1042 lines 3,5", "Verify vendor GSTIN"],
  "computed_at": "2026-11-29T10:15:00Z",
  "model_version": "prs-v1.2"
}
```

**Acceptance:**
- Score updates within 30s of any relevant event (upload, GRN create, approval, etc.)
- Band thresholds: `READY ≥ 80`, `NEEDS_REVIEW 40–79`, `BLOCKED < 40` (configurable)
- Deterministic calculation (no LLM required); LLM only used for natural-language summary if enabled

---

### 2.2 “Why Is This Blocked?” Explanation
**Endpoint:** `GET /api/v1/copilot/invoices/{id}/blocker-explanation`
**UI:** “Why blocked?” button → drawer with plain-language bullets

**Explanation Templates (deterministic, extensible):**
| Condition | Template |
|-----------|----------|
| Duplicate candidate unresolved | “Duplicate candidate: similar to INV-887 (14 Aug). Resolution required: Same invoice / Different invoice / Needs vendor confirmation.” |
| PO/GRN quantity mismatch | “PO line 3: 100 units. GRN: 85 units. Invoice: 100 units. Difference 15 units exceeds tolerance (0%).” |
| Vendor GSTIN inactive/mismatch | “Vendor GSTIN 29AAAAA0000A1Z5 is inactive per GST portal (checked 2026-11-28) / does not match PAN AAAAA0000A.” |
| Bank details changed recently | “Bank account changed 3 days ago. Dual approval required per policy.” |
| Missing GRN | “GRN not recorded for 12 units on PO-1042 line 3.” |
| Approval pending | “Awaiting approval from Finance Lead (step 2 of 3). Submitted 2 days ago.” |
| Tax arithmetic failure | “GST calculation mismatch: taxable ₹10,000 × 18% = ₹1,800; invoice shows ₹1,750.” |
| Extraction confidence low | “AI extraction confidence 0.42 on invoice number. Manual review recommended.” |

**Acceptance:**
- Every blocked invoice (`score < 80` or explicit blocker) returns ≥1 human-readable reason
- Reasons reference specific IDs (PO, GRN, line numbers, vendor, duplicate invoice)
- No LLM required; works offline. LLM-assisted phrasing opt-in only.

---

### 2.3 Smart Exception Resolver (Grouped Exception View)
**Endpoint:** `GET /api/v1/copilot/exceptions/grouped`
**UI:** Exception queue grouped by root cause with side-by-side comparison

**Grouping Logic:**
1. **Vendor-Level**: Same vendor, similar exception codes
2. **PO-Level**: Same PO, multiple invoices with same mismatch
3. **Pattern-Level**: Same exception code across vendors (e.g., “GRN missing”)
4. **Duplicate Clusters**: Cross-channel duplicate groups

**Side-by-Side Comparison Fields:**
| Field | Source |
|-------|--------|
| PO line qty/rate/tax | `purchase_orders` |
| GRN line qty/date | `grns` |
| Invoice line qty/rate/tax | `invoices` |
| Tolerance configured | `matching_settings` |
| Computed variance | `matching` outcome |

**Acceptance:**
- Groups reduce 50+ individual exceptions to ≤10 reviewable clusters
- Each group shows count, total value, common root cause, and “Resolve all” bulk action (preview → commit)
- Bulk resolve follows existing `bulk-jobs` flow with per-record revalidation

---

### 2.4 Vendor Trust Profile & Risk Flags
**Endpoint:** `GET /api/v1/copilot/vendors/{id}/trust-profile`
**UI:** Vendor card with trust badge, risk flags, scorecard

**Scorecard Metrics (computed daily via scheduled task):**
| Metric | Source | Refresh |
|--------|--------|---------|
| GSTIN verified (GST portal API / offline cache) | `vendors.gstin` + external check | Daily |
| Invoice acceptance rate (approved / submitted) | `invoices` | Daily |
| Duplicate submission rate | `duplicate_checks` | Daily |
| Avg invoice amount & variance | `invoices` | Daily |
| PO coverage (% invoice lines with PO) | `invoices` + `purchase_orders` | Daily |
| GRN mismatch rate | `matching` outcomes | Daily |
| Bank detail change count & recency | `vendors` audit log | Real-time |
| Payment terms compliance (on-time %) | `payments` + `invoices.due_date` | Daily |

**Risk Flags (auto-generated, shown on vendor & invoice):**
- `NEW_VENDOR` (first invoice < 90 days)
- `GSTIN_UNVERIFIED`
- `HIGH_DUPLICATE_RATE` (>10%)
- `FREQUENT_BANK_CHANGES` (>2 in 180 days)
- `GRN_MISMATCH_PATTERN` (>30% lines)
- `PO_COVERAGE_LOW` (<50%)

**Control Integration:**
- Workspace owners configure rules: “NEW_VENDOR → require Owner approval”, “HIGH_DUPLICATE_RATE → block auto-approval”
- Rules exposed as plain English (see §2.8)

**Acceptance:**
- Profile computes for all vendors in <5 min for 10k vendors
- Flags appear on invoice detail and exception queue
- Rule engine uses flags in PRS and approval routing

---

### 2.5 Approval Copilot (Draft Approval Note)
**Endpoint:** `POST /api/v1/copilot/invoices/{id}/draft-approval-note`
**UI:** “Draft note” button on approval step → pre-fills approver comment box

**Note Structure (deterministic template):**
```
Approved by PO-{po_number}, GRN-{grn_number}, within tolerance.
Duplicate check: {No duplicate found / Resolved as different invoice}.
Vendor trust: {Trusted / New / Flagged: <flags>}.
Tax arithmetic: {Pass / Fail: <detail>}.
Amount: ₹{amount} (within auto-approval limit: {Yes/No}).
Recommendation: {Approve / Review required}.
```

**Inputs:** Current invoice version, matching outcome, duplicate resolution, vendor trust, approval rules, compliance checks.

**Acceptance:**
- Generates in <2s
- Approver can edit before submitting
- Logged as `copilot_suggestion` with `type: approval_note`, `confidence: 0.95` (deterministic)

---

### 2.6 Payment Run Builder
**Endpoint:** `POST /api/v1/copilot/payment-runs/preview`
**UI:** “Build Payment Run” wizard → reviewable proposal → export CSV / Tally mapping preview

**Input Filters:**
- Due date range (e.g., “due ≤ 7 days”)
- Vendor(s)
- Approval status (`APPROVED` only)
- Payment readiness band (`READY` only)
- Cash availability ceiling (optional manual input)
- Vendor trust filter (exclude `HIGH_RISK`)

**Output Proposal:**
```json
{
  "proposal_id": "uuid",
  "created_at": "...",
  "filters": {...},
  "lines": [
    {"invoice_id": "...", "vendor": "...", "amount": "12500.00", "due_date": "2026-12-05", "readiness_score": 92}
  ],
  "totals": {"count": 23, "amount": "456789.00"},
  "cash_impact": {"available": "500000.00", "remaining_after": "43211.00"},
  "warnings": ["Vendor V-102 has bank change 2 days ago — dual approval needed"]
}
```

**Commit:** `POST /api/v1/copilot/payment-runs/{id}/commit` → creates `payment_run` record, marks invoices `PAYMENT_SCHEDULED`, audit log.

**Acceptance:**
- Preview updates in <3s for 500 invoices
- Never initiates bank transfer; produces controlled instruction/export
- Integrates with existing `payments` allocation workflow

---

### 2.7 Cash & Due-Date Planner
**Endpoint:** `GET /api/v1/copilot/cash-planner?from=2026-12-01&to=2026-12-31`
**UI:** Calendar/heatmap + list view with “Safe to Schedule” vs “Needs Approval” tags

**Data Points per Day:**
- Total due (approved, payment-ready)
- Total due (pending approval)
- Total due (blocked/exception)
- Vendor concentration (top 5 vendors by amount)
- Cash-in forecast (optional: from AR module / manual input)

**Safe-to-Schedule Criteria:**
- Invoice `READY` (PRS ≥ 80)
- Vendor not `HIGH_RISK`
- No recent bank change
- Within cash ceiling (if configured)

**Acceptance:**
- Loads in <2s for 30-day window
- Drill-down to invoice list per day
- Export CSV for finance review meeting

---

### 2.8 Document Confidence Repair Loop
**Trigger:** Extraction confidence < threshold (default 0.7) on any critical field (invoice number, date, vendor, amount, GSTIN)

**Actions (configurable per workspace):**
1. **Auto-request re-upload**: Notify uploader via in-app notification + email (template)
2. **Vendor portal prompt**: If vendor has portal access, create “Missing field” task in portal
3. **WhatsApp nudge**: If vendor consent + WhatsApp endpoint configured, send reviewed draft (existing flow)

**Tracking:** `extraction_repair` records with `field`, `original_confidence`, `action_taken`, `resolved_at`, `resolved_by`.

**Acceptance:**
- Repair loop initiates within 5 min of extraction completion
- User sees “Low confidence — action needed” badge on invoice
- Manual entry always remains an option

---

### 2.9 Voice / WhatsApp Status Bot
**Endpoint:** `POST /api/v1/copilot/whatsapp/status-query` (internal, called by WhatsApp webhook handler)
**Input:** `vendor_phone`, `query_text` (e.g., “INV-231 status”)
**Output:** Structured reply drafted for Finance review → explicit send (existing `whatsapp/drafts/send`)

**Reply Template:**
```
Invoice INV-231: ₹45,000 • Status: APPROVAL_PENDING (step 2/3, awaiting Finance Lead)
Pending: GRN for PO-1042 line 3 • Duplicate check: Clear
Action needed: Finance Lead approval
```

**Controls:**
- Only responds to consented vendor numbers
- Finance must review & send (no auto-reply)
- Rate-limited: 5 queries/vendor/hour

**Acceptance:**
- Uses existing WhatsApp infra (webhook, consent, drafts, send)
- No payment or approval actions via bot
- Audit log: `copilot_suggestion` type `status_reply`

---

### 2.10 Invoice Health Timeline
**Endpoint:** `GET /api/v1/copilot/invoices/{id}/timeline`
**UI:** Vertical timeline component on invoice detail (replaces status badge)

**Events (chronological, immutable):**
| Step | Event | Actor | Evidence | Outcome |
|------|-------|-------|----------|---------|
| 1 | Received | System | Upload source (email/WhatsApp/portal/manual) | `UPLOADED` |
| 2 | Extracted | AI/Manual | Extraction job ID, confidence per field | `EXTRACTION_COMPLETED` |
| 3 | Duplicate Checked | System | Duplicate check ID, match type, resolution | `DUPLICATE_RESOLVED` |
| 4 | PO Matched | System | Matching job ID, line results | `PO_MATCHED` / `PO_EXCEPTION` |
| 5 | GRN Matched | System | Matching job ID, line results | `GRN_MATCHED` / `GRN_EXCEPTION` |
| 6 | Approved | Approver | Approval step ID, comments, version | `APPROVED` |
| 7 | Payment Ready | System | PRS score, band | `PAYMENT_READY` |
| 8 | Exported | Finance | Export job ID, Tally CSV ref | `EXPORTED` |

**Failed/Blocked Steps:** Show red, with “Why blocked?” link (→ §2.2)

**Acceptance:**
- Timeline renders in <500ms
- Every step links to source record (extraction job, matching job, approval, export)
- Works for all invoices (including pre-Copilot historical data — reconstruct from audit log)

---

### 2.11 Duplicate Shield with Evidence
**Enhancements to existing duplicate detection:**

| Duplicate Type | Detection | Evidence Shown | Resolution Actions |
|----------------|-----------|----------------|---------------------|
| Exact (checksum) | File SHA-256 | Both files side-by-side | `CONFIRM_DUPLICATE` / `NOT_DUPLICATE` |
| Near (vendor+number+amount+date ±2 days) | Fuzzy match | Fields compared in table | Same actions |
| Cross-channel | Ingestion source tracking | Timeline shows: Email 10:00, WhatsApp 10:05, Portal 10:10 | Same actions |
| Payment duplicate | Existing payment/credit note for same vendor+invoice | Payment ref, date, amount | `CONFIRM_DUPLICATE` / `NOT_DUPLICATE` |

**Payment Blocking:** Any unresolved duplicate candidate → invoice `readiness_score` capped at 39 (`BLOCKED`), excluded from Payment Run Builder.

**Acceptance:**
- Cross-channel detection works across email, WhatsApp, portal, manual, API
- Evidence view loads in <1s
- Resolution logged in audit with actor, rationale, timestamp

---

### 2.12 Policy Rules as Plain English
**Endpoint:** `GET/POST /api/v1/copilot/policy-rules`
**UI:** Rule builder with natural-language editor + technical condition preview

**Rule Schema:**
```json
{
  "name": "High-value new vendor approval",
  "description": "Invoices above ₹50,000 from vendors onboarded < 90 days ago require Owner approval.",
  "condition": {
    "all": [
      {"field": "invoice.amount", "operator": ">", "value": 50000},
      {"field": "vendor.days_since_first_invoice", "operator": "<", "value": 90}
    ]
  },
  "actions": [
    {"type": "require_approval", "role": "OWNER"},
    {"type": "block_auto_approval"},
    {"type": "set_readiness_band", "band": "NEEDS_REVIEW"}
  ],
  "enabled": true,
  "created_by": "user_id",
  "created_at": "..."
}
```

**Supported Fields:** Invoice (amount, status, age, extraction_confidence), Vendor (trust_flags, gstin_verified, bank_change_recency), Matching (outcome, blocking_exceptions), Approval (pending_steps, maker_checker), Compliance (tax_pass).

**Actions:** `require_approval(role)`, `block_auto_approval`, `set_readiness_band`, `add_exception(code)`, `notify(user/group)`, `set_priority(level)`.

**Acceptance:**
- Rules evaluate in <50ms per invoice
- UI shows rule in plain English + technical JSON toggle
- Rule changes audited; effective immediately on next invoice event

---

### 2.13 Month-End Close Copilot
**Endpoint:** `GET /api/v1/copilot/month-end-close?period=2026-11`
**UI:** Dedicated `/close` dashboard with checklist

**Close Blocker Categories:**
| Category | Query | Owner | Due |
|----------|-------|-------|-----|
| Invoices pending approval | `status=APPROVAL_PENDING` | Approvers | Period end |
| Invoices missing GRN/PO | `matching.blocking_exceptions: GRN_MISSING, PO_MISSING` | Purchase/Store | Period end |
| Unmatched bank transactions | `bank_reconciliation.status=UNMATCHED` | Finance | Period end + 3d |
| Credit notes awaiting allocation | `credit_notes.status=APPROVED, allocation=null` | Finance | Period end |
| Export readiness by ledger | `exports.status != COMPLETED` | Finance | Period end |
| Vendor balances requiring confirmation | `vendors.balance != 0, last_confirmation > 90d` | Finance | Period end + 5d |

**Checklist Features:**
- Assign owner, set due date, mark complete
- “Close blocker” list sorted by due date
- Progress bar: `X of Y blockers resolved`
- Export close pack (CSV + summary PDF)

**Acceptance:**
- Dashboard loads in <3s
- Blockers auto-refresh on relevant events
- Close pack export includes all blocker details + audit references

---

### 2.14 Tally Export Preview & Diff
**Endpoint:** `POST /api/v1/copilot/exports/tally/preview`
**UI:** Modal before export — shows vouchers, balance check, mappings, skipped records

**Preview Contents:**
| Section | Content |
|---------|---------|
| Vouchers to Create | List: voucher type, date, party, debit/credit ledger, amount, narration |
| Balance Check | Total Debit = Total Credit (highlight mismatch) |
| Ledger Mappings | Vendor → ledger, GST rate → ledger, TDS section → ledger, cost center |
| Skipped Records | Invoices excluded + reason (not approved, blocked, mapping missing) |
| Before/After | Ledger balances before vs after this export (simulated) |

**Diff:** Compare with last export for same period — show new/modified/removed vouchers.

**Acceptance:**
- Preview generates in <5s for 1000 invoices
- Finance can adjust mappings inline (persists to `tally_mappings`)
- Export acknowledgment creates audit record with preview hash

---

## 3. Fleet Module Upgrades (Control Tower Philosophy)

### 3.1 Trip Profitability Predictor
**Endpoint:** `GET /api/v1/copilot/fleet/trips/{id}/profitability-prediction`
**Input:** Route, truck, fuel baseline, tolls, driver pay policy, historical variance
**Output:** Expected margin ± confidence interval, key risk factors (fuel variance, toll changes, driver overtime)

### 3.2 Fuel Anomaly Detector
**Scheduled Task:** Daily scan of `trip_expense_lines` (category=fuel)
**Flags:**
- Consumption (L/km) > 2σ from truck historical mean
- Repeated fueling at same station within 24h (possible card misuse)
- Fuel expense > expected for distance (using toll/GPS distance if available)
- Missing receipt for fuel > ₹5,000 (configurable)

**Output:** `fleet_follow_ups` auto-created with category `FUEL_ANOMALY`, evidence attached.

### 3.3 Proof-of-Completion Score
**Components:** POD uploaded (0.3), GPS/milestone coverage (0.25), Customer confirmation (0.25), Delivery time vs SLA (0.2)
**Score:** 0–100 → `COMPLETE` / `PARTIAL` / `INCOMPLETE`
**Used in:** Trip profitability, driver settlement, customer billing trigger.

### 3.4 Driver Settlement Copilot
**Endpoint:** `POST /api/v1/copilot/fleet/drivers/{id}/settlement-preview?period=2026-11`
**Calculates:** Earnings (per policy), advances, deductions (with reasons), missing receipts, net payable
**Output:** Line-by-line settlement proposal for review → `driver_settlements` draft.

### 3.5 Maintenance Trigger
**Signals:** Odometer approaching service interval, repeated repair codes, tyre/permit/insurance expiry (from `fleet_compliance`), repair cost > 2σ
**Output:** `fleet_follow_ups` category `MAINTENANCE_DUE` with truck, due item, estimated cost.

### 3.6 Trip Exception Inbox
**Unified Queue:** Missing POD, fuel variance, repair approval, overdue advance, delayed milestone, incomplete trip
**Grouping:** By truck, driver, or exception type
**Bulk Actions:** Assign, request evidence, waive (with reason) — uses existing `bulk-jobs` flow.

---

## 4. Technical Implementation Plan

### 4.1 New Django App: `copilot`
```
backend/
├── copilot/
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py           # CopilotSuggestion, PolicyRule, VendorTrustProfile, ExtractionRepair, PaymentRunProposal, CloseBlocker, FleetPrediction
│   ├── tasks.py            # Celery tasks: compute_prs, generate_explanation, compute_vendor_trust, month_end_close_scan, fuel_anomaly_scan, maintenance_scan
│   ├── services/
│   │   ├── __init__.py
│   │   ├── scoring.py      # PaymentReadinessScorer
│   │   ├── explanation.py  # BlockerExplainer (template + optional LLM)
│   │   ├── vendor_trust.py # VendorTrustCalculator
│   │   ├── payment_run.py  # PaymentRunBuilder
│   │   ├── planner.py      # CashPlanner
│   │   ├── timeline.py     # InvoiceTimelineBuilder
│   │   ├── duplicate.py    # DuplicateShield
│   │   ├── policy.py       # PolicyRuleEngine
│   │   ├── close.py        # MonthEndCloseScanner
│   │   ├── tally_preview.py# TallyExportPreview
│   │   └── fleet.py        # FleetCopilot (profitability, fuel, POD, settlement, maintenance)
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   ├── management/
│   │   └── commands/
│   │       ├── compute_vendor_trust.py
│   │       ├── month_end_close_scan.py
│   │       ├── fuel_anomaly_scan.py
│   │       └── maintenance_scan.py
│   └── tests/
```

### 4.2 Database Migrations
- `CopilotSuggestion`: id, tenant, object_type, object_id, suggestion_type, input_hash, model_provider, model_version, prompt_version, confidence, payload, status (PENDING/ACCEPTED/REJECTED/EDITED), reviewer, reviewed_at, created_at
- `PolicyRule`: id, tenant, name, description, condition_json, actions_json, enabled, created_by, created_at, updated_at
- `VendorTrustProfile`: id, tenant, vendor, score, flags_json, metrics_json, computed_at, next_compute_at
- `PaymentRunProposal`: id, tenant, filters_json, lines_json, totals_json, cash_impact_json, warnings_json, status (PREVIEW/COMMITTED/EXPIRED), created_by, created_at
- `CloseBlocker`: id, tenant, period, category, count, total_amount, owner, due_date, status (OPEN/IN_PROGRESS/RESOLVED), created_at, resolved_at
- `ExtractionRepair`: id, tenant, invoice, field, original_confidence, action, resolved_at, resolved_by
- Fleet predictions: extend existing fleet models with `copilot_prediction_json` field or separate tables.

### 4.3 Celery Task Triggers
| Event | Task | Schedule |
|-------|------|----------|
| Invoice uploaded/confirmed/matched/approved | `compute_prs` | Async (priority) |
| Invoice blocked/exception created | `generate_explanation` | Async |
| Daily 02:00 | `compute_vendor_trust` | Scheduled |
| Daily 03:00 | `month_end_close_scan` (if near period end) | Scheduled |
| Daily 04:00 | `fuel_anomaly_scan` | Scheduled |
| Daily 04:30 | `maintenance_scan` | Scheduled |
| On-demand (API) | `build_payment_run_preview`, `generate_tally_preview`, `predict_trip_profitability` | Async |

### 4.4 API Routes (all under `/api/v1/copilot/`)
```
GET  /invoices/{id}/readiness-score
GET  /invoices/{id}/blocker-explanation
GET  /invoices/{id}/timeline
POST /invoices/{id}/draft-approval-note
GET  /exceptions/grouped
GET  /vendors/{id}/trust-profile
POST /payment-runs/preview
POST /payment-runs/{id}/commit
GET  /cash-planner
GET  /month-end-close
POST /exports/tally/preview
GET  /policy-rules
POST /policy-rules
PATCH /policy-rules/{id}
GET  /fleet/trips/{id}/profitability-prediction
GET  /fleet/trips/{id}/pod-score
POST /fleet/drivers/{id}/settlement-preview
GET  /whatsapp/status-query (internal)
```

### 4.5 Frontend Components
```
Frontend/src/components/copilot/
├── ReadinessScoreBadge.tsx
├── BlockerExplanationDrawer.tsx
├── InvoiceTimeline.tsx
├── ExceptionGroupView.tsx
├── VendorTrustCard.tsx
├── PaymentRunBuilder.tsx
├── CashPlannerCalendar.tsx
├── MonthEndCloseDashboard.tsx
├── TallyExportPreviewModal.tsx
├── PolicyRuleBuilder.tsx
├── ApprovalNoteDrafter.tsx
└── fleet/
    ├── ProfitabilityPredictor.tsx
    ├── FuelAnomalyCard.tsx
    ├── PODScoreBadge.tsx
    ├── SettlementPreview.tsx
    └── MaintenanceTriggerCard.tsx
```

---

## 5. Build Order & Milestones

| Phase | Features | Target | Dependencies |
|-------|----------|--------|--------------|
| **1. Foundation** | PRS + Blocker Explanation + Invoice Timeline + Duplicate Shield | Week 1-2 | Existing matching, duplicate, audit models |
| **2. Vendor Intelligence** | Vendor Trust Profile + Risk Flags + Policy Rules Engine | Week 3 | Vendor, invoice, matching data; scheduled tasks |
| **3. Approval & Payment Ops** | Approval Copilot + Payment Run Builder + Cash Planner | Week 4 | PRS, approval workflow, payments model |
| **4. Close & Export** | Month-End Close Copilot + Tally Export Preview | Week 5 | Export pipeline, tally mappings, bank reconciliation |
| **5. Document Quality** | Confidence Repair Loop + WhatsApp Status Bot | Week 6 | Extraction pipeline, WhatsApp infra, notifications |
| **6. Fleet Upgrades** | Profitability Predictor, Fuel Anomaly, POD Score, Settlement Copilot, Maintenance Trigger, Trip Exception Inbox | Week 7-8 | Fleet models, expense/revenue data, follow-ups |

**Total Estimated:** 8 weeks (2 developers) for full spec.

---

## 6. Configuration & Feature Flags

All Copilot features behind tenant-scoped feature flags (extend existing entitlement system):

| Flag | Default | Description |
|------|---------|-------------|
| `copilot.prs` | `true` | Payment Readiness Score |
| `copilot.blocker_explanation` | `true` | Why Blocked explanations |
| `copilot.vendor_trust` | `true` | Vendor Trust Profile |
| `copilot.approval_copilot` | `true` | Draft approval notes |
| `copilot.payment_run_builder` | `true` | Payment Run Builder |
| `copilot.cash_planner` | `true` | Cash & Due-Date Planner |
| `copilot.close_copilot` | `true` | Month-End Close Copilot |
| `copilot.tally_preview` | `true` | Tally Export Preview |
| `copilot.policy_rules` | `true` | Plain-English Policy Rules |
| `copilot.repair_loop` | `false` | Extraction Confidence Repair (opt-in) |
| `copilot.whatsapp_bot` | `false` | WhatsApp Status Bot (requires WhatsApp config) |
| `copilot.fleet_upgrades` | `false` | Fleet Copilot features (opt-in per fleet workspace) |

LLM-assisted phrasing (blocker explanation, approval note) controlled by:
- `ai_review.provider` ∈ {`none`, `nvidia`} (existing)
- `copilot.llm_phrasing` ∈ {`true`, `false`} (default `false`)

---

## 7. Testing & Acceptance

### 7.1 Unit Tests (per service)
- `PaymentReadinessScorer`: 20+ cases covering factor weights, band thresholds, blocker generation
- `BlockerExplainer`: Template coverage for all exception codes + LLM phrasing parity
- `VendorTrustCalculator`: Metric computation, flag thresholds, refresh idempotency
- `PolicyRuleEngine`: Condition evaluation, action application, priority ordering
- `PaymentRunBuilder`: Filter combinations, cash ceiling, warning generation
- `CashPlanner`: Date range, categorization, safe-to-schedule logic
- `MonthEndCloseScanner`: Blocker category queries, owner assignment
- `TallyExportPreview`: Voucher generation, balance check, mapping application, diff logic
- `DuplicateShield`: Four duplicate types, evidence generation, payment blocking
- `FleetCopilot`: Profitability prediction, fuel anomaly thresholds, POD score components

### 7.2 Integration Tests
- Full invoice lifecycle: upload → extract → match → exception → approve → PRS updates at each step
- Payment run: preview → commit → invoices marked `PAYMENT_SCHEDULED` → allocation workflow
- Month-end close: blockers appear/resolve → close pack export
- Vendor trust: daily compute → flags appear on invoice → policy rule uses flag → approval routing changes
- Fleet: trip created → predictor runs → fuel anomaly detected → follow-up created → settlement preview matches ledger

### 7.3 E2E Tests (Playwright)
- Owner creates policy rule in plain English → invoice triggers rule → approval requires Owner
- Finance builds payment run → reviews warnings → commits → exports Tally preview → verifies balance
- Vendor queries WhatsApp status → Finance reviews draft → sends → vendor receives reply
- Month-end close: Finance resolves blockers → marks complete → exports close pack

### 7.4 Performance Benchmarks
| Operation | Target |
|-----------|--------|
| PRS compute (single invoice) | < 200ms |
| Blocker explanation | < 100ms |
| Payment run preview (500 invoices) | < 3s |
| Vendor trust daily compute (10k vendors) | < 5 min |
| Tally preview (1000 invoices) | < 5s |
| Timeline render (50 events) | < 500ms |

---

## 8. Audit & Compliance

Every Copilot action logged to existing audit log with:
- `object_type`: `copilot_suggestion`
- `action`: `generated` | `accepted` | `rejected` | `edited`
- `payload`: { `suggestion_type`, `model_provider`, `model_version`, `prompt_version`, `confidence`, `input_hash`, `output_summary` }
- `actor`: user (for accept/reject/edit) or `system` (for generated)
- `timestamp`

**Retention:** Same as financial audit logs (7 years minimum).

**No PII in LLM prompts:** Only structured metadata (amounts, dates, IDs, codes) sent to LLM; no vendor names, invoice PDFs, or raw text.

---

## 9. Rollout Strategy

1. **Internal Dogfood**: Enable all flags for KriyoTech internal workspace; process 500 real invoices
2. **Design Partner**: 2-3 transport + AP customers; weekly feedback; tune weights, templates, thresholds
3. **Phased GA**: Enable flags per workspace on request; default ON for PRS, Blocker Explanation, Timeline
4. **Documentation**: Update `UX.md`, `OPERATIONS.md`, `API_SPEC.md` with new endpoints/components
5. **Training**: Short video + cheat sheet for “Why blocked?”, Payment Run, Close Copilot

---

## 10. Success Metrics (Post-Launch)

| Metric | Baseline | Target (6 mo) |
|--------|----------|---------------|
| Avg invoice review time | 8 min | ≤ 3 min |
| % invoices auto-matched (no exception) | 55% | ≥ 75% |
| Duplicate candidates resolved < 24h | 40% | ≥ 85% |
| Approval cycle time (submit → approve) | 48h | ≤ 12h |
| Month-end close blockers | 25 avg | ≤ 5 |
| Payment run prep time | 2h | ≤ 15 min |
| Vendor trust profile coverage | 0% | 100% active vendors |
| Fleet trip profitability predicted | N/A | 90% trips |

---

## 11. Open Decisions (Resolve Before Phase 1)

1. **PRS Weight Configuration**: Per-tenant UI or global defaults with override?
2. **LLM Provider for Phrasing**: OpenAI vs Gemini vs both; cost/latency trade-off
3. **Vendor GSTIN Verification**: Real-time API (cost, rate limits) vs daily batch vs manual
4. **Cash Planner AR Integration**: Build minimal AR forecast or rely on manual input?
5. **Fleet GPS/Toll Integration**: Required for Fuel Anomaly + POD Score accuracy?
6. **Policy Rule Conflict Resolution**: Multiple matching rules — highest priority wins? Merge actions?
7. **Tally Preview Mapping UI**: Inline editor in modal or separate `/mappings` page?

---

**Document Status:** v1.0 — Ready for implementation planning.  
**Next Step:** Create GitHub issues per phase, assign owners, set up `copilot` app scaffold.

---

*KriyoPay Control Tower Copilot — Making every rupee payable visible, explainable, controlled, and ready for human-approved payment.*