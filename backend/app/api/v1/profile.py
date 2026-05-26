from __future__ import annotations

import os
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.config import settings
from app.core.security import hash_password, verify_password
from app.database import get_db
from app.models.user import User
from app.schemas.profile import (
    ChangePasswordRequest,
    FavoriteLineResponse,
    FavoriteStopResponse,
    NotificationSettingResponse,
    NotificationSettingUpdateRequest,
    ProfileResponse,
    ProfileUpdateRequest,
)
from app.services.profile_service import (
    ProfileError,
    add_favorite_line,
    add_favorite_stop,
    get_favorite_lines,
    get_favorite_stops,
    get_notification_settings,
    remove_favorite_line,
    remove_favorite_stop,
    update_notification_settings,
    update_profile,
)

router = APIRouter(prefix="/me", tags=["User — Profile"])


def _raise(exc: ProfileError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------


@router.get(
    "",
    response_model=ProfileResponse,
    summary="Get current user profile",
)
async def get_me(
    current_user: User = Depends(get_current_active_user),
) -> ProfileResponse:
    """
    Returns the authenticated user's profile.
    Safe fields only — no password hash or internal delete metadata.
    """
    return ProfileResponse.model_validate(current_user)


@router.patch(
    "",
    response_model=ProfileResponse,
    summary="Update current user profile",
)
async def patch_me(
    data: ProfileUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    """
    Partially update the authenticated user's profile.

    Editable fields: full_name, email, phone.
    role and is_active cannot be changed through this endpoint.
    """
    payload = data.model_dump(exclude_none=True)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No update fields provided.",
        )
    try:
        user = await update_profile(current_user, payload, db)
        return ProfileResponse.model_validate(user)
    except ProfileError as exc:
        _raise(exc)


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change current user password",
)
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    Rotate the password for the authenticated user. Requires the current
    password — protects against an attacker who hijacks an open session.

    Accounts that signed up via Google (no `password_hash`) get a 400 with a
    hint to use the OAuth provider for password management.
    """
    if not current_user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Şifre belirleme bu hesap için kullanılamıyor — Google ile "
                "giriş yapıyorsun, şifreyi Google üzerinden yönetebilirsin."
            ),
        )
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mevcut şifre hatalı.",
        )
    if data.current_password == data.new_password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Yeni şifre eskisiyle aynı olamaz.",
        )

    current_user.password_hash = hash_password(data.new_password)
    await db.flush()
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Avatar
# ---------------------------------------------------------------------------

# Mirror of the same allowlist used by /admin/uploads — keep them in sync if
# either side changes. We accept the same three formats the admin uploader
# does so existing magic-byte sniffing and content-type validation logic
# stay portable across endpoints.
_AVATAR_MIMES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
_AVATAR_MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"RIFF", "image/webp"),
)
_AVATAR_SUBDIR = "avatars"


def _sniff_avatar_mime(head: bytes) -> str | None:
    for prefix, mime in _AVATAR_MAGIC:
        if head.startswith(prefix):
            if mime == "image/webp" and (len(head) < 12 or head[8:12] != b"WEBP"):
                continue
            return mime
    return None


@router.post(
    "/avatar",
    response_model=ProfileResponse,
    summary="Upload current user avatar",
)
async def upload_avatar(
    file: UploadFile = File(..., description="JPEG / PNG / WebP, up to 8 MB"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    """
    Stream the uploaded image to `media/avatars/<random>.<ext>`, persist the
    public URL on the user record, and return the refreshed profile.

    Validation matches the admin uploader: declared content-type must be in
    the allowlist AND the file's magic bytes must agree. Old avatar (if any)
    is best-effort deleted from disk after the new one is committed.
    """
    declared = (file.content_type or "").lower()
    if declared not in _AVATAR_MIMES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                "Yalnızca JPEG, PNG veya WebP profil fotoğrafı yükleyebilirsin. "
                f"Aldığımız: {declared or 'bilinmiyor'}"
            ),
        )

    head = await file.read(16)
    sniffed = _sniff_avatar_mime(head)
    if sniffed is None or sniffed != declared:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dosya türü uyuşmuyor — bozulmuş veya yanlış etiketlenmiş bir görsel.",
        )

    target_dir = Path(settings.media_dir) / _AVATAR_SUBDIR
    target_dir.mkdir(parents=True, exist_ok=True)

    ext = _AVATAR_MIMES[declared]
    name = f"{current_user.id}-{secrets.token_urlsafe(8)}{ext}"
    target = target_dir / name

    total = len(head)
    with target.open("wb") as out:
        out.write(head)
        while True:
            chunk = await file.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
            total += len(chunk)

    if total == 0:
        try:
            os.remove(target)
        except OSError:
            pass
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yüklenen dosya boş.",
        )

    new_url = f"/media/{_AVATAR_SUBDIR}/{name}"
    old_url = current_user.avatar_url
    current_user.avatar_url = new_url
    await db.flush()
    await db.commit()

    # Best-effort: delete the previous avatar file from disk after commit.
    if old_url and old_url.startswith(f"/media/{_AVATAR_SUBDIR}/"):
        old_name = old_url.rsplit("/", 1)[-1]
        old_path = target_dir / old_name
        try:
            if old_path.exists() and old_path != target:
                os.remove(old_path)
        except OSError:
            pass

    await db.refresh(current_user)
    return ProfileResponse.model_validate(current_user)


@router.delete(
    "/avatar",
    response_model=ProfileResponse,
    summary="Remove current user avatar",
)
async def delete_avatar(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    old_url = current_user.avatar_url
    current_user.avatar_url = None
    await db.flush()
    await db.commit()

    if old_url and old_url.startswith(f"/media/{_AVATAR_SUBDIR}/"):
        old_name = old_url.rsplit("/", 1)[-1]
        old_path = Path(settings.media_dir) / _AVATAR_SUBDIR / old_name
        try:
            if old_path.exists():
                os.remove(old_path)
        except OSError:
            pass

    await db.refresh(current_user)
    return ProfileResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# Account export & deletion
# ---------------------------------------------------------------------------


@router.get(
    "/export",
    summary="Export current user data as JSON",
)
async def export_me(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Return everything we hold on the user — profile, favourites, notification
    settings — in a single JSON payload. The mobile client offers this as a
    "Verilerimi indir" download (KVKK art. 11 / GDPR art. 15 right of
    access).
    """
    profile = ProfileResponse.model_validate(current_user).model_dump(mode="json")
    # `get_favorite_*` already return list-of-dict shapes — they prebuild the
    # join payload, so feed them straight into the Pydantic response model
    # for normalisation (datetimes → ISO strings) without re-mapping fields.
    fav_lines = [
        FavoriteLineResponse(**row).model_dump(mode="json")
        for row in await get_favorite_lines(current_user.id, db)
    ]
    fav_stops = [
        FavoriteStopResponse(**row).model_dump(mode="json")
        for row in await get_favorite_stops(current_user.id, db)
    ]
    settings_obj = await get_notification_settings(current_user.id, db)
    notif = NotificationSettingResponse.model_validate(settings_obj).model_dump(
        mode="json"
    )
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "profile": profile,
        "favorite_lines": fav_lines,
        "favorite_stops": fav_stops,
        "notification_settings": notif,
    }


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete current user account",
)
async def delete_me(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    Mark the user as soft-deleted. We do NOT hard-delete because:
      - Audit columns elsewhere still reference the user id.
      - 30-day grace period lets the user recover via support if they
        regret the action.

    Side effects:
      - `is_active = False`     — login refused immediately
      - `deleted_at = now()`    — soft-delete flag picked up by every query
      - All refresh tokens are revoked so any open sessions die on the
        next access-token refresh.
    """
    now = datetime.now(timezone.utc)
    current_user.is_active = False
    current_user.deleted_at = now
    # Burn refresh tokens so siblings sessions can't resurrect.
    for rt in current_user.refresh_tokens:
        if rt.revoked_at is None:
            rt.revoked_at = now
    await db.flush()
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Favorite lines
# ---------------------------------------------------------------------------


@router.get(
    "/favorite-lines",
    response_model=list[FavoriteLineResponse],
    summary="List favorite lines",
)
async def list_favorite_lines(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[FavoriteLineResponse]:
    """
    Returns all lines the user has added to favorites,
    ordered by most recently added first.
    Soft-deleted lines are excluded automatically.
    """
    rows = await get_favorite_lines(current_user.id, db)
    return [FavoriteLineResponse.model_validate(row) for row in rows]


@router.post(
    "/favorite-lines/{line_id}",
    status_code=status.HTTP_201_CREATED,
    summary="Add a line to favorites",
)
async def add_line_to_favorites(
    line_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Add a transit line to the user's favorites.

    - 404 if the line does not exist.
    - 409 if already in favorites.
    """
    try:
        await add_favorite_line(current_user.id, line_id, db)
        return {"detail": "Line added to favorites."}
    except ProfileError as exc:
        _raise(exc)


@router.delete(
    "/favorite-lines/{line_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Remove a line from favorites",
)
async def remove_line_from_favorites(
    line_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Remove a transit line from the user's favorites.

    - 404 if the line is not in this user's favorites.
    """
    try:
        await remove_favorite_line(current_user.id, line_id, db)
    except ProfileError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# Favorite stops
# ---------------------------------------------------------------------------


@router.get(
    "/favorite-stops",
    response_model=list[FavoriteStopResponse],
    summary="List favorite stops",
)
async def list_favorite_stops(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[FavoriteStopResponse]:
    """
    Returns all stops the user has added to favorites,
    ordered by most recently added first.
    Soft-deleted stops are excluded automatically.
    """
    rows = await get_favorite_stops(current_user.id, db)
    return [FavoriteStopResponse.model_validate(row) for row in rows]


@router.post(
    "/favorite-stops/{stop_id}",
    status_code=status.HTTP_201_CREATED,
    summary="Add a stop to favorites",
)
async def add_stop_to_favorites(
    stop_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Add a transit stop to the user's favorites.

    - 404 if the stop does not exist.
    - 409 if already in favorites.
    """
    try:
        await add_favorite_stop(current_user.id, stop_id, db)
        return {"detail": "Stop added to favorites."}
    except ProfileError as exc:
        _raise(exc)


@router.delete(
    "/favorite-stops/{stop_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Remove a stop from favorites",
)
async def remove_stop_from_favorites(
    stop_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Remove a transit stop from the user's favorites.

    - 404 if the stop is not in this user's favorites.
    """
    try:
        await remove_favorite_stop(current_user.id, stop_id, db)
    except ProfileError as exc:
        _raise(exc)


# ---------------------------------------------------------------------------
# Notification settings
# ---------------------------------------------------------------------------


@router.get(
    "/notification-settings",
    response_model=NotificationSettingResponse,
    summary="Get notification preferences",
)
async def get_notif_settings(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationSettingResponse:
    """
    Returns the user's notification preferences.
    A default row (all enabled) is created automatically if none exists yet.
    Response is cached in Redis for 60 seconds.
    """
    ns = await get_notification_settings(current_user.id, db)
    return NotificationSettingResponse.model_validate(ns)


@router.patch(
    "/notification-settings",
    response_model=NotificationSettingResponse,
    summary="Update notification preferences",
)
async def patch_notif_settings(
    data: NotificationSettingUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationSettingResponse:
    """
    Partially update the user's notification preferences.
    Only fields explicitly provided are changed.
    Redis cache is invalidated on success.
    """
    payload = data.model_dump(exclude_none=True)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No update fields provided.",
        )
    ns = await update_notification_settings(current_user.id, payload, db)
    return NotificationSettingResponse.model_validate(ns)
