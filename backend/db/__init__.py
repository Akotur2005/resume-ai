import os
import psycopg2  # type: ignore
from psycopg2.pool import ThreadedConnectionPool  # type: ignore
from psycopg2.extras import RealDictCursor, Json  # type: ignore
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv  # type: ignore

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL is not set in environment variables")

_pool = None

def get_pool():
    global _pool
    if _pool is None:
        # Build candidate connection strings to handle Docker vs Local differences
        urls_to_try = [DATABASE_URL]
        
        if "@postgres:" in DATABASE_URL:
            urls_to_try.append(DATABASE_URL.replace("@postgres:", "@resume-ai-db:"))
            urls_to_try.append(DATABASE_URL.replace("@postgres:", "@localhost:"))
            urls_to_try.append(DATABASE_URL.replace("@postgres:", "@127.0.0.1:"))
        elif "@resume-ai-db:" in DATABASE_URL:
            urls_to_try.append(DATABASE_URL.replace("@resume-ai-db:", "@postgres:"))
            urls_to_try.append(DATABASE_URL.replace("@resume-ai-db:", "@localhost:"))
            urls_to_try.append(DATABASE_URL.replace("@resume-ai-db:", "@127.0.0.1:"))
        elif "@localhost:" in DATABASE_URL:
            urls_to_try.append(DATABASE_URL.replace("@localhost:", "@postgres:"))
            urls_to_try.append(DATABASE_URL.replace("@localhost:", "@resume-ai-db:"))
            urls_to_try.append(DATABASE_URL.replace("@localhost:", "@127.0.0.1:"))
            
        last_error = None
        for dsn in urls_to_try:
            try:
                _pool = ThreadedConnectionPool(minconn=1, maxconn=10, dsn=dsn)
                break
            except Exception as e:
                last_error = e
                
        if _pool is None:
            if last_error:
                raise last_error
            raise RuntimeError("Could not establish connection to PostgreSQL.")
            
    return _pool

@contextmanager
def get_db_cursor(commit=False):
    pool = get_pool()
    conn = pool.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)

def query(sql, params=None, fetch_one=False, fetch_all=False, commit=False):
    with get_db_cursor(commit=commit) as cur:
        cur.execute(sql, params or [])
        if fetch_one:
            return cur.fetchone()
        if fetch_all:
            return cur.fetchall()
        return None

__all__ = ["get_pool", "get_db_cursor", "query", "DATABASE_URL"]

