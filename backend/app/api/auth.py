from datetime import timedelta

from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Response
from sqlalchemy import delete, select, text, update

from ..core import Session, settings
from ..models import Token, User
from ..schemas import EmailIn, LoginIn, RegisterIn, ResetIn, TokenIn
from ..services.auth import DUMMY_HASH, attempts, consume, digest, hasher, issue, limit, now, send_mail

router = APIRouter()


@router.get("/health")
def health():
    with Session() as db:
        db.execute(text("select 1"))
    return {"api": "ok", "database": "ok"}


@router.post("/auth/register", status_code=202)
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


@router.post("/auth/verify")
def verify(data: TokenIn):
    with Session.begin() as db:
        consume(db, data.token, "verify").verified = True
    return {}


@router.post("/auth/login")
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
        if user.locked:
            raise HTTPException(403, "account_locked")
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
        user = db.get(User, row.user_id)
        if user.locked:
            raise HTTPException(401, "not_logged_in")
        return user


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "role": user.role}


@router.post("/auth/logout")
def logout(response: Response, session: str | None = Cookie(None)):
    if session:
        with Session.begin() as db:
            db.execute(delete(Token).where(Token.hash == digest(session)))
    response.delete_cookie("session")
    return {}


@router.post("/auth/forgot", status_code=202)
def forgot(data: EmailIn, tasks: BackgroundTasks):
    email = data.email.lower()
    limit(f"forgot:{email}")
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            tasks.add_task(send_mail, email, "reset", data.lang, issue(db, user, "reset", timedelta(minutes=30)))
    return {}


@router.post("/auth/reset")
def reset(data: ResetIn):
    with Session.begin() as db:
        user = consume(db, data.token, "reset")
        user.password_hash, user.verified = hasher.hash(data.password), True
        db.execute(delete(Token).where(Token.user_id == user.id, Token.kind == "session"))
        db.execute(update(Token).where(Token.user_id == user.id, Token.kind == "reset").values(used=True))
    return {}
