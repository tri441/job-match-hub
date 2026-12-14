import pytest

from app.api import profile
from app.core import settings

# CI and fresh checkouts have no .env; demo accounts need a password to exist.
if not settings.seed_password:
    settings.seed_password = "Ci-Test-Passw0rd!"


@pytest.fixture(autouse=True)
def clean_scanner(monkeypatch):
    """CI has no ClamAV; test_admin covers the scanner client itself."""
    monkeypatch.setattr(profile, "scan", lambda content: None)


@pytest.fixture(autouse=True, scope="session")
def demo_accounts():
    """Tests log in as demo users, so seed them even if no earlier test started the app."""
    from app.seed import seed
    seed()
