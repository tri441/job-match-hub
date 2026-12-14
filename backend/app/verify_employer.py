"""Temporary helper until the admin console (phase 4b): python -m app.verify_employer someone@example.com"""
import sys

from sqlalchemy import select

from .core import Session
from .models import User

if __name__ == "__main__":
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == sys.argv[1].lower(), User.role == "employer"))
        if not user:
            sys.exit("No employer with that email")
        user.employer_verified = True
    print("Verified")
