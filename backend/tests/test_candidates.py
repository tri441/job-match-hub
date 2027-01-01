from datetime import datetime, timezone

import pytest
from sqlalchemy import delete, select

from app import worker
from app.ai import matching
from app.core import Session, settings
from app.models import Job, Profile, User
from app.services.auth import hasher
from test_profile import login

BOSS = "boss6@example.com"
CAND_SPECS = [
    ("c6-1@example.com", ["Zig", "Nguyen Van A 0900000000", "Python", "FastAPI", "Docker", "Git", "PostgreSQL", "SecretPerson 0911111111"], True, True),
    ("c6-2@example.com", ["Python", "FastAPI", "Git", "Linux"], True, True),
    ("c6-3@example.com", ["Python", "FastAPI", "SQL"], True, True),
    ("c6-4@example.com", ["Python", "SQL"], True, True),
    ("c6-5@example.com", ["Python"], True, True),
    ("c6-off@example.com", ["Zig", "Python", "FastAPI", "Docker"], False, True),
    ("c6-zig@example.com", ["Zig"], True, True),
]
ALL_EMAILS = [BOSS, *(e for e, *_ in CAND_SPECS)]


def _clear() -> None:
    with Session.begin() as db:
        db.execute(delete(User).where(User.email.in_(ALL_EMAILS)))


def _create_scenario(job_skills: list[str], candidates: list[tuple[str, list[str], bool, bool]]) -> int:
    _clear()
    now = datetime.now(timezone.utc)
    with Session.begin() as db:
        boss = User(email=BOSS, password_hash=hasher.hash(settings.seed_password), verified=True,
                    consented_at=now, role="employer", employer_verified=True)
        db.add(boss)
        db.flush()
        job = Job(employer_id=boss.id, title="Backend Dev", company="c", location="Huế",
                  salary_million_vnd=10, min_years=2, skills=job_skills, description="d")
        db.add(job)
        for email, skills, visible, embed in candidates:
            user = User(email=email, password_hash=hasher.hash(settings.seed_password), verified=True,
                        consented_at=now, role="candidate")
            db.add(user)
            db.flush()
            db.add(Profile(user_id=user.id, visibility_consented_at=now if visible else None,
                           data={"skills": skills, "years": 3, "salary_million_vnd": 99,
                                 "visible_to_employers": visible}))
    worker.embed_job(job.id)
    for email, _, _, embed in candidates:
        if embed:
            with Session() as db:
                uid = db.scalar(select(User.id).where(User.email == email))
            worker.embed_profile(uid)
    return job.id


@pytest.fixture
def patched(monkeypatch):
    monkeypatch.setattr(matching, "encode", lambda *_: [1.0, 0.0])
    monkeypatch.setattr(worker, "enqueue_embed", worker.embed_profile)
    yield monkeypatch
    _clear()


def test_blocks_free_form_rare_skills_and_complement_inference(patched):
    patched.setattr(settings, "min_pool_size", 5)
    patched.setattr(settings, "min_skill_freq", 2)
    job_id = _create_scenario(
        ["Zig", "Python", "FastAPI", "Docker", "Nguyen Van A 0900000000"],
        CAND_SPECS,
    )
    url = f"/employer/jobs/{job_id}/candidates"
    with login("boss6") as boss, login("c6-5") as c5, login("c6-off") as hidden, login("employer") as other, login("admin") as admin:
        resp = boss.get(url)
        assert resp.status_code == 200
        body = resp.json()
        assert body["suppressed"] is False
        assert body["min_pool_size"] == 5
        assert body["pending"] is False
        cands = body["candidates"]
        assert len(cands) == 5

        for forbidden in ("Zig", "Nguyen", "0900000000", "SecretPerson", "0911111111", "Docker", "PostgreSQL", "Linux", "@"):
            assert forbidden not in resp.text

        for c in cands:
            assert set(c) == {"rank", "total", "parts", "matched", "missing", "other"}
            assert [p["key"] for p in c["parts"]] == ["skills", "semantic", "experience"]
            assert sum(p["max"] for p in c["parts"]) == 100
            assert set(c["matched"]) | set(c["missing"]) == {"Python", "FastAPI"}
            assert set(c["other"]) <= {"Git", "SQL"}
            skills_part = next(p for p in c["parts"] if p["key"] == "skills")
            expected_pts = int(skills_part["max"] * (len(c["matched"]) / 2) + 0.5)
            assert skills_part["points"] == expected_pts

        # c1 (matched Docker + Zig + Python + FastAPI) and c2 (Python + FastAPI) are indistinguishable on skills score.
        full_matches = [c for c in cands if c["matched"] == ["Python", "FastAPI"]]
        assert len(full_matches) == 3
        assert {next(p["points"] for p in c["parts"] if p["key"] == "skills") for c in full_matches} == {50}
        assert {c["total"] for c in full_matches} == {100}

        c5.put("/profile", json={"education": [], "experience": [], "skills": ["Python"], "visible_to_employers": False})
        suppressed = boss.get(url).json()
        assert suppressed["suppressed"] is True and suppressed["candidates"] == [] and suppressed["pending"] is False
        with Session() as db:
            uid = db.scalar(select(User.id).where(User.email == "c6-5@example.com"))
            assert db.get(Profile, uid).visibility_consented_at is None

        assert other.get(url).status_code == 404
        assert hidden.get(url).status_code == admin.get(url).status_code == 403
        boss.put(f"/employer/jobs/{job_id}/status", json={"status": "closed"})
        assert boss.get(url).status_code == 409


def test_pool_below_k_hides_pending_and_count(patched):
    patched.setattr(settings, "min_pool_size", 5)
    patched.setattr(settings, "min_skill_freq", 2)
    few = [
        ("c6-1@example.com", ["Python"], True, False),
        ("c6-2@example.com", ["Python"], True, True),
        ("c6-3@example.com", ["Python"], True, True),
        ("c6-4@example.com", ["Python"], True, True),
        ("c6-off@example.com", ["Python"], False, True),
    ]
    job_id = _create_scenario(["Python", "FastAPI"], few)
    with login("boss6") as boss:
        body = boss.get(f"/employer/jobs/{job_id}/candidates").json()
        assert body == {
            "title": "Backend Dev",
            "candidates": [],
            "suppressed": True,
            "min_pool_size": 5,
            "pending": False,
        }


def test_rare_required_skill_pruning_can_suppress_pool(patched):
    patched.setattr(settings, "min_pool_size", 5)
    patched.setattr(settings, "min_skill_freq", 2)
    split_pool = [
        ("c6-1@example.com", ["Python"], True, True),
        ("c6-2@example.com", ["Python"], True, True),
        ("c6-3@example.com", ["Python"], True, True),
        ("c6-4@example.com", ["Python"], True, True),
        ("c6-5@example.com", ["Docker"], True, True),
    ]
    job_id = _create_scenario(["Python", "Docker"], split_pool)
    with login("boss6") as boss:
        body = boss.get(f"/employer/jobs/{job_id}/candidates").json()
        assert body["suppressed"] is True and body["candidates"] == []


def test_min_pool_size_setting_controls_threshold(patched):
    trio = [
        ("c6-1@example.com", ["Python", "Git"], True, True),
        ("c6-2@example.com", ["Python", "Git"], True, True),
        ("c6-3@example.com", ["Python"], True, True),
    ]
    job_id = _create_scenario(["Python"], trio)
    with login("boss6") as boss:
        patched.setattr(settings, "min_pool_size", 4)
        assert boss.get(f"/employer/jobs/{job_id}/candidates").json()["suppressed"] is True
        patched.setattr(settings, "min_pool_size", 3)
        body = boss.get(f"/employer/jobs/{job_id}/candidates").json()
        assert body["suppressed"] is False and len(body["candidates"]) == 3
