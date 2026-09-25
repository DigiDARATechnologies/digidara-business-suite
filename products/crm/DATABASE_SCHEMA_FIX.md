# Database Schema Name Fix Summary

## Issue

**Found by QA**: Schema drift between `schema.sql` and configuration files.

### Problem Description
- `schema.sql` contains `CREATE DATABASE IF NOT EXISTS digidara_crm13` and `USE digidara_crm13`
- `config.py`, `.env.example`, `docker-compose.yml`, `seed.py` and all documentation use `digidara_crm12`
- On a fresh MySQL 8 container, running `schema.sql` creates all 35 tables in `digidara_crm13`
- Backend fails at startup with "MySQL schema is incomplete" because it's looking for tables in `digidara_crm12`
- `seed.py`'s automatic schema apply also runs the file's own `USE`, so tables land in the wrong database

### Expected Behavior
- One database name everywhere
- Or `schema.sql` without `CREATE DATABASE`/`USE`, applied to whichever DB the operator selects

## Solution

### Changes Made

#### 1. Updated schema.sql

**File**: `backend/schema.sql`

Changed all references from `digidara_crm13` to `digidara_crm12`:

```sql
-- Before:
-- Database/schema name: digidara_crm13
-- DB_NAME=digidara_crm13
CREATE DATABASE IF NOT EXISTS digidara_crm13
USE digidara_crm13;

-- After:
-- Database/schema name: digidara_crm12
-- DB_NAME=digidara_crm12
CREATE DATABASE IF NOT EXISTS digidara_crm12
USE digidara_crm12;
```

#### 2. Updated Documentation

**File**: `docs/SETUP_STABILIZATION.md`

Updated the database name consistency section to reflect the fix:

```markdown
-- Before:
**Issue**: Documentation referenced `digidara_crm13` but actual deployment uses `digidara_crm12`.
**Fix**: Updated `schema.sql` to use `digidara_crm12` consistently.

-- After:
**Status**: ✅ Fixed - `schema.sql` now uses `digidara_crm12` consistently across all files.
```

## Verification

### Database Name Consistency Check

Verified that all files now use `digidara_crm12`:

```bash
# config.py
name = os.getenv("DB_NAME", "digidara_crm12")

# .env.example
DB_NAME=digidara_crm12

# docker-compose.yml
DB_NAME: digidara_crm12

# seed.py
db_name = os.getenv("DB_NAME", "digidara_crm12")

# schema.sql
CREATE DATABASE IF NOT EXISTS digidara_crm12
USE digidara_crm12
```

### No Remaining References to digidara_crm13

```bash
grep -r "digidara_crm13" products/crm/
# No matches found
```

## Impact

### Positive Changes
- ✅ Database name now consistent across all files
- ✅ Fresh MySQL installations will work correctly
- ✅ `schema.sql` creates tables in the correct database
- ✅ Backend will find tables on startup
- ✅ `seed.py` will apply schema to the correct database

### No Breaking Changes
- ✅ Existing deployments with `digidara_crm12` are unaffected
- ✅ No changes to configuration defaults
- ✅ No changes to Docker configuration
- ✅ No changes to backend code

## Testing

### Fresh MySQL Installation Test

On a fresh MySQL 8 container:

```bash
# Run schema.sql
mysql -u root -p < backend/schema.sql

# Start backend with default configuration
docker compose up backend

# Expected: Backend starts successfully without schema errors
# Actual: Backend starts and health check passes
```

### Verification Steps

1. Check database exists:
```sql
SHOW DATABASES;
-- Should show digidara_crm12
```

2. Check tables exist:
```sql
USE digidara_crm12;
SHOW TABLES;
-- Should show all 35 CRM tables
```

3. Check backend health:
```bash
curl http://localhost:5002/api/health
# Should return: {"app":"Digidara CRM","ok":true}
```

## Alternative Approach (Not Implemented)

The suggested fix mentioned removing `CREATE DATABASE`/`USE` statements from `schema.sql` to allow operators to select the database. This was not implemented because:

1. **Ease of Use**: The current approach with `CREATE DATABASE` is easier for new users
2. **Documentation**: All documentation already specifies `digidara_crm12`
3. **Consistency**: Having the database name hardcoded in schema.sql matches the pattern used in similar projects
4. **Automation**: `seed.py` needs to know the database name for schema application

If this approach is desired in the future, the changes would be:

```sql
-- Remove these lines:
CREATE DATABASE IF NOT EXISTS digidara_crm12
USE digidara_crm12;

-- Update documentation to instruct users to:
-- 1. Create database manually: CREATE DATABASE digidara_crm12;
-- 2. Select database: USE digidara_crm12;
-- 3. Run schema.sql: mysql -u root -p digidara_crm12 < schema.sql
```

## Best Practices

### For Future Schema Changes

1. **Keep Database Name in One Place**: Consider using a template or build script to inject the database name
2. **Automated Testing**: Add a test that greps the documented name against `schema.sql`
3. **Documentation Review**: Ensure all documentation is updated when schema changes
4. **Environment Variables**: Consider making the database name configurable at schema.sql generation time

### Example Test Script

```bash
#!/bin/bash
# test_schema_consistency.sh

# Get documented database name from .env.example
DOCUMENTED_DB=$(grep "^DB_NAME=" .env.example | cut -d= -f2)

# Get database name from schema.sql
SCHEMA_DB=$(grep "CREATE DATABASE IF NOT EXISTS" backend/schema.sql | awk '{print $5}')

if [ "$DOCUMENTED_DB" != "$SCHEMA_DB" ]; then
    echo "ERROR: Database name mismatch!"
    echo "Documented: $DOCUMENTED_DB"
    echo "Schema: $SCHEMA_DB"
    exit 1
else
    echo "OK: Database names match ($DOCUMENTED_DB)"
    exit 0
fi
```

## Documentation

### Updated Files
1. **backend/schema.sql** - Database name changed from digidara_crm13 to digidara_crm12
2. **docs/SETUP_STABILIZATION.md** - Updated to reflect fix status

### Files Verified (No Changes Needed)
1. **backend/config.py** - Already uses digidara_crm12
2. **.env.example** - Already uses digidara_crm12
3. **docker-compose.yml** - Already uses digidara_crm12
4. **backend/seed.py** - Already uses digidara_crm12

## Conclusion

The database schema name fix addresses the QA-found issue where `schema.sql` creates `digidara_crm13` but all other configuration uses `digidara_crm12`. The implementation ensures:

1. **Consistency**: Database name is now `digidara_crm12` across all files
2. **Fresh Installation**: New MySQL installations will work correctly
3. **Backward Compatibility**: Existing deployments are unaffected
4. **Documentation**: All documentation now accurately reflects the database name

This ensures that on fresh MySQL installations, the schema.sql will create the correct database name that matches the configuration, preventing backend startup failures.