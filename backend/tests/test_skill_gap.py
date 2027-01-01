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


def test_skill_gap_gain_idempotence_and_advisory_related_skills(monkeypatch):
    from app.core import settings

    vec_768 = [1.0] + [0.0] * 767
    vec_literal = "[" + ",".join(str(x) for x in vec_768) + "]"
    monkeypatch.setattr(matching, "encode", lambda *_: vec_768)
    monkeypatch.setattr(worker, "enqueue_embed", worker.embed_profile)
    orig_job_embed = None
    job_id = None
    with login("candidate") as cand:
        cand.delete("/profile")
        try:
            job = next(j for j in cand.get("/jobs").json()["jobs"] if "FastAPI" in j["skills"] and "PostgreSQL" in j["skills"])
            job_id = job["id"]
            with Session.begin() as db:
                orig_job_embed = db.scalar(
                    text("SELECT embedding::text FROM job_embeddings WHERE job_id = :id AND model = :m"),
                    {"id": job_id, "m": settings.embedding_model},
                )
                db.execute(
                    text("DELETE FROM job_embeddings WHERE job_id = :id AND model = :m"),
                    {"id": job_id, "m": settings.embedding_model},
                )
                db.execute(
                    text("INSERT INTO job_embeddings (job_id, model, embedding) VALUES (:id, :m, CAST(:v AS vector))"),
                    {"id": job_id, "m": settings.embedding_model, "v": vec_literal},
                )

            # REST API is adjacent in backend_python (not required); Python/PostgreSQL/FastAPI must not duplicate in related_skills.
            cand.put("/profile", json={"education": [], "skills": ["Python", "postgres", "REST API"], "experience": []})
            with Session() as db:
                user_id = db.scalar(select(User.id).where(User.email == "candidate@example.com"))
            worker.embed_profile(user_id)

            detail_before = cand.get(f"/jobs/{job_id}?record=false").json()["jobs"][0]
            base_total = detail_before["score"]["total"]
            direct_names = {m["skill"] for m in detail_before["explanation"]["direct_matches"]}
            related = detail_before["explanation"]["related_skills"]
            assert "Python" in direct_names
            assert all(item["skill"] not in ("Python", "PostgreSQL", "FastAPI") for item in related["already_have"])
            assert any(item["skill"] == "REST API" for item in related["already_have"])
            assert all(item["skill"] not in job["skills"] for item in related["learn_next"])
            assert any(item["skill"] == "SQL" for item in related["learn_next"])
            learn_skill = related["learn_next"][0]["skill"]
            assert cand.post(f"/jobs/{job_id}/skills", json={"skill": learn_skill}).status_code == 400

            with Session() as db:
                assert db.scalar(text("SELECT count(*) FROM profile_embeddings WHERE user_id = :id"), {"id": user_id}) == 1

            first = cand.post(f"/jobs/{job_id}/skills", json={"skill": "FastAPI"}).json()
            assert first["added"] is True
            assert first["base_total"] == base_total
            assert first["delta"] == first["new_total"] - base_total
            assert first["delta"] > 0
            assert first["cosine_held_constant"] is True

            # Second call with enqueue disabled proves idempotence does not wipe existing embedding.
            monkeypatch.setattr(worker, "enqueue_embed", lambda *_: (_ for _ in ()).throw(AssertionError("should_not_enqueue")))
            second = cand.post(f"/jobs/{job_id}/skills", json={"skill": "fastapi"}).json()
            assert second["added"] is False and second["delta"] == 0 and second["pending"] is False
            with Session() as db:
                assert db.scalar(text("SELECT count(*) FROM profile_embeddings WHERE user_id = :id"), {"id": user_id}) == 1
        finally:
            cand.delete("/profile")
            if job_id is not None:
                with Session.begin() as db:
                    db.execute(
                        text("DELETE FROM job_embeddings WHERE job_id = :id AND model = :m"),
                        {"id": job_id, "m": settings.embedding_model},
                    )
                    if orig_job_embed is not None:
                        db.execute(
                            text("INSERT INTO job_embeddings (job_id, model, embedding) VALUES (:id, :m, CAST(:v AS vector))"),
                            {"id": job_id, "m": settings.embedding_model, "v": orig_job_embed},
                        )
