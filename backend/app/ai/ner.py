"""Entity-level Hybrid NER pipeline for AI 1 (Packages 6b / P1b).

Extracts 6 entity types — SCHOOL, DEGREE, TIME, TITLE, COMPANY, SKILL — from CV text.

Two back-ends:
- **Transformer** (XLM-R or PhoBERT weights under ``backend/models/ner/``).
- **Rule-based** (regex + ``backend/config/skills.yaml``).

When trained weights are present on disk, ``tag_tokens()`` merges both backends
per entity type using ``backend/config/ner.yaml`` (primary/fallback routing,
confidence threshold, overlap resolution, and deduplication). Whenever the model
directory is empty or inference fails, the pipeline automatically falls back to
rule-based for all 6 entity types so macOS dev installs and CI stay reliable.

Public API remains backward compatible with ``cv_parsing.parse()``: ``enrich()``
is additive only, and personal-information lines are skipped before tagging as
defence in depth on top of ``cv_parsing.redact_text()``.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from .cv_parsing import is_personal, skill_dictionary

ENTITY_TYPES = ["SCHOOL", "DEGREE", "TIME", "TITLE", "COMPANY", "SKILL"]
_ENTITY_ORDER = {etype: idx for idx, etype in enumerate(ENTITY_TYPES)}
MODEL_DIR = Path(__file__).parents[2] / "models" / "ner"
CONFIG_PATH = Path(__file__).parents[2] / "config" / "ner.yaml"

_VALID_BACKENDS = {"transformer", "rule_based"}
_VALID_FALLBACKS = {"transformer", "rule_based", "none"}
_VALID_STRATEGIES = {
    "primary_then_length_then_confidence",
    "primary_then_confidence_then_length",
}

_DEFAULT_CONFIG: dict = {
    "version": 1,
    "min_confidence": 0.50,
    "merge": {
        "conflict_strategy": "primary_then_length_then_confidence",
        "deduplicate_same_span": True,
    },
    "entities": {
        "SCHOOL": {"primary": "transformer", "fallback": "rule_based"},
        "DEGREE": {"primary": "transformer", "fallback": "rule_based"},
        "TIME": {"primary": "rule_based", "fallback": "transformer"},
        "TITLE": {"primary": "transformer", "fallback": "rule_based"},
        "COMPANY": {"primary": "transformer", "fallback": "rule_based"},
        "SKILL": {"primary": "rule_based", "fallback": "none"},
    },
}


@dataclass(frozen=True)
class EntitySpan:
    start_tok: int
    end_tok: int
    entity_type: str
    source: str
    confidence: float
    text: str


# ---------------------------------------------------------------------------
# Hybrid configuration loader
# ---------------------------------------------------------------------------
@lru_cache
def _load_config_cached(path_str: str) -> dict:
    cfg = copy.deepcopy(_DEFAULT_CONFIG)
    path = Path(path_str)
    if not path.exists():
        return cfg

    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        return cfg

    if "version" in raw:
        cfg["version"] = int(raw["version"])
    if "min_confidence" in raw:
        cfg["min_confidence"] = float(raw["min_confidence"])

    raw_merge = raw.get("merge")
    if isinstance(raw_merge, dict):
        strategy = raw_merge.get("conflict_strategy")
        if strategy in _VALID_STRATEGIES:
            cfg["merge"]["conflict_strategy"] = strategy
        if "deduplicate_same_span" in raw_merge:
            cfg["merge"]["deduplicate_same_span"] = bool(raw_merge["deduplicate_same_span"])

    raw_entities = raw.get("entities")
    if isinstance(raw_entities, dict):
        for etype in ENTITY_TYPES:
            entry = raw_entities.get(etype)
            if not isinstance(entry, dict):
                continue
            primary = entry.get("primary")
            fallback = entry.get("fallback")
            if primary in _VALID_BACKENDS:
                cfg["entities"][etype]["primary"] = primary
            if fallback in _VALID_FALLBACKS:
                cfg["entities"][etype]["fallback"] = fallback
            if "min_confidence" in entry and entry["min_confidence"] is not None:
                cfg["entities"][etype]["min_confidence"] = float(entry["min_confidence"])

    return cfg


def load_config(path: Path | None = None) -> dict:
    target = path if path is not None else CONFIG_PATH
    return copy.deepcopy(_load_config_cached(str(target)))


# ---------------------------------------------------------------------------
# Rule-based fallback (also the "Rule-based" baseline compared in evaluate_ner.py)
# ---------------------------------------------------------------------------
_DEGREE_RE = re.compile(
    r"(?:Cử nhân|Kỹ sư|Thạc sĩ|Tiến sĩ)[A-Za-zÀ-ỹ ]*|"
    r"Bachelor(?:'s)? (?:degree|of [A-Za-z ]+)|Master(?:'s)? (?:degree|of [A-Za-z ]+)", re.U)
_SCHOOL_RE = re.compile(
    r"(?:Trường Đại học|Đại học|Học viện)\s+[A-ZÀ-Ỹ][\w.À-ỹ]*(?:\s+(?!\d{1,2}/\d{4})[A-ZÀ-Ỹ0-9][\w.À-ỹ]*)*|"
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


def spans_to_tags(num_tokens: int, spans: list[EntitySpan]) -> list[str]:
    tags = ["O"] * num_tokens
    for span in spans:
        start = max(0, span.start_tok)
        end = min(num_tokens, span.end_tok)
        if start >= end or span.entity_type not in _ENTITY_ORDER:
            continue
        tags[start] = f"B-{span.entity_type}"
        for i in range(start + 1, end):
            tags[i] = f"I-{span.entity_type}"
    return tags


def rule_based_candidate_spans(tokens: list[str]) -> list[EntitySpan]:
    if not tokens:
        return []
    text = " ".join(tokens)
    offsets = _token_offsets(tokens)
    occupied = bytearray(len(text))
    raw_spans: list[tuple[int, int, str]] = []
    for etype, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            s, e = m.start(), m.end()
            if any(occupied[s:e]):
                continue
            raw_spans.append((s, e, etype))
            occupied[s:e] = b"\x01" * (e - s)
    for m in _skill_regex().finditer(text):
        s, e = m.start(), m.end()
        if any(occupied[s:e]):
            continue
        raw_spans.append((s, e, "SKILL"))
        occupied[s:e] = b"\x01" * (e - s)

    spans: list[EntitySpan] = []
    for s, e, etype in raw_spans:
        idxs = [i for i, (ts, te) in enumerate(offsets) if ts < e and te > s]
        if not idxs:
            continue
        spans.append(
            EntitySpan(
                start_tok=idxs[0],
                end_tok=idxs[-1] + 1,
                entity_type=etype,
                source="rule_based",
                confidence=1.0,
                text=" ".join(tokens[idxs[0]: idxs[-1] + 1]),
            )
        )
    return spans


def rule_based_tag_tokens(tokens: list[str]) -> list[str]:
    """Span-level rule-based tagger. Returns BIO tags aligned 1:1 with ``tokens``."""
    if not tokens:
        return []
    return spans_to_tags(len(tokens), rule_based_candidate_spans(tokens))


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


def model_candidate_spans(
    tokens: list[str],
    groups: list[dict] | None = None,
) -> list[EntitySpan] | None:
    """Returns candidate spans with confidence from the trained transformer, or None
    if inference could not run (missing weights, missing `transformers`, or error)."""
    if not tokens:
        return []
    if groups is None:
        try:
            pipe = _hf_pipeline()
            groups = pipe(" ".join(tokens))
        except Exception:
            return None

    offsets = _token_offsets(tokens)
    spans: list[EntitySpan] = []
    for g in groups:
        etype = str(g.get("entity_group", "")).split("-")[-1]
        if etype not in _ENTITY_ORDER:
            continue
        start_c = g.get("start")
        end_c = g.get("end")
        if start_c is None or end_c is None:
            continue
        idxs = [i for i, (ts, te) in enumerate(offsets) if ts < end_c and te > start_c]
        if not idxs:
            continue
        # Fail closed when a pipeline entry omits confidence score.
        score = float(g["score"]) if "score" in g and g["score"] is not None else 0.0
        spans.append(
            EntitySpan(
                start_tok=idxs[0],
                end_tok=idxs[-1] + 1,
                entity_type=etype,
                source="transformer",
                confidence=score,
                text=" ".join(tokens[idxs[0]: idxs[-1] + 1]),
            )
        )
    return spans


def model_tag_tokens(tokens: list[str]) -> list[str] | None:
    """Returns raw BIO tags from the trained transformer, or None on failure."""
    spans = model_candidate_spans(tokens)
    if spans is None:
        return None
    return spans_to_tags(len(tokens), spans)


# ---------------------------------------------------------------------------
# Hybrid merge, conflict resolution & deduplication
# ---------------------------------------------------------------------------
def merge_spans(
    tokens: list[str],
    rule_spans: list[EntitySpan],
    model_spans: list[EntitySpan],
    config: dict | None = None,
) -> list[EntitySpan]:
    if not tokens:
        return []
    cfg = load_config() if config is None else config
    global_min_conf = float(cfg.get("min_confidence", 0.50))
    merge_cfg = cfg.get("merge", {})
    strategy = merge_cfg.get("conflict_strategy", "primary_then_length_then_confidence")
    dedup_same = bool(merge_cfg.get("deduplicate_same_span", True))
    entities_cfg = cfg.get("entities", _DEFAULT_CONFIG["entities"])

    eligible: list[tuple[int, EntitySpan]] = []
    for span in (*model_spans, *rule_spans):
        if span.entity_type not in _ENTITY_ORDER:
            continue
        if span.start_tok < 0 or span.end_tok > len(tokens) or span.start_tok >= span.end_tok:
            continue
        rule = entities_cfg.get(span.entity_type, _DEFAULT_CONFIG["entities"][span.entity_type])
        primary = rule.get("primary")
        fallback = rule.get("fallback", "none")

        if span.source == primary:
            tier = 0
        elif fallback != "none" and span.source == fallback:
            tier = 1
        else:
            continue

        if span.source == "transformer":
            threshold = float(rule.get("min_confidence", global_min_conf))
            if span.confidence < threshold:
                continue

        eligible.append((tier, span))

    if strategy == "primary_then_confidence_then_length":
        eligible.sort(
            key=lambda item: (
                item[0],
                -item[1].confidence,
                -(item[1].end_tok - item[1].start_tok),
                item[1].start_tok,
                _ENTITY_ORDER[item[1].entity_type],
            )
        )
    else:
        eligible.sort(
            key=lambda item: (
                item[0],
                -(item[1].end_tok - item[1].start_tok),
                -item[1].confidence,
                item[1].start_tok,
                _ENTITY_ORDER[item[1].entity_type],
            )
        )

    accepted: list[EntitySpan] = []
    seen_exact: set[tuple[int, int, str]] = set()
    occupied = [False] * len(tokens)
    for _, span in eligible:
        key = (span.start_tok, span.end_tok, span.entity_type)
        if dedup_same and key in seen_exact:
            continue
        if any(occupied[i] for i in range(span.start_tok, span.end_tok)):
            continue
        accepted.append(span)
        seen_exact.add(key)
        for i in range(span.start_tok, span.end_tok):
            occupied[i] = True

    accepted.sort(key=lambda s: (s.start_tok, s.end_tok))
    return accepted


def hybrid_tag_spans(tokens: list[str], config: dict | None = None) -> list[EntitySpan]:
    """Run hybrid entity-level routing when a model is available, else rule-based."""
    if not tokens:
        return []
    rb_spans = rule_based_candidate_spans(tokens)
    if not model_available():
        return rb_spans
    tr_spans = model_candidate_spans(tokens)
    if tr_spans is None:
        return rb_spans
    return merge_spans(tokens, rb_spans, tr_spans, config=config)


def tag_tokens(tokens: list[str]) -> list[str]:
    """The method actually used at inference time: hybrid transformer + rule-based
    per ``backend/config/ner.yaml`` when weights exist, else rule-based fallback."""
    return spans_to_tags(len(tokens), hybrid_tag_spans(tokens))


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


def extract_entity_spans(text: str) -> list[EntitySpan]:
    """Extract deduplicated spans with source and confidence metadata (ready for
    field-level confidence reporting in P2). Personal-information lines are skipped
    before tagging as defence in depth on top of cv_parsing's own redaction."""
    spans: list[EntitySpan] = []
    seen: set[tuple[str, str]] = set()
    for raw in text.splitlines():
        line = raw.strip(" \t•-–*●▪")
        if not line or is_personal(line):
            continue
        tokens = line.split()
        for span in hybrid_tag_spans(tokens):
            cleaned = _clean_span(span.text)
            if not cleaned:
                continue
            key = (span.entity_type, cleaned)
            if key in seen:
                continue
            seen.add(key)
            spans.append(
                EntitySpan(
                    start_tok=span.start_tok,
                    end_tok=span.end_tok,
                    entity_type=span.entity_type,
                    source=span.source,
                    confidence=span.confidence,
                    text=cleaned,
                )
            )
    return spans


def extract_entities(text: str) -> dict[str, list[str]]:
    """Entity extraction over free text (used by `enrich`)."""
    result: dict[str, list[str]] = {t: [] for t in ENTITY_TYPES}
    for span in extract_entity_spans(text):
        result[span.entity_type].append(span.text)
    return result


def enrich(found: dict[str, list[str]], text: str, entities: dict[str, list[str]] | None = None) -> dict[str, list[str]]:
    """Augment the heading-based section parse (`cv_parsing.parse`) with NER
    entities. Additive only: never removes or rewrites what the existing parser
    found, it only appends values not already present (as a substring match)."""
    entities = extract_entities(text) if entities is None else entities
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
