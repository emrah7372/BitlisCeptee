"""Pydantic schemas for the SMTP settings admin API."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

EncryptionType = Literal["starttls", "ssl", "none"]


class SmtpSettingsUpdate(BaseModel):
    """Body for PUT /admin/smtp-settings.

    Password is optional: if omitted or null the existing encrypted password
    is preserved so the admin can update other fields without re-entering it.
    """

    host: str = Field("", max_length=255)
    port: int = Field(587, ge=1, le=65535)
    username: str = Field("", max_length=255)
    password: Optional[str] = Field(
        None,
        description="Plaintext password. Omit/null to keep the current password.",
    )
    from_email: str = Field("noreply@bitliscepte.com", max_length=255)
    from_name: str = Field("BitlisCepte", max_length=255)
    reply_to: Optional[str] = Field(None, max_length=255)
    encryption: EncryptionType = "starttls"
    timeout: int = Field(10, ge=1, le=120)


class SmtpSettingsResponse(BaseModel):
    """SMTP settings safe for the admin to read — password never included."""

    host: str
    port: int
    username: str
    has_password: bool
    from_email: str
    from_name: str
    reply_to: Optional[str]
    encryption: EncryptionType
    timeout: int
    is_configured: bool  # True when host is non-empty


class SmtpTestConnectionRequest(BaseModel):
    """Test an SMTP connection without necessarily saving the settings.

    Set `use_saved_password=True` (and omit `password`) to test the saved
    encrypted password against the provided (or currently saved) host/port.
    """

    host: str
    port: int = Field(587, ge=1, le=65535)
    username: str = ""
    password: Optional[str] = None
    encryption: EncryptionType = "starttls"
    timeout: int = Field(10, ge=1, le=30)
    use_saved_password: bool = False


class SmtpTestConnectionResult(BaseModel):
    success: bool
    message: str
    latency_ms: Optional[int] = None
    detail: Optional[str] = None


class SmtpTestEmailRequest(BaseModel):
    to_email: str = Field(..., max_length=255)
    to_name: str = Field("", max_length=255)
    subject: str = Field("BitlisCepte SMTP Test E-postası", max_length=255)
