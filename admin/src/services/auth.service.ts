import { api } from '@/lib/api'
import type { LoginRequest, TokenResponse, UserResponse } from '@/types'

export interface UpdateProfileRequest {
  full_name?: string | null
  email?: string | null
}

export interface ChangePasswordRequest {
  current_password: string
  new_password: string
}

export const authService = {
  login: (data: LoginRequest) =>
    api.post<TokenResponse>('/auth/login', data).then((r) => r.data),

  me: () =>
    api.get<UserResponse>('/auth/me').then((r) => r.data),

  // Profile read/write lives under /me (profile router). The /auth/me GET
  // returns the same payload, but PATCH and password change are only on
  // /me — keep both surfaces aligned with the backend.
  updateProfile: (data: UpdateProfileRequest) =>
    api.patch<UserResponse>('/me', data).then((r) => r.data),

  changePassword: (data: ChangePasswordRequest) =>
    api.post('/me/change-password', data),

  logout: (refreshToken: string) =>
    api.post('/auth/logout', { refresh_token: refreshToken }).catch(() => {
      // Logout is best-effort — clear local state regardless of server response
    }),
}
