from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    district: str | None = Field(default=None, max_length=50)
    marketing_opt_in: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class GoogleLoginRequest(BaseModel):
    """
    Payload for POST /auth/google.

    Mobile (`google_sign_in` on iOS/Android) supplies `id_token` — the
    server verifies it directly against Google's public keys. Flutter web's
    `google_sign_in_web` (GIS API) doesn't issue an id_token to the client;
    it only hands out an `access_token`, so the server falls back to
    calling Google's userinfo endpoint with that token to recover the
    same identity claims (sub, email, name, picture).

    Exactly one of the two must be present.
    """
    id_token: str | None = Field(default=None, min_length=10, max_length=4096)
    access_token: str | None = Field(default=None, min_length=10, max_length=4096)

    def model_post_init(self, _ctx) -> None:  # type: ignore[override]
        if not (self.id_token or self.access_token):
            from pydantic import ValidationError, ValidationInfo  # noqa: F401
            raise ValueError("id_token veya access_token alanlarından biri zorunlu.")


class OtpRequestRequest(BaseModel):
    email: EmailStr


class OtpVerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)
