from typing import Literal

from pydantic import BaseModel, EmailStr, Field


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
