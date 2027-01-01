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


def test_mmr_diversifies_company_and_skill_fallback(monkeypatch):
    monkeypatch.setattr(settings, "embedding_model", "similar-mmr-test")
    emails = ("sim-mmr-a@example.com", "sim-mmr-b@example.com", "sim-mmr-u@example.com")
    now = datetime.now(timezone.utc)
    with Session.begin() as db:
        db.execute(delete(User).where(User.email.in_(emails)))
        boss_a = User(email=emails[0], password_hash="x", role="employer", verified=True, employer_verified=True, consented_at=now)
        boss_b = User(email=emails[1], password_hash="x", role="employer", verified=True, employer_verified=True, consented_at=now)
        boss_u = User(email=emails[2], password_hash="x", role="employer", verified=True, employer_verified=False, consented_at=now)
        db.add_all([boss_a, boss_b, boss_u])
        db.flush()

        def mk(owner, title, company, skills, location="Đà Nẵng", status="open", hidden=False, vec=None):
            row = Job(employer_id=owner.id, title=title, company=company, location=location,
                      salary_million_vnd=20, min_years=1, skills=skills, description="desc",
                      status=status, hidden=hidden)
            db.add(row)
            db.flush()
            if vec is not None:
                db.execute(
                    text("INSERT INTO job_embeddings VALUES (:id, 'similar-mmr-test', CAST(:v AS vector))"),
                    {"id": row.id, "v": vec},
                )
            return row.id

        seed_vec = mk(boss_a, "Backend Python Developer", "Alpha", ["Python", "FastAPI", "SQL"], vec="[1.0, 0.0]")
        dup1 = mk(boss_a, "Backend Python Developer", "Alpha", ["Python", "FastAPI", "SQL"], vec="[0.99, 0.14]")
        dup2 = mk(boss_a, "Backend Python Developer", "Alpha", ["Python", "FastAPI", "SQL"], vec="[0.985, 0.17]")
        diverse = mk(boss_b, "FastAPI Engineer", "Beta", ["Python", "FastAPI"], location="Hà Nội", vec="[0.94, 0.34]")
        hidden_dup = mk(boss_a, "Backend Python Developer", "Alpha", ["Python", "FastAPI"], hidden=True, vec="[1.0, 0.0]")
        unv_dup = mk(boss_u, "Backend Python Developer", "Gamma", ["Python", "FastAPI"], vec="[1.0, 0.0]")
        no_vec_seed = mk(boss_a, "Backend Python Developer", "Alpha", ["Python", "FastAPI"], vec=None)
        no_skills_seed = mk(boss_a, "General Intern", "Delta", [], vec=None)

    try:
        with login("candidate") as cand:
            res = cand.get(f"/jobs/{seed_vec}/similar").json()
            assert not res["pending"] and res["mode"] == "embedding"
            ids = [j["id"] for j in res["jobs"]]
            assert hidden_dup not in ids and unv_dup not in ids
            assert ids.index(dup1) < ids.index(diverse) < ids.index(dup2)
            diverse_item = next(j for j in res["jobs"] if j["id"] == diverse)
            assert diverse_item["shared_skills"] == ["Python", "FastAPI"]
            assert diverse_item["same_company"] is False and diverse_item["same_location"] is False
            assert "embedding_similar" in diverse_item["reasons"] and "shared_skills" in diverse_item["reasons"]
            assert res["diversity"]["unique_companies"] >= 2

            fb = cand.get(f"/jobs/{no_vec_seed}/similar").json()
            assert fb["pending"] is True and fb["mode"] == "skill_overlap"
            fb_ids = [j["id"] for j in fb["jobs"]]
            assert len(fb_ids) > 0 and hidden_dup not in fb_ids and unv_dup not in fb_ids
            assert diverse in fb_ids
            assert all(j["cosine"] is None for j in fb["jobs"])

            empty_fb = cand.get(f"/jobs/{no_skills_seed}/similar").json()
            assert empty_fb["pending"] is True and empty_fb["mode"] == "skill_overlap"
            assert isinstance(empty_fb["jobs"], list)
    finally:
        with Session.begin() as db:
            db.execute(delete(User).where(User.email.in_(emails)))
