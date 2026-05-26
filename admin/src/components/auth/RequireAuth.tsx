import { useEffect } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuthStore } from '@/store/authStore'
import { authService } from '@/services/auth.service'
import { FullPageSpinner } from '@/components/ui/Spinner'
import { useQuery } from '@tanstack/react-query'

/**
 * Wraps protected routes.
 * - If no token → redirect to /login
 * - If token exists → fetch /auth/me to validate and populate user state
 * - If user is not admin → redirect to /login with an error message
 */
export default function RequireAuth({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, setUser, clearAuth } = useAuthStore()
  const location = useLocation()

  const { data: user, isLoading, isError } = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: authService.me,
    enabled: isAuthenticated,
    staleTime: 5 * 60_000,
    retry: false,
  })

  useEffect(() => {
    if (user) setUser(user)
  }, [user, setUser])

  useEffect(() => {
    if (isError) clearAuth()
  }, [isError, clearAuth])

  // Role enforcement is also deferred to useEffect — never mutate the store
  // during render, otherwise React 18 strict-mode surfaces an error that
  // can silently unmount the tree (observed as a blank page on /dashboard).
  useEffect(() => {
    if (user && user.role !== 'admin') clearAuth()
  }, [user, clearAuth])

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  if (isLoading) return <FullPageSpinner />

  if (isError || (user && user.role !== 'admin')) {
    return <Navigate to="/login" replace />
  }

  return <>{children}</>
}
