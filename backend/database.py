"""One short-lived connection per operation; safe across web requests."""
from contextlib import contextmanager
import os
import psycopg2
import settings  # Loads .env before reading connection settings.


@contextmanager
def connection():
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "policypal"),
        user=os.getenv("DB_USER", "policypal"),
        password=os.environ["DB_PASSWORD"],
        connect_timeout=5,
        options="-c statement_timeout=15000",
    )
    try:
        with conn:  # Commit on success, roll back on exception.
            yield conn
    finally:
        conn.close()


def document_status():
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM hr_rag")
        count = cur.fetchone()[0]
        cur.execute("SELECT filename, embedding_model FROM document_meta WHERE id=1")
        meta = cur.fetchone()
    return {
        "chunks": count,
        "document": meta[0] if meta else None,
        "ready": bool(count and meta and meta[1] == settings.EMBEDDING_MODEL),
    }

