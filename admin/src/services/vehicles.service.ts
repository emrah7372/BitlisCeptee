import { api } from '@/lib/api'
import type {
  PaginatedResponse,
  TripResponse,
  TripStartRequest,
  TripWithVehicleResponse,
  VehicleCreate,
  VehicleResponse,
  VehicleUpdate,
} from '@/types'

export interface VehiclesListParams {
  skip?: number
  limit?: number
  is_active?: boolean | null
  line_id?: string
  search?: string
}

export interface TripsListParams {
  vehicle_id?: string
  status?: string
  skip?: number
  limit?: number
}

export const vehiclesService = {
  list: (params: VehiclesListParams = {}) =>
    api
      .get<PaginatedResponse<VehicleResponse>>('/admin/vehicles', { params })
      .then((r) => r.data),

  getById: (id: string) =>
    api.get<VehicleResponse>(`/admin/vehicles/${id}`).then((r) => r.data),

  create: (data: VehicleCreate) =>
    api.post<VehicleResponse>('/admin/vehicles', data).then((r) => r.data),

  update: (id: string, data: VehicleUpdate) =>
    api.put<VehicleResponse>(`/admin/vehicles/${id}`, data).then((r) => r.data),

  setStatus: (id: string, is_active: boolean) =>
    api
      .patch<VehicleResponse>(`/admin/vehicles/${id}/status`, { is_active })
      .then((r) => r.data),

  delete: (id: string) => api.delete(`/admin/vehicles/${id}`),

  listTrips: (params: TripsListParams = {}) =>
    api
      .get<PaginatedResponse<TripWithVehicleResponse>>('/admin/trips', { params })
      .then((r) => r.data),

  startTrip: (vehicleId: string, data: TripStartRequest) =>
    api
      .post<TripResponse>(`/admin/vehicles/${vehicleId}/trips`, data)
      .then((r) => r.data),

  endTrip: (tripId: string) =>
    api
      .patch<TripResponse>(`/admin/trips/${tripId}/end`)
      .then((r) => r.data),

  cancelTrip: (tripId: string) =>
    api
      .patch<TripResponse>(`/admin/trips/${tripId}/cancel`)
      .then((r) => r.data),
}
