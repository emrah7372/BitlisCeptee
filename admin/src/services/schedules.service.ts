import { api } from '@/lib/api'
import type {
  AdminLineSchedulesResponse,
  PaginatedResponse,
  ScheduleCreate,
  ScheduleResponse,
  ScheduleTimeResponse,
  ScheduleUpdate,
  ScheduleWithTimesResponse,
} from '@/types'

export interface SchedulesListParams {
  line_id?: string
  skip?: number
  limit?: number
  is_active?: boolean | null
  day_type?: string
}

export const schedulesService = {
  list: (params: SchedulesListParams = {}) =>
    api
      .get<PaginatedResponse<ScheduleResponse>>('/admin/schedules', { params })
      .then((r) => r.data),

  getById: (id: string) =>
    api
      .get<ScheduleWithTimesResponse>(`/admin/schedules/${id}`)
      .then((r) => r.data),

  create: (data: ScheduleCreate) =>
    api.post<ScheduleResponse>('/admin/schedules', data).then((r) => r.data),

  update: (id: string, data: ScheduleUpdate) =>
    api.put<ScheduleResponse>(`/admin/schedules/${id}`, data).then((r) => r.data),

  setStatus: (id: string, is_active: boolean) =>
    api
      .patch<ScheduleResponse>(`/admin/schedules/${id}/status`, { is_active })
      .then((r) => r.data),

  delete: (id: string) => api.delete(`/admin/schedules/${id}`),

  // ── Times ─────────────────────────────────────────────────────────────────

  addTime: (scheduleId: string, departure_time: string, note?: string | null) =>
    api
      .post<ScheduleTimeResponse>(`/admin/schedules/${scheduleId}/times`, {
        departure_time,
        note: note || null,
      })
      .then((r) => r.data),

  deleteTime: (scheduleId: string, timeId: string) =>
    api.delete(`/admin/schedules/${scheduleId}/times/${timeId}`),

  /**
   * Atomically replace every departure time for a schedule. `times` is
   * an array of "HH:MM" or "HH:MM:SS" strings — the backend parses them
   * as `time` values and swaps the full set in one transaction.
   */
  replaceTimes: (scheduleId: string, times: string[]) =>
    api
      .put<ScheduleTimeResponse[]>(`/admin/schedules/${scheduleId}/times`, {
        times,
      })
      .then((r) => r.data),

  /**
   * Mobile-style grouped view of a line's timetable for the admin editor.
   * Includes inactive schedules so drafts can be rendered differently.
   */
  getLineTimetable: (lineId: string) =>
    api
      .get<AdminLineSchedulesResponse>(`/admin/lines/${lineId}/schedules`)
      .then((r) => r.data),
}
