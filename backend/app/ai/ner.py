"""NER pipeline for AI 1 (Package 6b).

Extracts 6 entity types — SCHOOL, DEGREE, TIME, TITLE, COMPANY, SKILL — from CV text.

Two back-ends, chosen automatically:
- **Transformer** (PhoBERT or XLM-R, whichever was trained and copied into
  ``backend/models/ner/`` — see ``ml/ner/train_ner.ipynb``). Used only if the weight
  files are actually present on disk.
- **Rule-based fallback** (regex + the existing ``skills.yaml`` dictionary). Used
  automatically whenever the model directory is empty, e.g. on a fresh macOS ARM64
  dev machine or in GitHub Actions CI, where no multi-hundred-MB model weights are
  checked in. This is the same tagger used as the "Rule-based" baseline in
  ``ml/ner/evaluate_ner.py``, so the F1 numbers reported there describe exactly what
  runs here when no model is available.

Nothing in this module changes the CV-confirmation screen or the public API: it only
feeds extra candidate values into ``cv_parsing.parse`` via ``enrich`` (additive only —
see docstring there). Personal-information lines are still dropped before tagging,
on top of the redaction cv_parsing already does.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .cv_parsing import PERSONAL, skill_dictionary

ENTITY_TYPES = ["SCHOOL", "DEGREE", "TIME", "TITLE", "COMPANY", "SKILL"]
MODEL_DIR = Path(__file__).parents[2] / "models" / "ner"

# ---------------------------------------------------------------------------
# Rule-based fallback (also the "Rule-based" baseline compared in evaluate_ner.py)
# ---------------------------------------------------------------------------
_DEGREE_RE = re.compile(
    r"(?:Cử nhân|Kỹ sư|Thạc sĩ|Tiến sĩ)[A-Za-zÀ-ỹ ]*|"
    r"Bachelor(?:'s)? (?:degree|of [A-Za-z ]+)|Master(?:'s)? (?:degree|of [A-Za-z ]+)", re.U)
_SCHOOL_RE = re.compile(
    r"(?:Trường Đại học|Đại học|Học viện)\s+[A-ZÀ-Ỹ][\w.À-ỹ]*(?:\s+[A-ZÀ-Ỹ0-9][\w.À-ỹ]*)*|"
    r"(?:[A-Z][\w.]*\s+){0,4}University(?:\s+of\s+[A-Z][\w]*(?:\s+[A-Z][\w]*)*)?|"
    r"(?:[A-Z][\w.]*\s+){0,4}College")
_TIME_RE = re.compile(
    r"(?:Tháng\s*\d{1,2}/\d{4}|\d{4})\s*(?:[-–~]|đến|to)\s*"
    r"(?:Tháng\s*\d{1,2}/\d{4}|\d{4}|Hiện tại|Present)|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s*\d{4}\s*[-–]\s*"
    r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s*\d{4}|Present)", re.I)
_COMPANY_RE = re.compile(
    r"Công ty(?:\s+(?:Cổ phần|TNHH))?[A-Za-zÀ-ỹ0-9 .&]*|"
    r"[A-Z][\w&.]*(?:\s+[A-Z][\w&.]*)*\s+(?:JSC|Pte\.?\s*Ltd\.?|Ltd\.?|Inc\.?|Corp\.?|"
    r"Solutions|Systems|Technology|Technologies|Labs|Services)")
_TITLE_RE = re.compile(
    r"(?:Lập trình viên|Nhân viên|Thực tập sinh|Quản trị viên|Chuyên viên)[A-Za-zÀ-ỹ ]*|"
    r"(?:Backend|Frontend|Full[- ]?[Ss]tack|Software|DevOps|QA|Machine Learning|Data) "
    r"(?:Developer|Engineer|Analyst)|\w+ Intern", re.I)
_PATTERNS = [("TIME", _TIME_RE), ("DEGREE", _DEGREE_RE), ("SCHOOL", _SCHOOL_RE),
             ("COMPANY", _COMPANY_RE), ("TITLE", _TITLE_RE)]


@lru_cache
def _skill_regex() -> re.Pattern:
    aliases = sorted(skill_dictionary().keys(), key=len, reverse=True)
    body = "|".join(re.escape(a) for a in aliases)
    return re.compile(rf"(?<![\w.])(?:{body})(?!\w)", re.I)


def _token_offsets(tokens: list[str]) -> list[tuple[int, int]]:
    offsets, pos = [], 0
    for tok in tokens:
        offsets.append((pos, pos + len(tok)))
        pos += len(tok) + 1
    return offsets


def rule_based_tag_tokens(tokens: list[str]) -> list[str]:
    """Span-level rule-based tagger. Returns BIO tags aligned 1:1 with ``tokens``."""
    if not tokens:
        return []
    text = " ".join(tokens)
    offsets = _token_offsets(tokens)
    occupied = bytearray(len(text))
    spans: list[tuple[int, int, str]] = []
    for etype, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            s, e = m.start(), m.end()
            if any(occupied[s:e]):
                continue
            spans.append((s, e, etype))
            occupied[s:e] = b"\x01" * (e - s)
    for m in _skill_regex().finditer(text):
        s, e = m.start(), m.end()
        if any(occupied[s:e]):
            continue
        spans.append((s, e, "SKILL"))
        occupied[s:e] = b"\x01" * (e - s)

    tags = ["O"] * len(tokens)
    for s, e, etype in spans:
        first = True
        for i, (ts, te) in enumerate(offsets):
            if ts < e and te > s:
                tags[i] = f"{'B' if first else 'I'}-{etype}"
                first = False
    return tags


# ---------------------------------------------------------------------------
# Transformer back-end (only loaded if weight files exist — heavy import deferred)
# ---------------------------------------------------------------------------
@lru_cache
def model_available() -> bool:
    if not (MODEL_DIR / "config.json").exists():
        return False
    return (MODEL_DIR / "pytorch_model.bin").exists() or any(MODEL_DIR.glob("*.safetensors"))


@lru_cache
def _hf_pipeline():
    from transformers import AutoModelForTokenClassification, AutoTokenizer, pipeline
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
    model = AutoModelForTokenClassification.from_pretrained(MODEL_DIR)
    return pipeline("token-classification", model=model, tokenizer=tokenizer, aggregation_strategy="simple")


def model_tag_tokens(tokens: list[str]) -> list[str] | None:
    """Returns BIO tags from the trained transformer, or None if it could not run
    (missing weights, missing `transformers` package, or any load/inference error) —
    callers must then use ``rule_based_tag_tokens`` instead."""
    if not tokens:
        return []
    try:
        pipe = _hf_pipeline()
        groups = pipe(" ".join(tokens))
    except Exception:
        return None
    offsets = _token_offsets(tokens)
    tags = ["O"] * len(tokens)
    for g in groups:
        etype = g["entity_group"].split("-")[-1]
        if etype not in ENTITY_TYPES:
            continue
        first = True
        for i, (ts, te) in enumerate(offsets):
            if ts < g["end"] and te > g["start"]:
                tags[i] = f"{'B' if first else 'I'}-{etype}"
                first = False
    return tags


def tag_tokens(tokens: list[str]) -> list[str]:
    """The method actually used at inference time: transformer if available, else
    the rule-based fallback — automatic, no configuration needed."""
    if model_available():
        tags = model_tag_tokens(tokens)
        if tags is not None:
            return tags
    return rule_based_tag_tokens(tokens)


_EDGE_PUNCT = " \t\n,.;:|•()[]\"'“”«»"


def _clean_span(value: str) -> str:
    """Strips punctuation a token-granularity tag can pick up at the edges (e.g. the
    trailing comma of "Python," in a comma-separated skills line), without touching
    punctuation inside the span (e.g. "C.")."""
    return value.strip(_EDGE_PUNCT)


def tags_to_entities(tokens: list[str], tags: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {t: [] for t in ENTITY_TYPES}
    cur: str | None = None
    buf: list[str] = []

    def flush() -> None:
        if cur and buf:
            value = _clean_span(" ".join(buf))
            if value:
                out[cur].append(value)

    for tok, tag in zip(tokens, tags):
        etype = tag[2:] if tag != "O" else None
        if tag.startswith("B-") or (etype != cur):
            flush()
            cur, buf = (etype, [tok]) if etype else (None, [])
        else:
            buf.append(tok)
    flush()
    return out


def extract_entities(text: str) -> dict[str, list[str]]:
    """Entity extraction over free text (used by `enrich`). Personal-information
    lines are skipped before tagging (defence in depth on top of cv_parsing's own
    redaction, including when a trained model is used)."""
    result: dict[str, list[str]] = {t: [] for t in ENTITY_TYPES}
    for raw in text.splitlines():
        line = raw.strip(" \t•-–*●▪")
        if not line or PERSONAL.search(line):
            continue
        tokens = line.split()
        tags = tag_tokens(tokens)
        for etype, values in tags_to_entities(tokens, tags).items():
            result[etype].extend(values)
    for etype in result:
        result[etype] = list(dict.fromkeys(result[etype]))  # de-dup, preserve order
    return result


def enrich(found: dict[str, list[str]], text: str) -> dict[str, list[str]]:
    """Augment the heading-based section parse (`cv_parsing.parse`) with NER
    entities. Additive only: never removes or rewrites what the existing parser
    found, it only appends values not already present (as a substring match), so
    output is unchanged on CVs/layouts where NER finds nothing new — e.g. on a
    machine with no trained weights, the rule-based tagger mostly rediscovers the
    same values the heading-based parser already captured."""
    entities = extract_entities(text)
    known = skill_dictionary()

    skills = list(found.get("skills", []))
    for raw in entities["SKILL"]:
        name = known.get(raw.strip().lower(), raw.strip())
        if name and name not in skills:
            skills.append(name)

    education = list(found.get("education", []))
    existing_edu = " | ".join(education).lower()
    for value in [*entities["SCHOOL"], *entities["DEGREE"]]:
        if value.lower() not in existing_edu:
            education.append(value)
            existing_edu += " | " + value.lower()

    experience = list(found.get("experience", []))
    existing_exp = " | ".join(experience).lower()
    for value in [*entities["TITLE"], *entities["COMPANY"]]:
        if value.lower() not in existing_exp:
            experience.append(value)
            existing_exp += " | " + value.lower()

    return {**found, "skills": skills, "education": education, "experience": experience}
