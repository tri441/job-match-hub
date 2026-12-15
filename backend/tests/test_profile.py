from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import main, worker
from app.ai.cv_parsing import extract_text, parse
from app.core import Session, settings
from app.services.auth import attempts

SAMPLES = Path(__file__).parents[1] / "samples"


def login(role):
    client = TestClient(main.app, base_url="http://localhost", headers={"origin": settings.frontend_url})
    attempts.clear()
    assert client.post("/auth/login", json={"email": f"{role}@example.com", "password": settings.seed_password}).status_code == 200
    return client


def test_parser_extracts_and_redacts():
    result = parse(extract_text(SAMPLES / "cv-vi.pdf"))
    assert {"Python", "FastAPI", "PostgreSQL", "Docker", "REST API", "Git"} <= set(result["skills"])
    assert result["education"] and result["experience"]
    assert not any(word in str(result) for word in ("2000", "Giới tính", "@"))
    assert "React" in parse(extract_text(SAMPLES / "cv-en.docx"))["skills"]


@pytest.mark.parametrize("name,outcome", [("cv-vi.pdf", "done"), ("cv-blank.pdf", "failed")])
def test_upload_confirm_delete(monkeypatch, tmp_path, name, outcome):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(worker, "enqueue", worker.parse_cv)
    monkeypatch.setattr(worker, "worker_online", lambda: False)
    with login("candidate") as client:
        client.delete("/profile")
        assert client.post("/profile/cv", files={"file": (name, (SAMPLES / name).read_bytes())}).status_code == 202
        state = client.get("/profile").json()
        assert state["cv"]["status"] == outcome and state["profile"] is None
        assert client.put("/profile", json={"education": [], "skills": ["Python"], "experience": []}).status_code == 200
        with Session.begin() as db:
            db.execute(text("INSERT INTO profile_embeddings SELECT id, 'test', array_fill(0, ARRAY[768])::vector FROM users WHERE email = 'candidate@example.com'"))
        client.delete("/profile")
        assert client.get("/profile").json() == {"profile": None, "cv": None}
        assert not list(tmp_path.iterdir())
        with Session() as db:
            assert db.scalar(text("SELECT count(*) FROM profile_embeddings")) == 0


def test_rejections():
    with login("candidate") as client:
        bad = (SAMPLES / "not-a-pdf.pdf").read_bytes()
        assert client.post("/profile/cv", files={"file": ("a.pdf", bad)}).status_code == 415
        assert client.post("/profile/cv", files={"file": ("a.pdf", b"%PDF-" + b"0" * 6_000_000)}).status_code == 413
    with login("employer") as client:
        assert client.get("/profile").status_code == 403
