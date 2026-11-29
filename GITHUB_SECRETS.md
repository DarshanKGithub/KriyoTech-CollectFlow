# GitHub Actions Secrets Configuration

This document lists all the secrets required for the CI/CD pipelines to work correctly.

## Required Secrets for CI/CD

### AWS Credentials
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `AWS_ACCESS_KEY_ID` | AWS access key for deployment | `AKIA...` |
| `AWS_SECRET_ACCESS_KEY` | AWS secret key | `wJalrXUtnFEMI/K7MDENG/bPxRfiCY...` |
| `AWS_ACCOUNT_ID` | AWS account ID (12-digit) | `123456789012` |

### Docker Registry
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `GITHUB_TOKEN` | Automatically provided by GitHub Actions | `${{ secrets.GITHUB_TOKEN }}` |

### Terraform
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `TF_API_TOKEN` | Terraform Cloud API token (optional) | `abc123...` |

### Database
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `DB_PASSWORD` | RDS PostgreSQL master password | `your-secure-password-here` |

### Redis
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `REDIS_AUTH_TOKEN` | ElastiCache Redis auth token | `your-redis-auth-token` |

### SSL/TLS
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `ACM_CERTIFICATE_ARN` | ACM certificate ARN for ALB | `arn:aws:acm:ap-south-1:123456789012:certificate/...` |

### Monitoring
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `ALERT_EMAIL` | Email for CloudWatch alerts | `alerts@yourcompany.com` |
| `SENTRY_DSN` | Sentry DSN for error tracking | `https://xxx@o123456.ingest.sentry.io/123456` |

### External APIs
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `GOOGLE_MAPS_ROUTES_API_KEY` | Google Maps Routes API | `AIzaSy...` |
| `FLEET_GPS_WEBHOOK_SECRET` | Fleet GPS webhook signing secret | `your-webhook-secret` |
| `FLEET_TRACCAR_FORWARD_SECRET` | Traccar forward secret | `your-traccar-secret` |

### Application Secrets (Staging)
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `STAGING_DJANGO_SECRET_KEY` | Django secret key for staging | `django-insecure-...` |
| `STAGING_POSTGRES_PASSWORD` | Staging database password | `staging-db-password` |
| `STAGING_GEMINI_API_KEY` | Google Gemini API key | `AIzaSy...` |
| `STAGING_OPENAI_API_KEY` | OpenAI API key | `sk-...` |
| `STAGING_FIELD_ENCRYPTION_KEY` | Field encryption key | `base64-encoded-key` |
| `STAGING_WEBHOOK_FERNET_KEY` | Webhook encryption key | `fernet-key...` |
| `STAGING_RAZORPAY_KEY_SECRET` | Razorpay secret key | `rzp_test_...` |
| `STAGING_RAZORPAY_WEBHOOK_SECRET` | Razorpay webhook secret | `...` |
| `STAGING_WHATSAPP_APP_SECRET` | WhatsApp app secret | `...` |
| `STAGING_WHATSAPP_ACCESS_TOKEN` | WhatsApp access token | `...` |
| `STAGING_WHATSAPP_VERIFY_TOKEN` | WhatsApp verify token | `...` |
| `STAGING_GMAIL_CLIENT_SECRET` | Gmail OAuth client secret | `...` |
| `STAGING_GOOGLE_SIGNIN_CLIENT_SECRET` | Google Sign-in client secret | `...` |
| `STAGING_FIELD_ENCRYPTION_KEY_V2` | Field encryption key v2 | `...` |
| `STAGING_NEXTAUTH_SECRET` | NextAuth secret | `...` |
| `STAGING_GOOGLE_MAPS_ROUTES_API_KEY` | Google Maps API key | `...` |
| `STAGING_FLEET_GPS_WEBHOOK_SECRET` | Fleet GPS webhook secret | `...` |
| `STAGING_FLEET_TRACCAR_FORWARD_SECRET` | Traccar forward secret | `...` |

### Application Secrets (Production)
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `PROD_DJANGO_SECRET_KEY` | Django secret key for production | `django-insecure-...` |
| `PROD_POSTGRES_PASSWORD` | Production database password | `prod-db-password` |
| `PROD_GEMINI_API_KEY` | Google Gemini API key | `AIzaSy...` |
| `PROD_OPENAI_API_KEY` | OpenAI API key | `sk-...` |
| `PROD_FIELD_ENCRYPTION_KEY` | Field encryption key | `base64-encoded-key` |
| `PROD_WEBHOOK_FERNET_KEY` | Webhook encryption key | `fernet-key...` |
| `PROD_RAZORPAY_KEY_SECRET` | Razorpay secret key | `rzp_live_...` |
| `PROD_RAZORPAY_WEBHOOK_SECRET` | Razorpay webhook secret | `...` |
| `PROD_WHATSAPP_APP_SECRET` | WhatsApp app secret | `...` |
| `PROD_WHATSAPP_ACCESS_TOKEN` | WhatsApp access token | `...` |
| `PROD_WHATSAPP_VERIFY_TOKEN` | WhatsApp verify token | `...` |
| `PROD_GMAIL_CLIENT_SECRET` | Gmail OAuth client secret | `...` |
| `PROD_GOOGLE_SIGNIN_CLIENT_SECRET` | Google Sign-in client secret | `...` |
| `PROD_FIELD_ENCRYPTION_KEY_V2` | Field encryption key v2 | `...` |
| `PROD_NEXTAUTH_SECRET` | NextAuth secret | `...` |
| `PROD_GOOGLE_MAPS_ROUTES_API_KEY` | Google Maps API key | `...` |
| `PROD_FLEET_GPS_WEBHOOK_SECRET` | Fleet GPS webhook secret | `...` |
| `PROD_FLEET_TRACCAR_FORWARD_SECRET` | Traccar forward secret | `...` |
| `PROD_NEXTAUTH_SECRET` | NextAuth secret | `...` |

### S3 Storage
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `S3_ACCESS_KEY` | S3 access key for backups | `AKIA...` |
| `S3_SECRET_KEY` | S3 secret key | `...` |
| `S3_REGION` | S3 region | `us-east-1` |
| `S3_ENDPOINT_URL` | S3 endpoint (for MinIO/DO Spaces) | `https://s3.amazonaws.com` |

### Vault/Doppler (Optional)
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `VAULT_ADDR` | HashiCorp Vault address | `https://vault.yourcompany.com` |
| `VAULT_TOKEN` | Vault authentication token | `hvs.xxx...` |
| `VAULT_NAMESPACE` | Vault namespace | `team/kriyopay` |
| `VAULT_ROLE` | Vault AppRole role ID | `kriyopay-app` |
| `VAULT_SECRET_ID` | Vault AppRole secret ID | `...` |
| `VAULT_MOUNT` | Vault KV mount path | `secret` |
| `DOPPLER_TOKEN` | Doppler API token | `dp.st.xxx...` |
| `DOPPLER_PROJECT` | Doppler project name | `kriyopay` |
| `DOPPLER_CONFIG` | Doppler config name | `production` |

### Slack Notifications
| Secret Name | Description | Example |
|-------------|-------------|---------|
| `SLACK_WEBHOOK_URL` | Slack incoming webhook URL | `https://hooks.slack.com/services/...` |

---

## How to Add Secrets in GitHub

1. Go to your repository on GitHub
2. Navigate to **Settings** → **Secrets and variables** → **Actions**
2. Click **New repository secret**
3. Add each secret from the tables above

### For Environment-Specific Secrets

Use **Environment secrets** for environment-specific values:

1. Go to **Settings** → **Environments**
2. Create `staging` and `production` environments
3. Add environment-specific secrets to each environment

### Example: Staging Environment Secrets
- `STAGING_DJANGO_SECRET_KEY`
- `STAGING_POSTGRES_PASSWORD`
- `STAGING_GEMINI_API_KEY`
- etc.

### Example: Production Environment Secrets
- `PROD_DJANGO_SECRET_KEY`
- `PROD_POSTGRES_PASSWORD`
- `PROD_GEMINI_API_KEY`
- etc.

---

## Required IAM Permissions for Deployment

The AWS credentials used for deployment need the following permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:*",
        "ecr:*",
        "elasticloadbalancing:*",
        "ec2:Describe*",
        "ec2:CreateTags",
        "rds:*",
        "elasticache:*",
        "s3:*",
        "iam:CreateRole",
        "iam:AttachRolePolicy",
        "iam:PutRolePolicy",
        "iam:PassRole",
        "logs:*",
        "cloudwatch:*",
        "sns:*",
        "secretsmanager:*",
        "ssm:*",
        "autoscaling:*",
        "application-autoscaling:*",
        "acm:DescribeCertificate",
        "route53:*",
        "cloudformation:*"
      ],
      "Resource": "*"
    }
  ]
}
```

---

## Quick Setup Checklist

- [ ] Add all AWS credentials
- [ ] Add database and Redis passwords
- [ ] Add SSL certificate ARN
- [ ] Add Sentry DSN
- [ ] Add external API keys
- [ ] Add staging environment secrets
- [ ] Add production environment secrets
- [ ] Add S3 backup credentials
- [ ] Add Vault/Doppler credentials (if using)
- [ ] Add Slack webhook for notifications
- [ ] Configure Terraform state bucket and DynamoDB lock table
- [ ] Test deployment to staging
- [ ] Test deployment to production