# Disaster Recovery Runbook

## Overview
This runbook covers disaster recovery procedures for the KriyoPay platform. It assumes a complete regional outage requiring failover to a backup region.

## Recovery Objectives

| Metric | Target | Measurement |
|--------|--------|-------------|
| **RPO** (Recovery Point Objective) | 1 hour | Maximum data loss |
| **RTO** (Recovery Time Objective) | 4 hours | Maximum downtime |
| **Backup Frequency** | Every 6 hours | Automated pg_dump to S3 |
| **Backup Retention** | 30 days local, 1 year S3 | Automated cleanup |

## Architecture

```
Primary Region (Mumbai)          DR Region (Hyderabad)
┌─────────────────────┐          ┌─────────────────────┐
│  PostgreSQL Primary │─────────▶│  PostgreSQL Replica │
│  (Async Replication)│          │  (Hot Standby)      │
└─────────────────────┘          └─────────────────────┘
         │                                │
         ▼                                ▼
┌─────────────────────┐          ┌─────────────────────┐
│  Redis Primary      │─────────▶│  Redis Replica      │
└─────────────────────┘          └─────────────────────┘
         │                                │
         ▼                                ▼
┌─────────────────────┐          ┌─────────────────────┐
│  App Servers (3+)   │          │  App Servers (2+)   │
│  (Active)           │          │  (Warm Standby)     │
└─────────────────────┘          └─────────────────────┘
```

## DR Failover Procedure

### Prerequisites
- [ ] DR region infrastructure provisioned (Terraform)
- [ ] PostgreSQL replica configured and replicating
- [ ] Redis replica configured
- [ ] S3 bucket accessible from DR region
- [ ] DNS failover configured (Route53/Cloudflare)
- [ ] Secrets replicated to DR region (AWS Secrets Manager cross-region)

### Step 1: Assess & Declare Disaster (0-30 min)
```
1. Confirm primary region is unreachable:
   - Health checks failing for > 5 minutes
   - Multiple AZs affected
   - Cloud provider status page confirms outage

2. Declare disaster in #incident-dr channel
3. Assign DR Coordinator
4. Notify stakeholders: "DR failover initiated, ETA 4 hours"
```

### Step 2: Promote Database Replica (30-60 min)
```bash
# On DR region PostgreSQL replica server
# 1. Check replication status
psql -h $DR_POSTGRES_HOST -U $POSTGRES_USER -c "
SELECT pg_is_in_recovery(), pg_last_wal_receive_lsn(), pg_last_wal_replay_lsn();
"

# 2. Promote to primary
pg_ctl promote -D /var/lib/postgresql/16/main

# 3. Verify promotion
psql -h $DR_POSTGRES_HOST -U $POSTGRES_USER -c "SELECT pg_is_in_recovery();"
# Should return 'f' (false = primary)
```

### Step 3: Update Application Configuration (60-90 min)
```bash
# Update environment variables in DR region
export POSTGRES_HOST=$DR_POSTGRES_HOST
export POSTGRES_REPLICA_HOST=""  # No replica in DR
export REDIS_URL=$DR_REDIS_URL
export DJANGO_ALLOWED_HOSTS="api.kriyopay.com,dr-api.kriyopay.com"

# Restart application services
systemctl restart kriyopay-backend
systemctl restart kriyopay-celery kriyopay-celery-beat
systemctl restart kriyopay-frontend
```

### Step 4: DNS Failover (90-120 min)
```bash
# Update DNS to point to DR region
# Using AWS Route53:
aws route53 change-resource-record-sets \
  --hosted-zone-id $HOSTED_ZONE_ID \
  --change-batch file://dr-failover-dns.json

# dr-failover-dns.json:
{
  "Changes": [{
    "Action": "UPSERT",
    "ResourceRecordSet": {
      "Name": "api.kriyopay.com",
      "Type": "A",
      "TTL": 60,
      "ResourceRecords": [{"Value": "<DR_REGION_ALB_IP>"}]
    }
  }]
}

# Verify DNS propagation
dig api.kriyopay.com +short
```

### Step 5: Validate Services (120-180 min)
```bash
# Run health checks
curl -s https://api.kriyopay.com/api/v1/health/full | jq
curl -s https://api.kriyopay.com/api/v1/health/ready | jq

# Test critical flows
# 1. User login
# 2. Invoice creation
# 3. Payment processing
# 4. Webhook delivery

# Run smoke tests
cd backend && pytest tests/smoke/ -v
```

### Step 6: Data Integrity Check (180-240 min)
```bash
# Verify data consistency
psql -h $DR_POSTGRES_HOST -U $POSTGRES_USER -c "
SELECT 'tenants', count(*) FROM tenants
UNION ALL SELECT 'users', count(*) FROM accounts_user
UNION ALL SELECT 'invoices', count(*) FROM invoices_invoice
UNION ALL SELECT 'payments', count(*) FROM payments_payment;
"

# Check for replication lag data loss
# Compare last transaction timestamps
psql -h $DR_POSTGRES_HOST -U $POSTGRES_USER -c "
SELECT max(created_at) FROM invoices_invoice;
"
```

### Step 7: Communication & Monitoring (240+ min)
```
1. Send all-clear notification to stakeholders
2. Update status page: "Service restored in DR region"
3. Monitor for 24 hours with enhanced alerting
4. Begin planning failback to primary region
```

## Failback Procedure

### When Primary Region Recovers
```
1. Verify primary region stability (24+ hours)
2. Set up replication from DR primary to original primary
3. Schedule maintenance window
4. Execute failback (reverse of failover)
5. Validate data consistency
6. Update DNS back to primary
```

## Backup Restoration (Alternative to Replica Failover)

### If Replica Unavailable - Restore from S3 Backup
```bash
# 1. Provision new PostgreSQL in DR region
# 2. Download latest backup
aws s3 cp s3://$BACKUP_S3_BUCKET/$BACKUP_S3_PREFIX/kriyopay_kriyopay_20260115_060000.sql.gz .

# 3. Decompress and restore
gunzip kriyopay_kriyopay_20260115_060000.sql.gz
psql -h $DR_POSTGRES_HOST -U $POSTGRES_USER -d kriyopay -f kriyopay_kriyopay_20260115_060000.sql

# 4. Continue with Step 3 above
```

## Testing Schedule

| Test | Frequency | Procedure |
|------|-----------|-----------|
| **Backup Restore Test** | Monthly | Restore latest backup to staging, verify data |
| **Replica Promotion Test** | Quarterly | Promote replica in DR, validate app |
| **Full DR Failover Test** | Semi-annually | Complete failover with DNS switch |
| **Failback Test** | After each DR test | Return to primary region |

## DR Test Checklist

```markdown
# DR Test - YYYY-MM-DD

## Pre-Test
- [ ] Stakeholders notified
- [ ] Test environment isolated
- [ ] Runbook reviewed with team

## During Test
- [ ] Disaster declared at HH:MM
- [ ] Replica promoted at HH:MM
- [ ] App config updated at HH:MM
- [ ] DNS failed over at HH:MM
- [ ] Health checks passing at HH:MM
- [ ] Data integrity verified at HH:MM
- [ ] Critical flows tested at HH:MM

## Post-Test
- [ ] Failback executed at HH:MM
- [ ] Lessons learned documented
- [ ] Runbook updated
- [ ] Action items created
```

## Contact Information

| System | Primary Contact | DR Contact |
|--------|----------------|------------|
| PostgreSQL | @db-admin | @dr-db-admin |
| Redis | @redis-admin | @dr-redis-admin |
| Kubernetes/AWS | @devops-lead | @dr-devops-lead |
| DNS | @network-admin | @dr-network-admin |
| Application | @backend-lead | @dr-backend-lead |

## Runbook Maintenance
- Review after each DR test
- Update infrastructure details quarterly
- Verify contact information monthly
- Test backup restoration monthly