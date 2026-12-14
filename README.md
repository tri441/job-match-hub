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

`cv-vi.pdf`, `cv-en.docx`, `cv-scan.pdf` (no text), `not-a-pdf.pdf`. Oversize file: `head -c 6000000 /dev/zero > big.pdf`.
They only show that the flow works; do not report F1 from them.

## Outstanding, required before the system accepts any real CV

| Item | Planned phase |
|---|---|
| OCR for scanned CVs (Tesseract) | Phase 7, before NER evaluation |
| Virus scanning of uploads (e.g. ClamAV) | Phase 4, with administration |
| Admin side of UC6 (lock account, delete profile on request) | Phase 4, with UC9 |

Also required: ethics clearance. NER training and evaluation are phase 7.
