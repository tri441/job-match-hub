import hashlib
import secrets
import smtplib
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import BackgroundTasks, Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select, text, update

from .core import Session, load_weights, settings
from .models import Token, User
from .seed import seed

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("timing-equaliser")
attempts: dict[str, list[float]] = defaultdict(list)


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_weights()
    seed()
    yield


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def check_origin(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("origin") != settings.frontend_url:
        return JSONResponse({"detail": "bad_origin"}, 403)
    return await call_next(request)


app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_url], allow_credentials=True,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


class EmailIn(BaseModel):
    email: EmailStr
    lang: Literal["vi", "en"] = "vi"


class RegisterIn(EmailIn):
    password: str = Field(min_length=10, max_length=128)
    role: Literal["candidate", "employer"]
    consent: Literal[True]


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenIn(BaseModel):
    token: str


class ResetIn(TokenIn):
    password: str = Field(min_length=10, max_length=128)


def now() -> datetime:
    return datetime.now(timezone.utc)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def limit(key: str) -> None:
    recent = [t for t in attempts[key] if time.time() - t < 300]
    if len(recent) >= 5:
        raise HTTPException(429, "too_many_attempts")
    attempts[key] = recent + [time.time()]


def issue(db, user: User, kind: str, life: timedelta) -> str:
    token = secrets.token_urlsafe(32)
    db.add(Token(hash=digest(token), user_id=user.id, kind=kind, expires_at=now() + life))
    return token


def consume(db, token: str, kind: str) -> User:
    row = db.get(Token, digest(token), with_for_update=True)
    if not row or row.kind != kind:
        raise HTTPException(400, "token_invalid")
    if row.used:
        raise HTTPException(400, "token_used")
    if row.expires_at < now():
        raise HTTPException(400, "token_expired")
    row.used = True
    return db.get(User, row.user_id)


MAIL = {
    ("verify", "vi"): ("Xác minh email của bạn", "Mở liên kết để xác minh (hạn 24 giờ):"),
    ("verify", "en"): ("Verify your email", "Open this link to verify (valid for 24 hours):"),
    ("reset", "vi"): ("Đặt lại mật khẩu", "Mở liên kết để đặt mật khẩu mới (hạn 30 phút):"),
    ("reset", "en"): ("Reset your password", "Open this link to set a new password (valid for 30 minutes):"),
}


def send_mail(to: str, kind: str, lang: str, token: str) -> None:
    subject, body = MAIL[kind, lang]
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = "no-reply@example.com", to, subject
    message.set_content(f"{body}\n{settings.frontend_url}/{kind}#{token}\n")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        smtp.send_message(message)


@app.get("/health")
def health():
    with Session() as db:
        db.execute(text("select 1"))
    return {"api": "ok", "database": "ok"}


@app.post("/auth/register", status_code=202)
def register(data: RegisterIn, tasks: BackgroundTasks):
    email = data.email.lower()
    limit(f"register:{email}")
    password_hash = hasher.hash(data.password)
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            user = User(email=email, password_hash=password_hash, role=data.role, consented_at=now())
            db.add(user)
            db.flush()
        elif user.verified:
            return {}  # same answer, so existing accounts are not revealed
        else:
            # Latest registration wins; older links stop working.
            user.password_hash, user.role = password_hash, data.role
            db.execute(delete(Token).where(Token.user_id == user.id))
        tasks.add_task(send_mail, email, "verify", data.lang, issue(db, user, "verify", timedelta(hours=24)))
    return {}


@app.post("/auth/verify")
def verify(data: TokenIn):
    with Session.begin() as db:
        consume(db, data.token, "verify").verified = True
    return {}


@app.post("/auth/login")
def login(data: LoginIn, response: Response):
    email = data.email.lower()
    limit(f"login:{email}")
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == email))
        try:
            hasher.verify(user.password_hash if user else DUMMY_HASH, data.password)
        except VerifyMismatchError:
            raise HTTPException(401, "bad_credentials")
        if not user:
            raise HTTPException(401, "bad_credentials")
        if not user.verified:
            raise HTTPException(403, "not_verified")
        token = issue(db, user, "session", timedelta(days=7))
    attempts.pop(f"login:{email}", None)
    response.set_cookie("session", token, max_age=7 * 86400, httponly=True, samesite="lax",
                        secure=settings.frontend_url.startswith("https"))
    return {"email": user.email, "role": user.role}


def current_user(session: str | None = Cookie(None)) -> User:
    with Session() as db:
        row = db.get(Token, digest(session)) if session else None
        if not row or row.kind != "session" or row.expires_at < now():
            raise HTTPException(401, "not_logged_in")
        return db.get(User, row.user_id)


@app.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "role": user.role}


@app.post("/auth/logout")
def logout(response: Response, session: str | None = Cookie(None)):
    if session:
        with Session.begin() as db:
            db.execute(delete(Token).where(Token.hash == digest(session)))
    response.delete_cookie("session")
    return {}


@app.post("/auth/forgot", status_code=202)
def forgot(data: EmailIn, tasks: BackgroundTasks):
    email = data.email.lower()
    limit(f"forgot:{email}")
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            tasks.add_task(send_mail, email, "reset", data.lang, issue(db, user, "reset", timedelta(minutes=30)))
    return {}


@app.post("/auth/reset")
def reset(data: ResetIn):
    with Session.begin() as db:
        user = consume(db, data.token, "reset")
        user.password_hash, user.verified = hasher.hash(data.password), True
        db.execute(delete(Token).where(Token.user_id == user.id, Token.kind == "session"))
        db.execute(update(Token).where(Token.user_id == user.id, Token.kind == "reset").values(used=True))
    return {}
