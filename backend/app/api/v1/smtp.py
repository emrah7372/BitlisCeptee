"""Admin SMTP settings API.

Endpoints
---------
GET  /admin/smtp-settings                — read current config (password masked)
PUT  /admin/smtp-settings                — save / update config
POST /admin/smtp-settings/test-connection — test connection with given credentials
POST /admin/smtp-settings/send-test-email — send a real test email via saved config
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.smtp_settings import (
    SmtpSettingsResponse,
    SmtpSettingsUpdate,
    SmtpTestConnectionRequest,
    SmtpTestConnectionResult,
    SmtpTestEmailRequest,
)
from app.services.email_service import (
    decrypt_password,
    encrypt_password,
    send_test_email,
    test_smtp_connection,
)

log = logging.getLogger(__name__)
router = APIRouter(tags=["Admin — SMTP Settings"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_or_create_settings(db: AsyncSession):
    """Return the singleton SmtpSettings row, creating it if absent."""
    from sqlalchemy import select
    from app.models.smtp_settings import SmtpSettings

    row = (
        await db.execute(
            select(SmtpSettings).where(SmtpSettings.singleton_key == "default")
        )
    ).scalar_one_or_none()

    if row is None:
        row = SmtpSettings(singleton_key="default")
        db.add(row)
        await db.flush()

    return row


def _row_to_response(row) -> SmtpSettingsResponse:
    return SmtpSettingsResponse(
        host=row.host,
        port=row.port,
        username=row.username,
        has_password=bool(row.encrypted_password),
        from_email=row.from_email,
        from_name=row.from_name,
        reply_to=row.reply_to,
        encryption=row.encryption,
        timeout=row.timeout,
        is_configured=bool(row.host),
    )


# ---------------------------------------------------------------------------
# GET  /admin/smtp-settings
# ---------------------------------------------------------------------------

@router.get(
    "/admin/smtp-settings",
    response_model=SmtpSettingsResponse,
    summary="[Admin] Get current SMTP configuration",
)
async def get_smtp_settings(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> SmtpSettingsResponse:
    row = await _get_or_create_settings(db)
    await db.commit()
    return _row_to_response(row)


# ---------------------------------------------------------------------------
# PUT  /admin/smtp-settings
# ---------------------------------------------------------------------------

@router.put(
    "/admin/smtp-settings",
    response_model=SmtpSettingsResponse,
    summary="[Admin] Save SMTP configuration",
)
async def save_smtp_settings(
    data: SmtpSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> SmtpSettingsResponse:
    row = await _get_or_create_settings(db)

    row.host = data.host
    row.port = data.port
    row.username = data.username
    row.from_email = data.from_email
    row.from_name = data.from_name
    row.reply_to = data.reply_to or None
    row.encryption = data.encryption
    row.timeout = data.timeout

    # Only update the stored password when a new one is provided.
    if data.password is not None:
        if data.password.strip():
            row.encrypted_password = encrypt_password(data.password)
        else:
            row.encrypted_password = None

    await db.commit()
    await db.refresh(row)

    log.info("smtp_settings_saved host=%s port=%d", row.host, row.port)
    return _row_to_response(row)


# ---------------------------------------------------------------------------
# POST /admin/smtp-settings/test-connection
# ---------------------------------------------------------------------------

@router.post(
    "/admin/smtp-settings/test-connection",
    response_model=SmtpTestConnectionResult,
    summary="[Admin] Test an SMTP connection",
)
async def test_connection(
    data: SmtpTestConnectionRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> SmtpTestConnectionResult:
    password = data.password or ""

    # If caller wants to reuse the saved password, decrypt it from the DB.
    if data.use_saved_password:
        from sqlalchemy import select
        from app.models.smtp_settings import SmtpSettings

        row = (
            await db.execute(
                select(SmtpSettings).where(SmtpSettings.singleton_key == "default")
            )
        ).scalar_one_or_none()

        if row and row.encrypted_password:
            try:
                password = decrypt_password(row.encrypted_password)
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Kayıtlı şifre çözülemedi.",
                )

    success, message, latency = await test_smtp_connection(
        host=data.host,
        port=data.port,
        username=data.username,
        password=password,
        encryption=data.encryption,
        timeout=data.timeout,
    )

    log.info(
        "smtp_test_connection host=%s port=%d success=%s latency=%s",
        data.host, data.port, success, latency,
    )

    return SmtpTestConnectionResult(
        success=success,
        message=message,
        latency_ms=latency,
    )


# ---------------------------------------------------------------------------
# POST /admin/smtp-settings/send-test-email
# ---------------------------------------------------------------------------

@router.post(
    "/admin/smtp-settings/send-test-email",
    response_model=SmtpTestConnectionResult,
    summary="[Admin] Send a test email via the saved SMTP configuration",
)
async def send_smtp_test_email(
    data: SmtpTestEmailRequest,
    _admin: User = Depends(require_admin),
) -> SmtpTestConnectionResult:
    success, message, latency = await send_test_email(
        to_addr=data.to_email,
        to_name=data.to_name,
        subject=data.subject,
    )

    log.info(
        "smtp_test_email to=%s success=%s latency=%s", data.to_email, success, latency
    )

    return SmtpTestConnectionResult(
        success=success,
        message=message,
        latency_ms=latency,
    )
