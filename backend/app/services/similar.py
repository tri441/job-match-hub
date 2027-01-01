"""AI 4: diverse similar open postings via pgvector + MMR, with skill-overlap fallback when unembedded."""
import math
import re

from sqlalchemy import text

from ..ai import matching
from ..core import settings
from .retrieval import INDEXED_E5_DIMS, INDEXED_E5_MODEL, fold_text

LIMIT = 5
POOL_LIMIT = 25
FALLBACK_POOL = 200
MMR_LAMBDA = 0.7
COMPANY_PENALTY = 0.08
TITLE_DUP_PENALTY = 0.05

_TOKENS = re.compile(r"[a-z0-9]+")

_BASE_JOB = text("""
    SELECT id, title, company, location, skills
    FROM jobs
    WHERE id = :id
""")

_BASE_EMBED = text("""
    SELECT embedding::text, vector_dims(embedding)
    FROM job_embeddings
    WHERE job_id = :id AND model = :model
""")

_QUERY_HNSW = text("""
    SELECT j.id, j.title, j.company, j.location, j.salary_million_vnd AS salary,
           j.skills, o.embedding::text AS vec,
           1 - ((o.embedding::vector(768)) <=> CAST(:qvec AS vector(768))) AS cosine
    FROM job_embeddings o
    JOIN jobs j ON j.id = o.job_id
    JOIN users u ON u.id = j.employer_id
    WHERE o.model = 'intfloat/multilingual-e5-base'
      AND vector_dims(o.embedding) = 768
      AND o.job_id <> :id
      AND j.status = 'open' AND NOT j.hidden AND u.employer_verified AND NOT u.locked
      AND (j.deadline IS NULL OR j.deadline >= current_date)
    ORDER BY (o.embedding::vector(768)) <=> CAST(:qvec AS vector(768)), j.id
    LIMIT :pool
""")

_QUERY_GENERIC = text("""
    SELECT j.id, j.title, j.company, j.location, j.salary_million_vnd AS salary,
           j.skills, o.embedding::text AS vec,
           1 - (o.embedding <=> CAST(:qvec AS vector)) AS cosine
    FROM job_embeddings o
    JOIN jobs j ON j.id = o.job_id
    JOIN users u ON u.id = j.employer_id
    WHERE o.model = :model
      AND vector_dims(o.embedding) = :dims
      AND o.job_id <> :id
      AND j.status = 'open' AND NOT j.hidden AND u.employer_verified AND NOT u.locked
      AND (j.deadline IS NULL OR j.deadline >= current_date)
    ORDER BY o.embedding <=> CAST(:qvec AS vector), j.id
    LIMIT :pool
""")

_QUERY_FALLBACK = text("""
    SELECT j.id, j.title, j.company, j.location, j.salary_million_vnd AS salary, j.skills
    FROM jobs j
    JOIN users u ON u.id = j.employer_id
    WHERE j.id <> :id
      AND j.status = 'open' AND NOT j.hidden AND u.employer_verified AND NOT u.locked
      AND (j.deadline IS NULL OR j.deadline >= current_date)
    ORDER BY j.id DESC
    LIMIT :pool
""")


def _parse_vec(raw: str | None) -> list[float] | None:
    if not raw:
        return None
    stripped = raw.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        stripped = stripped[1:-1]
    parts = [p for p in stripped.split(",") if p.strip()]
    if not parts:
        return None
    try:
        return [float(p) for p in parts]
    except ValueError:
        return None


def _cosine(a: list[float] | None, b: list[float] | None) -> float | None:
    if not a or not b or len(a) != len(b):
        return None
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return None
    return max(-1.0, min(1.0, dot / (na * nb)))


def _norm_company(value: str | None) -> str:
    return fold_text(value or "")


def _norm_title(value: str | None) -> str:
    return fold_text(value or "")


def _title_tokens(value: str | None) -> set[str]:
    return set(_TOKENS.findall(fold_text(value or "")))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _canon_set(skills: list[str] | None) -> set[str]:
    return {matching.canonical(s) for s in (skills or []) if isinstance(s, str) and s.strip()}


def _shared_skills(seed_skills: list[str] | None, cand_skills: list[str] | None) -> list[str]:
    cand = _canon_set(cand_skills)
    seen: set[str] = set()
    shared: list[str] = []
    for skill in seed_skills or []:
        if not isinstance(skill, str) or not skill.strip():
            continue
        canon = matching.canonical(skill)
        if canon in cand and canon not in seen:
            seen.add(canon)
            shared.append(skill)
    return shared


def _same_location(seed_loc: str | None, cand_loc: str | None) -> bool:
    a = (seed_loc or "").strip()
    b = (cand_loc or "").strip()
    return bool(a and b and matching.place(a) == matching.place(b))


def _pair_similarity(a: dict, b: dict) -> float:
    vec_sim = _cosine(a["_vec"], b["_vec"])
    if vec_sim is not None:
        return max(0.0, vec_sim)
    return 0.75 * _jaccard(a["_skills"], b["_skills"]) + 0.25 * _jaccard(a["_title_tokens"], b["_title_tokens"])


def list_diversity_stats(items: list[dict]) -> dict:
    """Compact diversity metrics for API metadata and offline evaluation."""
    if not items:
        return {"count": 0, "unique_companies": 0, "duplicate_companies": 0, "avg_pairwise_similarity": None}
    companies = [_norm_company(item.get("company")) for item in items]
    unique_companies = len(set(companies))
    vecs = [item.get("_vec") for item in items]
    sims: list[float] = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            cos = _cosine(vecs[i], vecs[j]) if vecs[i] is not None and vecs[j] is not None else None
            if cos is not None:
                sims.append(cos)
            elif "_skills" in items[i] and "_skills" in items[j]:
                sims.append(0.75 * _jaccard(items[i]["_skills"], items[j]["_skills"]) + 0.25 * _jaccard(items[i]["_title_tokens"], items[j]["_title_tokens"]))
    return {
        "count": len(items),
        "unique_companies": unique_companies,
        "duplicate_companies": len(items) - unique_companies,
        "avg_pairwise_similarity": round(sum(sims) / len(sims), 4) if sims else None,
    }


def _mmr_select(candidates: list[dict], limit: int = LIMIT) -> list[dict]:
    remaining = list(candidates)
    selected: list[dict] = []
    while remaining and len(selected) < limit:
        best_idx = 0
        best_key: tuple[float, float, int] | None = None
        for idx, cand in enumerate(remaining):
            rel = cand["_rel"]
            if not selected:
                mmr = rel
            else:
                redundancy = max(_pair_similarity(cand, chosen) for chosen in selected)
                same_comp_count = sum(1 for chosen in selected if chosen["_company"] and chosen["_company"] == cand["_company"])
                same_title_count = sum(1 for chosen in selected if chosen["_title_norm"] and chosen["_title_norm"] == cand["_title_norm"])
                mmr = (
                    MMR_LAMBDA * rel
                    - (1.0 - MMR_LAMBDA) * redundancy
                    - COMPANY_PENALTY * same_comp_count
                    - TITLE_DUP_PENALTY * same_title_count
                )
            key = (mmr, rel, -int(cand["id"]))
            if best_key is None or key > best_key:
                best_key = key
                best_idx = idx
        picked = remaining.pop(best_idx)
        picked["mmr_score"] = round(best_key[0], 4) if best_key is not None else round(picked["_rel"], 4)
        selected.append(picked)
    return selected


def has_embedding(db, job_id: int) -> bool:
    query = text("SELECT 1 FROM job_embeddings WHERE job_id = :id AND model = :model")
    return db.execute(query, {"id": job_id, "model": settings.embedding_model}).first() is not None


def _decorate_candidates(rows: list[dict], seed: dict, mode: str) -> list[dict]:
    seed_skills = seed.get("skills") or []
    seed_skill_set = _canon_set(seed_skills)
    seed_title_tokens = _title_tokens(seed.get("title"))
    seed_company = _norm_company(seed.get("company"))
    seed_loc = seed.get("location")

    items: list[dict] = []
    for row in rows:
        cand_skills = row.get("skills") or []
        cand_skill_set = _canon_set(cand_skills)
        cand_title_tokens = _title_tokens(row.get("title"))
        shared = _shared_skills(seed_skills, cand_skills)
        skill_overlap = _jaccard(seed_skill_set, cand_skill_set)
        title_overlap = _jaccard(seed_title_tokens, cand_title_tokens)
        same_loc = _same_location(seed_loc, row.get("location"))
        same_comp = bool(seed_company and seed_company == _norm_company(row.get("company")))

        cosine_val = float(row["cosine"]) if mode == "embedding" and row.get("cosine") is not None else None
        rel = cosine_val if mode == "embedding" and cosine_val is not None else (0.75 * skill_overlap + 0.25 * title_overlap)

        reasons = ["embedding_similar" if mode == "embedding" else "skill_overlap_fallback"]
        if shared:
            reasons.append("shared_skills")
        if same_loc:
            reasons.append("same_location")

        items.append({
            "id": int(row["id"]),
            "title": row["title"],
            "company": row["company"],
            "location": row["location"],
            "salary": row["salary"],
            "cosine": round(cosine_val, 4) if cosine_val is not None else None,
            "shared_skills": shared,
            "skill_overlap": round(skill_overlap, 4),
            "same_location": same_loc,
            "same_company": same_comp,
            "mode": mode,
            "reasons": reasons,
            "_rel": rel,
            "_vec": _parse_vec(row.get("vec")) if mode == "embedding" else None,
            "_skills": cand_skill_set,
            "_title_tokens": cand_title_tokens,
            "_company": _norm_company(row.get("company")),
            "_title_norm": _norm_title(row.get("title")),
        })
    return items


def similar_with_meta(db, job_id: int) -> dict:
    seed_row = db.execute(_BASE_JOB, {"id": job_id}).mappings().first()
    if not seed_row:
        return {"pending": True, "mode": "skill_overlap", "jobs": [], "diversity": list_diversity_stats([])}
    seed = dict(seed_row)

    base = db.execute(_BASE_EMBED, {"id": job_id, "model": settings.embedding_model}).first()
    if base:
        mode = "embedding"
        pending = False
        qvec, dims = base[0], int(base[1])
        if settings.embedding_model == INDEXED_E5_MODEL and dims == INDEXED_E5_DIMS:
            raw_rows = list(db.execute(_QUERY_HNSW, {"id": job_id, "qvec": qvec, "pool": POOL_LIMIT}).mappings())
        else:
            raw_rows = list(db.execute(
                _QUERY_GENERIC,
                {"id": job_id, "model": settings.embedding_model, "dims": dims, "qvec": qvec, "pool": POOL_LIMIT},
            ).mappings())
    else:
        mode = "skill_overlap"
        pending = True
        raw_rows = list(db.execute(_QUERY_FALLBACK, {"id": job_id, "pool": FALLBACK_POOL}).mappings())

    decorated = _decorate_candidates([dict(r) for r in raw_rows], seed, mode)
    selected = _mmr_select(decorated, limit=LIMIT)
    diversity = list_diversity_stats(selected)
    public_rows = [{k: v for k, v in item.items() if not k.startswith("_")} for item in selected]
    return {"pending": pending, "mode": mode, "jobs": public_rows, "diversity": diversity}


def similar_jobs(db, job_id: int) -> list[dict]:
    return similar_with_meta(db, job_id)["jobs"]
