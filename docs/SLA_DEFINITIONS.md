# Service Level Agreements (SLAs)

## Overview

This document defines the Service Level Objectives (SLOs) and Service Level Agreements (SLAs) for the KriyoPay platform. These metrics drive our reliability engineering practices and customer commitments.

## Definitions

| Term | Definition |
|------|------------|
| **SLO** | Service Level Objective - Internal target for service reliability |
| **SLA** | Service Level Agreement - Contractual commitment to customers |
| **SLI** | Service Level Indicator - Measurable metric (latency, availability, etc.) |
| **Error Budget** | Inverse of SLO (100% - SLO) - "Budget" for unreliability |
| **Burn Rate** | Rate at which error budget is consumed |

---

## Platform SLOs

### Availability

| Service | SLO | Measurement Window | Description |
|---------|-----|-------------------|-------------|
| **API Gateway** | 99.9% | 30 days | All `/api/v1/*` endpoints |
| **Authentication** | 99.95% | 30 days | Login, token refresh, password reset |
| **Webhook Delivery** | 99.9% | 30 days | Successful delivery to registered endpoints |
| **Background Processing** | 99.5% | 30 days | Celery task completion within SLA |

### Latency (API Endpoints)

| Endpoint Category | SLI | Target (p50) | Target (p95) | Target (p99) |
|-------------------|-----|--------------|--------------|--------------|
| **Read (GET)** | Response time | < 100ms | < 300ms | < 500ms |
| **Write (POST/PATCH)** | Response time | < 200ms | < 500ms | < 1000ms |
| **File Upload** | Response time | < 2s | < 5s | < 10s |
| **Report Generation** | Response time | < 5s | < 15s | < 30s |

### Throughput

| Metric | Target | Notes |
|--------|--------|-------|
| **API Requests** | 10,000 req/min | Sustained |
| **Invoice Processing** | 1,000 invoices/min | Peak |
| **Webhook Delivery** | 5,000 events/min | Peak |
| **Celery Task Throughput** | 5,000 tasks/min | Sustained |

### Data Durability

| Metric | Target |
|--------|--------|
| **Database Durability** | 99.999999999% (11 9's) |
| **Backup Recovery** | RPO < 1 hour, RTO < 4 hours |
| **Point-in-Time Recovery** | Yes (PITR enabled) |

---

## Customer-Facing SLAs

### Standard Tier

| Metric | Commitment | Remediation |
|--------|------------|-------------|
| **API Uptime** | 99.5% monthly | 10% credit per 0.1% below |
| **API Latency (p95)** | < 1s | 5% credit per violation |
| **Support Response** | 4 business hours | N/A |
| **Critical Bug Fix** | 5 business days | N/A |

### Professional Tier

| Metric | Commitment | Remediation |
|--------|------------|-------------|
| **API Uptime** | 99.9% monthly | 15% credit per 0.1% below |
| **API Latency (p95)** | < 500ms | 10% credit per violation |
| **Support Response** | 2 business hours | N/A |
| **Critical Bug Fix** | 2 business days | N/A |
| **Dedicated Slack Channel** | Yes | N/A |

### Enterprise Tier

| Metric | Commitment | Remediation |
|--------|------------|-------------|
| **API Uptime** | 99.95% monthly | 25% credit per 0.1% below |
| **API Latency (p95)** | < 300ms | 15% credit per violation |
| **Support Response** | 1 hour (24/7 for SEV-1) | N/A |
| **Critical Bug Fix** | 4 hours | N/A |
| **Dedicated Support Engineer** | Yes | N/A |
| **Custom SLA Metrics** | Negotiable | Per contract |

---

## Incident Response SLAs

### Severity Definitions

| Severity | Definition | Response Time | Resolution Target |
|----------|------------|---------------|-------------------|
| **SEV-1 (Critical)** | Complete outage, data loss, security breach | 15 minutes | 4 hours |
| **SEV-2 (High)** | Major feature down, significant degradation | 1 hour | 8 hours |
| **SEV-3 (Medium)** | Minor feature issue, workaround exists | 4 hours | 24 hours |
| **SEV-4 (Low)** | Cosmetic, enhancement | Next business day | Next release |

### Escalation Path

```
SEV-1: On-call Engineer → Engineering Lead → CTO (30 min intervals)
SEV-2: On-call Engineer → Engineering Lead (1 hour intervals)
SEV-3: Assigned Engineer → Team Lead (4 hour intervals)
SEV-4: Backlog → Sprint Planning
```

---

## Monitoring & Alerting

### Key Metrics to Monitor

| Metric | Alert Threshold | Notification |
|--------|-----------------|--------------|
| **API Error Rate** | > 1% for 5 min | PagerDuty (SEV-2) |
| **API Latency (p95)** | > 1s for 5 min | Slack (SEV-3) |
| **Database Connections** | > 80% | Slack (SEV-3) |
| **Celery Queue Depth** | > 1000 for 10 min | Slack (SEV-3) |
| **Disk Usage** | > 80% | Slack (SEV-3) |
| **Certificate Expiry** | < 30 days | Email (SEV-4) |

### Dashboard Links

- **Grafana Overview**: `https://grafana.kriyopay.com/d/kriyopay-overview`
- **Database**: `https://grafana.kriyopay.com/d/postgres`
- **Celery**: `https://grafana.kriyopay.com/d/celery`
- **Business Metrics**: `https://grafana.kriyopay.com/d/business`

---

## Error Budgets

### Calculation

```
Error Budget = (1 - SLO) * Total Requests in Window

Example: 99.9% SLO over 30 days with 1M requests/day
Error Budget = 0.001 * 30M = 30,000 errors/month
```

### Burn Rate Alerts

| Burn Rate | Window | Action |
|-----------|--------|--------|
| 1x (normal) | 1 hour | Info |
| 2x | 1 hour | Warning |
| 5x | 15 min | Page (SEV-2) |
| 10x | 5 min | Page (SEV-1) |

### Error Budget Policies

- **Exhausted**: Freeze non-critical deployments
- **50% consumed**: Review reliability investments
- **25% consumed**: Plan reliability work in next sprint

---

## Reporting

### Monthly SLA Report

Delivered to stakeholders by 5th business day:

- Uptime percentage
- Latency percentiles (p50, p95, p99)
- Error rate and top errors
- Incident count by severity
- Error budget remaining
- Upcoming maintenance windows

### Quarterly Business Review

- SLA trend analysis
- Capacity planning
- Reliability investments
- Customer feedback integration

---

## Maintenance Windows

| Type | Schedule | Duration | Notification |
|------|----------|----------|--------------|
| **Planned** | 2nd Saturday 02:00-06:00 IST | ≤ 4 hours | 7 days advance |
| **Emergency** | As needed | As needed | Immediate |
| **Security Patches** | Within 48h of release | ≤ 2 hours | 24h advance |

---

## Compliance

| Standard | Requirement | Status |
|----------|-------------|--------|
| **SOC 2 Type II** | Annual audit | In progress |
| **ISO 27001** | Certification | Planned 2025 |
| **PCI DSS** | SAQ-A (no card storage) | Compliant |
| **GDPR** | Data processing agreement | Compliant |
| **DPDP (India)** | Data localization | Compliant |

---

## Review Cycle

| Document | Review Frequency | Owner |
|----------|------------------|-------|
| SLA Definitions | Quarterly | Engineering Lead |
| SLO Targets | Monthly | Platform Team |
| Incident Runbooks | Post-incident | Incident Commander |
| Runbook Accuracy | Monthly | SRE Team |

---

*Last Updated: 2024-11-26*
*Version: 1.0*
*Next Review: 2025-02-26*