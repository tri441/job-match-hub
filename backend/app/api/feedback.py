from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from ..core import Session
from ..models import User
from ..services.auth import limit
from .auth import current_user

router = APIRouter(prefix="/feedback")


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    topic: Literal["recommendations", "experience", "other"]
    comment: str = Field("", max_length=2000)


@router.post("", status_code=201)
def send(data: FeedbackIn, user: User = Depends(current_user)):
    if user.role not in ("candidate", "employer"):
        raise HTTPException(403, "forbidden")
    limit(f"feedback:{user.id}")
    with Session.begin() as db:
        db.execute(text("INSERT INTO feedback (user_id, rating, topic, comment) VALUES (:user, :rating, :topic, :comment)"),
                   data.model_dump() | {"user": user.id, "comment": data.comment.strip()})
    return {}
