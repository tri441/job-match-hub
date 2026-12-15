import logging
from pathlib import Path
from types import SimpleNamespace

import pypdfium2
import pytesseract
import pytest
from PIL import Image
from sqlalchemy import delete, select

from app import worker
from app.ai import matching, ocr
from app.ai.cv_parsing import extract_text, parse
from app.ai.vi_text import diacritic_counts, is_valid_syllable
from app.core import ROOT, Session, load_ocr_config, settings
from app.models import CvUpload, User

SAMPLES = Path(__file__).parents[1] / "samples"  # all synthetic: fake people, fake companies
LONG = "Đại học Mẫu, Cử nhân Công nghệ thông tin, kỹ năng Python"  # at least 30 useful characters
CFG = {"min_page_chars": 30, "max_pages": 10, "timeout_seconds": 60, "total_budget_seconds": 540,
       "dpis": [200, 300], "languages": "vie+eng", "max_side_pixels": 3500}


@pytest.fixture
def fake_ocr(monkeypatch):
    """Replace rendering and Tesseract; `reads` maps dpi to (text, confidence); `calls` records dpi and timeout."""
    state = SimpleNamespace(calls=[], reads={200: (LONG, 0.9), 300: (LONG, 0.9)}, cfg=dict(CFG))
    monkeypatch.setattr(ocr, "config", lambda: state.cfg)
    monkeypatch.setattr(ocr, "_render", lambda page, dpi, side: SimpleNamespace(dpi=dpi))

    def recognise(image, languages, timeout):
        state.calls.append((image.dpi, timeout))
        result = state.reads[image.dpi]
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(ocr, "_recognise", recognise)
    return state


def test_only_pages_without_text_layer_are_read(fake_ocr, monkeypatch):
    for layer, expected_calls in [("a" * 29, 2), ("a" * 30, 0)]:  # boundary of the useful-character threshold
        fake_ocr.calls.clear()
        monkeypatch.setattr(ocr, "page_layers", lambda path, layer=layer: ["Học vấn " + "y" * 50, layer])
        text = ocr.read_pdf(SAMPLES / "cv-mixed.pdf")
        assert len(fake_ocr.calls) == expected_calls
        assert text.startswith("Học vấn") and (("Python" in text) == bool(expected_calls))


def test_both_resolutions_are_tried_and_the_better_accents_win(fake_ocr, monkeypatch):
    monkeypatch.setattr(ocr, "page_layers", lambda path: ["short"])
    wrong = "Đạii họcc Mẫu, Cử nhân Công nghệ thôngg tin, kỹ năngg Python"
    fake_ocr.reads = {200: (wrong, 0.95), 300: (LONG, 0.80)}
    assert "Đại học" in ocr.read_pdf(SAMPLES / "cv-scan-vi.pdf") and [c[0] for c in fake_ocr.calls] == [200, 300]
    fake_ocr.reads = {200: (LONG, 0.80), 300: (wrong, 0.95)}
    assert "Đại học" in ocr.read_pdf(SAMPLES / "cv-scan-vi.pdf")
    fake_ocr.reads = {200: ("Python and SQL developer at Sample Co", 0.80), 300: ("Python and SQL developer at Sample Co", 0.80)}
    best = max(ocr.readings(None, CFG, ocr._now() + 100, 1), key=lambda r: r.key)
    assert best.dpi == 200  # equal quality: the faster resolution


def test_timeouts_and_budget(fake_ocr, monkeypatch):
    monkeypatch.setattr(ocr, "page_layers", lambda path: ["short"])
    fake_ocr.reads[200] = ocr.OcrTimeout("slow")
    with pytest.raises(ocr.OcrTimeout):
        ocr.read_pdf(SAMPLES / "cv-scan-vi.pdf")
    fake_ocr.reads[200] = (LONG, 0.9)
    fake_ocr.calls.clear()
    fake_ocr.cfg = CFG | {"total_budget_seconds": 0}
    with pytest.raises(ocr.OcrTimeout):  # budget gone before the first call: nothing is read
        ocr.read_pdf(SAMPLES / "cv-scan-vi.pdf")
    assert not fake_ocr.calls


def test_tesseract_timeout_and_missing_tesseract_map_to_codes(monkeypatch):
    def slow(*args, **kwargs):
        raise RuntimeError("Tesseract process timeout")

    def missing(*args, **kwargs):
        raise pytesseract.TesseractNotFoundError()

    for failure, error in [(slow, ocr.OcrTimeout), (missing, ocr.OcrUnavailable)]:
        monkeypatch.setattr(pytesseract, "image_to_data", failure)
        with pytest.raises(error):
            ocr.read_pdf(SAMPLES / "cv-scan-vi.pdf")


def test_pdf_over_the_page_limit_is_rejected(tmp_path):
    pdf = pypdfium2.PdfDocument.new()
    for _ in range(11):
        pdf.new_page(595, 842)
    target = tmp_path / "long.pdf"
    pdf.save(target)
    with pytest.raises(ocr.TooManyPages):
        extract_text(target)


def test_real_tesseract_on_synthetic_scans():
    text = extract_text(SAMPLES / "cv-mixed.pdf")  # page 1: text layer, page 2: image only
    assert "Python, FastAPI" in text and "Lập trình viên backend" in text and "Docker" in text
    assert not any(word in text for word in ("mau@", "example.com"))
    result = parse(extract_text(SAMPLES / "cv-scan-vi-noisy.pdf"))
    assert {"Python", "Docker"} <= set(result["skills"])  # degraded synthetic scan: skills survive


def test_no_cv_text_is_logged(caplog):
    caplog.set_level(logging.DEBUG)
    extract_text(SAMPLES / "cv-mixed.pdf")
    assert "ocr page=2" in caplog.text
    assert not any(word in caplog.text for word in ("Python", "Mẫu", "Docker", "FastAPI", "Công ty"))


@pytest.mark.parametrize("error,code", [(ocr.OcrUnavailable("x"), "ocr_unavailable"), (ocr.OcrTimeout("x"), "ocr_timeout"),
                                        (ocr.TooManyPages("x"), "too_many_pages"), (ValueError("SECRET CV TEXT"), "unreadable")])
def test_worker_stores_the_error_code_without_logging_text(monkeypatch, caplog, error, code):
    def fail(path):
        raise error

    monkeypatch.setattr(worker, "extract_text", fail)
    with Session.begin() as db:
        user_id = db.scalar(select(User.id).where(User.email == "candidate@example.com"))
        db.execute(delete(CvUpload).where(CvUpload.user_id == user_id))
        db.add(CvUpload(user_id=user_id, path="x.pdf", status="pending"))
    try:
        worker.parse_cv(user_id, "x.pdf")
        with Session() as db:
            row = db.get(CvUpload, user_id)
            assert (row.status, row.error, row.draft) == ("failed", code, None)
        assert "SECRET" not in caplog.text
    finally:
        with Session.begin() as db:
            db.execute(delete(CvUpload).where(CvUpload.user_id == user_id))


def test_syllable_check():
    assert all(is_valid_syllable(w) for w in "Đại học Việt nghiệp thông tin Nguyễn phần mềm khoa quả bắc kỹ năng gì giường kế yêu".split())
    assert not any(is_valid_syllable(w) for w in ["họcc", "hòc", "nghiệpp", "thôngg", "kạ", "bắcc", "ngẻ", "cẻ"])
    assert diacritic_counts("Python và Docker") == (1, 0) and diacritic_counts("Python and Docker") == (0, 0)


def test_shipped_config_is_valid_and_bad_config_is_refused(tmp_path):
    assert load_ocr_config()["dpis"] == [200, 300]
    original = (ROOT / "backend/config/ocr.yaml").read_text()
    for broken in [original.replace("[200, 300]", "[]"), original.replace("540", "9999"), original.replace("vie+eng", "vie eng"),
                   original.replace("timeout_seconds: 60 ", "timeout_seconds: 600"), original.replace("max_pages: 10", "max_pages: yes")]:
        path = tmp_path / "bad.yaml"
        path.write_text(broken)
        with pytest.raises(ValueError):
            load_ocr_config(path)


def test_blank_experience_scores_zero_for_employers():
    job = SimpleNamespace(skills=["SQL"], min_years=2, location="", salary_million_vnd=0)
    result = matching.score({"skills": ["SQL"]}, job, 0.9, keys=("skills", "semantic", "experience"), blank_experience_is_zero=True)
    assert result["parts"][2]["points"] == 0 and result["total"] < 100
