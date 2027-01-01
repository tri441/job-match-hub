"""Synthetic candidates for trying AI 6: python -m app.seed_candidates"""
import sys
from datetime import datetime, timezone

from sqlalchemy import select

from .core import Session, settings
from .models import Profile, User
from .services.auth import hasher
from .worker import embed_missing

PEOPLE = [
    (["Python", "FastAPI", "PostgreSQL", "Git"], 4, True),
    (["Python", "Docker"], 1, True),
    (["Python", "FastAPI", "SQL"], 3, False),
    (["React", "TypeScript", "CSS"], 2, True),
    (["Java", "Spring Boot", "SQL"], 3, True),
    (["Python", "FastAPI", "PostgreSQL"], 5, False),
    (["Python", "FastAPI", "Docker", "SQL"], 3, True),
    (["Python", "PostgreSQL", "Docker", "Linux"], 2, True),
    (["Python", "FastAPI", "PostgreSQL", "REST API", "Git"], 4, True),
    (["Python", "SQL", "Docker", "CI/CD", "Linux"], 3, True),
]


def main() -> None:
    if not settings.seed_password:
        sys.exit("Set SEED_PASSWORD in .env first")
    now = datetime.now(timezone.utc)
    with Session.begin() as db:
        for n, (skills, years, visible) in enumerate(PEOPLE, 1):
            email = f"ung-vien-{n}@example.com"
            if db.scalar(select(User).where(User.email == email)):
                continue
            user = User(email=email, password_hash=hasher.hash(settings.seed_password), role="candidate",
                        verified=True, consented_at=now)
            db.add(user)
            db.flush()
            db.add(Profile(user_id=user.id, visibility_consented_at=now if visible else None, data={
                "education": ["Cử nhân Công nghệ thông tin (dữ liệu giả)"], "skills": skills,
                "experience": [f"{years} năm làm việc với {', '.join(skills)}"], "years": years,
                "location": "Đà Nẵng", "salary_million_vnd": 15, "visible_to_employers": visible}))
            print(email, "visible" if visible else "hidden", ", ".join(skills))
    embed_missing()


if __name__ == "__main__":
    main()
