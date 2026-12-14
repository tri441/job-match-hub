import pytest
from sqlalchemy import text

from app.core import Session
from test_profile import login


@pytest.fixture(autouse=True)
def empty_feedback():
    def clear():
        with Session.begin() as db:
            db.execute(text("DELETE FROM feedback"))
    clear()
    yield
    clear()


def test_feedback_roles_average_and_erasure():
    body = {"rating": 5, "topic": "recommendations", "comment": "Tốt"}
    with login("candidate") as candidate, login("employer") as employer, login("admin") as admin:
        assert candidate.post("/feedback", json=body).status_code == 201
        assert employer.post("/feedback", json=body | {"rating": 2}).status_code == 201
        assert admin.post("/feedback", json=body).status_code == 403
        assert candidate.post("/feedback", json=body | {"rating": 6}).status_code == 422
        assert candidate.get("/admin/feedback").status_code == 403
        result = admin.get("/admin/feedback").json()
        assert result["count"] == 2 and result["average"] == 3.5
        assert "email" not in result["items"][0]

        candidate.delete("/profile")
        assert [i["role"] for i in admin.get("/admin/feedback").json()["items"]] == ["employer"]
