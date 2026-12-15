"""SYNTHETIC OCR bench: does reading at both resolutions and keeping the better one help?

Pages are rendered from made-up text with seeded degradations, so the numbers describe this generator only.
They are NOT OCR accuracy on real CVs and must not be reported as such.

    cd backend && python ../ml/ocr/bench.py [--samples 12] [--font PATH]
"""
import argparse
import csv
import difflib
import io
import random
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "backend"))
sys.path.insert(0, str(Path(__file__).parent))
import pypdfium2  # noqa: E402
from PIL import ImageFilter  # noqa: E402

from app.ai import ocr  # noqa: E402
from make_samples import FONTS, PAGE1, PAGE2, page_image  # noqa: E402

ACCENTED = lambda text: [c for c in unicodedata.normalize("NFC", text) if unicodedata.normalize("NFD", c)[1:] or c in "đĐ"]
squash = lambda text: " ".join(unicodedata.normalize("NFC", text).split())


def degrade(image, rng: random.Random, level: int):
    scale = (1.0, 0.75, 0.6, 0.5)[level]
    image = image.resize((int(image.width * scale), int(image.height * scale))).filter(ImageFilter.GaussianBlur(0.4 * level))
    for _ in range(1500 * level):
        image.putpixel((rng.randrange(image.width), rng.randrange(image.height)), rng.randrange(40, 220))
    return image.rotate(rng.uniform(-1.5, 1.5) * (level > 0), fillcolor=240)


def score(truth: str, found: str) -> tuple[float, float]:
    truth, found = squash(truth), squash(found)
    matcher = difflib.SequenceMatcher(None, truth, found, autojunk=False)
    kept = sum(len(truth[block.a:block.a + block.size]) and sum(ch in ACCENTED(truth[block.a:block.a + block.size]) for ch in truth[block.a:block.a + block.size]) for block in matcher.get_matching_blocks())
    return matcher.ratio(), kept / max(1, len(ACCENTED(truth)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=12)
    parser.add_argument("--font", default=next((f for f in FONTS if Path(f).exists()), None))
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "bench_synthetic.csv")
    args = parser.parse_args()
    cfg, rng, rows = ocr.config(), random.Random(11), []
    truth = "\n".join(PAGE1[2:] + PAGE2)
    for n in range(args.samples):
        level = n % 4
        image = degrade(page_image(PAGE1[2:] + PAGE2, args.font), rng, level)
        buffer = io.BytesIO()
        image.save(buffer, "PDF", resolution=200)
        pdf = pypdfium2.PdfDocument(buffer.getvalue())
        found = ocr.readings(pdf[0], cfg, ocr._now() + 600, 1)
        best = max(found, key=lambda r: r.key)
        for name, reading in [*((f"{r.dpi} dpi", r) for r in found), ("auto", best)]:
            similarity, accents = score(truth, reading.text)
            rows.append({"sample": n, "degradation": level, "setting": name, "chosen_dpi": reading.dpi,
                         "similarity": round(similarity, 3), "accent_retention": round(accents, 3)})
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print("SYNTHETIC data, not real CV accuracy\nsetting      similarity  accent_retention")
    for setting in dict.fromkeys(r["setting"] for r in rows):
        chosen = [r for r in rows if r["setting"] == setting]
        print(f"{setting:<12} {sum(r['similarity'] for r in chosen) / len(chosen):.3f}       {sum(r['accent_retention'] for r in chosen) / len(chosen):.3f}")
    print("rows:", args.out)


if __name__ == "__main__":
    main()
