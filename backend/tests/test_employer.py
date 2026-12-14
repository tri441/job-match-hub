from datetime import datetime, timezone

import pytest
from sqlalchemy import delete, text

from app import worker
from app.ai import matching
from app.core import Session, settings
from app.models import User
from app.services.auth import hasher
from test_profile import login

EMAIL = "newboss@example.com"
JOB = {"title": "Tester", "company": "Mẫu", "skills": ["SQL"], "description": "Kiểm thử"}


@pytest.fixture
def new_employer(monkeypatch):
    embedded = []
    monkeypatch.setattr(matching, "encode", lambda content, kind: embedded.append(content) or [1.0, 0.0])
    monkeypatch.setattr(worker, "enqueue_job", worker.embed_job)
    with Session.begin() as db:
        db.execute(delete(User).where(User.email == EMAIL))
        db.add(User(email=EMAIL, password_hash=hasher.hash(settings.seed_password), role="employer",
                    verified=True, consented_at=datetime.now(timezone.utc)))
    yield embedded
    with Session.begin() as db:  # cascades to the postings
        db.execute(delete(User).where(User.email == EMAIL))


def visible(client):
    return {j["id"]: j for j in client.get("/jobs").json()["jobs"]}


def test_posting_lifecycle_and_access(new_employer):
    with login("newboss") as boss, login("candidate") as candidate, login("employer") as other:
        job_id = boss.post("/employer/jobs", json=JOB).json()["id"]
        assert job_id not in visible(candidate)  # employer not verified yet
        assert candidate.put(f"/jobs/{job_id}/save").status_code == 404
        with Session.begin() as db:
            db.execute(text("UPDATE users SET employer_verified = true WHERE email = :e"), {"e": EMAIL})
        assert job_id in visible(candidate)

        assert boss.put(f"/employer/jobs/{job_id}", json=JOB | {"skills": ["Python"]}).status_code == 200
        assert "Python" in new_employer[-1]
        mine = boss.get("/employer/jobs").json()["jobs"]
        assert [j["id"] for j in mine] == [job_id] and mine[0]["indexed"]

        assert other.put(f"/employer/jobs/{job_id}", json=JOB).status_code == 404
        assert other.put(f"/employer/jobs/{job_id}/status", json={"status": "closed"}).status_code == 404
        assert candidate.post("/employer/jobs", json=JOB).status_code == 403

        candidate.put(f"/jobs/{job_id}/save")
        boss.put(f"/employer/jobs/{job_id}/status", json={"status": "closed"})
        assert visible(candidate)[job_id]["closed"]  # kept because it was saved
        candidate.delete(f"/jobs/{job_id}/save")
        assert job_id not in visible(candidate)
        assert candidate.get(f"/jobs/{job_id}").status_code == 404
