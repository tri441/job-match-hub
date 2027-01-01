"""AI 2: hybrid retrieval (weighted PostgreSQL FTS + pg_trgm + pgvector HNSW) with RRF fusion."""
import re
import unicodedata

from sqlalchemy import bindparam, text

from ..ai import matching
from ..core import settings

INDEXED_E5_MODEL = "intfloat/multilingual-e5-base"
INDEXED_E5_DIMS = 768
RRF_K = 60
CANDIDATE_POOL = 200
TRGM_THRESHOLD = 0.4

_ALNUM = re.compile(r"[a-z0-9]+")
_PROFILE_EMBED = text("""
    SELECT embedding::text, vector_dims(embedding)
    FROM profile_embeddings
    WHERE user_id = :id AND model = :model
""")

_SCORES_BY_JOB_IDS_HNSW = text("""
    SELECT je.job_id, 1 - ((je.embedding::vector(768)) <=> CAST(:qvec AS vector(768)))
    FROM job_embeddings je
    WHERE je.model = 'intfloat/multilingual-e5-base'
      AND vector_dims(je.embedding) = 768
      AND je.job_id IN :ids
""").bindparams(bindparam("ids", expanding=True))

_SCORES_BY_JOB_IDS_GENERIC = text("""
    SELECT je.job_id, 1 - (je.embedding <=> CAST(:qvec AS vector))
    FROM job_embeddings je
    WHERE je.model = :model
      AND vector_dims(je.embedding) = :dims
      AND je.job_id IN :ids
""").bindparams(bindparam("ids", expanding=True))

_VECTOR_FILTER_OPEN = """
      AND NOT j.hidden
      AND u.employer_verified
      AND NOT u.locked
      AND (j.status = 'open' AND (j.deadline IS NULL OR j.deadline >= current_date))
"""

_VECTOR_FILTER_OPEN_OR_SAVED = """
      AND NOT j.hidden
      AND u.employer_verified
      AND NOT u.locked
      AND (
          (j.status = 'open' AND (j.deadline IS NULL OR j.deadline >= current_date))
          OR EXISTS (SELECT 1 FROM saved_jobs s WHERE s.user_id = :uid AND s.job_id = j.id)
      )
"""


def fold_text(value: str) -> str:
    """Lowercase and strip Vietnamese diacritics (including d-stroke), matching public.f_unaccent."""
    decomposed = unicodedata.normalize("NFD", value.replace("đ", "d").replace("Đ", "d"))
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(stripped.lower().split())


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _expand_tokens(folded: str, max_terms: int = 12) -> list[str]:
    terms: list[str] = []
    seen: set[str] = set()
    dictionary = matching.skill_dictionary()

    def add(token: str) -> None:
        if token and token not in seen and len(terms) < max_terms:
            seen.add(token)
            terms.append(token)

    for token in _ALNUM.findall(folded):
        add(token)
        mapped = dictionary.get(token)
        if mapped:
            for extra in _ALNUM.findall(fold_text(mapped)):
                add(extra)

    whole_mapped = dictionary.get(folded)
    if whole_mapped:
        for extra in _ALNUM.findall(fold_text(whole_mapped)):
            add(extra)
    return terms


def _tsquery_str(tokens: list[str], op: str) -> str:
    parts = [f"{tok}:*" if len(tok) >= 2 else tok for tok in tokens]
    return f" {op} ".join(parts)


def rrf_fuse(rankings: list[list[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion over ordered job ID lists (1-based ranks)."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, job_id in enumerate(ranking, 1):
            scores[job_id] = scores.get(job_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def encode_query(query_text: str) -> list[float]:
    return matching.encode(query_text, "query")


def _vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.8f}" for v in vec) + "]"


def vector_scores_for_jobs(db, user_id: int, job_ids: list[int]) -> dict[int, float]:
    """Cosine similarities only for the supplied job IDs (replaces LIMIT 10_000 full scan)."""
    if not job_ids:
        return {}
    row = db.execute(_PROFILE_EMBED, {"id": user_id, "model": settings.embedding_model}).first()
    if not row:
        return {}
    qvec, dims = row[0], int(row[1])
    if settings.embedding_model == INDEXED_E5_MODEL and dims == INDEXED_E5_DIMS:
        rows = db.execute(_SCORES_BY_JOB_IDS_HNSW, {"qvec": qvec, "ids": job_ids}).all()
    else:
        rows = db.execute(
            _SCORES_BY_JOB_IDS_GENERIC,
            {"qvec": qvec, "model": settings.embedding_model, "dims": dims, "ids": job_ids},
        ).all()
    return {int(job_id): float(score) for job_id, score in rows}


def vector_scores_for_vector(
    db,
    query_vector: str,
    query_dims: int,
    user_id: int | None = None,
    limit: int = CANDIDATE_POOL,
    include_saved: bool = False,
) -> list[tuple[int, float]]:
    """Top-K dense retrieval with status/hidden/verified/deadline filters pushed inside the SQL query."""
    use_saved = include_saved and user_id is not None
    visibility = _VECTOR_FILTER_OPEN_OR_SAVED if use_saved else _VECTOR_FILTER_OPEN
    params: dict = {"qvec": query_vector, "limit": limit}
    if use_saved:
        params["uid"] = user_id

    if settings.embedding_model == INDEXED_E5_MODEL and query_dims == INDEXED_E5_DIMS:
        sql = f"""
            SELECT je.job_id, 1 - ((je.embedding::vector(768)) <=> CAST(:qvec AS vector(768))) AS cosine
            FROM job_embeddings je
            JOIN jobs j ON j.id = je.job_id
            JOIN users u ON u.id = j.employer_id
            WHERE je.model = 'intfloat/multilingual-e5-base'
              AND vector_dims(je.embedding) = 768
              {visibility}
            ORDER BY (je.embedding::vector(768)) <=> CAST(:qvec AS vector(768))
            LIMIT :limit
        """
    else:
        params["model"] = settings.embedding_model
        params["dims"] = query_dims
        sql = f"""
            SELECT je.job_id, 1 - (je.embedding <=> CAST(:qvec AS vector)) AS cosine
            FROM job_embeddings je
            JOIN jobs j ON j.id = je.job_id
            JOIN users u ON u.id = j.employer_id
            WHERE je.model = :model
              AND vector_dims(je.embedding) = :dims
              {visibility}
            ORDER BY je.embedding <=> CAST(:qvec AS vector)
            LIMIT :limit
        """
    rows = db.execute(text(sql), params).all()
    return sorted(((int(job_id), float(cos)) for job_id, cos in rows), key=lambda item: (-item[1], item[0]))


def vector_scores_for_profile(
    db,
    user_id: int,
    limit: int = CANDIDATE_POOL,
    include_saved: bool = False,
) -> list[tuple[int, float]]:
    row = db.execute(_PROFILE_EMBED, {"id": user_id, "model": settings.embedding_model}).first()
    if not row:
        return []
    return vector_scores_for_vector(
        db,
        query_vector=row[0],
        query_dims=int(row[1]),
        user_id=user_id,
        limit=limit,
        include_saved=include_saved,
    )


def lexical_search_jobs(
    db,
    query_text: str,
    user_id: int | None = None,
    limit: int = CANDIDATE_POOL,
    include_saved: bool = True,
) -> list[tuple[int, float]]:
    """Accent-insensitive weighted FTS + pg_trgm word_similarity + skill-alias search."""
    folded = fold_text(query_text)
    if not folded:
        return []
    tokens = _expand_tokens(folded)
    base_tokens = _ALNUM.findall(folded)
    use_saved = include_saved and user_id is not None
    visibility = _VECTOR_FILTER_OPEN_OR_SAVED if use_saved else _VECTOR_FILTER_OPEN

    # Lower word_similarity threshold locally for this transaction so single-char typos like "pythn" match.
    db.execute(
        text("SELECT set_config('pg_trgm.word_similarity_threshold', :thr, true)"),
        {"thr": str(TRGM_THRESHOLD)},
    )

    params: dict = {
        "q_folded": folded,
        "q_like": f"%{_escape_like(folded)}%",
        "limit": limit,
    }
    if use_saved:
        params["uid"] = user_id

    fts_match_clauses = []
    score_expr = "COALESCE(word_similarity(:q_folded, public.job_trgm_text(j.title, j.company, j.skills)), 0)"
    if tokens:
        if len(tokens) == len(base_tokens):
            params["tsq"] = _tsquery_str(tokens, "&")
        else:
            params["tsq"] = _tsquery_str(tokens, "|")
        fts_match_clauses.append(
            "public.job_fts_vector(j.title, j.company, j.skills, j.description) @@ to_tsquery('simple', :tsq)"
        )
        score_expr = (
            "COALESCE(ts_rank_cd(public.job_fts_vector(j.title, j.company, j.skills, j.description), "
            "to_tsquery('simple', :tsq)), 0) * 2.0 + " + score_expr
        )

    trgm_match = (
        "(:q_folded <% public.job_trgm_text(j.title, j.company, j.skills))"
        " OR (public.job_trgm_text(j.title, j.company, j.skills) LIKE :q_like ESCAPE '\\')"
    )
    if base_tokens and len(base_tokens) <= len(tokens):
        match_where = " OR ".join([*fts_match_clauses, trgm_match])
    else:
        match_where = trgm_match

    sql = f"""
        SELECT j.id, ({score_expr}) AS lex_score
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        WHERE 1 = 1
          {visibility}
          AND ({match_where})
        ORDER BY lex_score DESC, j.id DESC
        LIMIT :limit
    """
    rows = db.execute(text(sql), params).all()
    return [(int(job_id), float(sc)) for job_id, sc in rows]


def lexical_search_for_profile(
    db,
    profile_data: dict,
    user_id: int | None = None,
    limit: int = CANDIDATE_POOL,
    include_saved: bool = False,
) -> list[tuple[int, float]]:
    """Lexical branch for candidate-to-job hybrid recommendations using profile skills."""
    skills = profile_data.get("skills") or []
    folded = fold_text(" ".join(str(s) for s in skills))
    tokens = _expand_tokens(folded, max_terms=24)
    if not tokens:
        return []
    use_saved = include_saved and user_id is not None
    visibility = _VECTOR_FILTER_OPEN_OR_SAVED if use_saved else _VECTOR_FILTER_OPEN
    params: dict = {"tsq": _tsquery_str(tokens, "|"), "limit": limit}
    if use_saved:
        params["uid"] = user_id

    sql = f"""
        SELECT j.id,
               ts_rank_cd(public.job_fts_vector(j.title, j.company, j.skills, j.description),
                          to_tsquery('simple', :tsq)) AS lex_score
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        WHERE 1 = 1
          {visibility}
          AND public.job_fts_vector(j.title, j.company, j.skills, j.description) @@ to_tsquery('simple', :tsq)
        ORDER BY lex_score DESC, j.id DESC
        LIMIT :limit
    """
    rows = db.execute(text(sql), params).all()
    return [(int(job_id), float(sc)) for job_id, sc in rows]


def hybrid_profile_job_ids(
    db,
    user_id: int,
    profile_data: dict,
    limit: int = CANDIDATE_POOL,
    include_saved: bool = False,
) -> tuple[list[int], str]:
    """Fuse dense profile HNSW retrieval and lexical skill FTS via RRF."""
    dense = [job_id for job_id, _ in vector_scores_for_profile(db, user_id, limit=limit, include_saved=include_saved)]
    lexical = [job_id for job_id, _ in lexical_search_for_profile(db, profile_data, user_id=user_id, limit=limit, include_saved=include_saved)]
    rankings = [r for r in (dense, lexical) if r]
    if not rankings:
        return [], "none"
    if len(rankings) == 2:
        return [job_id for job_id, _ in rrf_fuse(rankings)], "hybrid"
    return rankings[0], "semantic" if dense else "lexical"


def search_jobs(
    db,
    query_text: str,
    user_id: int | None = None,
    query_vector: list[float] | None = None,
    limit: int = CANDIDATE_POOL,
    include_saved: bool = True,
) -> tuple[list[int], str]:
    """Query-time hybrid search: FTS + pg_trgm (+ dense query embedding fused via RRF when available)."""
    lexical = [
        job_id for job_id, _ in lexical_search_jobs(db, query_text, user_id=user_id, limit=limit, include_saved=include_saved)
    ]
    vec = query_vector
    if vec is None and settings.enable_search_embeddings:
        try:
            vec = encode_query(query_text)
        except Exception:
            vec = None

    dense: list[int] = []
    if vec:
        dense = [
            job_id
            for job_id, _ in vector_scores_for_vector(
                db,
                query_vector=_vector_literal(vec),
                query_dims=len(vec),
                user_id=user_id,
                limit=limit,
                include_saved=include_saved,
            )
        ]

    rankings = [r for r in (lexical, dense) if r]
    if not rankings:
        return [], "lexical" if not vec else "hybrid"
    if len(rankings) == 2:
        return [job_id for job_id, _ in rrf_fuse(rankings)], "hybrid"
    return rankings[0], "semantic" if dense else "lexical"
