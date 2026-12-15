from pathlib import Path
from types import SimpleNamespace

import pdfplumber
import pytesseract
import pytest

from app.ai import matching
from app.ai.cv_parsing import extract_text, parse
from app.ai.ocr import OcrUnavailable, ocr_pdf

SAMPLES = Path(__file__).parents[1] / "samples"


@pytest.mark.parametrize("name,skills,school", [("cv-scan-vi.pdf", {"Python", "FastAPI", "PostgreSQL", "Docker"}, "Đại học"),
                                                ("cv-scan-en.pdf", {"React", "TypeScript", "CSS", "Figma"}, "University")])
def test_scanned_cv_is_read_and_redacted(name, skills, school):
    with pdfplumber.open(SAMPLES / name) as pdf:
        assert not (pdf.pages[0].extract_text() or "").strip()  # really image only
    result = parse(extract_text(SAMPLES / name))
    assert skills <= set(result["skills"]) and school in " ".join(result["education"]) and result["experience"]
    assert not any(word in str(result) for word in ("2000", "0900", "@"))


def test_missing_tesseract_is_reported(monkeypatch):
    def missing(*args, **kwargs):
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "image_to_string", missing)
    with pytest.raises(OcrUnavailable):
        ocr_pdf(SAMPLES / "cv-scan-vi.pdf")


def test_blank_experience_scores_zero_for_employers():
    job = SimpleNamespace(skills=["SQL"], min_years=2, location="", salary_million_vnd=0)
    keys = ("skills", "semantic", "experience")
    result = matching.score({"skills": ["SQL"]}, job, 0.9, keys=keys, blank_experience_is_zero=True)
    experience = result["parts"][2]
    assert experience["points"] == 0 and experience["max"] > 0 and result["total"] < 100
