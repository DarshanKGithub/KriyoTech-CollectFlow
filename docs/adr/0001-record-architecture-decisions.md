# ADR 0001: Record Architecture Decisions

## Status
Accepted

## Context
We need to document significant architectural decisions for the KriyoPay platform to ensure knowledge transfer, onboarding efficiency, and historical context for future changes.

## Decision
We will use Architecture Decision Records (ADRs) as described by Michael Nygard. Each ADR will be a markdown file in `docs/adr/` with a sequential number and descriptive title.

## Consequences
- All significant architectural decisions must be documented
- ADRs are immutable once accepted (superseded by new ADRs)
- ADRs are reviewed during architecture reviews

---

# ADR 0002: Multi-Tenant Architecture with Row-Level Security

## Status
Accepted

## Context
KriyoPay serves multiple companies (tenants) with strict data isolation requirements. Each tenant has its own users, invoices, vendors, and financial data.

## Decision
Implement multi-tenancy using:
1. **Shared database, shared schema** with `tenant_id` foreign key on all tenant-scoped tables
2. **Django middleware** to enforce tenant context via `X-Workspace` header
3. **Row-level filtering** in all querysets via custom managers
4. **Branch-level isolation** as an additional dimension via `X-Branch` header

## Consequences
- Strong data isolation guaranteed at application level
- Simplified operations (single database to manage)
- All queries must include tenant filtering (enforced by base managers)
- Branch-level access control adds complexity but enables fine-grained permissions

---

# ADR 0003: JWT Authentication with Refresh Token Rotation

## Status
Accepted

## Context
Need secure, stateless authentication for SPA and mobile clients with good UX (no frequent re-login).

## Decision
Use Django REST Framework SimpleJWT with:
- Short-lived access tokens (30 min default)
- Long-lived refresh tokens (14 days default)
- **Refresh token rotation**: New refresh token issued on each refresh
- **Blacklist after rotation**: Old refresh tokens blacklisted immediately
- **Token binding**: Tokens include workspace/branch context

## Consequences
- Reduced impact of token theft (short access token lifetime)
- Rotation prevents replay attacks
- Blacklisting requires token_blacklist app and DB storage
- Slightly more complex client implementation (handle 401 + refresh)

---

# ADR 0004: Event-Driven Architecture with Celery

## Status
Accepted

## Context
Many operations (invoice processing, email sending, webhook delivery) are async and can be retried.

## Decision
Use Celery with Redis broker for:
- Background task processing
- Scheduled periodic tasks (Celery Beat)
- Task routing by priority (default, high, low queues)
- Idempotency via task IDs and database locks

## Consequences
- Improved responsiveness for user-facing operations
- Operational complexity (monitoring workers, queues)
- Need for idempotency in all tasks
- Redis becomes critical infrastructure

---

# ADR 0005: Field-Level Encryption for PII

## Status
Accepted

## Context
GDPR/DPDP compliance requires encryption of personally identifiable information at rest.

## Decision
Implement field-level encryption using:
- **Fernet symmetric encryption** (AES-256)
- **Key versioning** for rotation support
- **EncryptedFieldMixin** for transparent model integration
- Keys stored in environment variables, rotated quarterly

## Consequences
- PII protected at rest (DB, backups, logs)
- Search/filter on encrypted fields not possible (by design)
- Key rotation requires re-encryption job
- Performance overhead minimal (<1ms per field)

---

# ADR 0006: Webhook Delivery with Dead Letter Queue

## Status
Accepted

## Context
External webhook endpoints can be unreliable. Need guaranteed delivery with observability.

## Decision
Implement webhook delivery with:
- **Encrypted secret storage** (Fernet)
- **Signature verification** (HMAC-SHA256)
- **Bounded retries**: 3 automatic + 3 manual
- **Dead letter queue**: Failed deliveries stored for inspection
- **Manual replay** via API/UI

## Consequences
- Guaranteed delivery for critical events
- Operational visibility into delivery failures
- Manual intervention required for persistent failures
- Storage growth for failed deliveries (cleanup policy needed)

---

# ADR 0007: OpenAPI-First API Development

## Status
Accepted

## Context
Need consistent API contracts, documentation, and client SDK generation.

## Decision
Use **drf-spectacular** for OpenAPI 3.0 schema generation:
- Schema served at `/api/v1/schema/`
- Swagger UI at `/api/v1/docs/`
- ReDoc at `/api/v1/redoc/`
- Tags for logical grouping
- Component schemas for request/response bodies

## Consequences
- Always-up-to-date documentation
- Client SDK generation possible
- Contract testing enabled
- Slight runtime overhead for schema generation

---

# ADR 0008: Self-Serve Onboarding Flow

## Status
Accepted

## Context
Reduce sales/ops friction by allowing companies to sign up independently.

## Decision
Implement 4-step onboarding wizard:
1. **Workspace Creation** - Company name, admin user
2. **Plan Selection** - Choose from public plans with trial
3. **Branch Configuration** - Add branches (optional)
4. **Completion** - Optional compliance details (GSTIN, address)

Creates tenant, admin user, default branch, trial subscription atomically.

## Consequences
- Reduced time-to-value for new customers
- Requires public plan catalog
- Trial management built into subscription model
- Invitation-only flow still supported for enterprise

---

# ADR 0009: Billing Operations with Proration

## Status
Accepted

## Context
Customers need to change plans mid-cycle with fair pricing.

## Decision
Implement proration calculation:
- Daily rate based on plan price / period days
- Credit for unused current plan
- Charge for new plan for remaining period
- Net amount = charge - credit
- Optional immediate payment or add to next invoice

## Consequences
- Fair billing for plan changes
- Complexity in edge cases (trial periods, discounts)
- Requires payment integration for proration charges
- Audit trail for all plan changes

---

# ADR 0010: PWA for Mobile-First Driver App

## Status
Proposed

## Context
Drivers need offline-capable mobile app for POD capture and trip updates.

## Decision
Build Progressive Web App with:
- **Service Worker** for offline caching
- **Background Sync** for pending uploads
- **IndexedDB** for local data storage
- **Push Notifications** for trip assignments
- **Camera API** for POD photos

## Consequences
- Single codebase for web + mobile
- Offline-first UX for unreliable connectivity
- Limited access to native APIs (Bluetooth, NFC)
- Service worker lifecycle complexity

---