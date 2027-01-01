import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from app import main, worker
from app.ai import ner, ocr
from app.ai.cv_parsing import extract_text, parse
from app.core import Session, settings
from app.services.auth import attempts

SAMPLES = Path(__file__).parents[1] / "samples"


def login(role):
    client = TestClient(main.app, base_url="http://localhost", headers={"origin": settings.frontend_url})
    attempts.clear()
    assert client.post("/auth/login", json={"email": f"{role}@example.com", "password": settings.seed_password}).status_code == 200
    return client


def _tiny_image(fmt: str) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buf, format=fmt)
    return buf.getvalue()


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
        if outcome == "done":
            assert "confidence" not in state["cv"]["draft"]
            assert set(state["cv"]["confidence"].keys()) == {"education", "skills", "experience"}
            assert set(state["cv"]["confidence"].values()) <= {"high", "medium", "low"}
        else:
            assert state["cv"]["confidence"] is None
        assert client.put("/profile", json={"education": [], "skills": ["Python"], "experience": []}).status_code == 200
        cleared = client.get("/profile").json()
        assert cleared["cv"]["draft"] is None and cleared["cv"]["confidence"] is None
        with Session.begin() as db:
            db.execute(text("INSERT INTO profile_embeddings SELECT id, 'test', array_fill(0, ARRAY[768])::vector FROM users WHERE email = 'candidate@example.com'"))
        client.delete("/profile")
        assert client.get("/profile").json() == {"profile": None, "cv": None}
        assert not list(tmp_path.iterdir())
        with Session() as db:
            assert db.scalar(text("SELECT count(*) FROM profile_embeddings")) == 0


@pytest.mark.parametrize("filename,fmt", [("cv.png", "PNG"), ("cv.jpg", "JPEG"), ("cv.jpeg", "JPEG")])
def test_image_upload_returns_coarse_confidence_without_raw_ocr(monkeypatch, tmp_path, filename, fmt):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(worker, "enqueue", worker.parse_cv)
    monkeypatch.setattr(worker, "worker_online", lambda: False)
    monkeypatch.setattr(ner, "MODEL_DIR", tmp_path / "no-ner")
    ner.model_available.cache_clear()
    monkeypatch.setattr(
        ocr,
        "_recognise",
        lambda image, langs, timeout: ("Full name: Secret Name\nSkills: Python, Docker, SQL\nRawMarkerTokenXYZ", 0.68),
    )
    with login("candidate") as client:
        client.delete("/profile")
        resp = client.post("/profile/cv", files={"file": (filename, _tiny_image(fmt))})
        assert resp.status_code == 202
        state = client.get("/profile").json()
        assert state["cv"]["status"] == "done"
        assert "confidence" not in state["cv"]["draft"]
        assert state["cv"]["confidence"] == {"education": "low", "skills": "medium", "experience": "low"}
        assert "RawMarkerTokenXYZ" not in str(state)
        assert "Secret Name" not in str(state)
        client.delete("/profile")


def test_rejections():
    png_bytes = _tiny_image("PNG")
    jpg_bytes = _tiny_image("JPEG")
    with login("candidate") as client:
        bad = (SAMPLES / "not-a-pdf.pdf").read_bytes()
        assert client.post("/profile/cv", files={"file": ("a.pdf", bad)}).status_code == 415
        assert client.post("/profile/cv", files={"file": ("a.pdf", b"%PDF-" + b"0" * 6_000_000)}).status_code == 413
        assert client.post("/profile/cv", files={"file": ("fake.jpg", png_bytes)}).status_code == 415
        assert client.post("/profile/cv", files={"file": ("fake.png", jpg_bytes)}).status_code == 415
        assert client.post("/profile/cv", files={"file": ("bad.png", b"not-an-image")}).status_code == 415
        assert client.post("/profile/cv", files={"file": ("pdf", b"%PDF-1.4")}).status_code == 415
    with login("employer") as client:
        assert client.get("/profile").status_code == 403
