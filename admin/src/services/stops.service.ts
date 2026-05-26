import { api } from '@/lib/api'
import type {
  PaginatedResponse,
  StopCreate,
  StopResponse,
  StopScope,
  StopUpdate,
} from '@/types'

export interface StopsListParams {
  skip?: number
  limit?: number
  is_active?: boolean | null
  terminal_only?: boolean
  scope?: StopScope
  line_id?: string
  search?: string
}

export const stopsService = {
  list: (params: StopsListParams = {}) =>
    api.get<PaginatedResponse<StopResponse>>('/admin/stops', { params }).then((r) => r.data),

  getById: (id: string) =>
    api.get<StopResponse>(`/admin/stops/${id}`).then((r) => r.data),

  create: (data: StopCreate) =>
    api.post<StopResponse>('/admin/stops', data).then((r) => r.data),

  update: (id: string, data: StopUpdate) =>
    api.put<StopResponse>(`/admin/stops/${id}`, data).then((r) => r.data),

  setStatus: (id: string, is_active: boolean) =>
    api.patch<StopResponse>(`/admin/stops/${id}/status`, { is_active }).then((r) => r.data),

  delete: (id: string) =>
    api.delete(`/admin/stops/${id}`),
}
