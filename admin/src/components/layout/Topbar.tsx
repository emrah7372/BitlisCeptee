import { useState } from 'react'
import { MenuIcon, LogOutIcon, UserIcon, ChevronDownIcon } from 'lucide-react'
import { useAuthStore } from '@/store/authStore'
import { authService } from '@/services/auth.service'
import { useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'

interface Props {
  onMenuClick: () => void
}

export default function Topbar({ onMenuClick }: Props) {
  const { user, clearAuth } = useAuthStore()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)

  const handleLogout = async () => {
    const refreshToken = localStorage.getItem('refresh_token') ?? ''
    await authService.logout(refreshToken)
    clearAuth()
    toast.success('Çıkış yapıldı')
    navigate('/login', { replace: true })
  }

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-surface-border bg-surface-card/90 px-4 backdrop-blur sm:px-8">
      {/* Left: hamburger (mobile) */}
      <button
        onClick={onMenuClick}
        className="btn-ghost -ml-2 rounded-md p-2 lg:hidden"
        aria-label="Menüyü aç"
      >
        <MenuIcon className="h-5 w-5" />
      </button>

      {/* Spacer */}
      <div className="flex-1" />

      {/* Right: user menu */}
      <div className="relative">
        <button
          onClick={() => setMenuOpen((v) => !v)}
          className="flex items-center gap-2.5 rounded-xl border border-transparent px-2.5 py-1.5 text-sm transition-all hover:border-surface-border hover:bg-white"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-50 text-brand-800 ring-1 ring-brand-600/15">
            <UserIcon className="h-4 w-4" />
          </div>
          <span className="hidden max-w-[160px] truncate font-semibold text-ink sm:block">
            {user?.full_name ?? user?.email ?? 'Admin'}
          </span>
          <ChevronDownIcon className="h-4 w-4 text-ink-muted" />
        </button>

        {menuOpen && (
          <>
            <div
              className="fixed inset-0 z-10"
              onClick={() => setMenuOpen(false)}
              aria-hidden="true"
            />
            <div className="absolute right-0 z-20 mt-2 w-56 overflow-hidden rounded-xl border border-surface-border bg-white shadow-medium">
              <div className="border-b border-surface-border bg-surface-card px-4 py-3">
                <p className="text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                  Oturum Açıldı
                </p>
                <p className="mt-0.5 truncate text-sm font-semibold text-ink">
                  {user?.email ?? '—'}
                </p>
              </div>
              <button
                onClick={handleLogout}
                className="flex w-full items-center gap-2 px-4 py-2.5 text-sm font-semibold text-danger transition-colors hover:bg-danger-soft"
              >
                <LogOutIcon className="h-4 w-4" />
                Çıkış Yap
              </button>
            </div>
          </>
        )}
      </div>
    </header>
  )
}
