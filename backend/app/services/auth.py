import hashlib
import secrets
import smtplib
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from argon2 import PasswordHasher
from fastapi import HTTPException

from ..core import settings
from ..models import Token, User

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("timing-equaliser")
attempts: dict[str, list[float]] = defaultdict(list)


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
