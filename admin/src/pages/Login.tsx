import { useState, type FormEvent } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { EyeIcon, EyeOffIcon, BusIcon, ShieldCheckIcon } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { authService } from '@/services/auth.service'
import { useAuthStore } from '@/store/authStore'
import { getApiError } from '@/lib/api'
import Spinner from '@/components/ui/Spinner'

/**
 * Login screen for the admin panel.
 *
 * Visual parity with the mobile Login screen (Van Gölü lake-gradient hero
 * on top, parchment-card form below) so the admin feels like the same
 * product. Login logic is unchanged — only the presentation was rebranded.
 */
export default function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { setAuth } = useAuthStore()
  const from = (location.state as { from?: Location })?.from?.pathname ?? '/dashboard'

  const [email, setEmail]       = useState('')
  const [password, setPassword] = useState('')
  const [showPwd, setShowPwd]   = useState(false)

  const loginMutation = useMutation({
    mutationFn: () => authService.login({ email, password }),
    onSuccess: async (tokens) => {
      localStorage.setItem('access_token', tokens.access_token)
      localStorage.setItem('refresh_token', tokens.refresh_token)
      try {
        const user = await authService.me()
        if (user.role !== 'admin') {
          localStorage.removeItem('access_token')
          localStorage.removeItem('refresh_token')
          toast.error('Bu panel sadece yöneticilere açıktır.')
          return
        }
        setAuth(user, tokens.access_token, tokens.refresh_token)
        navigate(from, { replace: true })
      } catch {
        localStorage.removeItem('access_token')
        localStorage.removeItem('refresh_token')
        toast.error('Kullanıcı bilgileri alınamadı.')
      }
    },
    onError: (error) => {
      toast.error(getApiError(error))
    },
  })

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (!email.trim() || !password.trim()) {
      toast.error('E-posta ve şifre gereklidir.')
      return
    }
    loginMutation.mutate()
  }

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-surface p-4">
      {/* Decorative gradient orbs — mirror the mobile lake/sunset palette */}
      <div className="pointer-events-none absolute -left-24 -top-24 h-72 w-72 rounded-full bg-brand-500/15 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-32 -right-24 h-80 w-80 rounded-full bg-accent-400/20 blur-3xl" />

      <div className="relative w-full max-w-md">
        {/* Hero — lake gradient, matches mobile AuthHero */}
        <div className="rounded-t-3xl bg-lake-gradient px-8 pb-14 pt-8 shadow-medium">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 ring-1 ring-white/30">
              <BusIcon className="h-6 w-6 text-white" />
            </div>
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-white/70">
                BitlisCepte
              </p>
              <h1 className="font-display text-2xl font-bold leading-tight text-white">
                Yönetim Paneli
              </h1>
            </div>
          </div>
          <p className="mt-4 max-w-sm text-sm leading-relaxed text-white/85">
            Hatları, durakları, seferleri ve duyuruları buradan yönet.
          </p>
        </div>

        {/* Form — overlaps the hero for a layered look */}
        <div className="-mt-8 rounded-2xl border border-surface-border bg-white p-7 shadow-medium">
          <h2 className="font-display text-xl font-bold text-ink">Giriş Yap</h2>
          <p className="mt-0.5 text-sm text-ink-soft">
            Yönetici hesabınla devam et.
          </p>

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="email" className="label">
                E-posta Adresi
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input"
                placeholder="admin@bitliscepte.com"
                disabled={loginMutation.isPending}
                autoFocus
              />
            </div>

            <div>
              <label htmlFor="password" className="label">
                Şifre
              </label>
              <div className="relative">
                <input
                  id="password"
                  type={showPwd ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input pr-11"
                  placeholder="••••••••"
                  disabled={loginMutation.isPending}
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-muted transition-colors hover:text-ink-soft"
                  tabIndex={-1}
                  aria-label={showPwd ? 'Şifreyi gizle' : 'Şifreyi göster'}
                >
                  {showPwd ? (
                    <EyeOffIcon className="h-4 w-4" />
                  ) : (
                    <EyeIcon className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loginMutation.isPending}
              className="btn-primary mt-2 w-full py-2.5"
            >
              {loginMutation.isPending ? (
                <>
                  <Spinner size="sm" />
                  Giriş yapılıyor…
                </>
              ) : (
                <>
                  <ShieldCheckIcon className="h-4 w-4" />
                  Giriş Yap
                </>
              )}
            </button>
          </form>
        </div>

        <p className="mt-6 text-center text-xs text-ink-muted">
          BitlisCepte © {new Date().getFullYear()}  ·  Yönetim arayüzü
        </p>
      </div>
    </div>
  )
}
