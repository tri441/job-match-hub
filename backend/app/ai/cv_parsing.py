"""Rule-based AI 1 baseline: text extraction, redaction, section splitting, skill normalisation."""
import re
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

import docx
import yaml

from .ocr import read_pdf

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
EMAIL_LIKE = re.compile(r"[\w.+-]+\s*[@©]\s*[\w-]+(?:\s*\.\s*\w+)+|\bwww\s*\.|https?\s*:\s*/\s*/")
PHONE_LIKE = re.compile(r"(?:\+?84|0)(?:[ .\-]?\d){9,10}")
DATE_ONLY = re.compile(r"\s*\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*(?:19|20)\d{2}\s*")
OCR_DIGITS = str.maketrans("OoIl", "0011")


def is_personal(line: str) -> bool:
    """Personal-data line, tolerant of OCR slips: lost accents, split e-mails, O/0 and l/1 mix-ups."""
    return bool(PERSONAL.search(line) or FOLDED_LABEL.search(_fold(line)) or EMAIL_LIKE.search(line)
                or PHONE_LIKE.search(line.translate(OCR_DIGITS)) or DATE_ONLY.fullmatch(line))


def redact_text(text: str) -> str:
    """Drop personal-data lines from every text source (text layer, DOCX, OCR) before anything else sees it."""
    return "\n".join(line for line in text.split("\n") if not is_personal(line))


def extract_text(path: Path) -> str:
    if path.suffix == ".pdf":
        text = read_pdf(path)
    else:
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > 20_000_000:
                raise ValueError("unreadable")
        document = docx.Document(str(path))
        lines = [p.text for p in document.paragraphs]
        lines += [c.text for t in document.tables for r in t.rows for c in r.cells]
        text = "\n".join(lines)
    return redact_text(unicodedata.normalize("NFC", text))


def parse(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {"education": [], "skills": [], "experience": []}
    current = None
    for raw in text.splitlines():
        line = raw.strip(" \t•-–*●▪")
        heading = next((k for k, p in HEADINGS.items() if re.fullmatch(p, line.rstrip(" :"), re.I)), None)
        if heading:
            current = heading
        elif line and current in found and not PERSONAL.search(line):
            found[current].append(line)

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

    from .ner import enrich  # local import: keeps cv_parsing import-light when ner/transformers aren't needed
    return enrich(found, text)
