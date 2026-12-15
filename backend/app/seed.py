from datetime import datetime, timedelta, timezone
from argon2 import PasswordHasher
from sqlalchemy import select
from .core import Session, settings
from .models import Job, User

# title | skills
ROLES = """Lập trình viên Frontend|React,TypeScript,CSS
Lập trình viên Backend Python|Python,FastAPI,PostgreSQL
Lập trình viên Java|Java,Spring Boot,SQL
Kỹ sư DevOps|Docker,Linux,CI/CD
Chuyên viên phân tích dữ liệu|SQL,Excel,Power BI
Kỹ sư học máy|Python,PyTorch,NLP
Kiểm thử phần mềm|Test case,Selenium,SQL
Lập trình viên di động|Flutter,Dart,REST API
Thiết kế UI/UX|Figma,Wireframe,User research
Chuyên viên phân tích nghiệp vụ|UML,SQL,Requirements
Quản trị cơ sở dữ liệu|PostgreSQL,Backup,Linux
Nhân viên hỗ trợ kỹ thuật|Windows,Networking,Troubleshooting""".split("\n")


def seed() -> None:
    """Create demo accounts and 24 sample jobs once."""
    if not settings.seed_password:
        return
    with Session.begin() as db:
        if db.scalar(select(User).where(User.email == "employer@example.com")):
            return
        password = PasswordHasher().hash(settings.seed_password)
        users = {r: User(email=f"{r}@example.com", password_hash=password, role=r, verified=True, employer_verified=r == "employer",
                         consented_at=datetime.now(timezone.utc))
                 for r in ("candidate", "employer", "admin")}
        db.add_all(users.values())
        db.flush()
        for i in range(24):
            title, skills = ROLES[i % 12].split("|")
            years = 0 if i < 12 else 3
            db.add(Job(deadline=datetime.now(timezone.utc).date() + timedelta(days=180), contact_email="tuyendung@example.com", contact_phone="0900 000 000", employer_id=users["employer"].id, title=title + (" (mới đi làm)" if i < 12 else " (có kinh nghiệm)"),
                       company=f"Công ty mẫu {i % 6 + 1}", location=["Hà Nội", "TP. Hồ Chí Minh", "Đà Nẵng", "Cần Thơ"][i % 4],
                       salary_million_vnd=10 + i % 5 + years * 4, min_years=years, skills=skills.split(","),
                       description=f"Vị trí {title.lower()}, yêu cầu {skills.replace(',', ', ')}."))


if __name__ == "__main__":
    seed()
