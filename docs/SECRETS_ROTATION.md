# Secrets Rotation Guide

## Overview

This document describes the process for rotating secrets in the KriyoPay platform. Regular rotation reduces the blast radius of credential leaks and is a security best practice.

## Secret Categories

### 1. Application Secrets (Rotate Quarterly)

| Secret | Purpose | Rotation Command |
|--------|---------|------------------|
| `DJANGO_SECRET_KEY` | Django signing, CSRF, sessions | `rotate_secrets --secret-type django` |
| `NEXTAUTH_SECRET` | NextAuth.js session encryption | `rotate_secrets --secret-type jwt` |
| `WEBHOOK_FERNET_KEY` | Encrypt webhook signing secrets | `rotate_secrets --secret-type fernet` |
| `ERP_CREDENTIALS_KEY` | Encrypt ERP connection credentials | `rotate_secrets --secret-type fernet` |

### 2. Webhook & Integration Secrets (Rotate Semi-Annually)

| Secret | Purpose | Rotation Notes |
|--------|---------|----------------|
| `RAZORPAY_WEBHOOK_SECRET` | Verify Razorpay webhooks | Update in Razorpay dashboard after rotation |
| `FLEET_GPS_WEBHOOK_SECRET` | Sign GPS provider payloads | Coordinate with GPS provider |
| `FLEET_TRACCAR_FORWARD_SECRET` | Traccar position forwarding | Update Traccar config |
| `WHATSAPP_VERIFY_TOKEN` | WhatsApp webhook verification | Update in Meta developer console |
| `WHATSAPP_APP_SECRET` | WhatsApp app secret | Update in Meta developer console |

### 3. External Service Credentials (Per Provider Policy)

| Secret | Rotation Method |
|--------|-----------------|
| `SENTRY_DSN` | Sentry dashboard → Project Settings → Client Keys |
| `OPENAI_API_KEY` | OpenAI dashboard → API Keys |
| `GEMINI_API_KEY` | Google AI Studio → API Keys |
| `GOOGLE_GMAIL_CLIENT_FILE` | Google Cloud Console → OAuth 2.0 Client IDs |
| `GOOGLE_SIGNIN_CLIENT_FILE` | Google Cloud Console → OAuth 2.0 Client IDs |
| `ZOHO_SMTP_APP_PASSWORD` | Zoho Mail → App Passwords |
| `RAZORPAY_KEY_ID/SECRET` | Razorpay Dashboard → Settings → API Keys |
| `EMAIL_HOST_PASSWORD` | Email provider (Titan/Zoho) |

## Rotation Procedure

### Development Environment

```bash
# Generate new secrets
cd backend
./venv/bin/python manage.py rotate_secrets --secret-type all --format env > new_secrets.env

# Review and update .env
cat new_secrets.env
# Manually copy needed values to .env

# Restart services
docker-compose restart backend frontend
```

### Production Environment

1. **Generate new secrets** using the management command
2. **Update secret manager** (AWS Secrets Manager / HashiCorp Vault / Azure Key Vault)
3. **Deploy updated secrets** to Kubernetes/ECS via secret injection
4. **Rotate external service credentials** in provider dashboards
5. **Verify** all services start correctly with new secrets
6. **Monitor** error logs for 24 hours post-rotation

### Zero-Downtime Rotation for Encryption Keys

For `WEBHOOK_FERNET_KEY` and `ERP_CREDENTIALS_KEY`:

1. Generate new key
2. Add new key to secret manager with version suffix (e.g., `WEBHOOK_FERNET_KEY_v2`)
3. Update application to support multiple key versions (try new, fallback to old)
4. Deploy application
5. Re-encrypt existing data with new key (background job)
6. Remove old key after verification

## Automation

### Scheduled Rotation (GitHub Actions Example)

```yaml
# .github/workflows/secrets-rotation.yml
name: Quarterly Secrets Rotation
on:
  schedule:
    - cron: '0 2 1 */3 *'  # Quarterly at 2 AM UTC

jobs:
  rotate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Generate secrets
        run: |
          cd backend
          pip install -r requirements.txt
          python manage.py rotate_secrets --secret-type django,fernet,jwt --format json > secrets.json
      - name: Update AWS Secrets Manager
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: ap-south-1
      - name: Store secrets
        run: |
          aws secretsmanager put-secret-value \
            --secret-id kriyopay/production/django \
            --secret-string "$(jq -r .DJANGO_SECRET_KEY secrets.json)"
          # ... repeat for other secrets
```

## Emergency Rotation

If a secret is compromised:

1. **Immediately** generate replacement using `rotate_secrets`
2. **Update** secret manager and deploy within 1 hour
3. **Revoke** compromised credentials in provider dashboards
4. **Audit** access logs for suspicious activity
5. **Document** incident in security log

## Verification Checklist

After rotation, verify:

- [ ] Backend starts without errors
- [ ] Frontend can authenticate
- [ ] Webhook endpoints accept signatures
- [ ] ERP integrations connect
- [ ] Email sending works
- [ ] Payment webhooks process
- [ ] GPS data ingestion works
- [ ] No 500 errors in logs for 30 minutes

## Secret Storage Requirements

| Environment | Storage |
|-------------|---------|
| Development | `.env` file (gitignored) |
| Staging | AWS Secrets Manager / HashiCorp Vault |
| Production | AWS Secrets Manager / HashiCorp Vault with automatic rotation |

Never commit secrets to version control. The `.env` file is in `.gitignore`.