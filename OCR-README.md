# OCR fallback for scanned CV pages

All sample files in `backend/samples/` and the numbers from `ml/ocr/bench.py` are **synthetic** (fake people, fake
companies, generated text). They show that the pipeline works; they are **not** OCR accuracy on real CVs and must not
be quoted as such.

## How it works
1. ClamAV scans the upload (unchanged, before the file is stored).
2. Each PDF page keeps its text layer when it has at least `min_page_chars` letters and digits; other pages are OCR'd
   with Tesseract `vie+eng` at every resolution in `dpis` (200 and 300). The reading with the most correctly accented
   Vietnamese words wins; ties go to Tesseract's confidence, then to the lower resolution.
3. Text from every source goes through `redact_text` (personal-data lines, tolerant of OCR slips), then rule-based
   parsing/NER, then the draft waits for the candidate's confirmation.
4. Log lines hold page numbers, resolutions, counts and durations, never CV text or Tesseract messages.

Limits and thresholds live in `backend/config/ocr.yaml` and are validated at start-up.

| Error code | When | UI |
|---|---|---|
| `ocr_unavailable` | Tesseract or `vie` data missing | bilingual message, type details manually |
| `ocr_timeout` | one call over 60 s, or the 540 s budget is used up | same |
| `too_many_pages` | PDF longer than 10 pages (never cut) | same |
| `no_text` | no readable text anywhere | same |

One failing scan page fails the whole file; there is no partial draft.

## Limits
- The accent check finds impossible syllables ("họcc", "hòc"); it cannot see accents that were dropped altogether.
- A text layer with 30 or more letters on a scanned page (for example a long watermark) suppresses OCR for that page.
- No deskew, no rotation detection, no handling of phone photos or two-column layouts; quality on real CVs is not measured.
- Two readings per scan page: expect tens of seconds per page on a laptop. Tesseract writes a temporary image file
  while it runs and removes it afterwards.
- `redact_text` keeps the old `PERSONAL` rules and adds accent-insensitive labels, split e-mails, O/0 and l/1 slips and
  date-only lines. Addresses without a label are not detected; the candidate reviews every draft.

## Mac
    brew install tesseract tesseract-lang
    cd backend && source .venv/bin/activate
    python -m app.ai.ocr --check          # version, languages, config; prints no CV content
    pytest -q                             # OCR tests need Tesseract with vie
    python ../ml/ocr/bench.py             # optional, synthetic

Licences: Tesseract and the `tesseract-ocr/tessdata*` language data repositories state Apache-2.0. Run
`brew info tesseract-lang` and check the licence line of the package you install; nothing is downloaded by this code.
