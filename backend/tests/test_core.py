"""Local checks with controlled substitutes; these are not live Gemini tests."""
from contextlib import contextmanager
from types import SimpleNamespace
import json
from pathlib import Path
import pytest
import app as web
import rag_app
import retrieval


def test_handbook_has_eight_real_sections():
    chunks = rag_app.create_chunks(Path("data/demo_hr_handbook.pdf"))
    assert len(chunks) == 8
    assert {c["page"] for c in chunks} == {1,2,3,4}
    leave = next(c for c in chunks if c["title"] == "Annual Leave")
    assert "18 working days" in leave["content"]
    assert all(100 < len(c["content"]) < 3000 for c in chunks)


@pytest.mark.parametrize("body", [{}, [], {"question": 7}, {"question": " "}, {"question": "x"*501}])
def test_invalid_questions_do_not_call_ai(monkeypatch, body):
    def forbidden(_):
        pytest.fail("AI should not run for invalid input")
    monkeypatch.setattr(web, "ask", forbidden)
    assert web.app.test_client().post("/ask", json=body).status_code == 400


def test_provider_errors_are_not_exposed(monkeypatch):
    def broken(_):
        raise RuntimeError("password=do-not-display")
    monkeypatch.setattr(web, "ask", broken)
    response = web.app.test_client().post("/ask", json={"question": "Hello"})
    assert response.status_code == 503
    assert "do-not-display" not in response.get_data(as_text=True)


def test_liveness_does_not_need_database(monkeypatch):
    monkeypatch.setattr(web, "document_status", lambda: (_ for _ in ()).throw(RuntimeError()))
    client = web.app.test_client()
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 503


def test_vector_dimension_guard():
    with pytest.raises(ValueError):
        retrieval.vector_text([1.0,2.0])
    with pytest.raises(ValueError):
        retrieval.vector_text([float("nan")]*1536)


@pytest.mark.parametrize("supported,ids,expected", [(True,[1],True),(True,[99],False),(False,[],False)])
def test_answer_source_validation(monkeypatch,supported,ids,expected):
    monkeypatch.setattr(web,"retrieve_context", lambda _: [{"title":"Annual Leave","page":1,"content":"18 working days"}])
    @contextmanager
    def client():
        yield SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kw: SimpleNamespace(text=json.dumps({"answer":"18 working days", "supported":supported,"source_ids":ids}))))
    monkeypatch.setattr(web,"ai_client",client)
    answer=web.ask("How much leave?")
    assert answer["grounded"] is expected
    assert bool(answer["sources"]) is expected


def test_failed_embedding_does_not_delete_old_data(monkeypatch):
    statements=[]
    class Cursor:
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def execute(self,sql,*args): statements.append(sql)
        def fetchone(self): return None if "document_meta" in statements[-1] else (8,)
    @contextmanager
    def connection():
        yield SimpleNamespace(cursor=Cursor)
    monkeypatch.setattr(rag_app,"connection",connection)
    monkeypatch.setattr(rag_app,"embed",lambda *a: (_ for _ in ()).throw(RuntimeError("quota")))
    with pytest.raises(RuntimeError):
        rag_app.ingest(Path("data/demo_hr_handbook.pdf"),force=True)
    assert not any("DELETE" in s or "INSERT" in s for s in statements)


def test_existing_index_skips_embedding(monkeypatch):
    import hashlib
    pdf=Path("data/demo_hr_handbook.pdf")
    fingerprint=hashlib.sha256(pdf.read_bytes()).hexdigest()
    class Cursor:
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def execute(self,sql,*args): self.sql=sql
        def fetchone(self): return (fingerprint,rag_app.EMBEDDING_MODEL) if "document_meta" in self.sql else (8,)
    @contextmanager
    def connection():
        yield SimpleNamespace(cursor=Cursor)
    monkeypatch.setattr(rag_app,"connection",connection)
    monkeypatch.setattr(rag_app,"embed",lambda *a: pytest.fail("Should not call embedding API"))
    assert rag_app.ingest(pdf)==8

