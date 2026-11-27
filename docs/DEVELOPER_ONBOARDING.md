# Developer Onboarding Guide

Welcome to the KriyoPay development team! This guide will help you set up your development environment and understand our codebase.

## Prerequisites

- **Docker & Docker Compose** (recommended)
- **Python 3.12+**
- **Node.js 20+**
- **PostgreSQL 15+**
- **Redis 7+**
- **Git**

## Quick Start (Docker)

```bash
# Clone repository
git clone <repo-url>
cd KriyoTech-CollectFlow

# Start all services
docker-compose up -d

# Run migrations
docker-compose exec backend python manage.py migrate

# Create superuser (optional)
docker-compose exec backend python manage.py createsuperuser

# Access applications
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000/api/v1/docs/
# Admin: http://localhost:8000/admin/
```

## Local Development (Without Docker)

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
cp ../.env.example ../.env
# Edit .env with your local settings

# Run migrations
python manage.py migrate

# Start development server
python manage.py runserver 0.0.0.0:8000
```

### Frontend Setup

```bash
cd Frontend

# Install dependencies
npm ci

# Start development server
npm run dev
```

### Required Environment Variables

Create `.env` in project root:

```env
# Django
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# Database
POSTGRES_DB=kriyopay
POSTGRES_USER=kriyopay
POSTGRES_PASSWORD=kriyopay
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Redis
REDIS_URL=redis://localhost:6379/0

# JWT
JWT_ACCESS_TOKEN_MINUTES=30
JWT_REFRESH_TOKEN_DAYS=14

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
FRONTEND_BASE_URL=http://localhost:3000
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Email (use console backend for dev)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
```

## Project Structure

```
KriyoTech-CollectFlow/
├── backend/                 # Django REST API
│   ├── config/             # Project settings, URLs, middleware
│   ├── accounts/           # User auth, memberships
│   ├── tenants/            # Multi-tenant models
│   ├── invoices/           # Invoice processing, exceptions
│   ├── vendors/            # Vendor management
│   ├── procurement/        # POs, GRNs
│   ├── payments/           # Payment processing
│   ├── fleet/              # Vehicle tracking, trips
│   ├── admin_console/      # Super admin, billing
│   ├── phase3/             # Advanced features (AI, bank rec)
│   └── ...                 # Other apps
├── Frontend/               # Next.js 14 App Router
│   ├── src/
│   │   ├── app/           # App Router pages
│   │   ├── components/    # React components
│   │   ├── lib/           # Utilities, API client
│   │   └── e2e/           # Playwright tests
│   └── ...
├── docs/                   # Documentation
│   ├── adr/               # Architecture Decision Records
│   └── ...
└── docker-compose.yml
```

## Key Concepts

### Multi-Tenancy
- All data scoped to `Tenant` (workspace)
- `X-Workspace` header identifies tenant
- `X-Branch` header for branch-level isolation
- Custom managers enforce tenant filtering

### Authentication
- JWT access/refresh tokens (SimpleJWT)
- Token rotation on refresh
- Role-based access control (8 roles)
- Branch-scoped permissions

### Background Jobs
- Celery with Redis broker
- Celery Beat for scheduled tasks
- Priority queues: default, high, low
- Idempotent task design

## Development Workflow

### 1. Create Feature Branch
```bash
git checkout -b feature/your-feature-name
```

### 2. Make Changes
- Write tests first (TDD)
- Follow code style (ruff, eslint)
- Update documentation

### 3. Run Tests
```bash
# Backend
cd backend
pytest                    # All tests
pytest module/tests.py    # Specific module
pytest -k "test_name"     # Specific test

# Frontend
cd Frontend
npm test                  # Unit tests
npm run test:e2e          # Playwright E2E
```

### 4. Code Quality
```bash
# Backend
ruff check .              # Linting
ruff format .             # Formatting
mypy .                    # Type checking (if configured)

# Frontend
npm run lint              # ESLint
npm run typecheck         # TypeScript
```

### 5. Commit & Push
```bash
git add .
git commit -m "feat: add amazing feature"
git push origin feature/your-feature-name
```

### 6. Pull Request
- Fill PR template
- Link related issues
- Request review from team

## Code Style Guidelines

### Python (Backend)
- **Ruff** for linting/formatting (line length: 100)
- **Type hints** for all public functions
- **Docstrings** for public classes/methods
- **Relative imports** within apps

### TypeScript/React (Frontend)
- **ESLint + Prettier** for formatting
- **Strict TypeScript** (`strict: true`)
- **Functional components** with hooks
- **MUI v6** components (no legacy)

## Database Migrations

### Creating Migrations
```bash
python manage.py makemigrations app_name
```

### Review Checklist
- [ ] Migration is reversible
- [ ] No data loss on rollback
- [ ] Indexes for new foreign keys
- [ ] Default values for new non-nullable fields
- [ ] Test on staging copy

## Celery Tasks

### Creating Tasks
```python
# tasks.py
from celery import shared_task

@shared_task(bind=True, max_retries=3)
def my_task(self, arg1, arg2):
    try:
        # Idempotent operation
        return result
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)
```

### Best Practices
- **Idempotent** by design (use DB locks)
- **Small, focused** tasks
- **Exponential backoff** for retries
- **Monitor** with Flower (if available)

## Debugging Tips

### Backend
- Use `pdb` or `breakpoint()` for debugging
- Check `backend.log` for errors
- Use Django Debug Toolbar (if installed)
- Check Celery logs: `docker-compose logs celery`

### Frontend
- React DevTools for component inspection
- Network tab for API calls
- Console for React errors
- Playwright trace for E2E debugging

## Common Commands

```bash
# Backend
python manage.py shell                  # Django shell
python manage.py dbshell                # PostgreSQL shell
python manage.py createsuperuser        # Admin user
python manage.py collectstatic          # Static files
python manage.py makemigrations         # Create migrations
python manage.py migrate                # Apply migrations
python manage.py runserver 0.0.0.0:8000 # Dev server

# Celery
celery -A config worker -l info         # Worker
celery -A config beat -l info           # Beat scheduler
celery -A config flower                 # Monitoring (if installed)

# Frontend
npm run dev                             # Dev server
npm run build                           # Production build
npm run lint                            # Lint
npm run typecheck                       # Type check
npm run test                            # Unit tests
npm run test:e2e                        # E2E tests
npm run test:e2e:ui                     # Playwright UI

# Docker
docker-compose up -d                    # Start all
docker-compose logs -f backend          # Backend logs
docker-compose exec backend bash        # Backend shell
docker-compose down -v                  # Stop + remove volumes
```

## Getting Help

- **Slack**: #kriyopay-dev
- **Wiki**: Internal Confluence
- **Issues**: GitHub Issues
- **On-call**: Check PagerDuty schedule

## Useful Links

- [API Documentation](/api/v1/docs/)
- [Architecture Decision Records](./adr/)
- [API Reference](./API_REFERENCE.md)
- [Deployment Runbook](./DEPLOYMENT_RUNBOOK.md)
- [Incident Response](./INCIDENT_RESPONSE_RUNBOOK.md)

---

*Welcome to the team! 🎉*