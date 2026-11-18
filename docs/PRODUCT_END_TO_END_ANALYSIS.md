# End-to-End Product Analysis: KriyoPay (KriyoTech-CollectFlow)

**Date of Analysis:** 11 November 2026  
**Repository:** `DarshanKGithub/KriyoTech-CollectFlow`  
**Stack:** Next.js 14 App Router, TypeScript, Tailwind CSS, MUI v9, Python 3.12, Django 5, DRF, PostgreSQL 18, Redis 7, Celery.

---

## 1. Executive Summary & Value Proposition

**KriyoPay** (codenamed `KriyoTech-CollectFlow`) is a cloud-native B2B SaaS platform engineered specifically for **Indian SMEs, manufacturers, distributors, and logistics/fleet operators**. 

The platform bridges two traditionally disconnected operational worlds into a unified operational command center:
1. **Accounts Payable (AP) Control Tower:** An intelligent, audit-grade invoice-to-payment automation engine that ingests supplier invoices from multiple channels, extracts line-item data using AI OCR, performs deterministic 3-way matching against Purchase Orders (POs) and Goods Received Notes (GRNs), manages exceptions/approvals with maker-checker controls, and exports clean, balanced journal entries to Tally Prime and enterprise ERPs.
2. **Transport & Fleet Management ERP:** A full-lifecycle logistics operations suite handling customer freight orders, lorry receipts (LR), automated dispatch planning, real-time GPS tracking and geofencing, trip lifecycle execution with proof of delivery (POD), driver payroll/advances, and customer freight billing.
3. **Internal Admin Control Plane (`/admin-console`):** A dedicated, multi-tenant subscription and commercial governance plane for platform staff to manage customer workspaces, tiered billing plans, feature entitlements, Razorpay payments, and immutable audit logs.

```mermaid
graph TB
    subgraph INTAKE["Multi-Channel Intake"]
        Upload[Direct PDF/Image Upload]
        Email[Tenant Inbound Email]
        Gmail[Gmail OAuth2 Sync]
        WA[Meta WhatsApp Inbound]
        VPortal[Vendor Portal]
        API[External REST API]
    end

    subgraph CORE_AP["AP Control Tower (InvoiceFlow / Procure / Reconcile)"]
        OCR["AI Extraction (Gemini / OpenAI)"]
        Dedup["Checksum & Fuzzy Deduplication"]
        Match["Deterministic 3-Way Matching Engine"]
        Exceptions["Exception Routing & SLA Escalation"]
        Approvals["Multi-Tier Approval & Maker-Checker"]
        TaxAudit["GST & Line-level Tax Verification"]
        BankRec["Bank Statement Reconciliation"]
    end

    subgraph FLEET_ERP["Transport & Fleet ERP (Logistics)"]
        Orders["Customer CRM & Transport Orders"]
        LR["Lorry Receipt (LR) Management"]
        Dispatch["Dispatch Planner & Dock Appointments"]
        Trips["Trip Execution & Driver Mobile Flow"]
        GPS["GPS Tracking & Geofence Engine"]
        POD["Proof of Delivery (POD)"]
        FleetFinance["Driver Pay, Advances & Customer Invoices"]
    end

    subgraph ACCOUNTING["ERP & Financial Output"]
        Tally[Tally Prime CSV & XML]
        ERPs[Dynamics 365 / ERPNext / Zoho Books]
        Razorpay[Razorpay Subscription Billing]
    end

    subgraph CONTROL["Internal Admin Plane (/admin-console)"]
        Staff[Staff RBAC & MFA]
        TenantMgmt[Company Onboarding & Entitlements]
        Billing[Plans, Features & Payment Audit]
    end

    INTAKE --> OCR --> Dedup --> Match
    Match --> Exceptions --> Approvals --> TaxAudit
    TaxAudit --> Tally & ERPs
    BankRec --> ERPs

    Orders --> LR --> Dispatch --> Trips --> GPS --> POD --> FleetFinance
    FleetFinance --> Tally & ERPs

    CONTROL -.->|Governance & Entitlements| CORE_AP
    CONTROL -.->|Governance & Entitlements| FLEET_ERP
```

---

## 2. High-Level Architecture & Technology Stack

The platform is structured as a decoupled full-stack architecture adhering to strict multi-tenant isolation and domain-driven backend modules:

```text
├── Frontend/                 # Next.js 14 App Router, TypeScript, Tailwind CSS, MUI v9
│   ├── src/app/              # Route handlers, tenant pages, admin console, vendor & customer portals
│   ├── src/components/       # Reusable UI widgets, visual overview dashboards, data grids, dialogs
│   └── src/lib/              # API fetch client, session management, RBAC navigation guards
│
├── backend/                  # Python 3.12, Django 5.x, Django REST Framework
│   ├── accounts/             # Custom User, Membership, BranchMembership, Invitations
│   ├── admin_console/        # Internal control plane, MFA, Plans, Subscriptions, Razorpay billing
│   ├── approvals/            # ApprovalRule, ApprovalStep, Delegation, AutoApprovalRule
│   ├── audit/                # Immutable append-only audit trail
│   ├── communications/       # WhatsApp Cloud API integration, message drafts, consent tracking
│   ├── documents/            # File storage, SHA-256 deduplication, signed document downloads
│   ├── erp/                  # Adapters for Dynamics 365, ERPNext, Zoho Books, TallyPrime XML
│   ├── exceptions_app/       # InvoiceException, ExceptionSLA, Escalation workflows
│   ├── exports_app/          # Tally ledger mapping, CSV & XML export generators
│   ├── fleet/                # Fleet assets, orders, trips, LRs, geofences, fuel, maintenance, driver pay
│   ├── inbound_email/        # Tokenized inbound email parser and webhook receiver
│   ├── invoices/             # Invoice domain, extraction results, line-item GST, custom fields
│   ├── matching/             # 3-way matching rules engine and tolerance evaluations
│   ├── payments/             # Payout instructions, payment allocations, credit/debit notes
│   ├── phase3/               # Bank reconciliation, vendor portal, Gemini AI review, API keys, webhooks
│   ├── procurement/          # Purchase orders (revisions), GRNs (quality inspection), lines
│   ├── settlements/          # Gateway and bank settlement source reconciliation
│   └── tenants/              # Tenant workspace registry, Branch model, brand profiles
│
├── PostgreSQL 18             # Primary relational database with UUID keys and tenant indexes
├── Redis 7.x                 # Celery task queue broker, fleet tracking caching, session lock
└── Celery & Celery Beat      # 14 periodic background jobs (Gmail sync, SLA timers, route monitor, etc.)
```

### Key Frameworks & Dependencies
- **Frontend:** Next.js 14.2, React 18, TypeScript 5.7, Material UI v9 (`@mui/material`, `@mui/x-charts`, `@mui/x-data-grid`), Tailwind CSS, Radix UI primitives, Lucide React.
- **Backend:** Django 5, DRF, SimpleJWT (with refresh token rotation and blacklisting), `django-filter`, Celery, Redis.
- **AI & Integrations:** Google Gemini API (`gemini-3.5-flash-lite`), OpenAI (`gpt-4o-mini`), Google Gmail OAuth2, Meta WhatsApp Cloud API, Razorpay Payment Gateway.

---

## 3. Core Product Pillars & Module Deep-Dive

### Pillar 1: AP Control Tower (Invoice-to-Payment Automation)

#### 1. Multi-Channel Intake & AI Extraction
- **Ingestion Channels:** Files can be uploaded manually (`InvoiceViewSet`), ingested via tokenized inbound emails (`inbound_email`), synced automatically via background Gmail polling (`GmailSync`), received via Meta WhatsApp Webhooks (`communications`), submitted via the Vendor Portal (`VendorPortalAccess`), or pushed via public REST API (`ExternalInvoiceAPI`).
- **Deduplication:** Every file is hashed with SHA-256 upon ingestion (`documents.Document`). If an identical hash exists within the tenant, or if an invoice shares matching vendor GSTIN, invoice number, and date/amount within a configurable similarity threshold, a `DuplicateCheck` is generated, blocking financial progression until human review.
- **AI Extraction Pipeline:** Uses Celery workers to call Google Gemini or OpenAI. Extracted fields (supplier name, GSTIN, invoice date, due date, PO number, line items, quantities, rates, HSN codes, CGST/SGST/IGST breakdown, TDS amounts) are recorded in `ExtractionResult` with confidence metrics. Operators can inspect the original document side-by-side with editable fields before finalizing version 1.

#### 2. Deterministic 3-Way Matching Engine
- Evaluates `Invoice` vs. `PurchaseOrder` vs. `GRN` line items.
- Configurable tenant-level tolerances in `MatchingSetting`:
  - Rate tolerance (percentage & fixed amount).
  - Quantity tolerance (percentage & fixed quantity).
  - Over-receipt tolerance (default 0%).
  - Tax variance tolerance.
- Supports **cumulative partial GRNs** (allowing multiple deliveries against a single PO) and requires **Service Acceptance** verification for service-based contracts.

#### 3. Exception Engine & SLA Management
- When match discrepancies occur (e.g., rate mismatch, over-billing, missing GRN, invalid GST calculation), an `InvoiceException` is generated.
- Exceptions carry severity (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) and can be assigned to designated functional teams (`FINANCE`, `PURCHASE`, `STORE`).
- `ExceptionSLA` tracks deadlines and automatically escalates overdue items to senior leadership (`ExceptionEscalation`).
- Overrides require mandatory explanation notes and are permanently recorded in the immutable audit log.

#### 4. Approval Workflows & Maker-Checker Separation
- `ApprovalRule` defines dynamic criteria (invoice amount tiers, vendor risk, cost centers).
- Enforces strict **Maker-Checker** separation of duties: the user who uploaded or created an invoice cannot approve it.
- Supports multi-step approval chains (`ApprovalStep`) and time-bound delegations (`ApprovalDelegation`).
- **Guarded Auto-Approval:** Opt-in automated approval rules (`AutoApprovalRule`) execute only when strict criteria are met (approved vendor, zero duplicate risk, 100% PO/GRN match, valid GST arithmetic, within spend limits). AI predictions can never approve invoices.

#### 5. Payments, Credit/Debit Notes & Bank Reconciliation
- `PayoutInstruction`: Maker-checker authorization for outgoing disbursement batches.
- `CreditDebitNote`: Ties price adjustments, damaged goods, or quantity shortages directly to original invoices and GRNs.
- `BankReconciliation`: Imports CSV/XLSX bank statements (`BankStatement`), extracts bank transaction rows, builds multi-entry reconciliation groups, and matches candidates against internal payment records with auditable sign-off.

#### 6. Accounting & ERP Export
- Maps tenant vendors, purchase categories, GST rates, and TDS sections to external chart of accounts using `TallyLedgerMapping`.
- Pre-export balancing check verifies that total debits equal total credits.
- Generates Tally-compatible CSVs, reviewed TallyPrime XML vouchers, and feeds data through adapters for Microsoft Dynamics 365 Finance, ERPNext, and Zoho Books (`erp`).

---

### Pillar 2: Logistics & Transport ERP

The transport platform (`backend/fleet/`) provides an operational backbone for freight movement and commercial fleet management:

#### 1. Customer CRM & Transport Orders
- **Master Directory:** Tenant-scoped transport customers (`FleetCustomer`), credit limits, and addresses.
- **Transport Orders:** Captures customer, origin/destination, cargo weight, freight value, agreed SLA, and billing parameters (`TransportOrder`).
- **Return Load Optimization:** `ReturnLoadOffer` engine suggests reverse haulage matches for returning empty vehicles to eliminate deadhead miles.

#### 2. Lorry Receipts (LR / Consignment Notes)
- Enterprise LR management module (`LorryReceipt`):
  - Generates tenant-scoped sequential LR numbers (`LorryReceiptSequence`).
  - Records consignor/consignee party details, invoice references, cargo descriptions, packages, and weight.
  - Freight charge breakdown (freight, loading, unloading, toll, insurance, detention).
  - LR cancellation audit with mandatory reason capture.
  - Browser printable receipt layout.

#### 3. Dispatch Planning & Dock Scheduling
- **Dispatch Planner:** `FleetDispatchPlan` groups open transport orders, suggests truck and driver pairings, and organizes multi-stop delivery routes.
- **Dock Management:** `FleetDock` and `DockAppointment` manage warehouse loading/unloading bays, dock check-in/out, and calculate detention charges when loading times exceed thresholds.

#### 4. Trip Execution, Tracking & Geofencing
- **Trip Lifecycle:** Transitions through `DRAFT` $\rightarrow$ `SCHEDULED` $\rightarrow$ `ASSIGNED` $\rightarrow$ `STARTED` $\rightarrow$ `LOADING` $\rightarrow$ `LOADED` $\rightarrow$ `IN_TRANSIT` $\rightarrow$ `UNLOADING` $\rightarrow$ `COMPLETED` $\rightarrow$ `SUBMITTED` $\rightarrow$ `APPROVED` $\rightarrow$ `BILLED`.
- **Driver Mobile Experience:** Dedicated driver endpoints (`MyDriverTrips`) allow drivers to start trips, record start/end odometers, update stop statuses, report delays, and upload delivery signatures and photos.
- **GPS & Telematics:** Hardware device intake (`FleetGpsDevice`), driver browser location logging, and breadcrumb tracking (`FleetTripLocationSample`).
- **Geofence Engine:** Polygonal and circular geofences (`FleetGeofence`) automatically log vehicle entry, exit, and dwell episodes (`FleetGeofenceEvent`), detecting off-route deviations and notifying operations.
- **Public Customer Portal:** Generates cryptographic tracking links (`ShipmentAccessLink`) allowing shippers and consignees to track shipments and view PODs without needing a system login.

#### 5. Fleet Finance & Driver Settlements
- **Customer Freight Invoicing:** Automatically aggregates completed trip revenue lines to generate customer transport invoices (`TransportInvoice`) and tracks collections (`TransportCollection`).
- **Trip Cost Accounting:** Tracks line-item trip revenues and expenses (fuel, tolls, driver daily batta, loading/unloading, maintenance) in `TripRevenueLine` and `TripExpenseLine`.
- **Driver Payroll & Advances:**
  - Configurable pay policies (`DriverPayPolicy`) supporting fixed trip rates or per-kilometre earnings.
  - Driver cash advances (`DriverAdvance`) with scheduled deduction recovery (`DriverAdvanceRecovery`).
  - Periodic salary settlements (`DriverSalaryRecord`) featuring independent maker-checker review, adjustment approvals, and driver ledger exports.

---

### Pillar 3: Internal Admin Control Plane (`/admin-console`)

The platform includes a privileged internal control plane isolated from tenant user accounts:

```mermaid
graph LR
    StaffUser[Admin Staff Member] --> MFA[TOTP MFA Challenge]
    MFA --> RBAC{Role Check}
    RBAC -->|SUPER_ADMIN / ADMIN| CoMgmt[Company Onboarding & Lifecycle]
    RBAC -->|BILLING_ADMIN| Plans[Plans, Features & Pricing]
    RBAC -->|SUPPORT| Audits[Tenant Inspection & Audit Logs]
    CoMgmt --> Provision[Atomic Workspace + Owner Provisioning]
    Plans --> RazorpayAPI[Razorpay Subscription Webhooks & Verification]
```

- **Staff Authentication:** Internal staff accounts (`AdminStaff`) with roles (`SUPER_ADMIN`, `ADMIN`, `SUPPORT`, `BILLING_ADMIN`, `READ_ONLY`) and enforced TOTP Multi-Factor Authentication (`AdminMFAChallenge`).
- **Zero Self-Service Onboarding:** Public self-signup is disabled. New companies are onboarded exclusively by staff via `/admin-console/companies`. Onboarding generates the tenant, assigns a default branch, creates the owner membership, generates a secure 7-day invitation link, and provisions an onboarding subscription atomically.
- **Subscription & Entitlement Engine:**
  - Plans (`Plan`): Trial (14-day), Starter, Growth, Control, Enterprise.
  - Granular Features (`Feature`): 20+ AP features and 20+ Fleet modules configured with monthly paise prices.
  - Tenant Overrides (`TenantFeatureOverride`): Enables support staff to toggle specific capabilities per workspace regardless of base plan.
  - Quota Enforcement: Hard limits on monthly invoice count, active users, storage MB, and AI extractions.
- **Razorpay Subscription Gateway:** Server-side verification of Razorpay orders and signatures, signed idempotent webhook processing via Celery, and refund handling with idempotency tokens.

---

## 4. End-to-End Data Flows & State Machines

### Flow A: The Supplier Invoice-to-Payment Lifecycle

```mermaid
stateDiagram-v2
    [*] --> UPLOADED: File uploaded / Inbound received
    UPLOADED --> EXTRACTING: Celery worker claims extraction
    EXTRACTING --> EXTRACTION_FAILED: Provider error / timeout
    EXTRACTION_FAILED --> REVIEW_REQUIRED: Manual entry fallback
    EXTRACTING --> REVIEW_REQUIRED: Fields extracted with confidence
    REVIEW_REQUIRED --> MATCHED: PO & GRN Match passed (0 Exceptions)
    REVIEW_REQUIRED --> EXCEPTION: Tolerance breach / Missing PO-GRN
    EXCEPTION --> REVIEW_REQUIRED: Exception resolved or overridden
    MATCHED --> APPROVAL_PENDING: Submitted for approval
    APPROVAL_PENDING --> REJECTED: Approver rejects with comments
    REJECTED --> REVIEW_REQUIRED: Corrected & resubmitted
    APPROVAL_PENDING --> APPROVED: Approvers sign off (Maker-Checker verified)
    APPROVED --> PAYMENT_READY: Financial lock engaged
    PAYMENT_READY --> EXPORTED: Balanced Tally / ERP export generated
    EXPORTED --> [*]
```

### Flow B: The Transport Booking-to-Collection Lifecycle

```mermaid
stateDiagram-v2
    [*] --> ORDER_CREATED: Customer orders freight
    ORDER_CREATED --> LR_ISSUED: Lorry Receipt generated
    LR_ISSUED --> DISPATCH_PLANNED: Truck & Driver assigned
    DISPATCH_PLANNED --> TRIP_STARTED: Driver begins trip (Odometer recorded)
    TRIP_STARTED --> AT_PICKUP: Arrived at origin
    AT_PICKUP --> LOADED: Cargo loaded & verified
    LOADED --> IN_TRANSIT: GPS tracking & geofencing active
    IN_TRANSIT --> AT_DELIVERY: Arrived at destination
    AT_DELIVERY --> COMPLETED: Proof of Delivery uploaded
    COMPLETED --> TRIP_SUBMITTED: Cost & revenue lines finalized
    TRIP_SUBMITTED --> TRIP_APPROVED: Operations & Finance approve trip
    TRIP_APPROVED --> INVOICE_ISSUED: Customer Transport Invoice generated
    INVOICE_ISSUED --> PAID: Customer collection recorded
    PAID --> [*]
```

---

## 5. Security, Multi-Tenancy & Compliance Model

1. **Row-Level Tenant Isolation:**
   - Every database model includes a foreign key to `Tenant`.
   - All API endpoints authenticate the tenant via both the JWT token and the `X-Workspace: <workspace_key>` header. Requests attempting cross-tenant access are rejected with HTTP 403/404.
2. **Branch-Level Access Scope:**
   - Workspaces support multiple branches (`Branch`).
   - Users can be restricted to specific branches via `BranchMembership`, enforced through the `X-Branch` request header.
3. **Role-Based Access Control (RBAC):**
   - Tenant roles: `OWNER`, `FINANCE`, `PURCHASE`, `STORE`, `APPROVER`, `AUDITOR`, `DRIVER`, `FLEET`.
   - Separate internal staff roles: `SUPER_ADMIN`, `ADMIN`, `SUPPORT`, `BILLING_ADMIN`, `READ_ONLY`.
   - Frontend navigation filters dynamically hide unauthorized screens, backed by strict server-side DRF permission checks.
4. **Append-Only Auditing:**
   - Tenant actions are recorded in `AuditLog` with actor, IP, timestamp, action code, target object, and state changes.
   - Admin plane actions are independently logged in `AdminAuditLog`.
5. **Cryptographic & Secret Protection:**
   - Webhook signatures: HMAC SHA-256 validation for incoming WhatsApp, Razorpay, and outgoing webhook deliveries.
   - Stored credentials: Fernet encryption for ERP connection secrets and TOTP seeds.
   - Throttled endpoints: Scoped rate limits on admin logins, password resets, MFA verifications, and external APIs.

---

## 6. Celery Periodic Tasks & Automation Schedules

The platform relies on 14 Celery Beat background jobs configured in `backend/config/settings.py`:

| Schedule | Task Name | Function |
|---|---|---|
| Every 60s | `invoice-workflow-maintenance` | Evaluates SLA timers, pending steps, and stalled invoice transitions |
| Every 60s | `extraction-queue-maintenance` | Reclaims orphaned or timed-out AI extraction jobs |
| Every 60s | `billing-webhook-recovery` | Re-delivers failed Razorpay webhook notifications |
| Every 60s | `invitation-delivery-recovery` | Retries failed owner email invitation deliveries |
| Every 60s | `erp-stalled-job-maintenance` | Resets or fails stuck ERP synchronization runs |
| Every 60s | `erp-scheduled-imports` | Triggers periodic PO/GRN imports from configured ERPs |
| Every 60s | `fleet-customer-notices` | Dispatches queued WhatsApp/email shipment status updates |
| Every 300s (5m) | `gmail-invoice-intake-poll` | Polls connected Gmail mailboxes for incoming invoice attachments |
| Every 300s (5m) | `fleet-eta-risk-monitor` | Checks active trips for route delays and ETA breaches |
| Every 300s (5m) | `fleet-exception-monitor` | Monitors fleet alerts (speeding, overdue stops, maintenance alerts) |
| Every 300s (5m) | `fleet-google-route-monitor` | Updates real-time traffic and route snapshots |
| Daily 08:00 | `daily-operations-digest` | Sends finance team summary of pending approvals and exceptions |
| Daily Hourly | `fleet-daily-reminders` | Sends vehicle document renewal reminders (insurance, fitness, tax) |
| Daily 02:35 | `fleet-location-history-retention` | Prunes high-frequency raw GPS coordinates based on retention policy |

---

## 7. Current Implementation Status vs. Roadmap

Based on the `docs/TRANSPORT_ERP_FEATURE_MATRIX.md` and repository audit:

### What Is Fully Functional & Verified
- **AP Automation:** Multi-channel intake, Gemini AI extraction, SHA-256 deduplication, line-item GST/TDS arithmetic, 3-way PO/GRN matching, exception management with SLAs, maker-checker approvals, and Tally CSV/XML export.
- **Transport Core:** Transport orders, return loads, sequential Lorry Receipts (LRs), dispatch planner, driver mobile workflow, GPS tracking, geofence event logging, dock appointments, trip expense/revenue lines, customer transport invoices, driver pay policies, and salary settlements.
- **Administration & Security:** Multi-tenancy, staff MFA, company onboarding wizard, tiered plan and feature catalog, Razorpay subscription billing, and append-only audit logs.
- **Verification Status:**
  - Backend: **339 / 339 tests passing** (`pytest`).
  - Frontend: **32 / 32 tests passing** (`vitest`).
  - Type Safety: **0 errors** (`tsc --noEmit`).
  - System Check: **0 issues** (`manage.py check`).

### Remaining Gaps & Strategic Roadmap
1. **Branch Data Isolation Across All Records:** While `Branch` and `BranchMembership` models exist, operational records (invoices, POs, trips, vehicles) need consistent branch foreign keys and query filtering before a branch picker can be safely exposed.
2. **Complete Accounting / General Ledger:** The product provides Tally/ERP interchange and bank reconciliation, but does not yet contain a native double-entry general ledger, chart of accounts, or P&L/Balance Sheet generation.
3. **Spare Parts & Inventory Management:** Purchase orders and GRNs exist, but an inventory stock ledger (tyre lifecycles, vehicle spare parts, warehouse bin tracking) remains to be implemented.
4. **Live WebSocket Telematics:** GPS tracking currently operates via REST polling and provider webhooks; continuous real-time map updates would benefit from a Django Channels / WebSocket pipeline.
5. **Government & Commercial Provider APIs:** NIC e-Way Bill, GST Portal, e-Invoice, and FASTag integration require formal government sandbox access and commercial credentials.

---

## 8. Summary Table of Endpoints and Frontend Routes

| Domain | Primary Backend Endpoint | Primary Frontend Route | Key Roles |
|---|---|---|---|
| **Auth & Workspace** | `POST /api/v1/auth/login`<br>`GET /api/v1/auth/workspaces` | `/login`, `/signup`, `/invite/accept` | All |
| **Invoices (AP)** | `/api/v1/invoices`<br>`/api/v1/external/invoices` | `/invoices`, `/invoices/[id]` | `OWNER`, `FINANCE`, `APPROVER` |
| **Procurement** | `/api/v1/purchase-orders`<br>`/api/v1/grns` | `/purchase-orders`, `/grns` | `PURCHASE`, `STORE` |
| **Matching & Exceptions** | `/api/v1/matching/run`<br>`/api/v1/exceptions` | `/exceptions`, `/attention` | `FINANCE`, `PURCHASE`, `STORE` |
| **Approvals** | `/api/v1/approvals/pending`<br>`/api/v1/approval-rules` | `/approvals`, `/approval-rules` | `APPROVER`, `OWNER` |
| **Tally & ERP** | `/api/v1/exports/tally-csv`<br>`/api/v1/erp/connections` | `/exports/settings`, `/integrations/erp` | `FINANCE`, `OWNER` |
| **Bank Reconciliation** | `/api/v1/bank-reconciliation` | `/bank-reconciliation` | `FINANCE`, `AUDITOR` |
| **Fleet & Trips** | `/api/v1/fleet/trips`<br>`/api/v1/fleet/orders` | `/fleet`, `/fleet/orders`, `/fleet/dispatch` | `FLEET`, `DRIVER`, `OWNER` |
| **Lorry Receipts (LR)** | `/api/v1/fleet/lorry-receipts` | `/fleet/lrs` | `FLEET`, `FINANCE` |
| **Driver Payroll** | `/api/v1/fleet/driver-salaries`<br>`/api/v1/fleet/driver-advances` | `/fleet/driver-salaries` | `FINANCE`, `OWNER` |
| **Admin Console** | `/api/v1/admin/companies`<br>`/api/v1/admin/plans` | `/admin-console`, `/admin-login` | Internal Staff Only |
| **Portals (External)** | `/api/v1/vendor-portal/access`<br>`/api/v1/fleet/public/shipment` | `/portal/[token]`, `/portal/shipment/[token]` | External Vendors / Shippers |
