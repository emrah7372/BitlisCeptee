#!/usr/bin/env python3
"""
BitlisCepte seed script.

Usage (inside Docker):
    python seed.py              # seed data (idempotent — safe to run multiple times)
    python seed.py --reset      # TRUNCATE all app data, then reseed from scratch
    python seed.py --check      # print current row counts without modifying anything

Examples:
    docker compose exec backend python seed.py
    docker compose exec backend python seed.py --reset
"""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Make sure the app package is importable when running from backend/.
# (When running inside Docker the working dir is /app, so this is a no-op.)
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import AsyncSessionLocal
from app.config import settings
from seed.seeders.users import seed_users
from seed.seeders.stops import seed_stops
from seed.seeders.lines import seed_lines
from seed.seeders.schedules import seed_schedules
from seed.seeders.vehicles import seed_vehicles
from seed.seeders.announcements import seed_announcements
from seed.seeders.favorites import seed_favorites

# Tables to truncate on --reset (order avoids FK violations).
# line_types are NOT included — they are managed by ensure_line_types_seeded() at startup.
_TRUNCATE_TABLES = [
    "vehicle_locations",
    "vehicle_trips",
    "vehicle_assignments",
    "schedule_times",
    "schedules",
    "announcement_lines",
    "announcements",
    "line_stops",
    "favorite_lines",
    "favorite_stops",
    "notification_settings",
    "push_tokens",
    "refresh_tokens",
    "vehicles",
    "lines",
    "stops",
    "users",
]

# Tables to check on --check
_CHECK_TABLES = [
    "users", "stops", "lines", "line_stops",
    "schedules", "schedule_times",
    "vehicles", "vehicle_assignments",
    "announcements", "announcement_lines",
    "favorite_lines", "favorite_stops",
]


# ---------------------------------------------------------------------------
# Reset
# ---------------------------------------------------------------------------

async def reset_database(db: AsyncSession) -> None:
    """TRUNCATE all app data tables.  Irreversible — use with caution."""
    print("⚠  Resetting database (truncating all app data)...")
    table_list = ", ".join(f'"{t}"' for t in _TRUNCATE_TABLES)
    await db.execute(text(f"TRUNCATE {table_list} RESTART IDENTITY CASCADE"))
    await db.commit()
    print("   Tables truncated.\n")


# ---------------------------------------------------------------------------
# Check
# ---------------------------------------------------------------------------

async def check_database() -> None:
    """Print current row counts for key tables."""
    print("Current database state:")
    print("-" * 36)
    async with AsyncSessionLocal() as db:
        for table in _CHECK_TABLES:
            row = (await db.execute(text(f'SELECT COUNT(*) FROM "{table}"'))).scalar()
            print(f"  {table:<28} {row:>6} rows")
    print()


# ---------------------------------------------------------------------------
# Main seed orchestrator
# ---------------------------------------------------------------------------

async def run_seed() -> None:
    """Run all seeders in dependency order inside a single transaction."""
    async with AsyncSessionLocal() as db:
        # 1 ── Users ──────────────────────────────────────────────────────────
        print("[1/7] Seeding users...")
        users = await seed_users(db)
        admin = users.get("admin")
        normal_user = users.get("user")
        if admin is None or normal_user is None:
            raise RuntimeError("Failed to resolve admin/user after seeding users.")

        # 2 ── Stops ──────────────────────────────────────────────────────────
        print("\n[2/7] Seeding stops...")
        stops = await seed_stops(db)

        # 3 ── Lines + LineStops ───────────────────────────────────────────────
        print("\n[3/7] Seeding lines and stop routes...")
        lines = await seed_lines(db, admin_id=admin.id, stops=stops)

        # 4 ── Schedules + ScheduleTimes ──────────────────────────────────────
        print("\n[4/7] Seeding schedules...")
        await seed_schedules(db, lines=lines)

        # 5 ── Vehicles + Assignments ─────────────────────────────────────────
        print("\n[5/7] Seeding vehicles...")
        await seed_vehicles(db, lines=lines, admin_id=admin.id)

        # 6 ── Announcements ──────────────────────────────────────────────────
        print("\n[6/7] Seeding announcements...")
        await seed_announcements(db, lines=lines, admin_id=admin.id)

        # 7 ── Favorites ──────────────────────────────────────────────────────
        print("\n[7/7] Seeding favorites and notification settings...")
        await seed_favorites(db, normal_user=normal_user, lines=lines, stops=stops)

        await db.commit()
        print("\n✅  Seed complete!\n")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""

    print("=" * 52)
    print("  BitlisCepte Seed Script")
    print("=" * 52)
    print(f"  Environment : {settings.environment}")
    print(f"  Database    : {settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}")
    print()

    if mode == "--check":
        await check_database()
        return

    if mode == "--reset":
        if settings.environment == "production":
            print("ERROR: --reset is not allowed in production.")
            sys.exit(1)
        async with AsyncSessionLocal() as db:
            await reset_database(db)

    await run_seed()


if __name__ == "__main__":
    asyncio.run(main())
