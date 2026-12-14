from datetime import datetime, timezone

import pytest
from sqlalchemy import delete, select

from app import worker
from app.ai import matching
from app.core import Session, settings
from app.models import Job, Profile, User
from app.services.auth import hasher
from test_profile import login

EMAILS = ["boss6@example.com", "c-on@example.com", "c-off@example.com", "c-other@example.com"]


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(matching, "encode", lambda *_: [1.0, 0.0])
    monkeypatch.setattr(worker, "enqueue_embed", worker.embed_profile)

    def clear():
        with Session.begin() as db:
            db.execute(delete(User).where(User.email.in_(EMAILS)))

    clear()
    now = datetime.now(timezone.utc)
    with Session.begin() as db:
        users = [User(email=e, password_hash=hasher.hash(settings.seed_password), verified=True, consented_at=now,
                      role="employer" if n == 0 else "candidate", employer_verified=n == 0) for n, e in enumerate(EMAILS)]
        db.add_all(users)
        db.flush()
        job = Job(employer_id=users[0].id, title="t", company="c", location="Huế", salary_million_vnd=10, min_years=2,
                  skills=["Zig", "FastAPI"], description="d")
        db.add(job)
        for user, skills, visible in zip(users[1:], (["Zig"], ["Zig"], ["Java"]), (True, False, True)):
            db.add(Profile(user_id=user.id, visibility_consented_at=now if visible else None,
                           data={"skills": skills, "years": 3, "salary_million_vnd": 99, "visible_to_employers": visible}))
    worker.embed_job(job.id)
    yield job.id
    clear()


def test_only_consenting_candidates_and_no_identity(setup):
    url = f"/employer/jobs/{setup}/candidates"
    with login("boss6") as boss, login("c-off") as hidden, login("employer") as other, login("admin") as admin:
        result = boss.get(url).json()["candidates"]
        assert len(result) == 1 and result[0]["matched"] == ["Zig"]
        assert set(result[0]) == {"rank", "total", "parts", "matched", "missing", "other"}
        assert [p["key"] for p in result[0]["parts"]] == ["skills", "semantic", "experience"]
        assert sum(p["max"] for p in result[0]["parts"]) == 100

        profile = {"education": [], "experience": [], "skills": ["Zig", "Python", "Nguyen Van A 0900000000"],
                   "visible_to_employers": True}
        hidden.put("/profile", json=profile)
        response = boss.get(url)
        assert len(response.json()["candidates"]) == 2 and "Nguyen" not in response.text and "@" not in response.text
        assert any(c["other"] == ["Python"] for c in response.json()["candidates"])
        hidden.put("/profile", json=profile | {"visible_to_employers": False})
        assert len(boss.get(url).json()["candidates"]) == 1
        with Session() as db:
            user_id = db.scalar(select(User.id).where(User.email == "c-off@example.com"))
            assert db.get(Profile, user_id).visibility_consented_at is None

        assert other.get(url).status_code == 404
        assert hidden.get(url).status_code == admin.get(url).status_code == 403
        boss.put(f"/employer/jobs/{setup}/status", json={"status": "closed"})
        assert boss.get(url).status_code == 409
