from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.database import get_db
from app.models.user import User

router = APIRouter(prefix="/admin/users", tags=["Admin — Users"])


# ---------------------------------------------------------------------------
# Schemas (inline — keeps the file self-contained)
# ---------------------------------------------------------------------------

from datetime import datetime
from pydantic import BaseModel


class AdminUserOut(BaseModel):
    id: str
    email: str | None
    full_name: str | None
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaginatedUsers(BaseModel):
    items: list[AdminUserOut]
    total: int
    skip: int
    limit: int


class SetRoleBody(BaseModel):
    role: str  # "admin" | "user"


class SetStatusBody(BaseModel):
    is_active: bool


def _user_to_out(u: User) -> AdminUserOut:
    return AdminUserOut(
        id=str(u.id),
        email=u.email,
        full_name=u.full_name,
        role=u.role,
        is_active=u.is_active,
        created_at=u.created_at,
        updated_at=u.updated_at,
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("", response_model=PaginatedUsers)
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    role: str | None = Query(None),
    is_active: bool | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> PaginatedUsers:
    q = select(User).where(User.deleted_at.is_(None))

    if search:
        pattern = f"%{search}%"
        q = q.where(
            User.email.ilike(pattern) | User.full_name.ilike(pattern)
        )
    if role:
        q = q.where(User.role == role)
    if is_active is not None:
        q = q.where(User.is_active == is_active)

    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    rows = (await db.execute(q.order_by(User.created_at.desc()).offset(skip).limit(limit))).scalars().all()

    return PaginatedUsers(
        items=[_user_to_out(u) for u in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{user_id}", response_model=AdminUserOut)
async def get_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminUserOut:
    user = (
        await db.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return _user_to_out(user)


@router.patch("/{user_id}/role", response_model=AdminUserOut)
async def set_user_role(
    user_id: str,
    body: SetRoleBody,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminUserOut:
    if str(admin.id) == user_id:
        raise HTTPException(status_code=400, detail="Cannot change your own role.")
    if body.role not in ("admin", "user"):
        raise HTTPException(status_code=422, detail="Role must be 'admin' or 'user'.")

    user = (
        await db.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.role = body.role
    await db.commit()
    await db.refresh(user)
    return _user_to_out(user)


@router.patch("/{user_id}/status", response_model=AdminUserOut)
async def set_user_status(
    user_id: str,
    body: SetStatusBody,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminUserOut:
    if str(admin.id) == user_id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account.")

    user = (
        await db.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.is_active = body.is_active
    await db.commit()
    await db.refresh(user)
    return _user_to_out(user)
