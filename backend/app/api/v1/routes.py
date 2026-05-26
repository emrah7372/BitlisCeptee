from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.route import RoutePlanRequest, RoutePlanResponse
from app.services.route_service import RouteServiceError, plan_route

router = APIRouter()


def _raise(exc: RouteServiceError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.post(
    "/route/plan",
    response_model=RoutePlanResponse,
    tags=["Public — Routes"],
    summary="Plan a journey between two stops",
)
async def plan_journey(
    body: RoutePlanRequest,
    db: AsyncSession = Depends(get_db),
) -> RoutePlanResponse:
    """
    Plan a journey between an origin and a destination.

    For each end-point supply **either**:
    - `origin_stop_id` / `destination_stop_id` — exact stop UUID, **or**
    - `origin_lat` + `origin_lng` / `destination_lat` + `destination_lng` — nearest stop
      is resolved automatically.

    Returns route options sorted by type (direct first) then estimated duration.
    Each option includes per-step line and stop details plus an `estimated_total_min`.
    Transfer routes additionally include a `transfer_info` block.
    """
    try:
        return await plan_route(body, db)
    except RouteServiceError as exc:
        _raise(exc)
