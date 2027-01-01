from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, text

from app import main
from app.core import Session, settings
from app.models import Job, Profile, SavedJob, User
from app.services import retrieval, similar
from app.services.auth import hasher
from test_profile import login

EMAILS = ["ret-boss@example.com", "ret-unverified@example.com", "ret-cand@example.com"]


def _unit_vec(idx: int, dims: int = 768) -> list[float]:
    v = [0.0] * dims
    v[idx] = 1.0
    return v


def _vec_str(vec: list[float]) -> str:
    return "[" + ",".join(str(x) for x in vec) + "]"


def _clear() -> None:
    with Session.begin() as db:
        db.execute(delete(User).where(User.email.in_(EMAILS)))


@pytest.fixture
def scenario(monkeypatch):
    monkeypatch.setattr(settings, "embedding_model", retrieval.INDEXED_E5_MODEL)
    monkeypatch.setattr(settings, "enable_search_embeddings", False)
    _clear()
    now = datetime.now(timezone.utc)
    with Session.begin() as db:
        boss = User(email=EMAILS[0], password_hash=hasher.hash(settings.seed_password),
                    role="employer", verified=True, employer_verified=True, consented_at=now)
        unverified = User(email=EMAILS[1], password_hash=hasher.hash(settings.seed_password),
                          role="employer", verified=True, employer_verified=False, consented_at=now)
        cand = User(email=EMAILS[2], password_hash=hasher.hash(settings.seed_password),
                    role="candidate", verified=True, consented_at=now)
        db.add_all([boss, unverified, cand])
        db.flush()
        db.add(Profile(user_id=cand.id, data={"skills": ["Python", "PostgreSQL"], "years": 3, "location": "Đà Nẵng"}))

        def add_job(owner, title, skills, desc, location="Đà Nẵng", salary=20, min_years=2,
                    status="open", hidden=False, deadline=None, vec_tuple=None):
            job = Job(employer_id=owner.id, title=title, company="Acme Retrieval", location=location,
                      salary_million_vnd=salary, min_years=min_years, skills=skills, description=desc,
                      status=status, hidden=hidden, deadline=deadline)
            db.add(job)
            db.flush()
            if vec_tuple is not None:
                db.execute(
                    text("INSERT INTO job_embeddings (job_id, model, embedding) VALUES (:id, :m, CAST(:v AS vector))"),
                    {"id": job.id, "m": retrieval.INDEXED_E5_MODEL, "v": _vec_str(vec_tuple)},
                )
            return job.id

        v_exact = _unit_vec(0)
        v_close = [0.8, 0.6] + [0.0] * 766
        v_mid = [0.6, 0.8] + [0.0] * 766
        v_far = _unit_vec(1)

        j_open_py = add_job(boss, "Lập trình viên Python", ["Python", "PostgreSQL"], "Xây dựng API backend nhanh",
                            vec_tuple=v_mid)
        j_open_js = add_job(boss, "Kỹ sư Frontend", ["JavaScript", "React"], "Phát triển giao diện web hiện đại",
                            location="Hồ Chí Minh", salary=25, min_years=3, vec_tuple=v_far)
        j_open_special = add_job(boss, "Kỹ sư bảo mật 100% remote", ["Linux"], "Kinh nghiệm foo_bar kiểm thử",
                                 location="Hà Nội", salary=12, min_years=0, vec_tuple=v_far)
        j_closed = add_job(boss, "Đóng tuyển Python", ["Python"], "Đã đóng", status="closed", vec_tuple=v_exact)
        j_hidden = add_job(boss, "Ẩn Python", ["Python"], "Đã ẩn", hidden=True, vec_tuple=v_exact)
        j_expired = add_job(boss, "Hết hạn Python", ["Python"], "Quá hạn",
                            deadline=date.today() - timedelta(days=1), vec_tuple=v_exact)
        j_unverified = add_job(unverified, "Chưa xác minh Python", ["Python"], "Chưa xác minh", vec_tuple=v_exact)
        j_saved_closed = add_job(boss, "Đã lưu đã đóng", ["Python"], "Saved closed job", status="closed",
                                 vec_tuple=v_close)
        db.add(SavedJob(user_id=cand.id, job_id=j_saved_closed))
        db.execute(
            text("INSERT INTO profile_embeddings (user_id, model, embedding) VALUES (:id, :m, CAST(:v AS vector))"),
            {"id": cand.id, "m": retrieval.INDEXED_E5_MODEL, "v": _vec_str(v_exact)},
        )

    yield {
        "cand_id": cand.id,
        "open_py": j_open_py,
        "open_js": j_open_js,
        "open_special": j_open_special,
        "closed": j_closed,
        "hidden": j_hidden,
        "expired": j_expired,
        "unverified": j_unverified,
        "saved_closed": j_saved_closed,
    }
    _clear()


def test_extensions_functions_and_indexes_exist():
    with Session() as db:
        ext = set(db.scalars(text("SELECT extname FROM pg_extension WHERE extname IN ('vector', 'pg_trgm', 'unaccent')")))
        assert ext == {"vector", "pg_trgm", "unaccent"}
        idx = set(db.scalars(text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")))
        for name in (
            "ix_jobs_fts_gin",
            "ix_jobs_trgm_gin",
            "ix_jobs_open_listing",
            "ix_job_embeddings_hnsw_e5_768",
            "ix_profile_embeddings_hnsw_e5_768",
        ):
            assert name in idx
        assert db.scalar(text("SELECT public.f_unaccent('Lập trình viên Đà Nẵng')")) == "lap trinh vien da nang"


def test_hnsw_index_is_planned_for_768_dim_e5(scenario):
    qvec = _vec_str(_unit_vec(0))
    with Session.begin() as db:
        db.execute(text("SET LOCAL enable_seqscan = off"))
        plan_lines = db.scalars(
            text("""
                EXPLAIN SELECT je.job_id
                FROM job_embeddings je
                WHERE je.model = 'intfloat/multilingual-e5-base'
                  AND vector_dims(je.embedding) = 768
                ORDER BY (je.embedding::vector(768)) <=> CAST(:qvec AS vector(768))
                LIMIT 5
            """),
            {"qvec": qvec},
        ).all()
        plan = "\n".join(plan_lines)
        assert "ix_job_embeddings_hnsw_e5_768" in plan


def test_rrf_fuse_matches_hand_calculation():
    fused = dict(retrieval.rrf_fuse([[10, 20], [20, 30]], k=60))
    assert fused[20] == pytest.approx(1 / 62 + 1 / 61)
    assert fused[10] == pytest.approx(1 / 61)
    assert fused[30] == pytest.approx(1 / 62)
    assert [jid for jid, _ in retrieval.rrf_fuse([[10, 20], [20, 30]], k=60)][0] == 20


def test_vector_retrieval_filters_inside_sql_before_limit(scenario):
    with Session() as db:
        top1_open = retrieval.vector_scores_for_profile(db, scenario["cand_id"], limit=1, include_saved=False)
        assert len(top1_open) == 1
        assert top1_open[0][0] == scenario["open_py"]

        top1_saved = retrieval.vector_scores_for_profile(db, scenario["cand_id"], limit=1, include_saved=True)
        assert len(top1_saved) == 1
        assert top1_saved[0][0] == scenario["saved_closed"]

        similar_ids = [j["id"] for j in similar.similar_jobs(db, scenario["open_py"])]
        for forbidden in (scenario["closed"], scenario["hidden"], scenario["expired"], scenario["unverified"]):
            assert forbidden not in similar_ids
        assert scenario["open_js"] in similar_ids


def test_vietnamese_unaccented_fuzzy_alias_and_special_chars(scenario):
    with Session() as db:
        vi_ids = [jid for jid, _ in retrieval.lexical_search_jobs(db, "lap trinh vien", include_saved=False)]
        assert scenario["open_py"] in vi_ids

        typo_ids = [jid for jid, _ in retrieval.lexical_search_jobs(db, "pythn", include_saved=False)]
        assert scenario["open_py"] in typo_ids

        prefix_ids = [jid for jid, _ in retrieval.lexical_search_jobs(db, "postgre", include_saved=False)]
        assert scenario["open_py"] in prefix_ids

        alias_ids = [jid for jid, _ in retrieval.lexical_search_jobs(db, "js", include_saved=False)]
        assert scenario["open_js"] in alias_ids

        special_ids = [jid for jid, _ in retrieval.lexical_search_jobs(db, "100%", include_saved=False)]
        assert special_ids == [scenario["open_special"]]

        underscore_ids = [jid for jid, _ in retrieval.lexical_search_jobs(db, "foo_bar", include_saved=False)]
        assert underscore_ids == [scenario["open_special"]]

        tricky = retrieval.lexical_search_jobs(db, "('\"&|!:*) --", include_saved=False)
        assert isinstance(tricky, list)


def test_hybrid_search_fuses_lexical_and_dense_query_vector(scenario):
    with Session() as db:
        ids, mode = retrieval.search_jobs(db, "react", query_vector=_unit_vec(1), include_saved=False)
        assert mode == "hybrid"
        assert ids[0] == scenario["open_js"]

        ids_py, mode_py = retrieval.search_jobs(db, "lap trinh vien", query_vector=_unit_vec(0), include_saved=False)
        assert mode_py == "hybrid"
        assert scenario["open_py"] in ids_py
        for forbidden in (scenario["closed"], scenario["hidden"], scenario["expired"], scenario["unverified"]):
            assert forbidden not in ids_py


def test_jobs_api_search_filters_and_guest_privacy(scenario):
    guest = TestClient(main.app, base_url="http://localhost", headers={"origin": "http://localhost:5173"})
    resp = guest.get("/jobs", params={"q": "lap trinh vien"})
    assert resp.status_code == 200
    assert "contact_" not in resp.text and "@" not in resp.text
    ids = [j["id"] for j in resp.json()["jobs"]]
    assert scenario["open_py"] in ids
    for forbidden in (scenario["closed"], scenario["hidden"], scenario["expired"], scenario["unverified"]):
        assert forbidden not in ids

    filtered = guest.get("/jobs", params={"city": "Da Nang", "skill": "postgres", "exp": "2", "pay": "mid"}).json()["jobs"]
    assert [j["id"] for j in filtered] == [scenario["open_py"]]

    with login("ret-cand") as cand:
        hybrid = cand.get("/jobs", params={"sort": "hybrid"}).json()["jobs"]
        hybrid_ids = [j["id"] for j in hybrid]
        assert scenario["open_py"] in hybrid_ids
        assert scenario["hidden"] not in hybrid_ids
        assert scenario["unverified"] not in hybrid_ids


def test_jobs_api_cat_view_pagination_and_facets(scenario):
    guest = TestClient(main.app, base_url="http://localhost", headers={"origin": "http://localhost:5173"})
    page1 = guest.get("/jobs", params={"view": "all", "limit": 2, "offset": 0}).json()
    page2 = guest.get("/jobs", params={"view": "all", "limit": 2, "offset": 2}).json()
    assert page1["total"] >= 3 and page1["limit"] == 2 and page1["offset"] == 0
    assert len(page1["jobs"]) == 2
    assert set(j["id"] for j in page1["jobs"]).isdisjoint({j["id"] for j in page2["jobs"]})
    assert "Đà Nẵng" in page1["facets"]["cities"] and "Python" in page1["facets"]["skills"]
    assert "@" not in str(page1["facets"])

    fe = guest.get("/jobs", params={"cat": "catFrontend", "view": "all"}).json()
    assert scenario["open_js"] in [j["id"] for j in fe["jobs"]]
    assert scenario["open_py"] not in [j["id"] for j in fe["jobs"]]

    with login("ret-cand") as cand:
        saved_only = cand.get("/jobs", params={"view": "saved"}).json()
        assert [j["id"] for j in saved_only["jobs"]] == [scenario["saved_closed"]]
        assert saved_only["total"] == 1

        rec = cand.get("/jobs", params={"view": "recommended"}).json()
        rec_ids = [j["id"] for j in rec["jobs"]]
        assert scenario["saved_closed"] not in rec_ids
        assert scenario["open_py"] in rec_ids
        totals = [j["score"]["total"] for j in rec["jobs"]]
        assert totals == sorted(totals, reverse=True)
