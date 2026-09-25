# CRM Setup Stabilization Guide

This guide addresses configuration drift between documentation, code, and actual deployment requirements.

## Critical Security Configuration Changes

### 1. Required Security Keys (NEW)

**Issue**: Recent code changes made `SECRET_KEY` and `JWT_SECRET_KEY` mandatory for production deployments.

**Impact**: Without these keys, the CRM backend will fail to start with:
```
RuntimeError: Secure application secrets are required: SECRET_KEY, JWT_SECRET_KEY
```

**Solution**: Generate and set these keys in your `.env` file:

```bash
# Generate secure random keys
python -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(32)); print('JWT_SECRET_KEY=' + secrets.token_urlsafe(32))"
```

Add the generated values to your `.env`:
```env
SECRET_KEY=your_generated_secret_key
JWT_SECRET_KEY=your_generated_jwt_secret_key
```

**Docker Compose Note**: These keys should be in your `.env` file (loaded via `env_file`), not hardcoded in `docker-compose.yml`. The environment file approach is more secure and follows best practices.

### 2. Database Schema Changes

**Issue**: Schema changes for tenant support and OAuth login require database updates.

**Required Migrations**:
1. `20260925_google_oidc_login.sql` - OAuth login tables
2. `20260925_tenant_roles_permissions.sql` - Tenant role permissions

**Apply Migrations**:
```bash
# Apply to existing database
docker exec -i shared-mysql mysql -u root -p${DB_PASSWORD} digidara_crm12 < backend/migrations/20260925_google_oidc_login.sql
docker exec -i shared-mysql mysql -u root -p${DB_PASSWORD} digidara_crm12 < backend/migrations/20260925_tenant_roles_permissions.sql
```

### 3. Schema.sql Updates

**Issue**: The main `schema.sql` file has been updated with tenant support and OAuth tables.

**Changes**:
- Added `tenants` table before `roles` table (correct dependency order)
- Added `tenant_id` to `roles` table with foreign key
- Added `tenant_id` to `role_permissions` table with foreign key
- Added `user_identities` table for OAuth providers
- Added `oauth_login_transactions` table for OAuth flow

**Fresh Install**: Running the updated `schema.sql` on a fresh database will work correctly.

**Existing Database**: Use the migration files instead of re-running `schema.sql`.

## Docker Compose Configuration

### Environment Variable Strategy

**Best Practice**: Use `.env` file for all sensitive configuration, not hardcoded values in `docker-compose.yml`.

**Current Implementation**:
```yaml
services:
  backend:
    env_file:
      - .env
    environment:
      # Override specific values for production safety
      FLASK_DEBUG: "0"
      FLASK_ENV: production
      JWT_COOKIE_SECURE: "1"
```

**Recommended**: Ensure your `.env` file contains all required variables:
```env
# Required security keys
SECRET_KEY=your_secure_random_key
JWT_SECRET_KEY=your_secure_random_jwt_key

# Database configuration
DB_HOST=shared-mysql
DB_PORT=3306
DB_USER=crm_app
DB_PASSWORD=your_db_password
DB_NAME=digidara_crm12

# Admin credentials (for initial setup)
INITIAL_ADMIN_EMAIL=admin@example.com
INITIAL_ADMIN_PASSWORD=secure_password_12_chars
```

## Port Configuration

**Issue**: Port 8080 is commonly used by other services.

**Solution**: Updated frontend port to 8081 in `docker-compose.yml`:
```yaml
frontend:
  ports:
    - "8081:80"  # Changed from 8080 to avoid conflicts
```

## Google OAuth Configuration

**New Feature**: Google Sign-In support is now available but disabled by default.

**Configuration** (in `.env`):
```env
# Enable Google OAuth
GOOGLE_OIDC_ENABLED=1
GOOGLE_OIDC_CLIENT_ID=your_google_client_id
GOOGLE_OIDC_CLIENT_SECRET=your_google_client_secret
GOOGLE_OIDC_REDIRECT_URI=http://localhost:5002/api/auth/google/callback
CRM_FRONTEND_URL=http://localhost:8081
```

**Setup Guide**: See `docs/GOOGLE_SIGN_IN.md` for complete setup instructions.

## Database Name Consistency

**Issue**: Documentation referenced `digidara_crm13` but actual deployment uses `digidara_crm12`.

**Fix**: Updated `schema.sql` to use `digidara_crm12` consistently.

**Configuration**: Ensure your `.env` matches:
```env
DB_NAME=digidara_crm12
```

## Startup Validation

The CRM now includes enhanced startup validation:

1. **Security Keys**: Validates that `SECRET_KEY` and `JWT_SECRET_KEY` are set and not placeholder values
2. **Schema Validation**: Checks that all required database tables exist
3. **Migration Status**: Verifies migrations are applied

**Error Messages**:
- Missing security keys: `RuntimeError: Secure application secrets are required...`
- Incomplete schema: `RuntimeError: MySQL schema is incomplete...`

## Stabilization Checklist

Before deploying or after pulling latest code:

- [ ] Generate and set `SECRET_KEY` and `JWT_SECRET_KEY` in `.env`
- [ ] Apply any new database migrations
- [ ] Update `.env.example` if new variables are added
- [ ] Verify port configuration doesn't conflict with other services
- [ ] Check database name consistency between config and schema
- [ ] Test backend startup: `curl http://localhost:5002/api/health`
- [ ] Test frontend access: `curl http://localhost:8081`

## Troubleshooting

### Backend fails to start
**Symptom**: Workers keep exiting with security key errors
**Solution**: Generate and set `SECRET_KEY` and `JWT_SECRET_KEY` in `.env`

### Database schema errors
**Symptom**: "MySQL schema is incomplete" error
**Solution**: Apply required migrations or re-run schema.sql on fresh database

### Port conflicts
**Symptom**: "port is already allocated" error
**Solution**: Update port mapping in `docker-compose.yml`

### Google OAuth not working
**Symptom**: Google Sign-In button not appearing or failing
**Solution**: Check `GOOGLE_OIDC_ENABLED=1` and verify Google Cloud Console configuration

## Documentation Updates

Keep these files in sync when making changes:
- `.env.example` - Template for environment variables
- `README.md` - Main setup instructions
- `docs/SETUP_STABILIZATION.md` - This file
- `docker-compose.yml` - Docker configuration
- `backend/schema.sql` - Database schema
- `backend/migrations/*.sql` - Database migrations

## Automated Setup Script

For consistent deployments, consider using the provided setup automation:

```bash
# Generate security keys
python -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(32)); print('JWT_SECRET_KEY=' + secrets.token_urlsafe(32))" >> .env

# Apply database migrations
docker exec -i shared-mysql mysql -u root -p${DB_PASSWORD} digidara_crm12 < backend/migrations/20260925_google_oidc_login.sql
docker exec -i shared-mysql mysql -u root -p${DB_PASSWORD} digidara_crm12 < backend/migrations/20260925_tenant_roles_permissions.sql

# Rebuild and restart
docker compose down
docker compose build
docker compose up -d
```

This ensures consistent configuration across environments and prevents config drift.