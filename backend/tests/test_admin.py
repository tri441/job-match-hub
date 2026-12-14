import socket
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select

from app.core import Session, settings
from app.models import Job, User
from app.services import scan
from app.services.auth import attempts, hasher
from test_profile import login

EMAILS = ["vic@example.com", "boss2@example.com"]


@pytest.fixture
def people():
    with Session.begin() as db:
        db.execute(delete(User).where(User.email.in_(EMAILS)))
        made = [User(email=e, password_hash=hasher.hash(settings.seed_password), role=r, verified=True,
                     consented_at=datetime.now(timezone.utc)) for e, r in zip(EMAILS, ["candidate", "employer"])]
        db.add_all(made)
        db.flush()
        job = Job(employer_id=made[1].id, title="t", company="c", location="", salary_million_vnd=0, min_years=0, skills=["SQL"], description="d")
        db.add(job)
    yield made[0].id, made[1].id, job.id
    with Session.begin() as db:
        db.execute(delete(User).where(User.email.in_(EMAILS)))


def test_admin_flow(people):
    candidate_id, boss_id, job_id = people

    def listed():
        return job_id in [j["id"] for j in victim.get("/jobs").json()["jobs"]]

    with login("admin") as admin, login("vic") as victim, login("employer") as other:
        assert other.get("/admin/users").status_code == victim.get("/admin/users").status_code == 403
        assert not listed()
        admin.put(f"/admin/users/{boss_id}/verify", json={"verified": True})
        assert listed()
        assert victim.post(f"/jobs/{job_id}/report", json={"reason": "fraud"}).status_code == 201
        assert victim.post(f"/jobs/{job_id}/report", json={"reason": "fraud"}).status_code == 409
        assert listed()  # a report never hides anything by itself
        report = admin.get("/admin/reports").json()[0]
        admin.put(f"/admin/reports/{report['id']}", json={"action": "hide"})
        assert not listed()
        admin.put(f"/admin/reports/{report['id']}", json={"action": "restore"})
        assert listed()
        assert admin.delete(f"/admin/users/{candidate_id}/profile").status_code == 200

        admin.put(f"/admin/users/{candidate_id}/lock", json={"locked": True})
        assert victim.get("/auth/me").status_code == 401
        attempts.clear()
        credentials = {"email": EMAILS[0], "password": settings.seed_password}
        assert victim.post("/auth/login", json=credentials).json()["detail"] == "account_locked"
        admin.put(f"/admin/users/{candidate_id}/lock", json={"locked": False})
        assert victim.post("/auth/login", json=credentials).status_code == 200

        assert admin.post(f"/admin/users/{boss_id}/delete", json={"confirm_email": "x"}).status_code == 400
        assert admin.post(f"/admin/users/{boss_id}/delete", json={"confirm_email": EMAILS[1]}).status_code == 200
        with Session() as db:
            assert db.get(Job, job_id) is None
            admin_id = db.scalar(select(User.id).where(User.role == "admin"))
        assert admin.put(f"/admin/users/{admin_id}/lock", json={"locked": True}).status_code == 403
        assert admin.get("/admin/config").json()["weights"]["skills"] == 40


def test_scanner_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "clamav_port", 1)
    with pytest.raises(HTTPException) as error:
        scan.scan(b"x")
    assert error.value.status_code == 503
