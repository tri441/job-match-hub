"""Appendix C exports, to be judged by hand: AI 4 (20 seed vacancies) and AI 5 (10 profile-vacancy pairs).

python -m app.export_eval            (add --force to overwrite an existing file and its judgements)
"""
import csv
import sys

from sqlalchemy import select

from .ai.matching import skill_gap
from .core import ROOT, Session, settings
from .models import Job, User
from .services.similar import LIMIT, similar_jobs


def safe(value: str) -> str:
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value  # spreadsheet formulas


def write(name: str, header: list[str], rows: list[list]) -> None:
    target = ROOT / "eval" / name
    if target.exists() and "--force" not in sys.argv:
        print(f"Kept existing {target} (use --force to overwrite; judgements would be lost)")
        return
    target.parent.mkdir(exist_ok=True)
    with target.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"Wrote {target}")


# Synthetic skill lists for the ten AI 5 pairs, in the order of the first ten role titles.
PROFILES = [["ReactJS", "css3", "Git"], ["Python", "postgres"], ["Java", "SQL", "Docker"], ["Linux", "docker"],
            ["Microsoft Excel", "SQL"], ["Python", "xử lý ngôn ngữ tự nhiên"], ["SQL", "Selenium", "Excel"],
            ["Flutter", "restful api"], ["figma"], ["UML", "Excel"]]


def export_skill_gap() -> None:
    with Session() as db:
        jobs = db.scalars(select(Job).join(User, User.id == Job.employer_id)
                          .where(User.email == "employer@example.com").order_by(Job.id).limit(len(PROFILES))).all()
    rows = [[n, "; ".join(mine), job.id, safe(job.title), "; ".join(job.skills), "; ".join(skill_gap(mine, job.skills)[1]), "", ""]
            for n, (mine, job) in enumerate(zip(PROFILES, jobs), 1)]
    write("ai5_skill_gap.csv", ["pair", "profile_skills", "job_id", "title", "required", "system_missing", "manual_missing", "agree (1/0)"], rows)
    print(f"AI 5: {len(rows)} pairs")


def main() -> None:
    rows, short = [], 0
    with Session() as db:
        seeds = db.scalars(select(Job).join(User, User.id == Job.employer_id)
                           .where(User.email == "employer@example.com").order_by(Job.id).limit(20)).all()
        for seed in seeds:
            found = similar_jobs(db, seed.id)
            short += len(found) < LIMIT
            rows += [[seed.id, safe(seed.title), rank, j["id"], safe(j["title"]), safe(j["company"]),
                      round(j["cosine"], 4), settings.embedding_model, ""] for rank, j in enumerate(found, 1)]
    write("ai4_similar.csv", ["seed_id", "seed_title", "rank", "job_id", "title", "company", "cosine", "model", "relevant (1/0)"], rows)
    print(f"AI 4: {len(seeds)} seed vacancies, {len(rows)} rows")
    if len(seeds) < 20 or short:
        print(f"WARNING: expected 20 seeds with {LIMIT} suggestions each; run python -m app.embed_missing")


if __name__ == "__main__":
    main()
    export_skill_gap()
