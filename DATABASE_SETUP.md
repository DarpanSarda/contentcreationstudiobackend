# Database Setup and Migration Guide

## Missing Tables Error Fix

If you're seeing errors like `relation "publishing_history" does not exist`, you need to run the database migrations to create the missing tables.

## Quick Fix

Run this command to create all missing tables:

```bash
# Using psql
psql -U postgres -d ContentCreation -f database_migrations.sql

# Or using Python
python -c "from utils.DbManager import DbManager; import os; db = DbManager(); conn = db.get_connection(); cur = conn.cursor(); cur.execute(open('database_migrations.sql').read()); conn.commit(); print('Migration complete!')"
```

## Missing Tables Created

The migration adds these tables:

1. **publishing_history** - Stores all publishing activity
2. **publishing_credentials** - Stores encrypted platform credentials
3. **support_tickets** - Stores user support tickets

## Missing Columns Added to Users Table

The migration also adds these columns to the `users` table:
- `theme` - UI theme preference (light/dark)
- `language` - Language preference (en, es, etc.)
- `timezone` - Timezone for scheduling (UTC, etc.)
- `email_notifications` - Email notification preference
- `push_notifications` - Push notification preference
- `preferences` - Additional JSON preferences

## Alternative: Run from PostgreSQL

```sql
-- Connect to your database
\c ContentCreation

-- Run the migration file
\i database_migrations.sql
```

## Verification

After running migrations, verify tables exist:

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
AND table_name IN ('publishing_history', 'publishing_credentials', 'support_tickets');
```

You should see all three tables listed.

## Full Schema

The complete database schema is in `database_schema.sql` which includes:
- workflows
- scheduled_publications
- publishing_history
- publishing_credentials
- support_tickets

Plus assumes these existing tables:
- users
- content

## Troubleshooting

**Issue**: psql command not found
**Solution**: Use the Python method or install PostgreSQL client tools

**Issue**: Permission denied
**Solution**: Make sure you're using a database user with CREATE TABLE privileges

**Issue**: Database does not exist
**Solution**: Create the database first: `createdb ContentCreation` or use your existing database name from .env
