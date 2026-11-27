# Incident Response Runbook

## Overview
This runbook defines the incident response process for the KriyoPay platform. All team members should be familiar with these procedures.

## Severity Levels

| Severity | Definition | Response Time | Examples |
|----------|------------|---------------|----------|
| **SEV-1** (Critical) | Complete service outage, data loss, security breach | 15 minutes | DB down, API 500s > 5%, PII exposure |
| **SEV-2** (High) | Major feature broken, performance degradation | 1 hour | Payment processing slow, email delivery failing |
| **SEV-3** (Medium) | Minor feature issue, non-critical bug | 4 hours | UI glitch, report generation error |
| **SEV-4** (Low) | Cosmetic issue, enhancement request | Next sprint | Typo, minor UI improvement |

## Incident Response Process

### 1. Detection & Alerting
- **Automated**: Prometheus alerts → PagerDuty → On-call
- **Manual**: Customer report → Support → Engineering
- **Internal**: Team member observes issue

### 2. Triage (First 15 minutes)
```
1. Acknowledge alert in PagerDuty
2. Assess severity using criteria above
3. Create incident channel: #incident-<date>-<brief-desc>
4. Assign Incident Commander (IC)
5. Post initial status: "Investigating - <summary>"
```

### 3. Investigation
```
1. Check health endpoints: /api/v1/health/full
2. Review logs: `grep -i error /var/log/kriyopay/*.log | tail -100`
3. Check metrics: Grafana dashboards (DB, Redis, Celery, API latency)
4. Check recent deployments: `git log --oneline -10`
5. Run diagnostic queries (see below)
```

### 4. Resolution
```
1. Apply fix or workaround
2. Verify fix in staging if possible
3. Deploy fix to production
4. Monitor for 30 minutes
5. Update incident channel with resolution
```

### 5. Post-Incident
```
1. Schedule post-mortem within 48 hours
2. Create post-mortem document (template below)
3. Create action items with owners and due dates
4. Share with team and stakeholders
```

## Diagnostic Commands

### Database
```bash
# Check connections
psql -h $POSTGRES_HOST -U $POSTGRES_USER -c "SELECT count(*) FROM pg_stat_activity;"

# Check long-running queries
psql -h $POSTGRES_HOST -U $POSTGRES_USER -c "
SELECT pid, now() - pg_stat_activity.query_start AS duration, query
FROM pg_stat_activity
WHERE state = 'active' AND now() - query_start > interval '30 seconds';
"

# Check replication lag (if replica)
psql -h $POSTGRES_REPLICA_HOST -U $POSTGRES_USER -c "
SELECT client_addr, state, sync_priority, replay_lag
FROM pg_stat_replication;
"
```

### Redis
```bash
# Check memory
redis-cli -h $REDIS_HOST INFO memory

# Check connected clients
redis-cli -h $REDIS_HOST CLIENT LIST

# Check slowlog
redis-cli -h $REDIS_HOST SLOWLOG GET 10
```

### Celery
```bash
# Check workers
celery -A config inspect ping

# Check active tasks
celery -A config inspect active

# Check queue lengths
celery -A config inspect active_queues
```

### Application
```bash
# Health checks
curl -s https://api.kriyopay.com/api/v1/health/full | jq
curl -s https://api.kriyopay.com/api/v1/health/ready | jq

# Check error rate (last 5 min)
grep "$(date -d '5 minutes ago' '+%Y-%m-%dT%H:%M')" /var/log/kriyopay/request.log | grep '"status_code": 5' | wc -l
```

## Common Incident Scenarios

### Database Primary Down
1. **Detect**: Health check fails, writes fail
2. **Failover**: If `FAILOVER_ENABLED=1` and replica exists:
   ```bash
   # Promote replica (run on replica server)
   pg_ctl promote -D /var/lib/postgresql/16/main
   ```
3. **Update DNS**: Point `POSTGRES_HOST` to replica IP
4. **Restart app**: `systemctl restart kriyopay-backend`
5. **Investigate primary**: Check logs, hardware, network

### High Error Rate (5xx > 5%)
1. **Check recent deploy**: `git log --oneline -5`
2. **Rollback if needed**: `kubectl rollout undo deployment/kriyopay-backend`
3. **Check logs**: `kubectl logs -l app=kriyopay-backend --tail=100 | grep -i error`
4. **Check dependencies**: Redis, Celery, external APIs

### Celery Workers Stuck/Down
1. **Check worker count**: `celery -A config inspect ping`
2. **Restart workers**: `systemctl restart kriyopay-celery kriyopay-celery-beat`
3. **Check queue backlog**: `celery -A config inspect active_queues`
4. **Purge stuck tasks**: `celery -A config purge` (careful!)

### Security Incident (PII Exposure)
1. **Contain**: Revoke affected API keys, rotate secrets
2. **Assess**: Determine scope (which tenants, what data)
3. **Notify**: Legal, affected customers (within 72 hours per GDPR/DPDP)
4. **Document**: Create security incident report
4. **Remediate**: Fix root cause, improve controls

## Communication Templates

### Initial Status (post in #incident channel)
```
🚨 INCIDENT DECLARED - SEV-<level>
**Summary**: <one-line description>
**Impact**: <who/what affected>
**Started**: <timestamp>
**IC**: @<incident-commander>
**Status**: Investigating
```

### Status Update (every 30 min for SEV-1, hourly for SEV-2)
```
🔄 UPDATE - <timestamp>
**Status**: Investigating / Mitigating / Resolved
**Progress**: <what we know, what we're doing>
**ETA**: <estimated resolution time>
```

### Resolution
```
✅ RESOLVED - <timestamp>
**Root Cause**: <brief explanation>
**Fix**: <what was done>
**Duration**: <total incident time>
**Post-mortem**: <link to doc>
```

## Post-Mortem Template

```markdown
# Incident Post-Mortem: <title>

## Summary
- **Date**: YYYY-MM-DD
- **Duration**: Xh Ym
- **Severity**: SEV-<level>
- **Incident Commander**: @name
- **Responder(s)**: @names

## Timeline
| Time (UTC) | Event |
|------------|-------|
| HH:MM | Alert fired |
| HH:MM | IC acknowledged |
| HH:MM | Root cause identified |
| HH:MM | Fix deployed |
| HH:MM | Resolved |

## Root Cause
<Detailed technical explanation>

## Impact
- **Users affected**: X tenants, Y users
- **Data affected**: None / <description>
- **Revenue impact**: <if applicable>

## What Went Well
- <item 1>
- <item 2>

## What Could Be Improved
- <item 1>
- <item 2>

## Action Items
| Action | Owner | Due Date | Tracking |
|--------|-------|----------|----------|
| <description> | @name | YYYY-MM-DD | JIRA-XXX |
```

## Escalation Contacts

| Role | Name | Phone | Slack |
|------|------|-------|-------|
| Primary On-Call | | | @ |
| Secondary On-Call | | | @ |
| Engineering Lead | | | @ |
| Security Lead | | | @ |
| CTO | | | @ |

## Runbook Maintenance
- Review quarterly
- Update after each incident
- Test procedures in staging monthly