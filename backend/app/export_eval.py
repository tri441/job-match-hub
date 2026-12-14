"""Appendix C export for AI 4: top-5 suggestions for 20 seed vacancies, to be judged by hand.

python -m app.export_eval            (add --force to overwrite an existing file and its judgements)
"""
import csv
import sys

from sqlalchemy import select

from .core import ROOT, Session, settings
from .models import Job, User
from .services.similar import LIMIT, similar_jobs


def safe(value: str) -> str:
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value  # spreadsheet formulas


def main() -> None:
    target = ROOT / "eval" / "ai4_similar.csv"
    if target.exists() and "--force" not in sys.argv:
        sys.exit(f"{target} exists; use --force to overwrite it (judgements would be lost)")
    rows, short = [], 0
    with Session() as db:
        seeds = db.scalars(select(Job).join(User, User.id == Job.employer_id)
                           .where(User.email == "employer@example.com").order_by(Job.id).limit(20)).all()
        for seed in seeds:
            found = similar_jobs(db, seed.id)
            short += len(found) < LIMIT
            rows += [[seed.id, safe(seed.title), rank, j["id"], safe(j["title"]), safe(j["company"]),
                      round(j["cosine"], 4), settings.embedding_model, ""] for rank, j in enumerate(found, 1)]
    target.parent.mkdir(exist_ok=True)
    with target.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["seed_id", "seed_title", "rank", "job_id", "title", "company", "cosine", "model", "relevant (1/0)"])
        writer.writerows(rows)
    print(f"{len(seeds)} seed vacancies, {len(rows)} rows -> {target}")
    if len(seeds) < 20 or short:
        print(f"WARNING: expected 20 seeds with {LIMIT} suggestions each; run python -m app.embed_missing")


if __name__ == "__main__":
    main()
