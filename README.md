# AI Job Match Hub: phases 1–2 (UC1–UC5, UC6 candidate side, UC11–UC13, AI 1 rule-based)

Requirements: Python 3.11+ (`python3 --version`), Node.js LTS (`node -v`), Docker Desktop **running**.
Ports used: 5433 (Postgres), 8000 (API), 5173 (web), 8025 (Mailpit inbox), 1025 (Mailpit SMTP), 6380 (Redis).

## Run (macOS)

    cp .env.example .env
    docker compose up -d
    cd backend
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    alembic upgrade head
    uvicorn app.main:app --reload

Second terminal, CV worker (in `backend`, venv activated):

    rq worker cv --url redis://localhost:6380 --worker-class rq.SimpleWorker

Third terminal:

    cd frontend && npm install && npm run dev

Open http://localhost:5173 (use `localhost`, not 127.0.0.1). Mail: http://localhost:8025.
Demo accounts: candidate@ / employer@ / admin@example.com, password = `SEED_PASSWORD` in `.env`.
Accounts and 24 sample jobs are created on first start.

## Tests

The tests change data, so use a separate database:

    docker compose exec db createdb -U app jobhub_test
    export DATABASE_URL=postgresql+psycopg://app:app@localhost:5433/jobhub_test
    alembic upgrade head && pytest -q
    unset DATABASE_URL

## Sample CVs (fake data, `backend/samples/`)

`cv-vi.pdf`, `cv-en.docx`, `cv-scan-vi.pdf`, `cv-scan-en.pdf` (image only, read by OCR), `cv-blank.pdf` (no text), `not-a-pdf.pdf`. Oversize file: `head -c 6000000 /dev/zero > big.pdf`.
They only show that the flow works; do not report F1 from them.

## Outstanding, required before the system accepts any real CV

| Item | Planned phase |
|---|---|

Also required: ethics clearance. NER training and evaluation are phase 7.

## Phase 3: matching (AI 2, AI 3, UC7, UC14, UC15)

    cd backend && source .venv/bin/activate
    pip install -r requirements.txt -r requirements-ml.txt
    alembic upgrade head
    python -m app.embed_missing   # downloads the model on first run

Restart the API and the worker afterwards. The worker also loads the model, so the first profile save is slow.
Re-run `python -m app.embed_missing` after changing `EMBEDDING_MODEL` (.env) or if the queue was down.

Scoring: skills and similarity count 0 when the profile lacks data. Experience, location and salary give full
points when the job sets no requirement, and are excluded (weight shared) when the candidate leaves them blank.
Weights and the similarity range are in `backend/config/scoring.yaml`; both are provisional.
Embedding input is confirmed education, skills and experience only. Contact details and labelled personal
lines are stripped, but a name typed inside free text is not detected.

## Phase 4a: job posting (UC8)

Run `alembic upgrade head`, then restart the API, worker and frontend.
New employers are unverified, so candidates do not see their postings. Until the admin console (4b):

    cd backend && python -m app.verify_employer someone@example.com

## Phase 4b: administration (UC9), reports, virus scanning

Port 3310 (ClamAV). `docker compose up -d`, then wait until `docker compose logs clamav` shows that clamd is
listening; the first start downloads the virus database. ClamAV needs a few GB of memory in Docker Desktop.
`alembic upgrade head`, then restart API and worker. Uploads are refused while the scanner is not ready.

Test file (harmless EICAR test string): `cd backend && python -m app.make_test_virus`

## Phase 4c: feedback (UC10)

Run `alembic upgrade head`, then restart the API. Candidates and employers rate the system (1–5) at `/feedback`;
administrators see the list and average under *Administration > Feedback*, without names or emails.
Deleting a job seeker profile (UC13) removes their feedback. Moderation reports are kept as an audit trail.

## Phase 5a: similar jobs (AI 4)

No migration; restart the API. Job pages list up to 5 open postings closest in embedding cosine similarity.
Appendix C export (20 seed vacancies, judge the last column by hand): `cd backend && python -m app.export_eval`
writes `eval/ai4_similar.csv` and will not overwrite it without `--force`.

## Phase 5b: skill-gap analysis (AI 5)

No migration; restart API and worker. Job pages list missing required skills; the candidate can declare one they have.
`python -m app.export_eval` also writes `eval/ai5_skill_gap.csv` (10 synthetic pairs) for the manual check.
Skill names are normalised with `backend/config/skills.yaml`; unknown synonyms show up as missing.
Tests run without `.env` (CI): `tests/conftest.py` supplies a test password.

## Phase 5c: candidate suggestions (AI 6)

    cd backend && alembic upgrade head          # turns every existing visibility consent OFF
    python -m app.seed_candidates               # synthetic candidates ung-vien-1..6@example.com

Restart API and worker. Verified employers open *Suggested candidates* on their own open postings: at most 10
consenting candidates matching at least one skill, scored on skills, similarity and experience only.

**Known limitation:** anonymity is not guaranteed. With few candidates, the skill set and score can point to a
person, and an employer can vary a posting's skills to learn more about one anonymous candidate. Views are not logged.

## UI update

Run `npm install` in `frontend/` (new dependency: lenis), then `npm run dev`. No backend or database changes.
Smooth scrolling and animations are off when the system asks for reduced motion.

## Portal layout and public browsing

Run `alembic upgrade head` (adds deadline and contact fields). Guests can read `GET /jobs` and `GET /jobs/{id}` for
open, unexpired postings of verified employers; scores and employer contacts are only sent to signed-in job seekers.
"How to apply" shows the employer's contact details; the system collects no applications (proposal 2.1).
Public browsing is a UX improvement over the UC7/UC14 actor model; record it in the design chapter.

## Phase 6a: OCR for scanned CVs

macOS: `brew install tesseract tesseract-lang`, then `pip install -r requirements.txt` and restart the worker.
PDFs without a text layer are rendered with pypdfium2 and read by Tesseract (`vie+eng`, first 10 pages).
Image files (JPG/PNG) and images inside DOCX are not supported. OCR output can contain errors, so the
confirmation screen matters. In AI 6 a blank "years of experience" scores 0 when the posting requires experience.
