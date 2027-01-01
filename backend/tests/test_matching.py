from types import SimpleNamespace

from sqlalchemy import text

from app import worker
from app.ai import explain, matching
from app.core import Session, settings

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


def test_explain_invariants_all_missing_combos():
    combos = [
        (years, loc, sal)
        for years in (None, 0, 2, 4)
        for loc in (None, "", "Đà Nẵng", "Hà Nội")
        for sal in (None, 0, 15, 25)
    ]
    jobs = [
        JOB,
        SimpleNamespace(skills=[], min_years=0, location="", salary_million_vnd=0),
    ]
    modes = [
        (None, False),
        (("skills", "semantic", "experience"), True),
    ]
    for job in jobs:
        for cosine in (None, 0.8):
            for keys, blank_zero in modes:
                for years, loc, sal in combos:
                    profile = {"skills": ["Python", "postgres"], "years": years, "location": loc, "salary_million_vnd": sal}
                    result = matching.score(profile, job, cosine, keys=keys, blank_experience_is_zero=blank_zero)
                    diag = explain.explain_score(profile, job, cosine, keys=keys, blank_experience_is_zero=blank_zero)
                    assert result["total"] == sum(p["points"] for p in result["parts"])
                    assert sum(p["max"] for p in result["parts"]) == 100
                    assert diag["total"] == result["total"]
                    assert sum(p["max"] for p in diag["parts"]) == 100
                    assert all(p["lost_points"] == p["max"] - p["points"] for p in diag["parts"])
                    if result["total"] == 100:
                        assert diag["biggest_drag"] is None
                    else:
                        assert diag["biggest_drag"] is not None
                        assert diag["biggest_drag"]["lost_points"] == max(p["lost_points"] for p in diag["parts"])


def test_explain_direct_vs_alias_and_precedence():
    job = SimpleNamespace(
        skills=["Python", "PostgreSQL", "React", "JavaScript", "FastAPI"],
        min_years=2,
        location="Đà Nẵng",
        salary_million_vnd=20,
    )
    profile = {
        "skills": ["Python", "postgres", "ReactJS", "JavaScript", "js", "   "],
        "years": 2,
        "location": "Da Nang",
        "salary_million_vnd": 20,
    }
    diag = explain.explain_score(profile, job, cosine=0.8)
    assert [m["skill"] for m in diag["direct_matches"]] == ["Python", "JavaScript"]
    assert [(m["skill"], m["profile_skill"], m["canonical"]) for m in diag["alias_matches"]] == [
        ("PostgreSQL", "postgres", "PostgreSQL"),
        ("React", "ReactJS", "React"),
    ]
    assert diag["missing"] == ["FastAPI"]


def test_explain_reasons_semantic_and_what_if():
    profile = {
        "skills": ["Python"],
        "years": 1,
        "location": "Da Nang",
        "salary_million_vnd": 25,
    }
    diag = explain.explain_score(profile, JOB, cosine=0.8)
    by_key = {p["key"]: p for p in diag["parts"]}

    assert by_key["experience"]["detail"] == {
        "reason": "below_requirement",
        "candidate_years": 1,
        "required_years": 3,
        "gap_years": 2,
    }
    assert by_key["experience"]["lost_points"] == 10
    assert by_key["salary"]["detail"] == {
        "reason": "below_expectation",
        "offered": 20,
        "expected": 25,
        "gap_million": 5,
    }
    assert by_key["salary"]["lost_points"] == 2
    assert by_key["location"]["detail"]["reason"] == "location_match"
    assert by_key["location"]["detail"]["normalized_match"] is True

    sem = diag["semantic"]
    assert sem["cosine"] == 0.8
    assert sem["calibration"] == [0.7, 0.9]
    assert sem["calibration_status"] == "provisional"
    assert sem["position"] == "in_range"
    assert sem["embedding_model"] == settings.embedding_model
    assert sem["embedding_dimensions"] == matching.embedding_metadata()["dimensions"]

    base = matching.score(profile, JOB, cosine=0.8)
    for item in diag["what_if"]:
        expected = matching.score({**profile, "skills": [*profile["skills"], item["skill"]]}, JOB, cosine=0.8)
        assert item["new_total"] == expected["total"]
        assert item["delta"] == expected["total"] - base["total"]
        assert item["cosine_held_constant"] is True
    assert diag["what_if_all"]["new_total"] == matching.score(
        {**profile, "skills": [*profile["skills"], *diag["missing"]]}, JOB, cosine=0.8
    )["total"]

    zero_exp = explain.explain_score({"skills": ["Python"], "years": 0}, JOB, cosine=0.6)
    zero_by_key = {p["key"]: p for p in zero_exp["parts"]}
    assert zero_by_key["experience"]["detail"]["reason"] == "below_requirement"
    assert zero_by_key["experience"]["detail"]["gap_years"] == 3
    assert zero_exp["semantic"]["position"] == "below_range"
    assert zero_exp["excluded_parts"] == ["location", "salary"]

    high_sal = explain.explain_score({"skills": ["Python"], "salary_million_vnd": 0}, JOB, cosine=0.95)
    high_by_key = {p["key"]: p for p in high_sal["parts"]}
    assert high_by_key["salary"]["detail"]["reason"] == "negotiable_expectation"
    assert high_sal["semantic"]["position"] == "above_range"

    pending_exp = explain.explain_score({"skills": ["Python"]}, JOB, cosine=None)
    assert pending_exp["semantic"]["status"] == "pending"
    assert pending_exp["semantic"]["cosine"] is None


def test_embedding_validation_and_score_contract():
    assert matching.validate_embedding([]) == (False, "empty_embedding")
    assert matching.validate_embedding([1.0, float("nan")]) == (False, "non_finite_embedding")
    assert matching.validate_embedding([1.0, float("inf")]) == (False, "non_finite_embedding")
    assert matching.validate_embedding([True, 1.0]) == (False, "non_finite_embedding")
    assert matching.validate_embedding([0.1, 0.2], expected_dim=768) == (False, "dim_mismatch:2!=768")
    assert matching.validate_embedding([0.1] * 4, expected_dim=4) == (True, None)
    assert set(matching.score({"skills": ["Python"]}, JOB, 0.8).keys()) == {"total", "parts", "matched", "missing"}


def test_api_detail_returns_explanation_only_to_candidate(monkeypatch):
    monkeypatch.setattr(matching, "encode", lambda *_: [1.0, 0.0])
    monkeypatch.setattr(worker, "enqueue_embed", worker.embed_profile)
    worker.embed_missing()
    with login("candidate") as client:
        try:
            client.put("/profile", json={
                "education": ["BSc CS"],
                "skills": ["Python", "postgres"],
                "experience": ["Backend developer"],
                "years": 1,
                "location": "Da Nang",
                "salary_million_vnd": 25,
            })
            listing = client.get("/jobs").json()
            assert "explanation" not in listing["jobs"][0]
            job_id = listing["jobs"][0]["id"]
            detail = client.get(f"/jobs/{job_id}").json()["jobs"][0]
            assert detail["explanation"]["total"] == detail["score"]["total"]
            assert detail["explanation"]["semantic"]["calibration_status"] == "provisional"
            assert detail["explanation"]["semantic"]["embedding_model"] == settings.embedding_model
        finally:
            client.delete("/profile")
        no_prof = client.get(f"/jobs/{job_id}").json()["jobs"][0]
        assert no_prof["score"] is None and "explanation" not in no_prof
    with login("employer") as client:
        emp_detail = client.get(f"/jobs/{job_id}").json()["jobs"][0]
        assert emp_detail["score"] is None and "explanation" not in emp_detail
