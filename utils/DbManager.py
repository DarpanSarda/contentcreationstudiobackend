"""
PostgreSQL Database Manager
A generalized database manager for PostgreSQL with connection pooling,
context managers, and common database operations.
"""

import logging
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Tuple, Union
import psycopg2
from psycopg2 import pool, sql
from psycopg2.extras import RealDictCursor, execute_values
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DbManager:
    """
    A generalized PostgreSQL database manager with connection pooling.

    Features:
    - Connection pooling for efficient resource management
    - Context managers for safe connection/cursor handling
    - Parameterized queries to prevent SQL injection
    - Support for transactions
    - Batch operations
    - Dictionary-based results
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        database: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        min_connections: int = 1,
        max_connections: int = 10
    ):
        """
        Initialize the database manager with connection pooling.

        Args:
            host: Database host (defaults to env var DB_HOST)
            port: Database port (defaults to env var DB_PORT or 5432)
            database: Database name (defaults to env var DB_NAME)
            user: Database user (defaults to env var DB_USER)
            password: Database password (defaults to env var DB_PASSWORD)
            min_connections: Minimum number of connections in pool
            max_connections: Maximum number of connections in pool
        """
        self.host = host or os.getenv('DB_HOST', 'localhost')
        self.port = port or int(os.getenv('DB_PORT', 5432))
        self.database = database or os.getenv('DB_NAME')
        self.user = user or os.getenv('DB_USER')
        self.password = password or os.getenv('DB_PASSWORD')

        if not all([self.database, self.user, self.password]):
            raise ValueError("Database credentials must be provided either as parameters or environment variables")

        self.min_connections = min_connections
        self.max_connections = max_connections
        self._pool: Optional[pool.SimpleConnectionPool] = None

        self._initialize_pool()

    def _initialize_pool(self):
        """Initialize the connection pool."""
        try:
            self._pool = psycopg2.pool.SimpleConnectionPool(
                self.min_connections,
                self.max_connections,
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
            logger.info(f"Database connection pool initialized for {self.database}")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {e}")
            raise

    @contextmanager
    def get_connection(self):
        """
        Context manager for getting a connection from the pool.

        Usage:
            with db_manager.get_connection() as conn:
                # Use connection
                pass
        """
        conn = None
        try:
            conn = self._pool.getconn()
            yield conn
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Connection error: {e}")
            raise
        finally:
            if conn:
                self._pool.putconn(conn)

    @contextmanager
    def get_cursor(self, dict_cursor: bool = True, connection=None):
        """
        Context manager for getting a cursor.

        Args:
            dict_cursor: If True, returns results as dictionaries
            connection: Optional existing connection to use

        Usage:
            with db_manager.get_cursor() as cursor:
                cursor.execute("SELECT * FROM table")
                results = cursor.fetchall()
        """
        cursor = None
        should_close_conn = False

        try:
            if connection is None:
                connection = self._pool.getconn()
                should_close_conn = True

            cursor_factory = RealDictCursor if dict_cursor else None
            cursor = connection.cursor(cursor_factory=cursor_factory)
            yield cursor

        except Exception as e:
            if connection:
                connection.rollback()
            logger.error(f"Cursor error: {e}")
            raise
        finally:
            if cursor:
                cursor.close()
            if should_close_conn and connection:
                self._pool.putconn(connection)

    def execute_query(
        self,
        query: str,
        params: Optional[Union[Tuple, Dict]] = None,
        fetch: str = 'all',
        dict_cursor: bool = True
    ) -> Optional[Union[List, Dict, Any]]:
        """
        Execute a SELECT query and return results.

        Args:
            query: SQL query string
            params: Query parameters (tuple or dict)
            fetch: 'all', 'one', or 'many' (for fetchmany)
            dict_cursor: If True, returns results as dictionaries

        Returns:
            Query results based on fetch parameter
        """
        with self.get_cursor(dict_cursor=dict_cursor) as cursor:
            cursor.execute(query, params)

            if fetch == 'all':
                return cursor.fetchall()
            elif fetch == 'one':
                return cursor.fetchone()
            elif fetch == 'many':
                return cursor.fetchmany()
            else:
                return cursor.fetchall()

    def execute_update(
        self,
        query: str,
        params: Optional[Union[Tuple, Dict]] = None,
        return_affected: bool = True
    ) -> Optional[int]:
        """
        Execute an INSERT, UPDATE, or DELETE query.

        Args:
            query: SQL query string
            params: Query parameters (tuple or dict)
            return_affected: If True, returns number of affected rows

        Returns:
            Number of affected rows if return_affected is True
        """
        with self.get_connection() as conn:
            with self.get_cursor(dict_cursor=False, connection=conn) as cursor:
                cursor.execute(query, params)
                conn.commit()

                if return_affected:
                    return cursor.rowcount

    def execute_many(
        self,
        query: str,
        params_list: List[Union[Tuple, Dict]],
        return_affected: bool = True
    ) -> Optional[int]:
        """
        Execute a query multiple times with different parameters.
        Useful for batch INSERT, UPDATE, or DELETE operations.

        Args:
            query: SQL query string
            params_list: List of parameter tuples/dicts
            return_affected: If True, returns total number of affected rows

        Returns:
            Total number of affected rows if return_affected is True
        """
        with self.get_connection() as conn:
            with self.get_cursor(dict_cursor=False, connection=conn) as cursor:
                cursor.executemany(query, params_list)
                conn.commit()

                if return_affected:
                    return cursor.rowcount

    def insert_returning(
        self,
        query: str,
        params: Optional[Union[Tuple, Dict]] = None,
        dict_cursor: bool = True
    ) -> Optional[Union[Dict, Tuple]]:
        """
        Execute an INSERT query with RETURNING clause.

        Args:
            query: SQL query string with RETURNING clause
            params: Query parameters
            dict_cursor: If True, returns result as dictionary

        Returns:
            The returned row from the INSERT
        """
        with self.get_connection() as conn:
            with self.get_cursor(dict_cursor=dict_cursor, connection=conn) as cursor:
                cursor.execute(query, params)
                conn.commit()
                return cursor.fetchone()

    def bulk_insert(
        self,
        table: str,
        columns: List[str],
        values: List[Tuple],
        page_size: int = 100
    ) -> int:
        """
        Efficiently insert multiple rows using execute_values.

        Args:
            table: Table name
            columns: List of column names
            values: List of value tuples
            page_size: Number of rows to insert per batch

        Returns:
            Number of rows inserted
        """
        query = sql.SQL("INSERT INTO {} ({}) VALUES %s").format(
            sql.Identifier(table),
            sql.SQL(', ').join(map(sql.Identifier, columns))
        )

        with self.get_connection() as conn:
            with self.get_cursor(dict_cursor=False, connection=conn) as cursor:
                execute_values(cursor, query, values, page_size=page_size)
                conn.commit()
                return cursor.rowcount

    @contextmanager
    def transaction(self):
        """
        Context manager for handling transactions.
        Automatically commits on success or rolls back on error.

        Usage:
            with db_manager.transaction() as conn:
                with db_manager.get_cursor(connection=conn) as cursor:
                    cursor.execute("UPDATE ...")
                    cursor.execute("INSERT ...")
                # Auto-commit happens here
        """
        with self.get_connection() as conn:
            try:
                yield conn
                conn.commit()
            except Exception as e:
                conn.rollback()
                logger.error(f"Transaction rolled back: {e}")
                raise

    def table_exists(self, table_name: str, schema: str = 'public') -> bool:
        """
        Check if a table exists in the database.

        Args:
            table_name: Name of the table
            schema: Schema name (default: 'public')

        Returns:
            True if table exists, False otherwise
        """
        query = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_schema = %s
                AND table_name = %s
            )
        """
        result = self.execute_query(query, (schema, table_name), fetch='one', dict_cursor=False)
        return result[0] if result else False

    def get_table_columns(self, table_name: str, schema: str = 'public') -> List[Dict]:
        """
        Get column information for a table.

        Args:
            table_name: Name of the table
            schema: Schema name (default: 'public')

        Returns:
            List of dictionaries containing column information
        """
        query = """
            SELECT column_name, data_type, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            ORDER BY ordinal_position
        """
        return self.execute_query(query, (schema, table_name))

    def close_all_connections(self):
        """Close all connections in the pool."""
        if self._pool:
            self._pool.closeall()
            logger.info("All database connections closed")

    def __enter__(self):
        """Support for context manager protocol."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Support for context manager protocol."""
        _ = exc_type, exc_val, exc_tb  # Unused but required for context manager protocol
        self.close_all_connections()

    def __del__(self):
        """Cleanup when object is destroyed."""
        self.close_all_connections()
