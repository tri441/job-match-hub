"""Writes the SYNTHETIC OCR sample CVs into backend/samples (fake people, fake companies).
Needs reportlab (pip install reportlab) and a Unicode TrueType font (--font, default tries DejaVu / Arial Unicode)."""
import argparse
import io
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]
PAGE1 = ["Ứng viên Mẫu", "Email: mau@example.com", "Học vấn", "Đại học Mẫu, Cử nhân Công nghệ thông tin, 2018-2022",
         "Kỹ năng", "Python, FastAPI, PostgreSQL, Docker"]
PAGE2 = ["Kinh nghiệm làm việc", "Lập trình viên backend, Công ty Mẫu, 2022-2025", "Xây dựng REST API bằng Python và Git",
         "Vận hành hệ thống bằng Docker trên Linux"]


def page_image(lines: list[str], font_path: str, dpi: int = 200, degrade: bool = False) -> Image.Image:
    rng = random.Random(7)
    image = Image.new("L", (int(8.27 * dpi), int(11.69 * dpi)), 245)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(font_path, int(34 * dpi / 200))
    for i, line in enumerate(lines):
        draw.text((int(150 * dpi / 200), int((170 + 80 * i) * dpi / 200)), line, fill=35, font=font)
    if degrade:  # low resolution, blur, weak contrast, speckle and a slight tilt
        image = image.resize((image.width * 3 // 4, image.height * 3 // 4)).filter(ImageFilter.GaussianBlur(1.0))
        image = image.point(lambda v: 90 + v * 0.55)
        for _ in range(4000):
            image.putpixel((rng.randrange(image.width), rng.randrange(image.height)), rng.randrange(60, 200))
        image = image.rotate(1.2, fillcolor=200, resample=Image.BICUBIC)
    return image


def main() -> None:
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    parser = argparse.ArgumentParser()
    parser.add_argument("--font", default=next((f for f in FONTS if Path(f).exists()), None))
    parser.add_argument("--out", type=Path, default=Path(__file__).parents[2] / "backend" / "samples")
    args = parser.parse_args()
    pdfmetrics.registerFont(TTFont("U", args.font))
    page_image(PAGE1 + PAGE2, args.font, degrade=True).save(args.out / "cv-scan-vi-noisy.pdf", "PDF", resolution=150)
    pdf = canvas.Canvas(str(args.out / "cv-mixed.pdf"))  # page 1 has a text layer, page 2 is an image
    pdf.setFont("U", 12)
    for i, line in enumerate(PAGE1):
        pdf.drawString(60, 780 - 18 * i, line)
    pdf.showPage()
    buffer = io.BytesIO()
    page_image(PAGE2, args.font).save(buffer, "PNG")
    buffer.seek(0)
    pdf.drawImage(ImageReader(buffer), 0, 0, width=595.27, height=841.89)
    pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    main()
