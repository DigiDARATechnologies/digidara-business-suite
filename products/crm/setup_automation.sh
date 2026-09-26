#!/bin/bash
# CRM Setup Automation Script
# This script helps prevent configuration drift by standardizing the setup process

set -e

echo "Digidara CRM Setup Automation"
echo "=================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_success() {
    echo -e "${GREEN}[+] $1${NC}"
}

print_error() {
    echo -e "${RED}[ERROR] $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}[WARNING] $1${NC}"
}

# Check if .env file exists
if [ ! -f .env ]; then
    print_warning ".env file not found. Creating from .env.example..."
    cp .env.example .env
    print_success "Created .env file from template"
    print_warning "Please edit .env file with your actual configuration before continuing"
    exit 1
fi

# Check if required security keys are set
print_success "Checking security configuration..."
if grep -q "replace_with_a_random_secret" .env || grep -q "replace_with_a_different_random_secret" .env; then
    print_warning "Security keys not properly set. Generating secure random keys..."
    
    # Generate secure keys
    SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
    JWT_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
    
    # Update .env file
    sed -i "s/SECRET_KEY=replace_with_a_random_secret/SECRET_KEY=$SECRET_KEY/" .env
    sed -i "s/JWT_SECRET_KEY=replace_with_a_different_random_secret/JWT_SECRET_KEY=$JWT_SECRET_KEY/" .env
    
    print_success "Generated and set security keys"
else
    print_success "Security keys already configured"
fi

# Check other placeholder values
PLACEHOLDER_COUNT=$(grep -c "replace_with_" .env || true)
if [ "$PLACEHOLDER_COUNT" -gt 0 ]; then
    print_warning "Found $PLACEHOLDER_COUNT placeholder values in .env"
    print_warning "Please review and update these values before production deployment"
    grep "replace_with_" .env || true
fi

# Check Docker
print_success "Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    print_error "Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

print_success "Docker and Docker Compose are installed"

# Check if shared infrastructure is running
print_success "Checking shared infrastructure..."
if ! docker ps | grep -q "shared-mysql"; then
    print_warning "Shared MySQL container not running. Starting infrastructure..."
    cd ../infrastructure
    docker compose up -d
    cd ../crm
    print_success "Shared infrastructure started"
else
    print_success "Shared infrastructure is running"
fi

# Apply database migrations
print_success "Applying database migrations..."
if [ -f "backend/migrations/20260925_google_oidc_login.sql" ]; then
    echo "Applying Google OIDC login migration..."
    docker exec -i shared-mysql mysql -u root -p${DB_PASSWORD} digidara_crm12 < backend/migrations/20260925_google_oidc_login.sql
    print_success "Google OIDC login migration applied"
fi

if [ -f "backend/migrations/20260925_tenant_roles_permissions.sql" ]; then
    echo "Applying tenant roles permissions migration..."
    docker exec -i shared-mysql mysql -u root -p${DB_PASSWORD} digidara_crm12 < backend/migrations/20260925_tenant_roles_permissions.sql
    print_success "Tenant roles permissions migration applied"
fi

# Check if admin user exists
print_success "Checking admin user..."
ADMIN_EXISTS=$(docker exec shared-mysql mysql -u root -p${DB_PASSWORD} -N -s -e "SELECT COUNT(*) FROM digidara_crm12.users WHERE role='admin'" 2>/dev/null || echo "0")

if [ "$ADMIN_EXISTS" -eq 0 ]; then
    print_warning "No admin user found. Running seed script..."
    docker exec crm-backend-1 python seed.py
    print_success "Admin user created"
else
    print_success "Admin user already exists"
fi

# Build and start containers
print_success "Building Docker containers..."
docker compose build

print_success "Starting Docker containers..."
docker compose down
docker compose up -d

# Wait for services to be healthy
print_success "Waiting for services to start..."
sleep 10

# Check service health
print_success "Checking service health..."
BACKEND_HEALTH=$(curl -s http://localhost:5002/api/health || echo "failed")
if [ "$BACKEND_HEALTH" = '{"app":"Digidara CRM","ok":true}' ]; then
    print_success "Backend is healthy"
else
    print_error "Backend health check failed"
    docker logs crm-backend-1 --tail 20
fi

FRONTEND_CHECK=$(curl -s http://localhost:8081 | head -1 || echo "failed")
if [[ "$FRONTEND_CHECK" == *"<!doctype html>"* ]]; then
    print_success "Frontend is accessible"
else
    print_error "Frontend check failed"
    docker logs crm-frontend-1 --tail 20
fi

# Final status
echo ""
echo "=================================="
print_success "CRM Setup Complete!"
echo "=================================="
echo ""
echo "Access Points:"
echo "  Frontend: http://localhost:8081"
echo "  Backend:  http://localhost:5002"
echo "  Bot:      http://localhost:3002"
echo ""
echo "Next Steps:"
echo "  1. Review .env file and update any remaining placeholder values"
echo "  2. Access the CRM at http://localhost:8081"
echo "  3. Login with admin credentials (check .env for INITIAL_ADMIN_*)"
echo "  4. Configure WhatsApp/Google integrations in Settings if needed"
echo ""
print_warning "For production deployment, ensure all security keys and credentials are properly configured"
echo ""