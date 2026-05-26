import { api } from '@/lib/api'
import type { AdminUserResponse, PaginatedResponse, UserRole } from '@/types'

export interface UsersListParams {
  skip?: number
  limit?: number
  search?: string
  role?: UserRole | null
  is_active?: boolean | null
}

export const usersService = {
  list: (params: UsersListParams = {}) =>
    api
      .get<PaginatedResponse<AdminUserResponse>>('/admin/users', { params })
      .then((r) => r.data),

  getById: (id: string) =>
    api.get<AdminUserResponse>(`/admin/users/${id}`).then((r) => r.data),

  setRole: (id: string, role: UserRole) =>
    api
      .patch<AdminUserResponse>(`/admin/users/${id}/role`, { role })
      .then((r) => r.data),

  setStatus: (id: string, is_active: boolean) =>
    api
      .patch<AdminUserResponse>(`/admin/users/${id}/status`, { is_active })
      .then((r) => r.data),
}
