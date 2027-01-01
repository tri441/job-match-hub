"""OCR fallback for scanned CV pages and uploaded CV images (Tesseract, Vietnamese and English).

Only PDF pages whose text layer is too short are read via OCR; JPG/JPEG/PNG images go straight
through EXIF normalization, bounded decoding and Tesseract. Nothing is cut silently and no CV text
is logged: log lines carry page numbers/variants, resolutions, counts and durations only."""
import argparse
import io
import logging
import sys
import time
import unicodedata
import warnings
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
import pypdfium2
import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError
from pytesseract import Output

from ..core import load_ocr_config
from .vi_text import diacritic_counts

log = logging.getLogger("app.ocr")
for _name in ("pdfminer", "pdfplumber", "PIL", "pytesseract"):
    logging.getLogger(_name).setLevel(logging.WARNING)
_now = time.monotonic

IMAGE_SUFFIXES = {"jpg", "jpeg", "png"}
_EXPECTED_FORMATS = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG"}
MAX_IMAGE_PIXELS = 40_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


class OcrError(RuntimeError):
    code = "unreadable"


class OcrUnavailable(OcrError):
    """Tesseract or one of its language packs is missing."""
    code = "ocr_unavailable"


class OcrTimeout(OcrError):
    code = "ocr_timeout"


class TooManyPages(OcrError):
    code = "too_many_pages"


@dataclass
class Reading:
    dpi: int
    text: str
    confidence: float
    valid: int
    invalid: int

    @property
    def key(self) -> tuple:
        return (self.valid - self.invalid, self.confidence, -self.dpi)


def config() -> dict:
    return load_ocr_config()


def useful_chars(text: str) -> int:
    return sum(c.isalnum() for c in text)


def detect_image_format(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return None


def validate_image_bytes(content: bytes, suffix: str) -> bool:
    """Validate extension, magic bytes, image header and pixel bound before storing an upload."""
    ext = suffix.lower().lstrip(".")
    expected = _EXPECTED_FORMATS.get(ext)
    detected = detect_image_format(content)
    if not expected or detected != expected.lower():
        return False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as im:
                if im.format != expected:
                    return False
                w, h = im.size
                if w <= 0 or h <= 0 or w * h > MAX_IMAGE_PIXELS:
                    return False
                im.verify()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
    ):
        return False
    return True


def _prepare_image(image: Image.Image, max_side: int) -> Image.Image:
    transposed = ImageOps.exif_transpose(image)
    if transposed.mode in ("RGBA", "LA") or (transposed.mode == "P" and "transparency" in transposed.info):
        rgba = transposed.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, (255, 255, 255))
        canvas.paste(rgba, mask=rgba.split()[-1])
        prepared = canvas
    elif transposed.mode != "RGB":
        prepared = transposed.convert("RGB")
    else:
        prepared = transposed.copy()
    if max(prepared.size) > max_side:
        prepared.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return prepared


def _open_checked_image(path: Path, max_side: int) -> Image.Image:
    ext = path.suffix.lower().lstrip(".")
    expected = _EXPECTED_FORMATS.get(ext)
    if not expected:
        raise OcrError("unsupported image suffix")
    try:
        with path.open("rb") as fh:
            head = fh.read(12)
        if detect_image_format(head) != expected.lower():
            raise OcrError("image magic bytes mismatch")
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as im:
                if im.format != expected:
                    raise OcrError("image format mismatch")
                w, h = im.size
                if w <= 0 or h <= 0 or w * h > MAX_IMAGE_PIXELS:
                    raise OcrError("image exceeds pixel limit")
                im.load()
                return _prepare_image(im, max_side)
    except OcrError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
    ):
        raise OcrError("unreadable image") from None


def _image_variants(image: Image.Image) -> list[tuple[str, Image.Image]]:
    gray = ImageOps.autocontrast(image.convert("L"), cutoff=1)
    return [("rgb", image), ("gray_autocontrast", gray)]


def page_layers(path: Path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        limit = config()["max_pages"]
        if len(pdf.pages) > limit:
            raise TooManyPages(f"{len(pdf.pages)} pages")
        return [page.extract_text() or "" for page in pdf.pages]


def _render(page, dpi: int, max_side: int):
    scale = min(dpi / 72, max_side / max(page.get_size()))
    return page.render(scale=scale).to_pil()


def _recognise(image, languages: str, timeout: float) -> tuple[str, float]:
    try:
        data = pytesseract.image_to_data(image, lang=languages, output_type=Output.DICT, timeout=timeout)
    except RuntimeError as error:
        if "timeout" in str(error).lower():
            raise OcrTimeout("tesseract call timed out") from None
        raise
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError):
        raise OcrUnavailable("tesseract or language data missing") from None
    lines: dict[tuple, list[str]] = {}
    confidences = []
    for word, conf, *place in zip(data["text"], data["conf"], data["block_num"], data["par_num"], data["line_num"]):
        if word.strip():
            lines.setdefault(tuple(place), []).append(word)
            if float(conf) >= 0:
                confidences.append(float(conf) / 100)
    text = "\n".join(" ".join(words) for words in lines.values())
    return unicodedata.normalize("NFC", text), sum(confidences) / len(confidences) if confidences else 0.0


def readings(page, cfg: dict, deadline: float, number: int) -> list[Reading]:
    found = []
    for dpi in cfg["dpis"]:
        remaining = deadline - _now()
        if remaining <= 0:
            raise OcrTimeout("total OCR budget used")
        started = _now()
        text, confidence = _recognise(
            _render(page, dpi, cfg["max_side_pixels"]),
            cfg["languages"],
            min(cfg["timeout_seconds"], remaining),
        )
        valid, invalid = diacritic_counts(text)
        found.append(Reading(dpi, text, confidence, valid, invalid))
        log.info(
            "ocr page=%d dpi=%d seconds=%.1f chars=%d accented_valid=%d accented_invalid=%d confidence=%.2f",
            number, dpi, _now() - started, useful_chars(text), valid, invalid, confidence,
        )
    return found


def read_pdf_with_meta(path: Path) -> tuple[str, float | None]:
    """Text layer where a page has one, OCR for the other pages, plus conservative OCR confidence."""
    cfg = config()
    pages = page_layers(path)
    scans = [i for i, layer in enumerate(pages) if useful_chars(layer) < cfg["min_page_chars"]]
    ocr_confs: list[float] = []
    if scans:
        deadline = _now() + cfg["total_budget_seconds"]
        pdf = pypdfium2.PdfDocument(path)
        try:
            for index in scans:
                best = max(readings(pdf[index], cfg, deadline, index + 1), key=lambda r: r.key)
                pages[index] = best.text if useful_chars(best.text) >= cfg["min_page_chars"] else ""
                ocr_confs.append(best.confidence)
                log.info("ocr page=%d chosen_dpi=%d", index + 1, best.dpi)
        finally:
            pdf.close()
    return "\n".join(pages), (min(ocr_confs) if ocr_confs else None)


def read_pdf(path: Path) -> str:
    """Text layer where a page has one, OCR for the other pages, in page order."""
    return read_pdf_with_meta(path)[0]


def read_image_with_meta(path: Path) -> tuple[str, float]:
    """Validate, EXIF-transpose and OCR a JPG/JPEG/PNG image, returning (text, confidence)."""
    cfg = config()
    prepared = _open_checked_image(path, cfg["max_side_pixels"])
    deadline = _now() + cfg["total_budget_seconds"]
    found: list[Reading] = []
    for variant, image in _image_variants(prepared):
        remaining = deadline - _now()
        if remaining <= 0:
            raise OcrTimeout("total OCR budget used")
        started = _now()
        text, confidence = _recognise(image, cfg["languages"], min(cfg["timeout_seconds"], remaining))
        valid, invalid = diacritic_counts(text)
        found.append(Reading(0, text, confidence, valid, invalid))
        log.info(
            "ocr image variant=%s seconds=%.1f chars=%d accented_valid=%d accented_invalid=%d confidence=%.2f",
            variant, _now() - started, useful_chars(text), valid, invalid, confidence,
        )
    best = max(found, key=lambda r: r.key)
    log.info("ocr image chosen_chars=%d chosen_confidence=%.2f", useful_chars(best.text), best.confidence)
    return (best.text if useful_chars(best.text) >= cfg["min_page_chars"] else ""), best.confidence


def read_image(path: Path) -> str:
    return read_image_with_meta(path)[0]


def check() -> int:
    """Environment check for developers. Prints no CV content."""
    cfg = config()
    print("config:", cfg)
    try:
        print("tesseract:", pytesseract.get_tesseract_version())
        installed = set(pytesseract.get_languages())
    except pytesseract.TesseractNotFoundError:
        print("tesseract not found: brew install tesseract tesseract-lang")
        return 1
    missing = set(cfg["languages"].split("+")) - installed
    print("languages available:", ", ".join(sorted(installed)))
    if missing:
        print("missing language data:", ", ".join(sorted(missing)), "(brew install tesseract-lang)")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OCR environment check")
    parser.add_argument("--check", action="store_true", required=True)
    parser.parse_args()
    sys.exit(check())
