import pytest

from app.api import profile


@pytest.fixture(autouse=True)
def clean_scanner(monkeypatch):
    """CI has no ClamAV; test_admin covers the scanner client itself."""
    monkeypatch.setattr(profile, "scan", lambda content: None)


@pytest.fixture(autouse=True, scope="session")
def demo_accounts():
    """Tests log in as demo users, so seed them even if no earlier test started the app."""
    from app.seed import seed
    seed()
