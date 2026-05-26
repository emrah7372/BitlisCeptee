import { api } from '@/lib/api'
import type {
  LineDetailResponse,
  LineStopAdd,
  LineStopItem,
  LineStopReorderPayload,
} from '@/types'

/**
 * Route leg / direction. 'forward' is the outbound (origin → destination)
 * leg, 'backward' is the return. Backend defaults everywhere to 'forward'
 * for backwards compatibility — pass it explicitly when editing the
 * return leg.
 */
export type RouteDirection = 'forward' | 'backward'

export const lineRouteService = {
  /** Full line detail. `stops` is filtered to the requested leg. */
  getLineDetail: (lineId: string, direction: RouteDirection = 'forward') =>
    api
      .get<LineDetailResponse>(`/admin/lines/${lineId}`, {
        params: { direction },
      })
      .then((r) => r.data),

  /** Stops on a specific leg of the line, in sequence order. */
  getStops: (lineId: string, direction: RouteDirection = 'forward') =>
    api
      .get<LineStopItem[]>(`/admin/lines/${lineId}/stops`, {
        params: { direction },
      })
      .then((r) => r.data),

  /** Add a stop to a specific leg of the line route. */
  addStop: (
    lineId: string,
    data: LineStopAdd,
    direction: RouteDirection = 'forward',
  ) =>
    api
      .post<LineStopItem>(`/admin/lines/${lineId}/stops`, {
        ...data,
        direction,
      })
      .then((r) => r.data),

  /** Remove a stop from a leg by stop_id. */
  removeStop: (
    lineId: string,
    stopId: string,
    direction: RouteDirection = 'forward',
  ) =>
    api.delete(`/admin/lines/${lineId}/stops/${stopId}`, {
      params: { direction },
    }),

  /** Reorder all stops on a leg of the line route. */
  reorderStops: (
    lineId: string,
    payload: LineStopReorderPayload,
    direction: RouteDirection = 'forward',
  ) =>
    api
      .put<LineStopItem[]>(`/admin/lines/${lineId}/stops/reorder`, {
        ...payload,
        direction,
      })
      .then((r) => r.data),
}
