# Deployment Runbook

## Overview
Standard deployment procedures for the KriyoPay platform.

## Environments

| Environment | Purpose | URL | Auto-Deploy |
|-------------|---------|-----|-------------|
| Development | Local development | http://localhost:3000 | N/A |
| Staging | Pre-production testing | https://staging.kriyopay.com | On merge to `develop` |
| Production | Live customer traffic | https://api.kriyopay.com | On tag `v*` |

## Pre-Deployment Checklist

### Code Quality
- [ ] All tests pass (`pytest` backend, `npm test` frontend)
- [ ] Linting passes (`npm run lint`, `ruff check`)
- [ ] Type checking passes (`npm run typecheck`, `mypy`)
- [ ] Security scan clean (`pip-audit`, `safety`, `npm audit`)
- [ ] No hardcoded secrets in code

### Database
- [ ] Migrations generated: `python manage.py makemigrations`
- [ ] Migrations reviewed for backward compatibility
- [ ] No `RunSQL` with destructive operations
- [ ] Data migrations tested on staging copy

### Configuration
- [ ] Environment variables updated in target environment
- [ ] Feature flags configured
- [ ] Secrets rotated if needed
- [ ] Health check endpoints accessible

## Deployment Steps

### Backend (Django)

```bash
# 1. Pull latest code
git fetch origin
git checkout <tag-or-branch>

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run migrations (with --check first)
python manage.py migrate --check
python manage.py migrate

# 4. Collect static files
python manage.py collectstatic --noinput

# 5. Restart services
systemctl restart kriyopay-backend
systemctl restart kriyopay-celery kriyopay-celery-beat

# 6. Verify health
curl -f https://api.kriyopay.com/api/v1/health/full
```

### Frontend (Next.js)

```bash
# 1. Install dependencies
npm ci

# 2. Build
npm run build

# 3. Run tests
npm test

# 4. Deploy to Vercel/container
vercel --prod
# OR
docker build -t kriyopay-frontend .
docker push registry.kriyopay.com/frontend:<tag>
kubectl set image deployment/frontend frontend=registry.kriyopay.com/frontend:<tag>
```

### Database Migrations (Production)

```bash
# For zero-downtime migrations:
# 1. Add new columns/tables (no locking)
# 2. Deploy code that writes to both old and new
# 3. Backfill data (background job)
# 4. Deploy code that reads from new
# 5. Drop old columns/tables (next release)

# Example safe migration:
# class Migration(migrations.Migration):
#     operations = [
#         migrations.AddField(
#             model_name='invoice',
#             name='new_field',
#             field=models.CharField(max_length=100, null=True, blank=True),
#         ),
#     ]
```

## Rollback Procedure

### Backend Rollback
```bash
# 1. Revert to previous tag
git checkout <previous-tag>

# 2. Revert migrations if needed
python manage.py migrate <app> <previous-migration>

# 3. Restart services
systemctl restart kriyopay-backend kriyopay-celery kriyopay-celery-beat

# 4. Verify
curl -f https://api.kriyopay.com/api/v1/health/full
```

### Frontend Rollback
```bash
# Vercel
vercel rollback <deployment-url>

# Kubernetes
kubectl rollout undo deployment/frontend
```

### Database Rollback (Emergency)
```bash
# ONLY if data corruption - restores from backup
# 1. Stop application
systemctl stop kriyopay-backend kriyopay-celery kriyopay-celery-beat

# 2. Restore from latest backup
./manage.py restore_db /path/to/backup.sql.gz --confirm

# 3. Restart application
systemctl start kriyopay-backend kriyopay-celery kriyopay-celery-beat
```

## Post-Deployment Verification

### Automated Checks (run in CI/CD)
```bash
# Health checks
curl -f https://api.kriyopay.com/api/v1/health/live
curl -f https://api.kriyopay.com/api/v1/health/ready
curl -f https://api.kriyopay.com/api/v1/health/full

# Smoke tests
pytest tests/smoke/ -v

# Critical user flows
# - User login
# - Invoice upload
# - Payment creation
# - Webhook delivery
```

### Manual Verification (Production)
- [ ] Login as admin user
- [ ] Create test invoice
- [ ] Verify email delivery
- [ ] Check Sentry for new errors
- [ ] Monitor Grafana for 30 minutes
- [ ] Verify Celery tasks processing

## Monitoring During Deployment

### Key Metrics to Watch
| Metric | Normal | Alert Threshold |
|--------|--------|-----------------|
| API Latency (p95) | < 500ms | > 2s |
| Error Rate | < 0.1% | > 1% |
| DB Connections | < 80% | > 90% |
| Celery Queue Depth | < 100 | > 1000 |
| Redis Memory | < 70% | > 85% |

### Grafana Dashboards
- **KriyoPay Overview**: `https://grafana.kriyopay.com/d/kriyopay-overview`
- **Database**: `https://grafana.kriyopay.com/d/postgres`
- **Celery**: `https://grafana.kriyopay.com/d/celery`

## Deployment Communication

### Pre-Deployment (24 hours before)
```
Channel: #deployments
Subject: 📅 Scheduled Deployment - vX.Y.Z - YYYY-MM-DD HH:MM UTC

**Changes**: <link to changelog>
**Impact**: <user-facing changes>
**Rollback Plan**: <link to rollback procedure>
**On-Call**: @name
```

### Deployment Start
```
Channel: #deployments
Subject: 🚀 Deployment Started - vX.Y.Z

**Started**: HH:MM UTC
**Deployer**: @name
**ETA**: HH:MM UTC
```

### Deployment Complete
```
Channel: #deployments
Subject: ✅ Deployment Complete - vX.Y.Z

**Completed**: HH:MM UTC
**Duration**: XX minutes
**Verification**: All health checks passing
**Next Steps**: Monitor for 30 minutes
```

### Deployment Failed
```
Channel: #deployments
Subject: ❌ Deployment Failed - vX.Y.Z

**Failed at**: HH:MM UTC
**Step**: <which step failed>
**Error**: <error message>
**Rollback**: Initiated / Manual intervention needed
**On-Call**: @name paged
```

## Emergency Hotfix Deployment

For critical production bugs (SEV-1):

```bash
# 1. Create hotfix branch from production tag
git checkout vX.Y.Z -b hotfix/critical-bug

# 2. Make minimal fix
# 3. Test locally
# 4. Push and create PR with "hotfix" label
# 5. Expedited review (1 approver)
# 6. Merge and tag: vX.Y.Z+1
# 7. CI/CD deploys automatically
# 8. Verify fix in production
# 9. Backport to develop branch
```

## Deployment Tools

| Tool | Purpose |
|------|---------|
| GitHub Actions | CI/CD pipelines |
| Terraform | Infrastructure as Code |
| kubectl/Helm | Kubernetes deployments |
| pg_dump/pg_restore | Database backup/restore |
| AWS CLI | S3, Route53, Secrets Manager |
| Sentry | Error tracking |
| Grafana | Metrics & alerting |

## Runbook Maintenance
- Update after each deployment process change
- Review quarterly
- Test rollback procedure monthly