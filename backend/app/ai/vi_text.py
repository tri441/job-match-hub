"""Plausibility of Vietnamese syllables: used to compare OCR readings, never to correct text.

A reading is wrong when an accent lands on an impossible syllable ("họcc", "hòc"). Accents that were
dropped altogether cannot be detected here; that would need a word list with a verified licence."""
import re
import unicodedata

TONES = {"\u0300", "\u0301", "\u0303", "\u0309", "\u0323"}  # grave, acute, tilde, hook above, dot below
SPECIFIC = re.compile("[ăâêôơưđ]")
ONSET = r"(?:ngh|ng|nh|ch|gh|gi|kh|ph|qu|th|tr|[bcdđghklmnpqrstvx])?"
SYLLABLE = re.compile(rf"({ONSET})([aăâeêioôơuưy]{{1,3}})(ng|nh|ch|c|m|n|p|t)?")
SOFT = "eêiy"


def _split(token: str) -> tuple[str, str | None] | None:
    """Return (base syllable, tone mark) or None when more than one tone mark is present."""
    tones = [c for c in unicodedata.normalize("NFD", token) if c in TONES]
    if len(tones) > 1:
        return None
    base = "".join(c for c in unicodedata.normalize("NFD", token) if c not in TONES)
    return unicodedata.normalize("NFC", base), tones[0] if tones else None


def is_valid_syllable(token: str) -> bool:
    parts = _split(token.lower())
    if not parts:
        return False
    base, tone = parts
    match = SYLLABLE.fullmatch(base)
    if not match:
        return False
    onset, nucleus, coda = match.group(1) or "", match.group(2), match.group(3) or ""
    if onset == "qu" and nucleus[0] == "u":
        return False
    first = nucleus[0]
    if (onset == "k" and first not in SOFT) or (onset in ("gh", "ngh") and first not in "eêi"):
        return False
    if (onset == "c" and first in SOFT) or (onset == "g" and first in "eêy") or (onset == "ng" and first in "eêiy"):
        return False
    if coda in ("ch", "nh") and nucleus[-1] not in "aêiy":
        return False
    if coda in ("c", "ch", "p", "t") and tone not in (None, "\u0301", "\u0323"):
        return False
    return True


def diacritic_counts(text: str) -> tuple[int, int]:
    """(valid, invalid) among words that carry Vietnamese-specific letters or tone marks."""
    valid = invalid = 0
    for token in re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", text)):
        decomposed = unicodedata.normalize("NFD", token.lower())
        if not (SPECIFIC.search(unicodedata.normalize("NFC", token.lower())) or TONES & set(decomposed)):
            continue
        if is_valid_syllable(token):
            valid += 1
        else:
            invalid += 1
    return valid, invalid
