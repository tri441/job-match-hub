from datetime import datetime, timezone

import pytest
from sqlalchemy import delete, text

from app.core import Session, settings
from app.models import Job, User
from test_profile import login

EMAIL = "sim@example.com"


@pytest.fixture
def jobs(monkeypatch):
    monkeypatch.setattr(settings, "embedding_model", "similar-test")
    with Session.begin() as db:
        db.execute(delete(User).where(User.email == EMAIL))
        boss = User(email=EMAIL, password_hash="x", role="employer", verified=True, employer_verified=True,
                    consented_at=datetime.now(timezone.utc))
        db.add(boss)
        db.flush()
        ids = []
        for i in range(9):  # job i drifts further from job 0 as i grows
            job = Job(employer_id=boss.id, title=f"j{i}", company="c", location="", salary_million_vnd=0, min_years=0,
                      skills=["SQL"], description="d", status="closed" if i == 1 else "open", hidden=i == 2)
            db.add(job)
            db.flush()
            ids.append(job.id)
            db.execute(text("INSERT INTO job_embeddings VALUES (:id, 'similar-test', CAST(:v AS vector))"),
                       {"id": job.id, "v": f"[1, {i / 10}]"})
    yield ids
    with Session.begin() as db:
        db.execute(delete(User).where(User.email == EMAIL))


def test_similar_jobs_are_ranked_and_filtered(jobs):
    with login("candidate") as candidate, login("employer") as employer:
        result = candidate.get(f"/jobs/{jobs[0]}/similar").json()
        assert [j["id"] for j in result["jobs"]] == jobs[3:8] and not result["pending"]
        assert employer.get(f"/jobs/{jobs[0]}/similar").status_code == 403
        assert candidate.get(f"/jobs/{jobs[2]}/similar").status_code == 404
        with Session.begin() as db:
            db.execute(text("UPDATE users SET employer_verified = false WHERE email = :e"), {"e": EMAIL})
        assert candidate.get(f"/jobs/{jobs[0]}/similar").status_code == 404
