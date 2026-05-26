"""Async SMTP email service.

Architecture
------------
* Configuration is loaded from the `smtp_settings` DB row (admin-managed).
  Falls back to environment variables (`settings.smtp_*`) when no DB row exists.
* Passwords are stored Fernet-encrypted; they are decrypted only at send time
  and are never written to logs.
* All blocking SMTP calls run inside `asyncio.run_in_executor` so the event
  loop is never stalled.
* Sending supports three encryption modes:
    - "starttls" — plain SMTP on port 587, upgraded via STARTTLS
    - "ssl"      — SMTPS on port 465 (SSL from the first byte)
    - "none"     — plain SMTP, no encryption (dev/internal only)
* A simple retry wrapper (3 attempts, 1-second back-off) is applied to
  transient failures on each individual send.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import smtplib
import time
from dataclasses import dataclass
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Sequence

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings

log = logging.getLogger(__name__)

# (email_address, display_name) — display_name may be empty string
Recipient = tuple[str, str]

# ---------------------------------------------------------------------------
# Password encryption helpers
# ---------------------------------------------------------------------------

def _derive_fernet_key() -> bytes:
    """Derive a 32-byte URL-safe base64 Fernet key from the app SECRET_KEY."""
    raw = hashlib.sha256(settings.secret_key.encode()).digest()
    return base64.urlsafe_b64encode(raw)


def encrypt_password(plain: str) -> str:
    """Encrypt a plaintext SMTP password for DB storage."""
    f = Fernet(_derive_fernet_key())
    return f.encrypt(plain.encode()).decode()


def decrypt_password(encrypted: str) -> str:
    """Decrypt a Fernet-encrypted SMTP password. Raises InvalidToken on bad input."""
    f = Fernet(_derive_fernet_key())
    return f.decrypt(encrypted.encode()).decode()


# ---------------------------------------------------------------------------
# Active SMTP configuration
# ---------------------------------------------------------------------------

@dataclass
class SmtpConfig:
    host: str
    port: int
    username: str
    password: str
    from_email: str
    from_name: str
    reply_to: str | None
    encryption: str   # "starttls" | "ssl" | "none"
    timeout: int


async def get_active_smtp_config() -> SmtpConfig | None:
    """Return the active SMTP configuration.

    Tries the DB row first; falls back to environment variables.
    Returns None when no host is configured at all.
    """
    # --- Try DB row -----------------------------------------------------------
    try:
        from app.database import AsyncSessionLocal
        from app.models.smtp_settings import SmtpSettings
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            row: SmtpSettings | None = (
                await db.execute(
                    select(SmtpSettings).where(SmtpSettings.singleton_key == "default")
                )
            ).scalar_one_or_none()

        if row and row.host:
            plain_pw = ""
            if row.encrypted_password:
                try:
                    plain_pw = decrypt_password(row.encrypted_password)
                except (InvalidToken, Exception) as exc:
                    log.error("smtp_password_decrypt_failed: %s", exc)

            return SmtpConfig(
                host=row.host,
                port=row.port,
                username=row.username,
                password=plain_pw,
                from_email=row.from_email,
                from_name=row.from_name,
                reply_to=row.reply_to,
                encryption=row.encryption,
                timeout=row.timeout,
            )
    except Exception as exc:
        log.warning("smtp_db_config_load_failed (falling back to env): %s", exc)

    # --- Fall back to environment variables -----------------------------------
    if not settings.smtp_host:
        return None

    encryption = "starttls" if settings.smtp_use_tls else "ssl"
    return SmtpConfig(
        host=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_username,
        password=settings.smtp_password,
        from_email=settings.smtp_from_email,
        from_name=settings.smtp_from_name,
        reply_to=None,
        encryption=encryption,
        timeout=10,
    )


# ---------------------------------------------------------------------------
# Low-level blocking SMTP helpers
# ---------------------------------------------------------------------------

def _open_smtp_blocking(cfg: SmtpConfig) -> smtplib.SMTP | smtplib.SMTP_SSL:
    """Open and authenticate an SMTP connection synchronously."""
    if cfg.encryption == "ssl":
        smtp: smtplib.SMTP | smtplib.SMTP_SSL = smtplib.SMTP_SSL(
            cfg.host, cfg.port, timeout=cfg.timeout
        )
    else:
        smtp = smtplib.SMTP(cfg.host, cfg.port, timeout=cfg.timeout)
        if cfg.encryption == "starttls":
            smtp.starttls()

    if cfg.username:
        smtp.login(cfg.username, cfg.password)

    return smtp


def _send_one_blocking(
    cfg: SmtpConfig,
    to_addr: str,
    to_name: str,
    subject: str,
    html_body: str,
    plain_body: str,
) -> None:
    """Send a single email synchronously (called inside a thread pool)."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{cfg.from_name} <{cfg.from_email}>"
    msg["To"] = f"{to_name} <{to_addr}>" if to_name else to_addr
    if cfg.reply_to:
        msg["Reply-To"] = cfg.reply_to

    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with _open_smtp_blocking(cfg) as smtp:
        smtp.sendmail(cfg.from_email, [to_addr], msg.as_string())


def _test_connection_blocking(cfg: SmtpConfig) -> int:
    """Open an SMTP connection, verify it, close it. Returns latency in ms."""
    t0 = time.monotonic()
    with _open_smtp_blocking(cfg):
        pass
    return int((time.monotonic() - t0) * 1000)


# ---------------------------------------------------------------------------
# Retry wrapper
# ---------------------------------------------------------------------------

async def _send_with_retry(
    cfg: SmtpConfig,
    to_addr: str,
    to_name: str,
    subject: str,
    html_body: str,
    plain_body: str,
    *,
    max_attempts: int = 3,
) -> bool:
    loop = asyncio.get_event_loop()
    for attempt in range(1, max_attempts + 1):
        try:
            await loop.run_in_executor(
                None,
                _send_one_blocking,
                cfg,
                to_addr,
                to_name,
                subject,
                html_body,
                plain_body,
            )
            return True
        except Exception as exc:
            log.warning(
                "smtp_send_attempt_%d_failed addr=%s err=%s", attempt, to_addr, exc
            )
            if attempt < max_attempts:
                await asyncio.sleep(1)

    log.error("smtp_send_all_attempts_failed addr=%s", to_addr)
    return False


# ---------------------------------------------------------------------------
# Public async API
# ---------------------------------------------------------------------------

async def send_email_blast(
    recipients: Sequence[Recipient],
    subject: str,
    html_body: str,
    plain_body: str,
) -> tuple[int, int]:
    """Send *subject/html_body* to every address in *recipients*.

    Returns ``(sent_count, failed_count)``.
    Concurrency is capped at 10 simultaneous connections.
    """
    cfg = await get_active_smtp_config()
    if cfg is None:
        log.warning(
            "smtp_not_configured — email blast skipped (%d recipients)", len(recipients)
        )
        return 0, len(recipients)

    sem = asyncio.Semaphore(10)

    async def _guarded(addr: str, name: str) -> bool:
        async with sem:
            return await _send_with_retry(cfg, addr, name, subject, html_body, plain_body)

    results = await asyncio.gather(*[_guarded(addr, name) for addr, name in recipients])
    sent = sum(1 for r in results if r)
    return sent, len(results) - sent


async def test_smtp_connection(
    host: str,
    port: int,
    username: str,
    password: str,
    encryption: str,
    timeout: int,
) -> tuple[bool, str, int | None]:
    """Test an SMTP connection without sending any email.

    Returns ``(success, message, latency_ms)``.
    """
    cfg = SmtpConfig(
        host=host,
        port=port,
        username=username,
        password=password,
        from_email="test@test.com",
        from_name="Test",
        reply_to=None,
        encryption=encryption,
        timeout=timeout,
    )
    loop = asyncio.get_event_loop()
    try:
        latency = await loop.run_in_executor(None, _test_connection_blocking, cfg)
        return True, "Bağlantı başarılı", latency
    except smtplib.SMTPAuthenticationError as exc:
        return False, f"Kimlik doğrulama hatası: {exc.smtp_error.decode(errors='replace')}", None
    except smtplib.SMTPConnectError as exc:
        return False, f"Bağlantı kurulamadı: {exc}", None
    except TimeoutError:
        return False, f"Bağlantı zaman aşımı ({timeout}s)", None
    except Exception as exc:
        return False, str(exc), None


async def send_test_email(
    to_addr: str,
    to_name: str,
    subject: str,
) -> tuple[bool, str, int | None]:
    """Send a test email using the currently active SMTP config.

    Returns ``(success, message, latency_ms)``.
    """
    cfg = await get_active_smtp_config()
    if cfg is None:
        return False, "SMTP yapılandırılmamış", None

    html, plain = build_notification_html(
        "SMTP Test E-postası",
        "Bu e-posta BitlisCepte yönetim panelinden gönderilmiş bir test mesajıdır.\n\n"
        "SMTP bağlantınız başarıyla çalışıyor.",
        "system",
    )

    loop = asyncio.get_event_loop()
    t0 = time.monotonic()
    try:
        await loop.run_in_executor(
            None, _send_one_blocking, cfg, to_addr, to_name, subject, html, plain
        )
        latency = int((time.monotonic() - t0) * 1000)
        return True, f"Test e-postası gönderildi: {to_addr}", latency
    except Exception as exc:
        return False, str(exc), None


# ---------------------------------------------------------------------------
# HTML template builder
# ---------------------------------------------------------------------------

def build_notification_html(
    title: str,
    body: str,
    notification_type: str = "system",
) -> tuple[str, str]:
    """Build ``(html_body, plain_body)`` for a notification email."""
    type_colors: dict[str, str] = {
        "system": "#0f766e",       # teal-700
        "alert": "#dc2626",        # red-600
        "promo": "#d97706",        # amber-600
        "announcement": "#0891b2", # cyan-600
    }
    accent = type_colors.get(notification_type, "#0f766e")

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="margin:0;padding:0;background:#f4f4f5;font-family:system-ui,-apple-system,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f4f5;padding:40px 16px;">
    <tr><td align="center">
      <table width="600" cellpadding="0" cellspacing="0"
             style="background:#ffffff;border-radius:16px;overflow:hidden;
                    box-shadow:0 2px 8px rgba(0,0,0,.08);">
        <!-- Header -->
        <tr>
          <td style="background:{accent};padding:28px 36px;">
            <p style="margin:0;color:rgba(255,255,255,.75);font-size:11px;
                      font-weight:700;letter-spacing:.12em;text-transform:uppercase;">
              BitlisCepte Yönetim Paneli
            </p>
          </td>
        </tr>
        <!-- Body -->
        <tr>
          <td style="padding:36px;">
            <h1 style="margin:0 0 18px;font-size:22px;font-weight:700;
                       color:#111827;line-height:1.35;">{title}</h1>
            <p style="margin:0;font-size:15px;color:#374151;
                      line-height:1.75;white-space:pre-line;">{body}</p>
          </td>
        </tr>
        <!-- Footer -->
        <tr>
          <td style="padding:20px 36px 32px;border-top:1px solid #f3f4f6;">
            <p style="margin:0;font-size:12px;color:#9ca3af;line-height:1.5;">
              Bu mesaj BitlisCepte yönetim paneli tarafından otomatik olarak
              gönderilmiştir. Lütfen bu e-postaya yanıt vermeyiniz.
            </p>
          </td>
        </tr>
      </table>

      <p style="margin:20px 0 0;font-size:11px;color:#9ca3af;">
        © {_current_year()} Bitlis Belediyesi · BitlisCepte
      </p>
    </td></tr>
  </table>
</body>
</html>"""

    plain = (
        f"{title}\n\n{body}\n\n"
        "---\nBu mesaj BitlisCepte yönetim paneli tarafından gönderilmiştir."
    )
    return html, plain


def build_otp_html(code: str, recipient_name: str) -> tuple[str, str]:
    """Build ``(html_body, plain_body)`` for an OTP login-code email."""
    year = _current_year()
    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="margin:0;padding:0;background:#f4f4f5;font-family:system-ui,-apple-system,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f4f5;padding:40px 16px;">
    <tr><td align="center">
      <table width="560" cellpadding="0" cellspacing="0"
             style="background:#ffffff;border-radius:16px;overflow:hidden;
                    box-shadow:0 2px 8px rgba(0,0,0,.08);">
        <tr>
          <td style="background:linear-gradient(135deg,#0f766e,#0891b2);padding:28px 36px;">
            <p style="margin:0;color:rgba(255,255,255,.8);font-size:11px;
                      font-weight:700;letter-spacing:.12em;text-transform:uppercase;">
              BitlisCepte
            </p>
            <p style="margin:8px 0 0;color:#ffffff;font-size:22px;font-weight:700;">
              Giriş Kodunuz
            </p>
          </td>
        </tr>
        <tr>
          <td style="padding:36px;">
            <p style="margin:0 0 24px;font-size:15px;color:#374151;line-height:1.6;">
              Merhaba {recipient_name},<br>
              Aşağıdaki tek kullanımlık kodu BitlisCepte uygulamasına girerek giriş yapabilirsiniz.
            </p>
            <div style="background:#f0fdf9;border:2px solid #0d9488;border-radius:14px;
                        padding:28px;text-align:center;margin-bottom:24px;">
              <p style="margin:0 0 8px;font-size:11px;color:#0f766e;font-weight:700;
                        letter-spacing:.15em;text-transform:uppercase;">Giriş Kodu</p>
              <p style="margin:0;font-size:42px;font-weight:800;color:#0f766e;
                        letter-spacing:10px;font-family:monospace;">{code}</p>
            </div>
            <p style="margin:0;font-size:13px;color:#6b7280;line-height:1.55;">
              Bu kod <strong>10 dakika</strong> geçerlidir. Kodu kimseyle paylaşmayın.<br>
              Giriş talebinde bulunmadıysanız bu e-postayı yok sayabilirsiniz.
            </p>
          </td>
        </tr>
        <tr>
          <td style="padding:20px 36px 32px;border-top:1px solid #f3f4f6;">
            <p style="margin:0;font-size:12px;color:#9ca3af;line-height:1.5;">
              Bu mesaj BitlisCepte tarafından otomatik olarak gönderilmiştir.
            </p>
          </td>
        </tr>
      </table>
      <p style="margin:20px 0 0;font-size:11px;color:#9ca3af;">
        © {year} Bitlis Belediyesi · BitlisCepte
      </p>
    </td></tr>
  </table>
</body>
</html>"""

    plain = (
        f"Merhaba {recipient_name},\n\n"
        f"BitlisCepte giriş kodunuz: {code}\n\n"
        "Bu kod 10 dakika geçerlidir. Kodu kimseyle paylaşmayın.\n"
        "Giriş talebinde bulunmadıysanız bu e-postayı yok sayabilirsiniz.\n\n"
        "---\nBitlisCepte · Bitlis Belediyesi"
    )
    return html, plain


def _current_year() -> int:
    import datetime
    return datetime.date.today().year
