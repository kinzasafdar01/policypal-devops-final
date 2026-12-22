"""top-three cosine search, with explicit dimensions and cleanup."""
import math
import os
from google import genai
from google.genai import types
from database import connection
from settings import EMBEDDING_MODEL, DIMENSIONS


def ai_client():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or key.startswith("PASTE_"):
        raise RuntimeError("Set GEMINI_API_KEY before making AI requests.")
    return genai.Client(
        api_key=key,
        http_options=types.HttpOptions(
            timeout=45000, retry_options=types.HttpRetryOptions(attempts=1)
        ),
    )


def vector_text(values):
    if len(values) != DIMENSIONS or not all(math.isfinite(v) for v in values):
        raise ValueError("Embedding has the wrong size or non-finite values.")
    if not any(values):
        raise ValueError("Embedding must not be a zero vector.")
    return "[" + ",".join(map(str, values)) + "]"


def embed(text, task_type="RETRIEVAL_QUERY"):
    with ai_client() as client:
        response = client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=text,
            config=types.EmbedContentConfig(
                output_dimensionality=DIMENSIONS, task_type=task_type
            ),
        )
    return vector_text(response.embeddings[0].values)


def retrieve_context(question, top_k=3):
    # Check that the stored vectors were made with the configured model.
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT embedding_model FROM document_meta WHERE id=1")
        meta = cur.fetchone()
    if not meta:
        raise RuntimeError("The handbook has not been indexed. Run rag_app.py once.")
    if meta[0] != EMBEDDING_MODEL:
        raise RuntimeError("Embedding model changed. Re-index the handbook.")
    q_vector = embed(question)
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT section_title, content, page_number
               FROM hr_rag ORDER BY embedding <=> %s::vector LIMIT %s""",
            (q_vector, top_k),
        )
        return [dict(title=r[0], content=r[1], page=r[2]) for r in cur.fetchall()]

