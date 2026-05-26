"""
Line route geometry — gerçek yol güzergahını OSRM üzerinden çeker.

- Kaynak: OSRM demo sunucusu (router.project-osrm.org).
- Cache:  Redis, TTL 7 gün (güzergah nadiren değişir).
- Fallback: OSRM başarısız olursa durakların düz çizgi birleşimi döner
  (client her koşulda bir polyline elde eder).
"""
from __future__ import annotations

import json as _json
import logging
import uuid
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.stop import LineStop
from app.redis_client import redis_client

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

OSRM_URL = "https://router.project-osrm.org/route/v1/driving/{coords}"
OSRM_TIMEOUT = 20.0
CACHE_KEY = "cache:v1:line:{line_id}:geometry"
CACHE_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


# ---------------------------------------------------------------------------
# DTO
# ---------------------------------------------------------------------------


@dataclass
class RouteGeometry:
    line_id: str
    source: str                 # "osrm" | "straight" | "empty"
    distance_m: float           # toplam mesafe, metre
    duration_s: float           # tahmini süre, saniye
    coordinates: list[list[float]]   # [[lat, lng], ...] — çizim sırası
    stop_indices: list[int]     # durak noktalarının coordinates içindeki index'i

    def to_dict(self) -> dict[str, Any]:
        return {
            "line_id": self.line_id,
            "source": self.source,
            "distance_m": self.distance_m,
            "duration_s": self.duration_s,
            "coordinates": self.coordinates,
            "stop_indices": self.stop_indices,
        }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _fetch_line_stop_coords(
    line_id: uuid.UUID, db: AsyncSession
) -> list[tuple[float, float]]:
    """Return [(lat, lng), ...] in route sequence — only stops with coords."""
    result = await db.execute(
        select(LineStop)
        .where(LineStop.line_id == line_id)
        .order_by(LineStop.sequence_order)
        .options(selectinload(LineStop.stop))
    )
    coords: list[tuple[float, float]] = []
    for ls in result.scalars().all():
        stop = ls.stop
        if stop is None or stop.latitude is None or stop.longitude is None:
            continue
        coords.append((float(stop.latitude), float(stop.longitude)))
    return coords


async def _call_osrm(waypoints: list[tuple[float, float]]) -> dict[str, Any] | None:
    """Query the OSRM demo server. Returns raw JSON or None on failure."""
    # OSRM uses lng,lat (not lat,lng); separated by ;
    coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for (lat, lng) in waypoints)
    url = OSRM_URL.format(coords=coord_str)
    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "false",
        "annotations": "false",
    }
    try:
        async with httpx.AsyncClient(timeout=OSRM_TIMEOUT) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        logger.warning("osrm_fetch_failed: %s", exc)
        return None
    except Exception as exc:  # noqa: BLE001
        logger.warning("osrm_unknown_error", exc_info=exc)
        return None

    if data.get("code") != "Ok":
        logger.warning("osrm_non_ok: %s", data.get("code"))
        return None
    return data


def _build_from_osrm(
    line_id: uuid.UUID,
    waypoints: list[tuple[float, float]],
    osrm_data: dict[str, Any],
) -> RouteGeometry | None:
    routes = osrm_data.get("routes") or []
    if not routes:
        return None
    route = routes[0]
    geom = (route.get("geometry") or {}).get("coordinates") or []
    # GeoJSON: [[lng, lat], ...] — convert to [[lat, lng], ...]
    flipped: list[list[float]] = [[c[1], c[0]] for c in geom if len(c) >= 2]
    if not flipped:
        return None

    # Match each waypoint to the nearest coordinate index in the geometry.
    # OSRM also returns per-waypoint snapping, but walking the geometry once
    # is simpler and robust.
    stop_indices: list[int] = []
    cursor = 0
    for wp_lat, wp_lng in waypoints:
        best_i = cursor
        best_d = _sq_dist(flipped[cursor], wp_lat, wp_lng)
        # walk forward from the last match — monotonic on a linear route
        for i in range(cursor + 1, len(flipped)):
            d = _sq_dist(flipped[i], wp_lat, wp_lng)
            if d < best_d:
                best_d = d
                best_i = i
        stop_indices.append(best_i)
        cursor = best_i

    return RouteGeometry(
        line_id=str(line_id),
        source="osrm",
        distance_m=float(route.get("distance") or 0.0),
        duration_s=float(route.get("duration") or 0.0),
        coordinates=flipped,
        stop_indices=stop_indices,
    )


def _sq_dist(point: list[float], lat: float, lng: float) -> float:
    dlat = point[0] - lat
    dlng = point[1] - lng
    return dlat * dlat + dlng * dlng


def _build_straight_line_fallback(
    line_id: uuid.UUID, waypoints: list[tuple[float, float]]
) -> RouteGeometry:
    """Fallback: polyline that just connects the stops in order."""
    coords = [[lat, lng] for (lat, lng) in waypoints]
    return RouteGeometry(
        line_id=str(line_id),
        source="straight",
        distance_m=0.0,
        duration_s=0.0,
        coordinates=coords,
        stop_indices=list(range(len(coords))),
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def get_line_route_geometry(
    line_id: uuid.UUID, db: AsyncSession, *, force_refresh: bool = False
) -> RouteGeometry:
    cache_key = CACHE_KEY.format(line_id=str(line_id))

    if not force_refresh:
        try:
            cached = await redis_client.get(cache_key)
            if cached:
                data = _json.loads(cached)
                return RouteGeometry(**data)
        except Exception as exc:  # noqa: BLE001
            logger.warning("route_geometry_cache_read_failed", exc_info=exc)

    waypoints = await _fetch_line_stop_coords(line_id, db)

    if not waypoints:
        return RouteGeometry(
            line_id=str(line_id),
            source="empty",
            distance_m=0.0,
            duration_s=0.0,
            coordinates=[],
            stop_indices=[],
        )

    if len(waypoints) == 1:
        lat, lng = waypoints[0]
        return RouteGeometry(
            line_id=str(line_id),
            source="straight",
            distance_m=0.0,
            duration_s=0.0,
            coordinates=[[lat, lng]],
            stop_indices=[0],
        )

    geometry: RouteGeometry | None = None
    osrm_data = await _call_osrm(waypoints)
    if osrm_data:
        geometry = _build_from_osrm(line_id, waypoints, osrm_data)

    if geometry is None:
        geometry = _build_straight_line_fallback(line_id, waypoints)

    try:
        await redis_client.setex(
            cache_key,
            CACHE_TTL_SECONDS,
            _json.dumps(geometry.to_dict()),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("route_geometry_cache_write_failed", exc_info=exc)

    return geometry
