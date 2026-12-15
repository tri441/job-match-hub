from types import SimpleNamespace

from sqlalchemy import text

from app import worker
from app.ai import matching
from app.core import Session

from test_profile import login

JOB = SimpleNamespace(skills=["Python", "FastAPI", "PostgreSQL"], min_years=3, location="Đà Nẵng", salary_million_vnd=20)


def parts(profile, job=JOB, cosine=None):
    result = matching.score(profile, job, cosine)
    assert result["total"] == sum(p["points"] for p in result["parts"])
    assert sum(p["max"] for p in result["parts"]) == 100
    return result, {p["key"]: p for p in result["parts"]}


def test_missing_data_rules():
    result, p = parts({})
    assert result["total"] == 0 and p["skills"]["max"] > 40  # core stays counted at zero
    assert p["salary"]["status"] == "not_provided" and p["salary"]["max"] == 0
    open_job = SimpleNamespace(skills=["Python"], min_years=0, location="", salary_million_vnd=0)
    result, p = parts({"skills": ["python"]}, open_job, 0.9)
    assert result["total"] == 100 and p["salary"]["status"] == "no_requirement"


def test_full_profile_and_privacy():
    profile = {"skills": ["Python", "postgres"], "years": 3, "location": "Da Nang", "salary_million_vnd": 25,
               "education": ["Email: a@example.com"], "experience": ["Backend, 0900 000 000"]}
    result, p = parts(profile, cosine=0.8)
    assert result["matched"] == ["Python", "PostgreSQL"] and result["missing"] == ["FastAPI"]
    assert [p[k]["points"] for k in ("skills", "semantic", "experience", "location", "salary")] == [27, 13, 15, 10, 8]
    sent = matching.profile_text(profile)
    assert "@" not in sent and "0900" not in sent


def test_api_save_and_erase(monkeypatch):
    monkeypatch.setattr(matching, "encode", lambda *_: [1.0, 0.0])
    monkeypatch.setattr(worker, "enqueue_embed", worker.embed_profile)
    worker.embed_missing()
    with login("candidate") as client:
        client.delete("/profile")
        assert client.get("/jobs").json()["jobs"][0]["score"] is None
        client.put("/profile", json={"education": [], "skills": ["Python"], "experience": []})
        listing = client.get("/jobs").json()
        assert len(listing["jobs"]) == 24 and not listing["pending"]
        job_id = listing["jobs"][0]["id"]
        client.put(f"/jobs/{job_id}/save")
        assert client.get(f"/jobs/{job_id}").json()["jobs"][0]["saved"]
        client.delete("/profile")
        with Session() as db:
            for table in ("saved_jobs", "job_views", "profile_embeddings"):
                assert db.scalar(text(f"SELECT count(*) FROM {table}")) == 0
    with login("employer") as client:
        assert client.get("/jobs").json()["jobs"][0]["score"] is None
