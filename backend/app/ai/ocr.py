"""OCR fallback for PDFs without a text layer (Tesseract, Vietnamese and English)."""
from pathlib import Path

import pypdfium2
import pytesseract

MAX_PAGES = 10
MAX_SIDE = 3500  # pixels; bounds memory for oversized pages


class OcrUnavailable(RuntimeError):
    """Tesseract or one of its language packs is missing."""


def ocr_pdf(path: Path) -> str:
    pdf = pypdfium2.PdfDocument(path)
    try:
        texts = []
        for index in range(min(len(pdf), MAX_PAGES)):
            page = pdf[index]
            scale = min(300 / 72, MAX_SIDE / max(page.get_size()))
            image = page.render(scale=scale).to_pil()
            try:
                texts.append(pytesseract.image_to_string(image, lang="vie+eng", timeout=60))
            except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError) as error:
                raise OcrUnavailable(str(error)) from error
        return "\n".join(texts)
    finally:
        pdf.close()
