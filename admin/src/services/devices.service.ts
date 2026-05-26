import { api } from '@/lib/api'
import type {
  DeviceCreate,
  DeviceCreatedResponse,
  DeviceResponse,
  DeviceTokenRotateResponse,
  DeviceUpdate,
  PaginatedResponse,
} from '@/types'

export interface DevicesListParams {
  skip?: number
  limit?: number
  is_active?: boolean | null
  vehicle_id?: string
}

export const devicesService = {
  list: (params: DevicesListParams = {}) =>
    api
      .get<PaginatedResponse<DeviceResponse>>('/admin/devices', { params })
      .then((r) => r.data),

  getById: (id: string) =>
    api.get<DeviceResponse>(`/admin/devices/${id}`).then((r) => r.data),

  // Returns the raw token in `token` — show it ONCE in a copy-once modal.
  create: (data: DeviceCreate) =>
    api.post<DeviceCreatedResponse>('/admin/devices', data).then((r) => r.data),

  update: (id: string, data: DeviceUpdate) =>
    api.patch<DeviceResponse>(`/admin/devices/${id}`, data).then((r) => r.data),

  delete: (id: string) => api.delete(`/admin/devices/${id}`),

  rotateToken: (id: string) =>
    api
      .post<DeviceTokenRotateResponse>(`/admin/devices/${id}/rotate`)
      .then((r) => r.data),
}
