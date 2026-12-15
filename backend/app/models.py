from datetime import date, datetime
from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(String(10))
    verified: Mapped[bool] = mapped_column(default=False)
    employer_verified: Mapped[bool] = mapped_column(default=False)
    locked: Mapped[bool] = mapped_column(default=False)
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Token(Base):
    """Sessions and one-time email links; only the SHA-256 of a token is stored."""
    __tablename__ = "tokens"
    hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used: Mapped[bool] = mapped_column(default=False)


class Profile(Base):
    __tablename__ = "profiles"
    visibility_consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class CvUpload(Base):
    """At most one CV per user; only the extracted draft is kept, never the raw text."""
    __tablename__ = "cv_uploads"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    path: Mapped[str]
    status: Mapped[str]
    draft: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    error: Mapped[str | None]


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)


class JobView(Base):
    __tablename__ = "job_views"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    employer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str]
    company: Mapped[str]
    location: Mapped[str]
    salary_million_vnd: Mapped[int]
    min_years: Mapped[int]
    skills: Mapped[list] = mapped_column(JSON)
    description: Mapped[str]
    status: Mapped[str] = mapped_column(String(10), default="open")
    hidden: Mapped[bool] = mapped_column(default=False)
    deadline: Mapped[date | None]
    contact_email: Mapped[str | None]
    contact_phone: Mapped[str] = mapped_column(default="")
