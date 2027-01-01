"""Appendix C exports, to be judged by hand: AI 4 (20 seed vacancies) and AI 5 (10 profile-vacancy pairs).

python -m app.export_eval            (add --force to overwrite an existing file and its judgements)
"""
import csv
import sys
from types import SimpleNamespace

from sqlalchemy import select

from .ai import explain
from .core import ROOT, Session, settings
from .models import Job, User
from .services.similar import LIMIT, similar_with_meta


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
    rows = []
    with Session() as db:
        jobs = db.scalars(select(Job).join(User, User.id == Job.employer_id)
                          .where(User.email == "employer@example.com").order_by(Job.id).limit(len(PROFILES))).all()
        for n, (mine, job) in enumerate(zip(PROFILES, jobs), 1):
            job_view = SimpleNamespace(
                skills=job.skills,
                min_years=job.min_years,
                location=job.location,
                salary_million_vnd=job.salary_million_vnd,
            )
            diag = explain.explain_score({"skills": mine}, job_view, cosine=None)
            related = diag["related_skills"]
            direct_names = [m["skill"] for m in diag["direct_matches"]]
            alias_names = [f"{m['skill']}<-{m['profile_skill']}" for m in diag["alias_matches"]]
            learn_next = [e["skill"] for e in related["learn_next"]]
            already_have = [e["skill"] for e in related["already_have"]]
            what_if_all_delta = diag["what_if_all"]["delta"] if diag["what_if_all"] else 0
            rows.append([
                n,
                safe("; ".join(mine)),
                job.id,
                safe(job.title),
                safe("; ".join(job.skills)),
                safe("; ".join(direct_names)),
                safe("; ".join(alias_names)),
                safe("; ".join(diag["missing"])),
                safe("; ".join(learn_next)),
                safe("; ".join(already_have)),
                what_if_all_delta,
                "",
                "",
            ])
    write(
        "ai5_skill_gap.csv",
        [
            "pair", "profile_skills", "job_id", "title", "required",
            "direct_matched", "alias_matched", "system_missing",
            "related_learn_next", "related_already_have", "what_if_all_delta",
            "manual_missing", "agree (1/0)",
        ],
        rows,
    )
    print(f"AI 5: {len(rows)} pairs")


def main() -> None:
    rows, short = [], 0
    with Session() as db:
        seeds = db.scalars(select(Job).join(User, User.id == Job.employer_id)
                           .where(User.email == "employer@example.com").order_by(Job.id).limit(20)).all()
        for seed in seeds:
            meta = similar_with_meta(db, seed.id)
            found = meta["jobs"]
            div = meta["diversity"]
            short += len(found) < LIMIT
            for rank, j in enumerate(found, 1):
                cosine_cell = "" if j["cosine"] is None else round(j["cosine"], 4)
                rows.append([
                    seed.id,
                    safe(seed.title),
                    meta["mode"],
                    rank,
                    j["id"],
                    safe(j["title"]),
                    safe(j["company"]),
                    cosine_cell,
                    round(j["skill_overlap"], 4),
                    safe("; ".join(j["shared_skills"])),
                    int(bool(j["same_location"])),
                    int(bool(j["same_company"])),
                    round(j["mmr_score"], 4),
                    safe("; ".join(j["reasons"])),
                    div["unique_companies"],
                    "" if div["avg_pairwise_similarity"] is None else div["avg_pairwise_similarity"],
                    settings.embedding_model,
                    "",
                ])
    write(
        "ai4_similar.csv",
        [
            "seed_id", "seed_title", "mode", "rank", "job_id", "title", "company",
            "cosine", "skill_overlap", "shared_skills", "same_location", "same_company",
            "mmr_score", "reasons", "unique_companies_in_top", "avg_pairwise_similarity",
            "model", "relevant (1/0)",
        ],
        rows,
    )
    print(f"AI 4: {len(seeds)} seed vacancies, {len(rows)} rows")
    if len(seeds) < 20 or short:
        print(f"WARNING: expected 20 seeds with {LIMIT} suggestions each; run python -m app.embed_missing")


if __name__ == "__main__":
    main()
    export_skill_gap()
