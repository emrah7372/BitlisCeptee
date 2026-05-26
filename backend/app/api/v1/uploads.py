"""
Admin-only media upload endpoints.

Why a separate router:
  - These accept multipart/form-data, not JSON, so they need the larger
    `upload_max_bytes` budget set in `main.py` via
    `RequestSizeLimitMiddleware.upload_paths`.
  - Validation (mime type, magic bytes, size) is endpoint-specific.
  - Return shape is just a URL — callers POST this URL into whatever
    entity they're creating (announcements, lines, etc.), which keeps
    the upload concern isolated from business entities.

Files are written to `settings.media_dir` under subfolders. In Docker the
dir is bind-mounted so uploads survive container restarts.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel

from app.api.deps import require_admin
from app.config import settings
from app.models.user import User

router = APIRouter(prefix="/admin/uploads", tags=["Admin — Uploads"])

# ---------------------------------------------------------------------------
# Config — picked to match product reality, not arbitrary
# ---------------------------------------------------------------------------

# We keep allowed MIME types short — jpeg/png/webp cover every admin use
# case and dodge known decode-time exploits in less common formats.
_ALLOWED_IMAGE_MIMES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

# Magic-byte signatures to cross-check the declared MIME. Clients can lie
# about Content-Type, so we also sniff the first few bytes.
_MAGIC_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"RIFF", "image/webp"),  # WebP starts with RIFF (then WEBP at offset 8)
)

_ANNOUNCEMENT_SUBDIR = "announcements"


class UploadedFileResponse(BaseModel):
    """Minimal payload — caller persists `url` into their own entity."""

    url: str
    filename: str
    size: int
    content_type: str


def _sniff_mime(head: bytes) -> str | None:
    for prefix, mime in _MAGIC_SIGNATURES:
        if head.startswith(prefix):
            # Extra check for WebP: bytes 8..11 must spell "WEBP"
            if mime == "image/webp" and len(head) >= 12 and head[8:12] != b"WEBP":
                continue
            return mime
    return None


@router.post(
    "/announcement-image",
    response_model=UploadedFileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="[Admin] Upload a cover image for an announcement",
)
async def upload_announcement_image(
    file: UploadFile = File(..., description="JPEG / PNG / WebP, up to 8 MB"),
    _admin: User = Depends(require_admin),
) -> UploadedFileResponse:
    """
    Stream the uploaded file to disk under `media/announcements/<random>.<ext>`
    and return the public URL clients should paste into
    `AnnouncementCreate.image_url` / `AnnouncementUpdate.image_url`.

    The file is validated at two levels:

    1. The declared `Content-Type` must be in our allowlist.
    2. The first bytes of the stream must match the expected magic
       signature. This catches mislabelled / malicious uploads.

    Size is enforced by the request-size middleware BEFORE reaching this
    handler — by the time we read the body we know it's ≤ `upload_max_bytes`.
    """
    declared = (file.content_type or "").lower()
    if declared not in _ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                "Only JPEG, PNG or WebP images are accepted. "
                f"Received: {declared or 'unknown'}"
            ),
        )

    # Peek at the first 16 bytes to verify the declared type.
    head = await file.read(16)
    sniffed = _sniff_mime(head)
    if sniffed is None or sniffed != declared:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "File content does not match its declared type — "
                "the image appears to be corrupt or mislabelled."
            ),
        )

    # Build target path
    target_dir = Path(settings.media_dir) / _ANNOUNCEMENT_SUBDIR
    target_dir.mkdir(parents=True, exist_ok=True)

    ext = _ALLOWED_IMAGE_MIMES[declared]
    name = f"{secrets.token_urlsafe(16)}{ext}"
    target = target_dir / name

    # Write: head bytes we already read + rest of the stream.
    total = len(head)
    with target.open("wb") as out:
        out.write(head)
        while True:
            chunk = await file.read(1 << 16)  # 64 KB
            if not chunk:
                break
            out.write(chunk)
            total += len(chunk)

    # Defensive: if the stream produced 0 bytes somehow, clean up.
    if total == 0:
        try:
            os.remove(target)
        except OSError:
            pass
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file was empty.",
        )

    return UploadedFileResponse(
        url=f"/media/{_ANNOUNCEMENT_SUBDIR}/{name}",
        filename=name,
        size=total,
        content_type=declared,
    )
