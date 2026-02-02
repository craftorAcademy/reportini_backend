from pydantic import BaseModel, EmailStr


class RegisterPayload(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None
    phone: str | None = None
    language: str | None = "fr"


class LoginPayload(BaseModel):
    email: EmailStr
    password: str


class VerifyEmailPayload(BaseModel):
    email: EmailStr
    code: str


class ResendCodePayload(BaseModel):
    email: EmailStr


class RegisterOut(BaseModel):
    message: str
    debug_code: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
