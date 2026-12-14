from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from app import main
from app.api import auth
from app.services.auth import now
from app.core import Session, load_weights
from app.models import Token, User


@pytest.fixture
def client(monkeypatch):
    sent = []
    monkeypatch.setattr(auth, "send_mail", lambda *a: sent.append(a))
    auth.attempts.clear()
    with Session.begin() as db:
        db.query(User).filter(User.email == "new@example.com").delete()
    with TestClient(main.app, base_url="http://localhost", headers={"origin": "http://localhost:5173"}) as c:
        c.sent = sent
        yield c


def test_full_auth_flow(client):
    account = {"email": "new@example.com", "password": "first-password"}
    assert client.post("/auth/register", json=account | {"role": "candidate", "consent": True}).status_code == 202
    assert client.post("/auth/login", json=account).status_code == 403
    token = client.sent[-1][3]
    assert client.post("/auth/verify", json={"token": token}).status_code == 200
    assert client.post("/auth/verify", json={"token": token}).json()["detail"] == "token_used"
    assert client.post("/auth/login", json=account).status_code == 200
    assert client.get("/auth/me").status_code == 200
    client.post("/auth/forgot", json={"email": account["email"], "lang": "en"})
    reset = {"token": client.sent[-1][3], "password": "second-password"}
    assert client.post("/auth/reset", json=reset).status_code == 200
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/login", json=account).status_code == 401
    assert client.post("/auth/login", json=account | {"password": "second-password"}).status_code == 200
    client.post("/auth/logout")
    assert client.get("/auth/me").status_code == 401


def test_expired_token(client):
    client.post("/auth/register", json={"email": "new@example.com", "password": "first-password", "role": "employer", "consent": True})
    with Session.begin() as db:
        db.execute(update(Token).values(expires_at=now() - timedelta(seconds=1)))
    assert client.post("/auth/verify", json={"token": client.sent[-1][3]}).json()["detail"] == "token_expired"


def test_origin_and_weights(client):
    assert client.post("/auth/logout", headers={"origin": "http://evil.example"}).status_code == 403
    assert sum(load_weights().values()) == 100
