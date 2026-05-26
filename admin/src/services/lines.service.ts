import { api } from '@/lib/api'
import type {
  LineCreate,
  LineDetailResponse,
  LineResponse,
  LineType,
  LineUpdate,
  PaginatedResponse,
} from '@/types'

export interface LinesListParams {
  skip?: number
  limit?: number
  type?: string
  is_active?: boolean | null
  search?: string
}

export const linesService = {
  getTypes: () =>
    api.get<LineType[]>('/line-types').then((r) => r.data),

  list: (params: LinesListParams = {}) =>
    api.get<PaginatedResponse<LineResponse>>('/admin/lines', { params }).then((r) => r.data),

  getById: (id: string) =>
    api.get<LineDetailResponse>(`/admin/lines/${id}`).then((r) => r.data),

  create: (data: LineCreate) =>
    api.post<LineResponse>('/admin/lines', data).then((r) => r.data),

  update: (id: string, data: LineUpdate) =>
    api.put<LineResponse>(`/admin/lines/${id}`, data).then((r) => r.data),

  setStatus: (id: string, is_active: boolean) =>
    api.patch<LineResponse>(`/admin/lines/${id}/status`, { is_active }).then((r) => r.data),

  delete: (id: string) =>
    api.delete(`/admin/lines/${id}`),
}
