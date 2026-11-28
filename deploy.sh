#!/bin/bash
# KriyoPay Production Deployment Script
# Usage: ./deploy.sh [environment]
# Environment: production (default), staging

set -euo pipefail

ENVIRONMENT="${1:-production}"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🚀 Deploying KriyoPay to ${ENVIRONMENT}..."

# Check required files
if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
    echo "❌ .env file not found. Please copy .env.docker.example to .env and configure it."
    exit 1
fi

# Load environment variables
source "${PROJECT_DIR}/.env"

# Validate required variables
required_vars=(
    "POSTGRES_PASSWORD"
    "SECRET_KEY"
    "ALLOWED_HOSTS"
    "CSRF_TRUSTED_ORIGINS"
    "DOMAIN"
    "NEXT_PUBLIC_API_URL"
    "WEBHOOK_FERNET_KEY"
)

for var in "${required_vars[@]}"; do
    if [[ -z "${!var:-}" ]]; then
        echo "❌ Required variable ${var} is not set in .env"
        exit 1
    fi
done

echo "✅ Environment variables validated"

# Create necessary directories
mkdir -p "${PROJECT_DIR}/certbot/conf" "${PROJECT_DIR}/certbot/www"
mkdir -p "${PROJECT_DIR}/nginx/conf.d"

# Generate SSL certificates if not present
if [[ ! -f "${PROJECT_DIR}/certbot/conf/live/${DOMAIN}/fullchain.pem" ]]; then
    echo "🔐 Generating SSL certificates for ${DOMAIN}..."
    
    # Start nginx temporarily for ACME challenge
    docker compose up -d nginx
    sleep 5
    
    # Request certificates
    docker compose run --rm certbot certonly \
        --webroot -w /var/www/certbot \
        --email "admin@${DOMAIN}" \
        --agree-tos \
        --no-eff-email \
        -d "${DOMAIN}"
    
    # Reload nginx with certificates
    docker compose exec nginx nginx -s reload
    echo "✅ SSL certificates generated"
else
    echo "✅ SSL certificates already exist"
fi

# Build and start services
echo "🔨 Building Docker images..."
docker compose build --parallel

echo "🚀 Starting services..."
docker compose up -d

# Wait for services to be healthy
echo "⏳ Waiting for services to be healthy..."
sleep 10

# Run database migrations
echo "🗄️ Running database migrations..."
docker compose exec -T backend python manage.py migrate --noinput

# Collect static files
echo "📦 Collecting static files..."
docker compose exec -T backend python manage.py collectstatic --noinput

# Create superuser if needed (only for first deployment)
if [[ "${CREATE_SUPERUSER:-false}" == "true" ]]; then
    echo "👤 Creating admin superuser..."
    docker compose exec -T backend python manage.py bootstrap_super_admin admin@${DOMAIN}
fi

# Health checks
echo "🏥 Running health checks..."
for i in {1..30}; do
    if curl -sf "https://${DOMAIN}/health" > /dev/null; then
        echo "✅ Health check passed"
        break
    fi
    if [[ $i -eq 30 ]]; then
        echo "❌ Health check failed after 30 attempts"
        docker compose logs --tail=50
        exit 1
    fi
    sleep 2
done

echo "
╔══════════════════════════════════════════════════════════════╗
║  🎉 KriyoPay deployed successfully!                           ║
║  🌐 Frontend: https://${DOMAIN}                                ║
║  🔧 Backend API: https://${DOMAIN}/api/v1/                     ║
║  📊 Admin Console: https://${DOMAIN}/admin-console             ║
╚══════════════════════════════════════════════════════════════╝
"