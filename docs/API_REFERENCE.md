# KriyoPay API Reference

## Overview

This document provides a comprehensive reference for the KriyoPay API v1. All endpoints are prefixed with `/api/v1/`.

## Base URL

```
Production:  https://api.kriyopay.com/api/v1
Staging:     https://staging-api.kriyopay.com/api/v1
Development: http://localhost:8000/api/v1
```

## Authentication

All API endpoints (except health checks and public onboarding) require authentication via JWT Bearer token.

### Headers

```
Authorization: Bearer <access_token>
X-Workspace: <workspace_key>        # Required for tenant-scoped endpoints
X-Branch: <branch_id>               # Optional, for branch-scoped access
Content-Type: application/json
```

### Token Management

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/auth/login` | POST | Obtain access/refresh tokens |
| `/auth/refresh` | POST | Refresh access token |
| `/auth/logout` | POST | Blacklist refresh token |
| `/auth/me` | GET | Get current user info |
| `/auth/workspaces` | GET | List user's workspaces |

### Token Lifetimes

- Access Token: 30 minutes (configurable via `JWT_ACCESS_TOKEN_MINUTES`)
- Refresh Token: 14 days (configurable via `JWT_REFRESH_TOKEN_DAYS`)
- Token Rotation: Enabled (new refresh token issued on each refresh)

## Rate Limiting

All endpoints are rate-limited. Headers are included in responses:

```
X-RateLimit-Limit: <max_requests>
X-RateLimit-Remaining: <remaining_requests>
X-RateLimit-Reset: <unix_timestamp>
Retry-After: <seconds>  # On 429 responses
```

### Default Limits

| Scope | Limit |
|-------|-------|
| Authenticated User | 1000/hour |
| Anonymous | 100/hour |
| Mutating (POST/PATCH/DELETE) | 200/hour |
| Mutating Anonymous | 20/hour |
| Burst | 60/minute |
| Onboarding | 10/hour |
| Admin Login | 10/hour |
| Password Reset | 5/hour |

## Error Format

All errors follow a consistent format:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description",
    "details": {}
  }
}
```

### Common Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `UNAUTHENTICATED` | 401 | Missing or invalid token |
| `PERMISSION_DENIED` | 403 | Insufficient permissions |
| `NOT_FOUND` | 404 | Resource not found |
| `VALIDATION_ERROR` | 400 | Request validation failed |
| `RATE_LIMITED` | 429 | Rate limit exceeded |
| `INTERNAL_ERROR` | 500 | Server error |

## Pagination

List endpoints use cursor-based pagination:

```json
{
  "count": 100,
  "next": "https://api.example.com/api/v1/invoices/?cursor=abc123",
  "previous": null,
  "results": [...]
}
```

Query parameters:
- `page_size` (default: 25, max: 100)
- `cursor` for next/previous page
- `ordering` (e.g., `-created_at`, `invoice_number`)

## Filtering

Use query parameters for filtering:
- `search` - Full-text search
- `status` - Exact status match
- `vendor_id` - Filter by vendor
- `date_from` / `date_to` - Date range
- `branch_id` - Filter by branch

## Versioning

API version is in the URL path (`/api/v1/`). Breaking changes will result in a new version (`/api/v2/`). Deprecated endpoints will include `Sunset` header.

## Endpoints

### Health Checks

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health/live` | Liveness probe (always 200) |
| GET | `/health/ready` | Readiness probe (checks DB, Redis) |
| GET | `/health/full` | Full health check (DB, Redis, Celery) |

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/login` | Login with email/password |
| POST | `/auth/refresh` | Refresh access token |
| POST | `/auth/logout` | Blacklist refresh token |
| GET | `/auth/me` | Current user info |
| GET | `/auth/workspaces` | User's workspaces |
| POST | `/auth/password-reset/request` | Request password reset |
| POST | `/auth/password-reset/confirm` | Confirm password reset |
| POST | `/auth/accept-invitation` | Accept workspace invitation |

### Onboarding (Public)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/onboarding/workspace` | Create workspace |
| GET | `/onboarding/plan` | List available plans |
| POST | `/onboarding/plan` | Select plan |
| GET | `/onboarding/branch` | List branches |
| POST | `/onboarding/branch` | Add branch |
| POST | `/onboarding/complete` | Complete onboarding |
| GET | `/onboarding/status` | Get onboarding status |

### Invoices

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/invoices/` | List invoices |
| POST | `/invoices/` | Upload invoice |
| GET | `/invoices/{id}` | Get invoice details |
| PATCH | `/invoices/{id}` | Update invoice |
| DELETE | `/invoices/{id}` | Delete invoice |
| POST | `/invoices/{id}/approve` | Approve invoice |
| POST | `/invoices/{id}/reject` | Reject invoice |
| GET | `/invoices/{id}/pdf` | Download GST invoice PDF |

### Exceptions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/exceptions/` | List exceptions |
| GET | `/exceptions/overdue` | List overdue exceptions |
| POST | `/exceptions/{id}/assign` | Assign exception |
| POST | `/exceptions/{id}/resolve` | Resolve exception |
| POST | `/exceptions/bulk-assign` | Bulk assign (preview) |
| POST | `/exceptions/bulk-resolve` | Bulk resolve (preview) |

### Vendors

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/vendors/` | List vendors |
| POST | `/vendors/` | Create vendor |
| GET | `/vendors/{id}` | Get vendor |
| PATCH | `/vendors/{id}` | Update vendor |

### Purchase Orders

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/purchase-orders/` | List POs |
| POST | `/purchase-orders/` | Create PO |
| GET | `/purchase-orders/{id}` | Get PO |
| PATCH | `/purchase-orders/{id}` | Update PO |
| POST | `/purchase-orders/import` | Import POs |
| GET | `/purchase-orders/{id}/print` | Print PO |

### GRNs

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/grns/` | List GRNs |
| POST | `/grns/` | Create GRN |
| GET | `/grns/{id}` | Get GRN |
| POST | `/grns/import` | Import GRNs |

### Payments

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/payments/` | List payments |
| POST | `/payments/` | Create payment |
| GET | `/payments/{id}` | Get payment |
| POST | `/payments/instructions` | Create payout instruction |
| POST | `/payments/instructions/{id}/decision` | Decide on payout |

### Approvals

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/approval-rules/` | List approval rules |
| POST | `/approval-rules/` | Create approval rule |
| GET | `/approvals/pending` | Pending approvals |
| POST | `/invoices/{id}/approve` | Approve invoice |
| POST | `/invoices/{id}/reject` | Reject invoice |

### Webhooks

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/webhooks/` | List webhook endpoints |
| POST | `/webhooks/` | Create webhook |
| GET | `/webhooks/{id}` | Get webhook details |
| PATCH | `/webhooks/{id}` | Update webhook |
| POST | `/webhooks/{id}/test` | Send test event |
| POST | `/webhooks/deliveries/{id}/retry` | Retry delivery |

### API Keys

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api-keys/` | List API keys |
| POST | `/api-keys/` | Create API key |
| PATCH | `/api-keys/{id}` | Revoke API key |

### Billing Operations

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/billing/proration/preview` | Preview plan change proration |
| POST | `/billing/plan/change` | Change plan |
| GET | `/billing/invoices/{id}/pdf` | Download billing invoice PDF |
| GET | `/billing/export/tally` | Export to Tally XML |
| POST | `/billing/dunning/process` | Trigger dunning (admin) |
| GET | `/billing/usage` | Get usage metrics |

### Health & Monitoring

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health/live` | Liveness probe |
| GET | `/health/ready` | Readiness probe |
| GET | `/health/full` | Full health check |

## Webhook Events

### Event Format

```json
{
  "id": "evt_abc123",
  "type": "invoice.created",
  "created_at": "2024-01-15T10:30:00Z",
  "data": {
    "invoice_id": "inv_xyz789",
    "invoice_number": "INV-001",
    "amount": 10000,
    "status": "APPROVED"
  }
}
```

### Supported Events

| Event | Description |
|-------|-------------|
| `invoice.created` | New invoice uploaded |
| `invoice.approved` | Invoice approved |
| `invoice.rejected` | Invoice rejected |
| `invoice.paid` | Invoice marked paid |
| `invoice.exception` | Exception raised |
| `payment.created` | Payment initiated |
| `payment.completed` | Payment completed |
| `payment.failed` | Payment failed |
| `vendor.created` | New vendor added |
| `purchase_order.created` | PO created |
| `grn.created` | GRN created |

### Signature Verification

Each webhook includes `X-KriyoPay-Signature` header:

```
X-KriyoPay-Signature: t=1234567890,v1=abc123...
```

Verify using the webhook secret:

```python
import hmac
import hashlib

def verify(payload, signature, secret):
    timestamp, sig = parse_signature(signature)
    expected = hmac.new(secret.encode(), f"{timestamp}.{payload}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)
```

## SDKs

### JavaScript/TypeScript

```bash
npm install @kriyopay/sdk
```

```typescript
import { KriyoPay } from '@kriyopay/sdk';

const client = new KriyoPay({
  apiKey: 'your-api-key',
  workspace: 'your-workspace-key',
});

const invoices = await client.invoices.list({ status: 'APPROVED' });
```

### Python

```bash
pip install kriyopay-sdk
```

```python
from kriyopay import KriyoPay

client = KriyoPay(api_key='your-api-key', workspace='your-workspace-key')
invoices = client.invoices.list(status='APPROVED')
```

## Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2024-11-26 | Initial release |
| 1.1.0 | 2024-12-01 | Added billing operations, Tally export |
| 1.2.0 | 2024-12-15 | Added onboarding endpoints, webhook DLQ |

---

*For the interactive API documentation, visit `/api/v1/docs/` (Swagger UI) or `/api/v1/redoc/` (ReDoc).*