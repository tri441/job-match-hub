from app import worker
from app.ai import matching
from app.core import Session
from app.models import CvUpload, User
from sqlalchemy import select, text
from test_profile import login


def test_declaring_a_missing_skill(monkeypatch):
    monkeypatch.setattr(matching, "encode", lambda *_: [1.0, 0.0])
    monkeypatch.setattr(worker, "enqueue_embed", worker.embed_profile)
    with login("candidate") as candidate, login("employer") as employer:
        candidate.delete("/profile")
        job = next(j for j in candidate.get("/jobs").json()["jobs"] if "FastAPI" in j["skills"])
        url = f"/jobs/{job['id']}/skills"
        assert candidate.post(url, json={"skill": "FastAPI"}).status_code == 409
        candidate.put("/profile", json={"education": [], "skills": ["Python"], "experience": []})
        with Session.begin() as db:
            user_id = db.scalar(select(User.id).where(User.email == "candidate@example.com"))
            db.add(CvUpload(user_id=user_id, path="none.pdf", status="done", draft={"skills": ["Git"]}))
        assert candidate.post(url, json={"skill": "Cooking"}).status_code == 400
        assert employer.post(url, json={"skill": "FastAPI"}).status_code == 403
        for _ in range(2):
            assert candidate.post(url, json={"skill": "fastapi"}).status_code == 200
        state = candidate.get("/profile").json()
        assert state["profile"]["skills"] == ["Python", "FastAPI"]
        assert state["cv"]["draft"]["skills"] == ["Git", "FastAPI"]
        result = candidate.get(f"/jobs/{job['id']}?record=false").json()
        assert result["jobs"][0]["score"]["missing"] == ["PostgreSQL"] and not result["pending"]
        with Session() as db:
            assert db.scalar(text("SELECT count(*) FROM job_views WHERE user_id = :id"), {"id": user_id}) == 0
        candidate.delete("/profile")
