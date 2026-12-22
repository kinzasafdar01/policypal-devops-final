"""Run once: PDF -> chunks -> embeddings -> atomic database replacement."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from pypdf import PdfReader
from database import connection
from retrieval import embed
from settings import EMBEDDING_MODEL

ROOT = Path(__file__).resolve().parent


def create_chunks(pdf_path):
    chunks = []
    for number, page in enumerate(PdfReader(pdf_path).pages, 1):
        text = page.extract_text() or ""
        # Our demo uses explicit SECTION markers, never table-of-contents matches.
        text = re.sub(r"PolicyPal demo handbook \| Page \d+", "", text)
        parts = re.split(r"(?m)^SECTION:\s*(.+?)\s*$", text)
        for i in range(1, len(parts), 2):
            title = parts[i].strip()
            words = parts[i+1].strip().split()
            for start in range(0, len(words), 150):
                segment = words[start:start+180]
                if not segment:
                    continue
                chunks.append({"title": title, "content": " ".join(segment), "page": number})
                if start + 180 >= len(words):
                    break
    if not chunks:
        raise ValueError("No SECTION headings found. Use the included demo PDF.")
    return chunks


def ingest(pdf_path, force=False, dry_run=False):
    chunks = create_chunks(pdf_path)
    (ROOT / "data" / "chunks.json").write_text(json.dumps(chunks, indent=2), encoding="utf-8")
    print(f"Extracted {len(chunks)} chunks from {len(PdfReader(pdf_path).pages)} pages.")
    if dry_run:
        print("Dry run: no API calls and no database changes.")
        return len(chunks)
    fingerprint = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT file_hash, embedding_model FROM document_meta WHERE id=1")
        old = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM hr_rag")
        count = cur.fetchone()[0]
    if old == (fingerprint, EMBEDDING_MODEL) and count == len(chunks) and not force:
        print(f"Already indexed: {count} chunks. Nothing changed; no API calls made.")
        return count
    # Finish ALL API calls first. Existing database data survives any API failure.
    vectors = []
    for n, chunk in enumerate(chunks, 1):
        print(f"Embedding {n}/{len(chunks)}: {chunk['title']}", flush=True)
        vectors.append(embed(chunk["content"], "RETRIEVAL_DOCUMENT"))
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(817230)")
        cur.execute("DELETE FROM hr_rag")
        for chunk, vector in zip(chunks, vectors):
            cur.execute(
                "INSERT INTO hr_rag(section_title, content, page_number, embedding) VALUES (%s,%s,%s,%s::vector)",
                (chunk["title"], chunk["content"], chunk["page"], vector),
            )
        cur.execute(
            """INSERT INTO document_meta(id,filename,file_hash,embedding_model) VALUES (1,%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET filename=EXCLUDED.filename,
            file_hash=EXCLUDED.file_hash, embedding_model=EXCLUDED.embedding_model, indexed_at=NOW()""",
            (pdf_path.name, fingerprint, EMBEDDING_MODEL),
        )
    print(f"Indexed successfully: {len(chunks)} chunks. Previous records replaced in one transaction.")
    return len(chunks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        ingest(ROOT / "data" / "demo_hr_handbook.pdf", args.force, args.dry_run)
    except Exception as exc:
        print(f"Indexing failed ({type(exc).__name__}). Check configuration, API quota and database. Existing committed data is retained.")
        raise SystemExit(1)

