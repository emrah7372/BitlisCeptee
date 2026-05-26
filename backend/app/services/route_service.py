from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.line import Line
from app.models.stop import Stop
from app.schemas.route import (
    LineBrief,
    RouteOption,
    RoutePlanRequest,
    RoutePlanResponse,
    RouteStep,
    StopBrief,
    TransferInfo,
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class RouteServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code


class StopNotFoundError(RouteServiceError):
    def __init__(self) -> None:
        super().__init__("Stop not found or inactive.", status_code=404)


class NoRouteFoundError(RouteServiceError):
    def __init__(self) -> None:
        super().__init__(
            "No route found between the given stops.", status_code=404
        )


# ---------------------------------------------------------------------------
# Internal data structures
# ---------------------------------------------------------------------------

@dataclass
class _StopNode:
    id: uuid.UUID
    name: str
    lat: float
    lng: float


@dataclass
class _LineData:
    id: uuid.UUID
    code: str
    name: str
    color_hex: str | None
    # Ordered list of (stop_id, estimated_duration_sec_from_prev_stop)
    ordered_stops: list[tuple[uuid.UUID, int | None]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )
    return R * 2 * math.asin(math.sqrt(a))


def _nearest_stop(stops: list[_StopNode], lat: float, lng: float) -> _StopNode:
    return min(stops, key=lambda s: _haversine_km(lat, lng, s.lat, s.lng))


def _duration_between(line: _LineData, from_idx: int, to_idx: int) -> int:
    """
    Sum estimated_duration_sec for segments [from_idx..to_idx-1].
    Falls back to 2 minutes per segment when data is missing.
    """
    total = 0
    for i in range(from_idx, to_idx):
        dur = line.ordered_stops[i][1]
        total += dur if dur is not None else 120  # 2-min fallback
    return total


def _has_real_duration(line: _LineData, from_idx: int, to_idx: int) -> bool:
    return any(
        line.ordered_stops[i][1] is not None for i in range(from_idx, to_idx)
    )


def _to_stop_brief(node: _StopNode) -> StopBrief:
    return StopBrief(id=node.id, name=node.name, latitude=node.lat, longitude=node.lng)


def _to_line_brief(line: _LineData) -> LineBrief:
    return LineBrief(id=line.id, code=line.code, name=line.name, color_hex=line.color_hex)


# ---------------------------------------------------------------------------
# Graph loading
# ---------------------------------------------------------------------------

async def _load_graph(
    db: AsyncSession,
) -> tuple[dict[uuid.UUID, _StopNode], list[_LineData]]:
    stop_rows = (
        await db.execute(
            select(Stop).where(Stop.is_active.is_(True), Stop.deleted_at.is_(None))
        )
    ).scalars().all()

    stops: dict[uuid.UUID, _StopNode] = {
        s.id: _StopNode(
            id=s.id,
            name=s.name,
            lat=float(s.latitude),
            lng=float(s.longitude),
        )
        for s in stop_rows
    }

    line_rows = (
        await db.execute(
            select(Line)
            .where(Line.is_active.is_(True), Line.deleted_at.is_(None))
            .options(selectinload(Line.line_stops))
        )
    ).scalars().all()

    lines: list[_LineData] = []
    for line in line_rows:
        sorted_ls = sorted(line.line_stops, key=lambda ls: ls.sequence_order)
        ordered = [
            (ls.stop_id, ls.estimated_duration_sec) for ls in sorted_ls
        ]
        lines.append(
            _LineData(
                id=line.id,
                code=line.code,
                name=line.name,
                color_hex=line.color_hex,
                ordered_stops=ordered,
            )
        )

    return stops, lines


# ---------------------------------------------------------------------------
# Routing algorithms
# ---------------------------------------------------------------------------

def _find_direct_routes(
    lines: list[_LineData],
    origin_id: uuid.UUID,
    dest_id: uuid.UUID,
) -> list[tuple[_LineData, int, int]]:
    """Return (line, origin_idx, dest_idx) for all direct routes."""
    results: list[tuple[_LineData, int, int]] = []
    for line in lines:
        stop_ids = [s[0] for s in line.ordered_stops]
        if origin_id not in stop_ids or dest_id not in stop_ids:
            continue
        oi = stop_ids.index(origin_id)
        di = stop_ids.index(dest_id)
        if oi < di:  # must travel in forward direction
            results.append((line, oi, di))
    return results


def _find_transfer_routes(
    lines: list[_LineData],
    origin_id: uuid.UUID,
    dest_id: uuid.UUID,
) -> list[tuple[_LineData, int, int, uuid.UUID, _LineData, int, int]]:
    """
    Return tuples of:
        (line1, origin_idx, transfer_idx_on_l1,
         transfer_stop_id,
         line2, transfer_idx_on_l2, dest_idx)
    """
    # Lines reachable from origin (line, origin_idx)
    origin_lines: list[tuple[_LineData, int]] = []
    for line in lines:
        stop_ids = [s[0] for s in line.ordered_stops]
        if origin_id in stop_ids:
            origin_lines.append((line, stop_ids.index(origin_id)))

    # Lines that reach destination (line, dest_idx)
    dest_lines: list[tuple[_LineData, int]] = []
    for line in lines:
        stop_ids = [s[0] for s in line.ordered_stops]
        if dest_id in stop_ids:
            dest_lines.append((line, stop_ids.index(dest_id)))

    results: list[tuple[_LineData, int, int, uuid.UUID, _LineData, int, int]] = []
    seen: set[tuple[uuid.UUID, uuid.UUID, uuid.UUID]] = set()

    for l1, oi in origin_lines:
        l1_stop_ids = [s[0] for s in l1.ordered_stops]
        # Stops reachable from origin on l1 (strictly after origin)
        reachable_from_origin: set[uuid.UUID] = set(l1_stop_ids[oi + 1:])

        for l2, di in dest_lines:
            if l1.id == l2.id:
                continue  # would be a direct route
            l2_stop_ids = [s[0] for s in l2.ordered_stops]

            # A valid transfer stop must appear on l2 before destination
            # AND appear on l1 after origin
            for l2_ti, ts_id in enumerate(l2_stop_ids[:di]):
                if ts_id not in reachable_from_origin:
                    continue
                l1_ti = l1_stop_ids.index(ts_id)
                if l1_ti <= oi:
                    continue
                key = (l1.id, ts_id, l2.id)
                if key in seen:
                    continue
                seen.add(key)
                results.append((l1, oi, l1_ti, ts_id, l2, l2_ti, di))

    return results


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

_TRANSFER_WAIT_MIN = 5
_MAX_TRANSFER_OPTIONS = 3


async def plan_route(
    request: RoutePlanRequest,
    db: AsyncSession,
) -> RoutePlanResponse:
    stops, lines = await _load_graph(db)

    if not stops:
        raise NoRouteFoundError()

    all_nodes = list(stops.values())

    # Resolve origin stop
    if request.origin_stop_id is not None:
        origin_node = stops.get(request.origin_stop_id)
        if not origin_node:
            raise StopNotFoundError()
    else:
        origin_node = _nearest_stop(all_nodes, request.origin_lat, request.origin_lng)  # type: ignore[arg-type]

    # Resolve destination stop
    if request.destination_stop_id is not None:
        dest_node = stops.get(request.destination_stop_id)
        if not dest_node:
            raise StopNotFoundError()
    else:
        dest_node = _nearest_stop(all_nodes, request.destination_lat, request.destination_lng)  # type: ignore[arg-type]

    if origin_node.id == dest_node.id:
        raise RouteServiceError(
            "Origin and destination are the same stop.", status_code=400
        )

    options: list[RouteOption] = []

    # --- Direct routes ---
    for line, oi, di in _find_direct_routes(lines, origin_node.id, dest_node.id):
        dur_sec = _duration_between(line, oi, di)
        real_data = _has_real_duration(line, oi, di)
        options.append(
            RouteOption(
                route_type="direct",
                steps=[
                    RouteStep(
                        line=_to_line_brief(line),
                        from_stop=_to_stop_brief(origin_node),
                        to_stop=_to_stop_brief(dest_node),
                        intermediate_stop_count=di - oi - 1,
                        estimated_duration_sec=dur_sec if real_data else None,
                    )
                ],
                estimated_total_min=max(1, round(dur_sec / 60)),
                transfer_info=None,
            )
        )

    # --- Transfer routes (up to _MAX_TRANSFER_OPTIONS best) ---
    transfer_candidates = _find_transfer_routes(lines, origin_node.id, dest_node.id)
    # Prefer routes with fewer combined stops
    transfer_candidates.sort(
        key=lambda t: (t[2] - t[1]) + (t[6] - t[5])
    )

    for l1, oi, l1_ti, ts_id, l2, l2_ti, di in transfer_candidates[:_MAX_TRANSFER_OPTIONS]:
        transfer_node = stops.get(ts_id)
        if not transfer_node:
            continue

        dur1 = _duration_between(l1, oi, l1_ti)
        dur2 = _duration_between(l2, l2_ti, di)
        real1 = _has_real_duration(l1, oi, l1_ti)
        real2 = _has_real_duration(l2, l2_ti, di)

        total_min = max(
            1, round((dur1 + dur2) / 60) + _TRANSFER_WAIT_MIN
        )

        options.append(
            RouteOption(
                route_type="transfer",
                steps=[
                    RouteStep(
                        line=_to_line_brief(l1),
                        from_stop=_to_stop_brief(origin_node),
                        to_stop=_to_stop_brief(transfer_node),
                        intermediate_stop_count=l1_ti - oi - 1,
                        estimated_duration_sec=dur1 if real1 else None,
                    ),
                    RouteStep(
                        line=_to_line_brief(l2),
                        from_stop=_to_stop_brief(transfer_node),
                        to_stop=_to_stop_brief(dest_node),
                        intermediate_stop_count=di - l2_ti - 1,
                        estimated_duration_sec=dur2 if real2 else None,
                    ),
                ],
                estimated_total_min=total_min,
                transfer_info=TransferInfo(
                    at_stop=_to_stop_brief(transfer_node),
                    estimated_wait_min=_TRANSFER_WAIT_MIN,
                ),
            )
        )

    if not options:
        raise NoRouteFoundError()

    # Direct routes first, then sort each group by duration
    options.sort(
        key=lambda o: (0 if o.route_type == "direct" else 1, o.estimated_total_min)
    )

    return RoutePlanResponse(
        origin=_to_stop_brief(origin_node),
        destination=_to_stop_brief(dest_node),
        options=options,
    )
