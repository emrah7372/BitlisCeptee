from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.user import User
from seed.data import USERS


async def seed_users(db: AsyncSession) -> dict[str, User]:
    """
    Create the seed users (admin + regular user).
    Skips any user whose email already exists.

    Returns: {"admin": User, "user": User}
    """
    result: dict[str, User] = {}

    for u in USERS:
        existing = (
            await db.execute(select(User).where(User.email == u["email"]))
        ).scalar_one_or_none()

        if existing:
            print(f"  → {u['email']} already exists, skipping")
            result[u["role"]] = existing
            continue

        user = User(
            email=u["email"],
            full_name=u["full_name"],
            role=u["role"],
            password_hash=hash_password(u["password"]),
            is_active=True,
        )
        db.add(user)
        await db.flush()   # populate user.id before returning
        print(f"  ✓ {u['email']}  ({u['role']})")
        result[u["role"]] = user

    return result
