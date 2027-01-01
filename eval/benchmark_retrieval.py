"""Synthetic retrieval latency benchmark (10k jobs default).

In-memory mode runs anywhere without PostgreSQL:
    python eval/benchmark_retrieval.py --mode in-memory --n-jobs 10000 --n-queries 50

Postgres mode uses TEMP TABLEs on a single connection (never modifies real tables):
    DATABASE_URL=postgresql+psycopg://app:app@localhost:5433/jobhub_test \
        python eval/benchmark_retrieval.py --mode postgres --n-jobs 10000 --n-queries 50
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.systems import TOKENIZER_MODE, rrf, tokens

ROLE_TEMPLATES = [
    ("Lập trình viên Backend Python", ["Python", "FastAPI", "PostgreSQL", "Docker", "REST API"]),
    ("Frontend Engineer React", ["TypeScript", "React", "JavaScript", "CSS", "Git"]),
    ("Kỹ sư Dữ liệu SQL", ["Python", "SQL", "PostgreSQL", "Power BI", "Excel"]),
    ("Kỹ sư DevOps Cloud", ["Docker", "Linux", "CI/CD", "Git", "Python"]),
    ("Lập trình viên Java Spring", ["Java", "Spring Boot", "SQL", "REST API", "Docker"]),
    ("Kỹ sư Học máy NLP", ["Python", "PyTorch", "NLP", "SQL", "Linux"]),
    ("Lập trình viên Mobile Flutter", ["Flutter", "Dart", "REST API", "Git", "Figma"]),
    ("Chuyên viên Kiểm thử QA", ["Selenium", "SQL", "Excel", "Git", "UML"]),
]
CITIES = ["Đà Nẵng", "Hà Nội", "TP. Hồ Chí Minh", "Cần Thơ"]


def _latency_summary(samples_ms: list[float]) -> dict:
    arr = np.asarray(samples_ms, dtype=np.float64)
    mean_ms = float(np.mean(arr))
    return {
        "n_queries": len(samples_ms),
        "p50_ms": round(float(np.percentile(arr, 50)), 3),
        "p95_ms": round(float(np.percentile(arr, 95)), 3),
        "p99_ms": round(float(np.percentile(arr, 99)), 3),
        "mean_ms": round(mean_ms, 3),
        "qps": round(1000.0 / mean_ms, 2) if mean_ms > 0 else None,
    }


def _generate_corpus(n_jobs: int, dims: int, seed: int):
    rng = np.random.default_rng(seed)
    n_roles = len(ROLE_TEMPLATES)
    centers = rng.standard_normal((n_roles, dims)).astype(np.float32)
    centers /= np.linalg.norm(centers, axis=1, keepdims=True) + 1e-12

    titles: list[str] = []
    docs: list[str] = []
    is_open: list[bool] = []
    role_ids = rng.integers(0, n_roles, size=n_jobs)
    city_ids = rng.integers(0, len(CITIES), size=n_jobs)
    for i in range(n_jobs):
        r = int(role_ids[i])
        title, skills = ROLE_TEMPLATES[r]
        city = CITIES[int(city_ids[i])]
        titles.append(f"{title} #{i}")
        docs.append(f"{title} {city} {' '.join(skills)} phát triển hệ thống web tối ưu hiệu năng")
        is_open.append(i % 10 != 0)

    noise = rng.standard_normal((n_jobs, dims)).astype(np.float32) * 0.25
    vecs = centers[role_ids] + noise
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
    return titles, docs, is_open, vecs, centers


def _make_queries(n_queries: int, dims: int, centers: np.ndarray, seed: int):
    rng = np.random.default_rng(seed + 1)
    q_texts: list[str] = []
    q_vecs = np.zeros((n_queries, dims), dtype=np.float32)
    for i in range(n_queries):
        r = i % len(ROLE_TEMPLATES)
        title, skills = ROLE_TEMPLATES[r]
        q_texts.append(f"{title} {' '.join(skills[:3])}")
        v = centers[r] + rng.standard_normal(dims).astype(np.float32) * 0.15
        v /= np.linalg.norm(v) + 1e-12
        q_vecs[i] = v
    return q_texts, q_vecs


def _collect_plan_info(node: dict, nodes: set[str], indexes: set[str]) -> None:
    if "Node Type" in node:
        nodes.add(node["Node Type"])
    if "Index Name" in node:
        indexes.add(node["Index Name"])
    for child in node.get("Plans", ()):
        _collect_plan_info(child, nodes, indexes)


def run_in_memory(args) -> dict:
    _, docs, is_open, vecs, centers = _generate_corpus(args.n_jobs, args.dims, args.seed)
    open_idx = np.flatnonzero(np.asarray(is_open))
    open_vecs = vecs[open_idx]
    q_texts, q_vecs = _make_queries(args.n_queries + args.warmup, args.dims, centers, args.seed)

    t0 = time.perf_counter()
    tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(docs)
    tfidf_mat = tfidf.transform(docs)
    tfidf_build_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    bm25 = BM25Okapi([tokens(d, args.accent_mode) for d in docs])
    bm25_build_ms = (time.perf_counter() - t0) * 1000.0

    lat_tfidf: list[float] = []
    lat_bm25: list[float] = []
    lat_dense: list[float] = []
    lat_hybrid: list[float] = []
    k = args.k
    pool = min(50, len(docs))

    for idx in range(args.n_queries + args.warmup):
        q = q_texts[idx]
        qv = q_vecs[idx]
        q_toks = tokens(q, args.accent_mode)

        t0 = time.perf_counter()
        tf_scores = (tfidf_mat @ tfidf.transform([q]).T).toarray().ravel()
        _ = np.argpartition(-tf_scores, k)[:k]
        tf_ms = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        bm_scores = bm25.get_scores(q_toks)
        bm_top = np.argpartition(-bm_scores, pool)[:pool]
        bm_rank = [int(i) for i in bm_top[np.argsort(-bm_scores[bm_top])]]
        bm_ms = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        dense_scores = open_vecs @ qv
        d_top_local = np.argpartition(-dense_scores, min(pool, len(open_vecs) - 1))[:pool]
        d_rank = [int(open_idx[i]) for i in d_top_local[np.argsort(-dense_scores[d_top_local])]]
        dense_ms = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        _ = rrf([bm_rank, d_rank])[:k]
        rrf_ms = (time.perf_counter() - t0) * 1000.0

        if idx >= args.warmup:
            lat_tfidf.append(tf_ms)
            lat_bm25.append(bm_ms)
            lat_dense.append(dense_ms)
            lat_hybrid.append(bm_ms + dense_ms + rrf_ms)

    return {
        "mode": "in-memory",
        "n_jobs": args.n_jobs,
        "n_open_jobs": int(len(open_idx)),
        "dims": args.dims,
        "k": k,
        "accent_mode": args.accent_mode,
        "tokenizer_mode": TOKENIZER_MODE,
        "build_ms": {"tfidf": round(tfidf_build_ms, 2), "bm25": round(bm25_build_ms, 2)},
        "latency": {
            "tfidf": _latency_summary(lat_tfidf),
            "bm25": _latency_summary(lat_bm25),
            "dense_open_exact": _latency_summary(lat_dense),
            "hybrid_bm25_dense_rrf": _latency_summary(lat_hybrid),
        },
        "note": "Synthetic vectors/texts for systems latency only; does not measure relevance quality or model encode time.",
    }


def _vec_lit(v: np.ndarray) -> str:
    return "[" + ",".join(f"{float(x):.5f}" for x in v) + "]"


def run_postgres(args) -> dict:
    from sqlalchemy import create_engine, text

    db_url = args.database_url or os.environ.get("DATABASE_URL")
    if not db_url:
        raise SystemExit("Pass --database-url or set DATABASE_URL for --mode postgres")
    dims = int(args.dims)
    if not (1 <= dims <= 2000):
        raise SystemExit("--dims must be between 1 and 2000")

    titles, docs, is_open, vecs, centers = _generate_corpus(args.n_jobs, dims, args.seed)
    open_idx = np.flatnonzero(np.asarray(is_open))
    open_vecs = vecs[open_idx]
    q_texts, q_vecs = _make_queries(args.n_queries + args.warmup, dims, centers, args.seed)
    k = args.k
    pool = min(50, len(open_idx))

    engine = create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            try:
                conn.execute(text(f"""
                    CREATE TEMP TABLE bench_jobs (
                        id INTEGER PRIMARY KEY,
                        is_open BOOLEAN NOT NULL,
                        tsv TSVECTOR NOT NULL,
                        embedding VECTOR({dims}) NOT NULL
                    ) ON COMMIT DROP
                """))
                t0 = time.perf_counter()
                batch_size = 500
                ins = text("""
                    INSERT INTO bench_jobs (id, is_open, tsv, embedding)
                    VALUES (:id, :is_open, to_tsvector('simple', :doc), CAST(:vec AS vector))
                """)
                for start in range(0, args.n_jobs, batch_size):
                    end = min(start + batch_size, args.n_jobs)
                    rows = [
                        {"id": i, "is_open": bool(is_open[i]), "doc": f"{titles[i]} {docs[i]}", "vec": _vec_lit(vecs[i])}
                        for i in range(start, end)
                    ]
                    conn.execute(ins, rows)
                insert_ms = (time.perf_counter() - t0) * 1000.0

                t0 = time.perf_counter()
                conn.execute(text("CREATE INDEX bench_jobs_tsv_idx ON bench_jobs USING gin (tsv) WHERE is_open"))
                conn.execute(text("""
                    CREATE INDEX bench_jobs_hnsw_idx ON bench_jobs
                    USING hnsw (embedding vector_cosine_ops)
                    WITH (m = 16, ef_construction = 64)
                    WHERE is_open
                """))
                conn.execute(text("ANALYZE bench_jobs"))
                conn.execute(text("SET LOCAL hnsw.ef_search = 64"))
                index_ms = (time.perf_counter() - t0) * 1000.0

                q_hnsw = text("""
                    SELECT id FROM bench_jobs
                    WHERE is_open
                    ORDER BY embedding <=> CAST(:qvec AS vector)
                    LIMIT :lim
                """)
                q_fts = text("""
                    SELECT id FROM bench_jobs
                    WHERE is_open AND tsv @@ plainto_tsquery('simple', :q)
                    ORDER BY ts_rank_cd(tsv, plainto_tsquery('simple', :q)) DESC, id
                    LIMIT :lim
                """)

                sample_plan_hnsw = conn.execute(
                    text("""
                        EXPLAIN (ANALYZE, FORMAT JSON)
                        SELECT id FROM bench_jobs
                        WHERE is_open
                        ORDER BY embedding <=> CAST(:qvec AS vector)
                        LIMIT :lim
                    """),
                    {"qvec": _vec_lit(q_vecs[0]), "lim": pool},
                ).scalar()
                hnsw_nodes, hnsw_indexes = set(), set()
                _collect_plan_info(sample_plan_hnsw[0]["Plan"], hnsw_nodes, hnsw_indexes)

                sample_plan_fts = conn.execute(
                    text("""
                        EXPLAIN (ANALYZE, FORMAT JSON)
                        SELECT id FROM bench_jobs
                        WHERE is_open AND tsv @@ plainto_tsquery('simple', :q)
                        ORDER BY ts_rank_cd(tsv, plainto_tsquery('simple', :q)) DESC, id
                        LIMIT :lim
                    """),
                    {"q": q_texts[0], "lim": pool},
                ).scalar()
                fts_nodes, fts_indexes = set(), set()
                _collect_plan_info(sample_plan_fts[0]["Plan"], fts_nodes, fts_indexes)

                lat_hnsw: list[float] = []
                lat_fts: list[float] = []
                lat_hybrid: list[float] = []
                recalls: list[float] = []

                for idx in range(args.n_queries + args.warmup):
                    qvec_str = _vec_lit(q_vecs[idx])
                    qt = q_texts[idx]

                    t0 = time.perf_counter()
                    h_ids = [int(r[0]) for r in conn.execute(q_hnsw, {"qvec": qvec_str, "lim": pool})]
                    h_ms = (time.perf_counter() - t0) * 1000.0

                    t0 = time.perf_counter()
                    f_ids = [int(r[0]) for r in conn.execute(q_fts, {"q": qt, "lim": pool})]
                    f_ms = (time.perf_counter() - t0) * 1000.0

                    t0 = time.perf_counter()
                    _ = rrf([f_ids, h_ids])[:k]
                    r_ms = (time.perf_counter() - t0) * 1000.0

                    if idx >= args.warmup:
                        lat_hnsw.append(h_ms)
                        lat_fts.append(f_ms)
                        lat_hybrid.append(h_ms + f_ms + r_ms)
                        exact_scores = open_vecs @ q_vecs[idx]
                        exact_top = {int(open_idx[i]) for i in np.argpartition(-exact_scores, k)[:k]}
                        recalls.append(len(exact_top & set(h_ids[:k])) / k)
            finally:
                trans.rollback()
    finally:
        engine.dispose()

    return {
        "mode": "postgres",
        "n_jobs": args.n_jobs,
        "n_open_jobs": int(len(open_idx)),
        "dims": dims,
        "k": k,
        "hnsw_recall_at_k": round(float(np.mean(recalls)), 4),
        "build_ms": {"insert": round(insert_ms, 2), "index_and_analyze": round(index_ms, 2)},
        "explain": {
            "hnsw_nodes": sorted(hnsw_nodes),
            "hnsw_indexes": sorted(hnsw_indexes),
            "fts_nodes": sorted(fts_nodes),
            "fts_indexes": sorted(fts_indexes),
        },
        "latency": {
            "pgvector_hnsw_pool": _latency_summary(lat_hnsw),
            "postgres_gin_fts_pool": _latency_summary(lat_fts),
            "hybrid_hnsw_fts_rrf": _latency_summary(lat_hybrid),
        },
        "note": "Ran on TEMP TABLE bench_jobs (ON COMMIT DROP + rollback); no persistent tables touched.",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["in-memory", "postgres"], default="in-memory")
    ap.add_argument("--n-jobs", type=int, default=10000)
    ap.add_argument("--n-queries", type=int, default=50)
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--dims", type=int, default=768)
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--accent-mode", choices=["preserve", "strip"], default="preserve")
    ap.add_argument("--database-url", default="")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()
    if args.n_jobs <= args.k or args.n_queries < 1:
        ap.error("--n-jobs must exceed --k and --n-queries must be >= 1")
    result = run_in_memory(args) if args.mode == "in-memory" else run_postgres(args)
    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    print(rendered)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
