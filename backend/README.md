# KriyoPay Backend

Industry-standard Django project structure for the KriyoPay Business Operations Platform.

## Architecture Overview

```
backend/
├── apps/                    # Domain-driven apps
│   ├── core/               # Shared utilities, health, permissions
│   ├── accounts/           # Authentication, users, roles, MFA
│   ├── tenants/            # Multi-tenancy, workspaces, branches
│   ├── fleet/              # Fleet management domain (14 sub-apps)
│   ├── finance/            # Invoices, payments, ledger, tax
│   ├── operations/         # Dispatch, scheduling, routing
│   ├── compliance/         # Documents, e-way bills, e-invoice, GSTR
│   ├── integrations/       # External APIs (ERP, WhatsApp, GPS, etc.)
│   └── infrastructure/     # Celery, Redis, storage, monitoring
├── config/                  # Project configuration
│   ├── settings/           # Environment-specific settings
│   ├── urls/               # Root URL routing
│   ├── wsgi.py             # WSGI entry point
│   └── asgi.py             # ASGI entry point (WebSocket support)
├── tests/                   # Test suites
│   ├── unit/               # Unit tests
│   ├── integration/        # Integration tests
│   └── e2e/                # End-to-end tests
├── scripts/                 # Management scripts
├── docs/                    # Documentation
├── requirements.txt         # Python dependencies
├── pyproject.toml           # Tool configuration
└── manage.py               # Django management
```

## Domain Structure

### Fleet Domain (14 Sub-apps)
Each sub-app is a bounded context with its own models, views, serializers, services, and tests:

| App | Responsibility | Branch | Team |
|-----|----------------|--------|------|
| `trips` | Trip lifecycle, dispatch, stops, manifests | `feature/extract-trips-domain` | Dispatch |
| `vehicles` | Vehicle registry, maintenance, tyres, workshops | `feature/extract-vehicles-domain` | Fleet Ops |
| `drivers` | Driver profiles, schedules, payroll, safety | `feature/extract-drivers-domain` | HR/Payroll |
| `tracking` | GPS, geofencing, real-time location | `feature/extract-tracking-domain` | IoT/Tracking |
| `compliance` | Documents, permits, fitness, PUC | `feature/extract-compliance-domain` | Compliance |
| `billing` | Contracts, invoices, collections, revenue | `feature/extract-billing-domain` | Finance/AR |
| `fuel` | Fuel indents, wallets, FASTag, fuel cards | `feature/extract-fuel-domain` | Finance/Ops |
| `marketplace` | Loads, bids, shippers, transporters | `feature/extract-marketplace-domain` | Business Dev |
| `ev` | EV charging, battery health, range | `feature/extract-ev-domain` | Sustainability |
| `cold_chain` | Temperature monitoring, excursions | `feature/extract-cold-chain-domain` | Specialized |
| `insurance` | Policies, claims, settlements | `feature/extract-insurance-domain` | Risk |
| `predictive` | ML predictions, sensor readings | `feature/extract-predictive-domain` | Data Science |
| `carbon` | Emissions tracking, green routing | `feature/extract-carbon-domain` | Sustainability |
| `market_truck` | Owner-operator management | `feature/extract-market-truck-domain` | Owner-Ops |

### Other Domains
- **Finance**: Invoices, Payments, Ledger, Settlements, Tax, Budgets
- **Operations**: Dispatch, Scheduling, Routing, Docks, Customer Portal
- **Compliance**: Documents, E-way Bills, E-Invoice, GSTR, Vehicle/Driver Docs
- **Integrations**: ERP, WhatsApp, Email, SMS, GPS, FASTag, Fuel Cards, Banking
- **Infrastructure**: Celery, Redis Cache, Storage, Monitoring, Logging, Security

## Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Node.js 20+ (for frontend)

### Installation

```bash
# Clone and enter backend
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
pip install -e ".[dev]"

# Environment setup
cp ../.env.example ../.env
# Edit .env with your settings

# Database
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Run development server
python manage.py runserver
```

### Environment Variables

```bash
# Required
DJANGO_SECRET_KEY=your-secret-key
DJANGO_ENV=development|staging|production
POSTGRES_DB=kriyopay
POSTGRES_USER=kriyopay
POSTGRES_PASSWORD=secure-password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
REDIS_URL=redis://localhost:6379/0
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Optional
STORAGE_BACKEND=local|s3
STORAGE_BUCKET_NAME=your-bucket
STORAGE_REGION=us-east-1
AWS_ACCESS_KEY_ID=xxx
AWS_SECRET_ACCESS_KEY=xxx

SENTRY_DSN=https://xxx@sentry.io/xxx
EMAIL_HOST=smtp.gmail.com
EMAIL_HOST_USER=xxx
EMAIL_HOST_PASSWORD=xxx

OPENAI_API_KEY=sk-xxx
GEMINI_API_KEY=xxx
```

## Development

### Code Quality
```bash
# Format
ruff format .

# Lint
ruff check .

# Type check
mypy .

# Security scan
bandit -r .
pip-audit
safety check
```

### Testing
```bash
# Unit tests
pytest tests/unit -v

# Integration tests
pytest tests/integration -v

# All tests with coverage
pytest --cov=apps --cov-report=html --cov-report=term-missing
```

### Database Migrations
```bash
# Create migration
python manage.py makemigrations apps.fleet.vehicles

# Apply migrations
python manage.py migrate

# Show migration status
python manage.py showmigrations
```

## Project Structure Details

### App Structure (Standard)
Each app follows this structure:
```
apps/<domain>/<app>/
├── __init__.py           # default_app_config
├── apps.py               # AppConfig
├── models.py             # Database models
├── views.py              # API views (DRF)
├── serializers.py        # DRF serializers
├── urls.py               # App URL routing
├── services.py           # Business logic (write operations)
├── selectors.py          # Read operations, queries
├── permissions.py        # Custom permissions
├── tests.py              # App-specific tests
└── migrations/           # Database migrations
```

### Naming Conventions
- **Models**: PascalCase, singular (`FleetVehicle`, `TripStop`)
- **Views**: PascalCase, suffix `View` (`VehicleListView`)
- **Serializers**: PascalCase, suffix `Serializer` (`VehicleSerializer`)
- **Services**: Verb-based (`create_vehicle`, `assign_driver`)
- **Selectors**: Noun-based (`get_vehicle`, `list_vehicles`)
- **URLs**: kebab-case, plural (`vehicles`, `trip-stops`)

### Settings Structure
```
config/settings/
├── __init__.py       # Auto-loads based on DJANGO_ENV
├── base.py           # Common settings
├── development.py    # Local development
├── staging.py        # Staging environment
└── production.py     # Production (hardened)
```

## Deployment

### Docker
```dockerfile
# Multi-stage build
FROM python:3.11-slim as builder
# ... build dependencies

FROM python:3.11-slim
# ... runtime
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
```

### Kubernetes
```yaml
# Deployment with HPA
apiVersion: apps/v1
kind: Deployment
spec:
  replicas: 3
  template:
    spec:
      containers:
      - name: backend
        image: ghcr.io/org/kriyopay-backend:latest
        envFrom:
        - secretRef:
            name: kriyopay-secrets
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
```

### Health Checks
- **Liveness**: `GET /api/v1/health/live`
- **Readiness**: `GET /api/v1/health/ready`
- **Full**: `GET /api/v1/health/full`
- **Metrics**: `GET /metrics` (Prometheus)

## Team Workflow & Branching Strategy

Each team works on their own feature branch, ensuring zero conflicts:

```bash
# Team Dispatch - works on trips & dispatch
git checkout feature/extract-trips-domain
# ... make changes, commit, push ...
# Create PR → review → merge to main

# Team Fleet Ops - works on vehicles & maintenance
git checkout feature/extract-vehicles-domain
# ... make changes, commit, push ...
# Create PR → review → merge to main

# Team HR/Payroll - works on drivers & payroll
git checkout feature/extract-drivers-domain
# ... make changes, commit, push ...
# Create PR → review → merge to main

# Team IoT/Tracking - works on GPS & geofencing
git checkout feature/extract-tracking-domain
# ... make changes, commit, push ...
# Create PR → review → merge to main

# Team Compliance - works on documents & AIS140
git checkout feature/extract-compliance-domain
# ... make changes, commit, push ...
# Create PR → review → merge to main

# Team Finance/AR - works on billing & invoices
git checkout feature/extract-billing-domain
# ... make changes, commit, push ...
# Create PR → review → merge to main
```

### Keeping Branches in Sync

```bash
# Rebase onto main regularly to avoid conflicts
git checkout feature/extract-trips-domain
git fetch origin
git rebase origin/main
git push --force-with-lease
```

## Contributing

1. Create feature branch: `git checkout -b feature/your-feature`
2. Follow code style: `ruff format && ruff check`
3. Add tests for new functionality
4. Ensure type safety: `mypy .`
5. Run full test suite: `pytest`
6. Create PR with description

## License

Proprietary - KriyoTech Labs