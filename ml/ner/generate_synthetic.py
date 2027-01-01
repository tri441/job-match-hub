"""Generate synthetic bilingual (VI/EN) CVs labelled with BIO spans for 6 entity
types: SCHOOL, DEGREE, TIME, TITLE, COMPANY, SKILL.

Design notes (see annotation_guideline.md for the full rationale):
- 14 distinct layouts (> the 12 required) cover different line orderings and
  punctuation conventions used by real CVs (pipe-separated, parenthesised dates,
  "tai"/"at" company phrasing, bullet lists, table-like "Field: value", etc.).
- Each CV is tagged with its layout id. The train/val/test split is done by
  layout, not by CV, so no layout appears in more than one split -> no leakage
  of surface-form/template patterns between training and evaluation.
- No real personal data is used: all names of people, emails, phone numbers and
  birth dates are deliberately NEVER generated (see proposal-R13.md scope: AI 1
  must strip ngay sinh/gioi tinh/anh/lien he). The synthetic generator only
  produces the 6 in-scope entity types plus structural connector text.
- Tokenisation is whitespace-based (consistent with how the rule-based parser
  and the transformer tokenisers' word-level alignment will treat the text),
  so entity spans are exact token ranges -> safe for seqeval exact-span scoring.

Output: JSONL files, one example per CV, each example:
  {"layout": int, "lang": "vi"|"en", "tokens": [...], "ner_tags": [...]}
written to <out_dir>/{train,val,test}.jsonl, plus <out_dir>/labels.txt.
Existing dataset files are never overwritten.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

OUT_DIR = Path(__file__).parent / "data"
ENTITY_TYPES = ["SCHOOL", "DEGREE", "TIME", "TITLE", "COMPANY", "SKILL"]
LABELS = ["O"] + [f"{p}-{t}" for t in ENTITY_TYPES for p in ("B", "I")]

# ---------------------------------------------------------------------------
# Value pools (bilingual). None of these are real people/companies; they are
# generic/plausible placeholders built from common nouns, in line with the
# synthetic-only scope noted in proposal-R13.md section 4.3.2.
# ---------------------------------------------------------------------------
SCHOOLS = {
    "vi": ["Đại học Bách Khoa Hà Nội", "Đại học Công nghệ Thông tin TP.HCM", "Đại học Kinh tế Quốc dân",
           "Đại học FPT", "Đại học Khoa học Tự nhiên", "Đại học Sư phạm Kỹ thuật", "Học viện Công nghệ Bưu chính Viễn thông",
           "Đại học Tôn Đức Thắng", "Đại học Cần Thơ", "Đại học Duy Tân"],
    "en": ["National University of Singapore", "RMIT University Vietnam", "University of Melbourne",
           "Ho Chi Minh City University of Technology", "Swinburne University of Technology",
           "University of Economics Ho Chi Minh City", "Vietnam National University", "Hanoi University of Science and Technology"],
}
DEGREES = {
    "vi": ["Cử nhân Công nghệ Thông tin", "Kỹ sư Phần mềm", "Cử nhân Khoa học Máy tính", "Thạc sĩ Khoa học Máy tính",
           "Cử nhân Kinh tế", "Kỹ sư Hệ thống Thông tin", "Cử nhân Quản trị Kinh doanh"],
    "en": ["Bachelor of Science in Computer Science", "Bachelor of Engineering in Software Engineering",
           "Master of Information Technology", "Bachelor of Business Administration", "Bachelor of Information Systems"],
}
TITLES = {
    "vi": ["Lập trình viên Backend", "Kỹ sư Phần mềm", "Nhân viên Phân tích Dữ liệu", "Thực tập sinh Phát triển Web",
           "Quản trị viên Hệ thống", "Chuyên viên Kiểm thử Phần mềm", "Lập trình viên Frontend", "Kỹ sư DevOps"],
    "en": ["Backend Developer", "Software Engineer", "Data Analyst", "Web Development Intern", "QA Engineer",
           "Frontend Developer", "DevOps Engineer", "Machine Learning Engineer"],
}
COMPANIES = {
    "vi": ["Công ty TNHH Giải pháp Công nghệ Phương Nam", "Công ty Cổ phần Phần mềm Hoàng Long",
           "Công ty TNHH Dịch vụ Số Á Châu", "Công ty Cổ phần Công nghệ Việt Tiến", "Công ty TNHH Thương mại Điện tử Minh Khang"],
    "en": ["BlueWave Technology JSC", "Northstar Software Solutions", "Delta Digital Pte. Ltd.",
           "Horizon Data Systems", "GreenLeaf IT Services", "Pacific Software Labs"],
}
SKILLS_POOL = ["Python", "JavaScript", "TypeScript", "React", "FastAPI", "SQL", "PostgreSQL", "Docker", "Git",
               "Java", "Spring Boot", "Linux", "CI/CD", "Figma", "NLP", "PyTorch", "REST API", "Excel", "Power BI", "Flutter"]


def _time_range(lang: str) -> str:
    start = random.randint(2016, 2022)
    end = start + random.randint(1, 4)
    if lang == "vi":
        return random.choice([f"{start} - {end}", f"Tháng {random.randint(1,12)}/{start} - Tháng {random.randint(1,12)}/{end}",
                               f"{start} - Hiện tại"])
    return random.choice([f"{start} - {end}", f"Jan {start} - Dec {end}", f"{start} - Present"])


def _record(lang: str) -> dict:
    return {
        "school": random.choice(SCHOOLS[lang]),
        "degree": random.choice(DEGREES[lang]),
        "edu_time": _time_range(lang),
        "title": random.choice(TITLES[lang]),
        "company": random.choice(COMPANIES[lang]),
        "exp_time": _time_range(lang),
        "skills": random.sample(SKILLS_POOL, k=random.randint(4, 8)),
    }


Segment = tuple[str, str | None]  # (text, entity_type or None)


def _tok_tags(segments: list[Segment]) -> tuple[list[str], list[str]]:
    tokens: list[str] = []
    tags: list[str] = []
    for text, etype in segments:
        words = text.split()
        for i, w in enumerate(words):
            tokens.append(w)
            if etype is None:
                tags.append("O")
            else:
                tags.append(f"{'B' if i == 0 else 'I'}-{etype}")
    return tokens, tags


def _skills_line(skills: list[str], sep: str) -> list[Segment]:
    segs: list[Segment] = []
    for i, s in enumerate(skills):
        if i:
            segs.append((sep, None))
        segs.append((s, "SKILL"))
    return segs


# ---------------------------------------------------------------------------
# 14 layouts: each takes (record, lang) -> list[list[Segment]] (one list per line)
# ---------------------------------------------------------------------------
def layout_0(r, lang):  # "Field: value" table style
    edu = "Học vấn:" if lang == "vi" else "Education:"
    exp = "Kinh nghiệm:" if lang == "vi" else "Experience:"
    sk = "Kỹ năng:" if lang == "vi" else "Skills:"
    return [
        [(edu, None), (" ", None), (r["degree"], "DEGREE"), (", ", None), (r["school"], "SCHOOL"), (" (", None), (r["edu_time"], "TIME"), (")", None)],
        [(exp, None), (" ", None), (r["title"], "TITLE"), (" - ", None), (r["company"], "COMPANY"), (" (", None), (r["exp_time"], "TIME"), (")", None)],
        [(sk, None), (" ", None), *_skills_line(r["skills"], ", ")],
    ]


def layout_1(r, lang):  # bullet list, "tai"/"at" phrasing
    at = "tại" if lang == "vi" else "at"
    return [
        [("- ", None), (r["degree"], "DEGREE"), (" — ", None), (r["school"], "SCHOOL")],
        [("  ", None), (r["edu_time"], "TIME")],
        [("- ", None), (r["title"], "TITLE"), (f" {at} ", None), (r["company"], "COMPANY"), (", ", None), (r["exp_time"], "TIME")],
        [("- ", None), *_skills_line(r["skills"], " | ")],
    ]


def layout_2(r, lang):  # date first
    return [
        [(r["edu_time"], "TIME"), (": ", None), (r["degree"], "DEGREE"), (", ", None), (r["school"], "SCHOOL")],
        [(r["exp_time"], "TIME"), (": ", None), (r["title"], "TITLE"), (", ", None), (r["company"], "COMPANY")],
        [("Skill set: ", None), *_skills_line(r["skills"], ", ")],
    ]


def layout_3(r, lang):  # company first then title
    return [
        [(r["school"], "SCHOOL"), (" (", None), (r["degree"], "DEGREE"), (") ", None), (r["edu_time"], "TIME")],
        [(r["company"], "COMPANY"), (" — ", None), (r["title"], "TITLE"), (" (", None), (r["exp_time"], "TIME"), (")", None)],
        [*_skills_line(r["skills"], "; ")],
    ]


def layout_4(r, lang):  # pipe-separated single-line entries
    return [
        [(r["school"], "SCHOOL"), (" | ", None), (r["degree"], "DEGREE"), (" | ", None), (r["edu_time"], "TIME")],
        [(r["title"], "TITLE"), (" | ", None), (r["company"], "COMPANY"), (" | ", None), (r["exp_time"], "TIME")],
        [*_skills_line(r["skills"], " / ")],
    ]


def layout_5(r, lang):  # parentheses around company
    return [
        [(r["degree"], "DEGREE"), (" tại " if lang == "vi" else " at ", None), (r["school"], "SCHOOL"), (", ", None), (r["edu_time"], "TIME")],
        [(r["title"], "TITLE"), (" (", None), (r["company"], "COMPANY"), (") ", None), (r["exp_time"], "TIME")],
        [("Thành thạo: " if lang == "vi" else "Proficient in: ", None), *_skills_line(r["skills"], ", ")],
    ]


def layout_6(r, lang):  # two-column-ish, dash separated, time last
    return [
        [(r["school"], "SCHOOL"), (" - ", None), (r["degree"], "DEGREE"), (" - ", None), (r["edu_time"], "TIME")],
        [(r["company"], "COMPANY"), (" - ", None), (r["title"], "TITLE"), (" - ", None), (r["exp_time"], "TIME")],
        [*_skills_line(r["skills"], ", ")],
    ]


def layout_7(r, lang):  # narrative sentence style
    if lang == "vi":
        return [
            [("Tốt nghiệp ", None), (r["degree"], "DEGREE"), (" tại ", None), (r["school"], "SCHOOL"), (" vào ", None), (r["edu_time"], "TIME")],
            [("Từng làm ", None), (r["title"], "TITLE"), (" tại ", None), (r["company"], "COMPANY"), (" trong giai đoạn ", None), (r["exp_time"], "TIME")],
            [("Các kỹ năng chính gồm ", None), *_skills_line(r["skills"], ", ")],
        ]
    return [
        [("Graduated with a ", None), (r["degree"], "DEGREE"), (" from ", None), (r["school"], "SCHOOL"), (" in ", None), (r["edu_time"], "TIME")],
        [("Worked as ", None), (r["title"], "TITLE"), (" at ", None), (r["company"], "COMPANY"), (" during ", None), (r["exp_time"], "TIME")],
        [("Core skills include ", None), *_skills_line(r["skills"], ", ")],
    ]


def layout_8(r, lang):  # time in brackets, skills as separate bullets
    segs = [[(r["degree"], "DEGREE"), (", ", None), (r["school"], "SCHOOL"), (" [", None), (r["edu_time"], "TIME"), ("]", None)],
            [(r["title"], "TITLE"), (", ", None), (r["company"], "COMPANY"), (" [", None), (r["exp_time"], "TIME"), ("]", None)]]
    segs += [[("• ", None), (s, "SKILL")] for s in r["skills"]]
    return segs


def layout_9(r, lang):  # company/title reversed order with "voi vai tro"/"as"
    role = "với vai trò" if lang == "vi" else "as"
    return [
        [(r["school"], "SCHOOL"), (", ", None), (r["degree"], "DEGREE"), (" (", None), (r["edu_time"], "TIME"), (")", None)],
        [(r["company"], "COMPANY"), (f" {role} ", None), (r["title"], "TITLE"), (" (", None), (r["exp_time"], "TIME"), (")", None)],
        [*_skills_line(r["skills"], ", ")],
    ]


def layout_10(r, lang):  # all-caps-ish headers kept literal, comma list skills on one run
    hdr_e = "QUÁ TRÌNH HỌC TẬP" if lang == "vi" else "EDUCATION HISTORY"
    hdr_x = "QUÁ TRÌNH LÀM VIỆC" if lang == "vi" else "WORK HISTORY"
    return [
        [(hdr_e, None)],
        [(r["degree"], "DEGREE"), (" — ", None), (r["school"], "SCHOOL"), (" — ", None), (r["edu_time"], "TIME")],
        [(hdr_x, None)],
        [(r["title"], "TITLE"), (" — ", None), (r["company"], "COMPANY"), (" — ", None), (r["exp_time"], "TIME")],
        [*_skills_line(r["skills"], ", ")],
    ]


def layout_11(r, lang):  # time range split with "den"/"to"
    to = "đến" if lang == "vi" else "to"
    return [
        [(r["degree"], "DEGREE"), (", ", None), (r["school"], "SCHOOL"), (f", từ {r['edu_time']} " if lang == "vi" else f", from {r['edu_time']} ", None)],
        [(r["title"], "TITLE"), (f" {to} tại " if lang == "vi" else " at ", None), (r["company"], "COMPANY"), (", ", None), (r["exp_time"], "TIME")],
        [*_skills_line(r["skills"], " · ")],
    ]


def layout_12(r, lang):  # skills before experience, semicolon-dense
    return [
        [*_skills_line(r["skills"], "; ")],
        [(r["school"], "SCHOOL"), (": ", None), (r["degree"], "DEGREE"), (" (", None), (r["edu_time"], "TIME"), (")", None)],
        [(r["company"], "COMPANY"), (": ", None), (r["title"], "TITLE"), (" (", None), (r["exp_time"], "TIME"), (")", None)],
    ]


def layout_13(r, lang):  # minimal connectors, newline-dense single-field lines
    lines = [[(r["school"], "SCHOOL")], [(r["degree"], "DEGREE")], [(r["edu_time"], "TIME")],
             [(r["company"], "COMPANY")], [(r["title"], "TITLE")], [(r["exp_time"], "TIME")]]
    lines += [[(s, "SKILL")] for s in r["skills"]]
    return lines


LAYOUTS = [layout_0, layout_1, layout_2, layout_3, layout_4, layout_5, layout_6, layout_7,
           layout_8, layout_9, layout_10, layout_11, layout_12, layout_13]

# Split layouts (not CVs) across train/val/test so no template leaks across splits.
LAYOUT_SPLIT = {
    "train": list(range(0, 10)),   # 10 layouts
    "val": [10, 11],               # 2 layouts
    "test": [12, 13],              # 2 layouts
}


def make_example(layout_id: int) -> dict:
    lang = random.choice(["vi", "en"])
    r = _record(lang)
    lines = LAYOUTS[layout_id](r, lang)
    tokens: list[str] = []
    tags: list[str] = []
    for line in lines:
        t, g = _tok_tags(line)
        tokens += t
        tags += g
    return {"layout": layout_id, "lang": lang, "tokens": tokens, "ner_tags": tags}


def generate(total: int = 400, seed: int = 13) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    # proportion by number of layouts in each split, so each layout gets a
    # similar number of examples regardless of which split it lives in
    per_layout = max(1, total // len(LAYOUTS))
    state = random.getstate()
    random.seed(seed)
    try:
        for split, layout_ids in LAYOUT_SPLIT.items():
            for lid in layout_ids:
                for _ in range(per_layout):
                    out[split].append(make_example(lid))
        for split in out:
            random.shuffle(out[split])
    finally:
        random.setstate(state)
    return out


def _ensure_no_existing_outputs(out_dir: Path, splits: tuple[str, ...] = ("train", "val", "test")) -> None:
    existing = [
        out_dir / name
        for name in ("labels.txt", *(f"{split}.jsonl" for split in splits))
        if (out_dir / name).exists()
    ]
    if existing:
        joined = ", ".join(str(p) for p in existing)
        raise FileExistsError(
            f"Refusing to overwrite existing dataset file(s): {joined}. "
            "Choose a new output directory with --out-dir."
        )


def write(out: dict[str, list[dict]], out_dir: Path = OUT_DIR) -> None:
    _ensure_no_existing_outputs(out_dir, tuple(out.keys()))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "labels.txt").write_text("\n".join(LABELS) + "\n", encoding="utf-8")
    for split, examples in out.items():
        path = out_dir / f"{split}.jsonl"
        with path.open("w", encoding="utf-8") as f:
            for ex in examples:
                f.write(json.dumps(ex, ensure_ascii=False) + "\n")
        print(f"{split}: {len(examples)} examples -> {path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=13, help="Random seed (default: 13)")
    ap.add_argument("--total", type=int, default=400, help="Approximate total CVs across all layouts (default: 400)")
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=OUT_DIR,
        help="Output directory; must not already contain dataset JSONL/labels files",
    )
    args = ap.parse_args()

    if args.total < 1:
        ap.error("--total must be >= 1")

    try:
        _ensure_no_existing_outputs(args.out_dir, tuple(LAYOUT_SPLIT.keys()))
        data = generate(total=args.total, seed=args.seed)
        write(data, out_dir=args.out_dir)
    except FileExistsError as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1) from exc

    total = sum(len(v) for v in data.values())
    print(f"Total: {total} synthetic CVs (seed={args.seed}) across {len(LAYOUTS)} layouts "
          f"(train layouts={LAYOUT_SPLIT['train']}, val={LAYOUT_SPLIT['val']}, test={LAYOUT_SPLIT['test']})")


if __name__ == "__main__":
    main()
