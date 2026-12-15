from datetime import date, timedelta

from sqlalchemy import select, update

from app import main
from app.core import Session
from app.models import Job
from fastapi.testclient import TestClient
from test_profile import login


def test_guests_browse_without_private_data():
    guest = TestClient(main.app, base_url="http://localhost", headers={"origin": "http://localhost:5173"})
    jobs = guest.get("/jobs").json()["jobs"]
    job_id = jobs[0]["id"]
    body = guest.get(f"/jobs/{job_id}")
    assert body.status_code == 200 and "contact_" not in body.text and "@" not in guest.get("/jobs").text
    assert jobs[0]["score"] is None
    assert guest.put(f"/jobs/{job_id}/save").status_code == 401
    assert guest.get(f"/jobs/{job_id}/similar").status_code == 401
    with login("candidate") as candidate:
        assert "contact_email" in candidate.get(f"/jobs/{job_id}").json()["jobs"][0]
    with Session.begin() as db:
        original = db.scalar(select(Job.deadline).where(Job.id == job_id))
        db.execute(update(Job).where(Job.id == job_id).values(deadline=date.today() - timedelta(days=2)))
    try:
        assert guest.get(f"/jobs/{job_id}").status_code == 404
        assert job_id not in [j["id"] for j in guest.get("/jobs").json()["jobs"]]
    finally:
        with Session.begin() as db:
            db.execute(update(Job).where(Job.id == job_id).values(deadline=original))
