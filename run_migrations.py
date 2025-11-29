#!/usr/bin/env python3
"""
Database Migration Script
Run this to create missing tables for the routers
"""

import os
import sys
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_migrations():
    """Run database migrations to create missing tables"""
    try:
        from utils.DbManager import DbManager

        logger.info("Starting database migrations...")

        migration_file = Path(__file__).parent / "database_migrations.sql"

        if not migration_file.exists():
            logger.error(f"Migration file not found: {migration_file}")
            return False

        with open(migration_file, 'r', encoding='utf-8') as f:
            migration_sql = f.read()

        db = DbManager()

        logger.info("Executing migration SQL...")

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(migration_sql)
                conn.commit()

                logger.info("Migration executed successfully!")

                cursor.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name IN ('publishing_history', 'publishing_credentials', 'support_tickets')
                    ORDER BY table_name
                """)

                tables = cursor.fetchall()

                logger.info("\nVerifying created tables:")
                for table in tables:
                    logger.info(f"  ✓ {table['table_name']}")

                if len(tables) == 3:
                    logger.info("\n✅ All tables created successfully!")
                    return True
                else:
                    logger.warning(f"\n⚠️  Only {len(tables)}/3 tables found")
                    return False

    except ImportError as e:
        logger.error(f"Failed to import DbManager: {e}")
        logger.error("Make sure you're in the project directory and dependencies are installed")
        return False
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def verify_tables():
    """Verify all required tables exist"""
    try:
        from utils.DbManager import DbManager

        logger.info("\nVerifying database schema...")

        required_tables = [
            'users',
            'content',
            'workflows',
            'scheduled_publications',
            'publishing_history',
            'publishing_credentials',
            'support_tickets'
        ]

        db = DbManager()

        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                    ORDER BY table_name
                """)

                existing_tables = [row['table_name'] for row in cursor.fetchall()]

                logger.info("\nDatabase tables:")
                missing = []

                for table in required_tables:
                    if table in existing_tables:
                        logger.info(f"  ✓ {table}")
                    else:
                        logger.warning(f"  ✗ {table} (MISSING)")
                        missing.append(table)

                if missing:
                    logger.warning(f"\n⚠️  Missing tables: {', '.join(missing)}")
                    return False
                else:
                    logger.info("\n✅ All required tables exist!")
                    return True

    except Exception as e:
        logger.error(f"Verification failed: {e}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("DATABASE MIGRATION SCRIPT")
    print("=" * 60)
    print()

    if len(sys.argv) > 1 and sys.argv[1] == "--verify":
        success = verify_tables()
    else:
        success = run_migrations()
        if success:
            print()
            verify_tables()

    print()
    print("=" * 60)

    sys.exit(0 if success else 1)
