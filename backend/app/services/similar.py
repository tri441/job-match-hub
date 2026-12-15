"""AI 4: nearest open postings by cosine similarity of job embeddings."""
from sqlalchemy import text

from ..core import settings

LIMIT = 5
QUERY = text("""SELECT j.id, j.title, j.company, j.location, j.salary_million_vnd AS salary,
       1 - (o.embedding <=> b.embedding) AS cosine
    FROM job_embeddings b
    JOIN job_embeddings o ON o.model = b.model AND o.job_id <> b.job_id
    JOIN jobs j ON j.id = o.job_id
    JOIN users u ON u.id = j.employer_id
    WHERE b.job_id = :id AND b.model = :model
      AND j.status = 'open' AND NOT j.hidden AND u.employer_verified AND NOT u.locked
      AND (j.deadline IS NULL OR j.deadline >= current_date)
    ORDER BY o.embedding <=> b.embedding, j.id LIMIT :limit""")


def has_embedding(db, job_id: int) -> bool:
    query = text("SELECT 1 FROM job_embeddings WHERE job_id = :id AND model = :model")
    return db.execute(query, {"id": job_id, "model": settings.embedding_model}).first() is not None


def similar_jobs(db, job_id: int) -> list[dict]:
    rows = db.execute(QUERY, {"id": job_id, "model": settings.embedding_model, "limit": LIMIT})
    return [dict(row) for row in rows.mappings()]
