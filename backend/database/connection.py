"""
Database connection management (PostgreSQL).
"""
import psycopg2
from contextlib import contextmanager
from backend.config.settings import DATABASE_URL


@contextmanager
def get_db():
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Initialize PostgreSQL database schema."""
    with get_db() as conn:
        cursor = conn.cursor()
        # cursor.execute("CREATE TYPE status as ENUM ('active', 'inactive');")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS employees (
                id SERIAL PRIMARY KEY,
                employee_id VARCHAR(10) UNIQUE NOT NULL,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT,
                department TEXT,
                position TEXT,
                salary NUMERIC,
                join_date DATE,
                status status DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
