"""Rule-based AI 1 baseline: text extraction, redaction, section splitting, skill normalisation."""
import re
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

import docx
import yaml

from .ocr import IMAGE_SUFFIXES, read_image_with_meta, read_pdf_with_meta

HEADINGS = {
    "education": r"học vấn|trình độ học vấn|education",
    "skills": r"kỹ năng|kĩ năng|(technical )?skills",
    "experience": r"kinh nghiệm( làm việc)?|(work )?experience",
    "other": r"mục tiêu( nghề nghiệp)?|objective|summary|thông tin (cá nhân|liên hệ)|personal (information|details)|contact|"
             r"sở thích|hobbies|interests|người tham chiếu|references|dự án|projects|chứng chỉ|certificates?|ngoại ngữ|languages",
}
PERSONAL = re.compile(
    r"ngày sinh|năm sinh|giới tính|hôn nhân|date of birth|\bdob\b|gender|marital|địa chỉ|address|"
    r"điện thoại|phone|e-?mail|\S+@\S+|(?:\+84|\b0)(?:[ .\-]?\d){9}\b|https?://", re.I)


@lru_cache
def skill_dictionary() -> dict[str, str]:
    data = yaml.safe_load((Path(__file__).parents[2] / "config/skills.yaml").read_text(encoding="utf-8"))
    return {alias.lower(): name for name, aliases in data.items() for alias in [name, *aliases]}


def _fold(text: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return plain.replace("đ", "d")


FOLDED_LABEL = re.compile(
    r"^[\s\W]*(ngay sinh|nam sinh|gioi tinh|hon nhan|tinh trang hon nhan|dia chi|so dien thoai|dien thoai|sdt|di dong|"
    r"date of birth|dob|birthday|gender|sex|marital status|address|phone|mobile|tel|e-?mail|facebook|linkedin|zalo|skype|"
    r"cccd|cmnd|passport|quoc tich|nationality|ton giao|religion)\b|\b(ngay sinh|gioi tinh|dia chi|dien thoai|date of birth)\s*:")
# Anchored strictly to line start plus ':' or spaced '-/–' separator so labels like
# "Tên dự án:", "Tên công ty:", "Tên trường:", "Project name:", and "Name-based" survive.
NAME_LABEL = re.compile(
    r"^[\s•\-–*●▪|]*(?:ho\s+(?:va\s+)?ten|ten\s+ung\s+vien|full[\s\-]?name|candidate\s+name|applicant\s+name|name)"
    r"(?:\s*[:：]|\s*[-–]\s+|\s+[-–])")
EMAIL_LIKE = re.compile(r"[\w.+-]+\s*[@©]\s*[\w-]+(?:\s*\.\s*\w+)+|\bwww\s*\.|https?\s*:\s*/\s*/")
PHONE_LIKE = re.compile(r"(?:\+?84|0)(?:[ .\-]?\d){9,10}")
DATE_ONLY = re.compile(r"\s*\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*(?:19|20)\d{2}\s*")
OCR_DIGITS = str.maketrans("OoIl", "0011")


def is_personal(line: str) -> bool:
    """Personal-data line, tolerant of OCR slips: lost accents, split e-mails, O/0 and l/1 mix-ups."""
    folded = _fold(line)
    return bool(
        PERSONAL.search(line)
        or FOLDED_LABEL.search(folded)
        or NAME_LABEL.search(folded)
        or EMAIL_LIKE.search(line)
        or PHONE_LIKE.search(line.translate(OCR_DIGITS))
        or DATE_ONLY.fullmatch(line)
    )


def redact_text(text: str) -> str:
    """Drop personal-data lines from every text source (text layer, DOCX, OCR, image) before anything else sees it."""
    return "\n".join(line for line in text.split("\n") if not is_personal(line))


def extract_text_with_meta(path: Path) -> tuple[str, float | None]:
    """Return (redacted_text, ocr_confidence_or_None). None means native PDF text layer or DOCX."""
    suffix = path.suffix.lower().lstrip(".")
    if suffix == "pdf":
        text, ocr_conf = read_pdf_with_meta(path)
    elif suffix in IMAGE_SUFFIXES:
        text, ocr_conf = read_image_with_meta(path)
    elif suffix == "docx":
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > 20_000_000:
                raise ValueError("unreadable")
        document = docx.Document(str(path))
        lines = [p.text for p in document.paragraphs]
        lines += [c.text for t in document.tables for r in t.rows for c in r.cells]
        text, ocr_conf = "\n".join(lines), None
    else:
        raise ValueError("unreadable")
    return redact_text(unicodedata.normalize("NFC", text)), ocr_conf


def extract_text(path: Path) -> str:
    return extract_text_with_meta(path)[0]


def _confidence_level(score: float) -> str:
    if score >= 0.80:
        return "high"
    if score >= 0.55:
        return "medium"
    return "low"


def _field_confidence(
    enriched: dict[str, list[str]],
    heading_counts: dict[str, int],
    spans: list,
    known: dict[str, str],
    ocr_confidence: float | None,
) -> dict[str, str]:
    spans_by_field = {
        "education": [s for s in spans if s.entity_type in ("SCHOOL", "DEGREE")],
        "experience": [s for s in spans if s.entity_type in ("TITLE", "COMPANY")],
        "skills": [s for s in spans if s.entity_type == "SKILL"],
    }
    levels: dict[str, str] = {}
    for field in ("education", "skills", "experience"):
        items = enriched.get(field, [])
        if not items:
            levels[field] = "low"
            continue
        if field == "skills":
            known_hits = sum(1 for item in items if item.lower() in known)
            known_ratio = known_hits / len(items)
            if known_ratio >= 0.5:
                base = 0.85 if heading_counts[field] > 0 else 0.80
            else:
                base = 0.65
        elif heading_counts[field] > 0:
            base = 0.85
        else:
            field_spans = spans_by_field[field]
            tr_scores = [s.confidence for s in field_spans if s.source == "transformer"]
            if tr_scores:
                base = sum(tr_scores) / len(tr_scores)
            elif field_spans:
                base = 0.65
            else:
                base = 0.50
        if ocr_confidence is not None:
            base = min(base, ocr_confidence)
        levels[field] = _confidence_level(base)
    return levels


def parse_with_confidence(
    text: str,
    ocr_confidence: float | None = None,
) -> tuple[dict[str, list[str]], dict[str, str]]:
    """Extract structured sections plus coarse per-field confidence ('high'/'medium'/'low')."""
    found: dict[str, list[str]] = {"education": [], "skills": [], "experience": []}
    current = None
    for raw in text.splitlines():
        line = raw.strip(" \t•-–*●▪")
        heading = next((k for k, p in HEADINGS.items() if re.fullmatch(p, line.rstrip(" :"), re.I)), None)
        if heading:
            current = heading
        elif line and current in found and not is_personal(line):
            found[current].append(line)

    heading_counts = {k: len(found[k]) for k in found}

    known = skill_dictionary()
    skills: list[str] = []
    for line in found["skills"]:
        for item in re.split(r"[,;|•]", line.split(":", 1)[-1]):
            item = item.strip(" .")
            if item:
                skills.append(known.get(item.lower(), item))
    body = "\n".join(found["experience"]).lower()
    skills += [name for alias, name in known.items() if re.search(rf"(?<![\w.]){re.escape(alias)}(?!\w)", body)]
    found["skills"] = list(dict.fromkeys(skills))

    from .ner import ENTITY_TYPES, enrich, extract_entity_spans
    spans = extract_entity_spans(text)
    entities: dict[str, list[str]] = {t: [] for t in ENTITY_TYPES}
    for span in spans:
        entities[span.entity_type].append(span.text)
    enriched = enrich(found, text, entities=entities)
    confidence = _field_confidence(enriched, heading_counts, spans, known, ocr_confidence)
    return enriched, confidence


def parse(text: str) -> dict[str, list[str]]:
    return parse_with_confidence(text)[0]
