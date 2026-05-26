import { create } from 'zustand'
import type { UserResponse } from '@/types'

interface AuthState {
  user: UserResponse | null
  accessToken: string | null
  isAuthenticated: boolean

  setAuth: (user: UserResponse, accessToken: string, refreshToken: string) => void
  setUser: (user: UserResponse) => void
  clearAuth: () => void
}

// Hydrate from localStorage on first load so refreshes keep the session
const storedToken = localStorage.getItem('access_token')

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  accessToken: storedToken,
  isAuthenticated: !!storedToken,

  setAuth: (user, accessToken, refreshToken) => {
    localStorage.setItem('access_token', accessToken)
    localStorage.setItem('refresh_token', refreshToken)
    set({ user, accessToken, isAuthenticated: true })
  },

  setUser: (user) => set({ user }),

  clearAuth: () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    set({ user: null, accessToken: null, isAuthenticated: false })
  },
}))
