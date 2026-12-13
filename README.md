# AI Job Match Hub: phase 1 (UC1–UC5)

Requirements: Python 3.11+ (`python3 --version`), Node.js LTS (`node -v`), Docker Desktop **running**.
Ports used: 5433 (Postgres), 8000 (API), 5173 (web), 8025 (Mailpit inbox), 1025 (Mailpit SMTP).

## Run (macOS)

    cp .env.example .env
    docker compose up -d
    cd backend
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    alembic upgrade head
    uvicorn app.main:app --reload

Second terminal:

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
