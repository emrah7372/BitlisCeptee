import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  UserIcon,
  KeyIcon,
  ServerIcon,
  CheckIcon,
  EyeIcon,
  EyeOffIcon,
  ShieldIcon,
  ActivityIcon,
  DatabaseIcon,
  ZapIcon,
  AlertCircleIcon,
  CheckCircle2Icon,
  ClockIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'
import { tr } from 'date-fns/locale'
import toast from 'react-hot-toast'
import { authService } from '@/services/auth.service'
import { healthService } from '@/services/health.service'
import { getApiError } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import PageHeader from '@/components/ui/PageHeader'
import SectionCard from '@/components/ui/SectionCard'
import Spinner from '@/components/ui/Spinner'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function FieldError({ msg }: { msg?: string }) {
  if (!msg) return null
  return <p className="mt-1 text-xs text-red-500">{msg}</p>
}

function InfoRow({
  label,
  value,
  last = false,
}: {
  label: string
  value: React.ReactNode
  last?: boolean
}) {
  return (
    <div
      className={clsx(
        'flex items-center justify-between py-3 text-sm',
        !last && 'border-b border-gray-100',
      )}
    >
      <dt className="text-gray-500">{label}</dt>
      <dd className="font-medium text-gray-900">{value}</dd>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Profile section
// ---------------------------------------------------------------------------

function ProfileSection() {
  const { user, setUser } = useAuthStore()
  const [editing,  setEditing]  = useState(false)
  const [fullName, setFullName] = useState(user?.full_name ?? '')
  const [email,    setEmail]    = useState(user?.email ?? '')
  const [errors,   setErrors]   = useState<Record<string, string>>({})

  const mutation = useMutation({
    mutationFn: () =>
      authService.updateProfile({
        full_name: fullName.trim() || null,
        email:     email.trim()    || null,
      }),
    onSuccess: (updated) => {
      setUser(updated)
      setEditing(false)
      toast.success('Profil güncellendi')
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const validate = () => {
    const e: Record<string, string> = {}
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      e.email = 'Geçerli bir e-posta adresi girin'
    }
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSave = () => {
    if (!validate()) return
    mutation.mutate()
  }

  const handleCancel = () => {
    setFullName(user?.full_name ?? '')
    setEmail(user?.email ?? '')
    setErrors({})
    setEditing(false)
  }

  return (
    <SectionCard
      title="Hesap Bilgileri"
      icon={UserIcon}
      actions={
        !editing ? (
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="btn-secondary btn-sm"
          >
            Düzenle
          </button>
        ) : undefined
      }
    >
      {!editing ? (
        <dl className="space-y-0">
          <InfoRow label="Ad Soyad" value={user?.full_name ?? '—'} />
          <InfoRow label="E-posta"  value={user?.email ?? '—'} />
          <InfoRow
            label="Rol"
            last
            value={
              <span
                className={clsx(
                  'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold',
                  user?.role === 'admin'
                    ? 'bg-purple-100 text-purple-700'
                    : 'bg-gray-100 text-gray-600',
                )}
              >
                <ShieldIcon className="h-3 w-3" />
                {user?.role === 'admin' ? 'Yönetici' : 'Kullanıcı'}
              </span>
            }
          />
        </dl>
      ) : (
        <div className="space-y-4">
          <div>
            <label className="label">Ad Soyad</label>
            <input
              className="input"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Adınız Soyadınız"
              autoFocus
            />
          </div>
          <div>
            <label className="label">E-posta</label>
            <input
              type="email"
              className={clsx('input', errors.email && 'input-error')}
              value={email}
              onChange={(e) => {
                setEmail(e.target.value)
                if (errors.email) setErrors((p) => ({ ...p, email: '' }))
              }}
              placeholder="ornek@email.com"
            />
            <FieldError msg={errors.email} />
          </div>
          <div className="flex gap-2 pt-1">
            <button
              type="button"
              onClick={handleCancel}
              disabled={mutation.isPending}
              className="btn-secondary"
            >
              İptal
            </button>
            <button
              type="button"
              onClick={handleSave}
              disabled={mutation.isPending}
              className="btn-primary"
            >
              {mutation.isPending ? (
                'Kaydediliyor…'
              ) : (
                <span className="flex items-center gap-1">
                  <CheckIcon className="h-4 w-4" />
                  Kaydet
                </span>
              )}
            </button>
          </div>
        </div>
      )}
    </SectionCard>
  )
}

// ---------------------------------------------------------------------------
// Change password section
// ---------------------------------------------------------------------------

function ChangePasswordSection() {
  const [current, setCurrent] = useState('')
  const [next,    setNext]    = useState('')
  const [confirm, setConfirm] = useState('')
  const [showPwd, setShowPwd] = useState(false)
  const [errors,  setErrors]  = useState<Record<string, string>>({})

  const mutation = useMutation({
    mutationFn: () =>
      authService.changePassword({
        current_password: current,
        new_password:     next,
      }),
    onSuccess: () => {
      toast.success('Şifre başarıyla değiştirildi')
      setCurrent('')
      setNext('')
      setConfirm('')
      setErrors({})
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const validate = () => {
    const e: Record<string, string> = {}
    if (!current)             e.current = 'Mevcut şifrenizi girin'
    if (!next)                e.next    = 'Yeni şifre girin'
    else if (next.length < 8) e.next    = 'En az 8 karakter olmalı'
    if (next !== confirm)     e.confirm = 'Şifreler eşleşmiyor'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const strengthLevel =
    next.length === 0 ? 0 :
    next.length < 6   ? 1 :
    next.length < 10  ? 2 : 3

  const strengthLabel = ['', 'Zayıf', 'Orta', 'Güçlü'][strengthLevel]
  const strengthColor = ['', 'bg-red-400', 'bg-amber-400', 'bg-emerald-500'][strengthLevel]

  // PwdField is defined at module scope (see end of file). Defining it
  // inline inside this component re-created the component identity on
  // every render, which made React unmount the input on every keystroke
  // and dropped focus — that's why typing was impossible.

  const clearError = (key: string) => {
    if (errors[key]) setErrors((p) => ({ ...p, [key]: '' }))
  }

  return (
    <SectionCard title="Şifre Değiştir" icon={KeyIcon}>
      <div className="space-y-4">
        <PwdField
          label="Mevcut Şifre"
          value={current}
          onChange={(v) => {
            setCurrent(v)
            clearError('current')
          }}
          showPwd={showPwd}
          onTogglePwd={() => setShowPwd((p) => !p)}
          error={errors.current}
          placeholder="••••••••"
        />
        <PwdField
          label="Yeni Şifre"
          value={next}
          onChange={(v) => {
            setNext(v)
            clearError('next')
          }}
          showPwd={showPwd}
          onTogglePwd={() => setShowPwd((p) => !p)}
          error={errors.next}
          placeholder="En az 8 karakter"
        />
        <PwdField
          label="Yeni Şifre (Tekrar)"
          value={confirm}
          onChange={(v) => {
            setConfirm(v)
            clearError('confirm')
          }}
          showPwd={showPwd}
          onTogglePwd={() => setShowPwd((p) => !p)}
          error={errors.confirm}
          placeholder="••••••••"
        />

        {/* Strength bar */}
        {next.length > 0 && (
          <div className="flex items-center gap-2">
            {[1, 2, 3].map((level) => (
              <div
                key={level}
                className={clsx(
                  'h-1.5 flex-1 rounded-full transition-colors',
                  strengthLevel >= level ? strengthColor : 'bg-gray-200',
                )}
              />
            ))}
            <span className="w-10 text-right text-xs text-gray-400">{strengthLabel}</span>
          </div>
        )}

        <button
          type="button"
          onClick={() => {
            if (!validate()) return
            mutation.mutate()
          }}
          disabled={mutation.isPending}
          className="btn-primary"
        >
          {mutation.isPending ? 'Değiştiriliyor…' : 'Şifreyi Değiştir'}
        </button>
      </div>
    </SectionCard>
  )
}

// ---------------------------------------------------------------------------
// Session info section
// ---------------------------------------------------------------------------

function SessionSection() {
  const { user } = useAuthStore()

  const sessionStart = (() => {
    try {
      const token = localStorage.getItem('access_token')
      if (!token) return null
      const payload = JSON.parse(atob(token.split('.')[1]))
      return payload.iat ? new Date(payload.iat * 1000) : null
    } catch {
      return null
    }
  })()

  return (
    <SectionCard title="Oturum Bilgisi" icon={ClockIcon}>
      <dl className="space-y-0">
        <InfoRow label="Oturum açan" value={user?.email ?? '—'} />
        <InfoRow
          label="Oturum başlangıcı"
          last
          value={
            sessionStart ? (
              formatDistanceToNow(sessionStart, { addSuffix: true, locale: tr })
            ) : (
              '—'
            )
          }
        />
      </dl>
    </SectionCard>
  )
}

// ---------------------------------------------------------------------------
// System health section
// ---------------------------------------------------------------------------

function DepIndicator({
  label,
  icon: Icon,
  status,
  detail,
}: {
  label: string
  icon: typeof DatabaseIcon
  status: 'ok' | 'error' | 'loading'
  detail?: string
}) {
  return (
    <div className="flex items-center justify-between py-3 text-sm border-b border-gray-100 last:border-0">
      <div className="flex items-center gap-2 text-gray-600">
        <Icon className="h-4 w-4 text-gray-400" />
        {label}
      </div>
      {status === 'loading' ? (
        <Spinner size="sm" />
      ) : status === 'ok' ? (
        <span className="flex items-center gap-1 text-xs font-medium text-emerald-600">
          <CheckCircle2Icon className="h-3.5 w-3.5" />
          Bağlı
        </span>
      ) : (
        <span
          className="flex items-center gap-1 text-xs font-medium text-red-600"
          title={detail}
        >
          <AlertCircleIcon className="h-3.5 w-3.5" />
          Hata
        </span>
      )}
    </div>
  )
}

function SystemHealthSection() {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['system-status'],
    queryFn:  healthService.getStatus,
    staleTime: 30_000,
    retry: false,
  })

  const overallOk = data?.status === 'ok'

  return (
    <SectionCard
      title="Sistem Durumu"
      icon={ActivityIcon}
      actions={
        <button
          type="button"
          onClick={() => refetch()}
          className="btn-secondary btn-sm"
        >
          Yenile
        </button>
      }
    >
      {/* Overall pill */}
      {!isLoading && (
        <div className="mb-4 flex items-center gap-2">
          <span
            className={clsx(
              'inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold',
              isError
                ? 'bg-amber-100 text-amber-700'
                : overallOk
                ? 'bg-emerald-100 text-emerald-700'
                : 'bg-red-100 text-red-700',
            )}
          >
            {isError ? (
              <>
                <AlertCircleIcon className="h-3.5 w-3.5" />
                Durum Alınamadı
              </>
            ) : overallOk ? (
              <>
                <CheckCircle2Icon className="h-3.5 w-3.5" />
                Sistem Normal
              </>
            ) : (
              <>
                <AlertCircleIcon className="h-3.5 w-3.5" />
                Sistem Bozuk
              </>
            )}
          </span>
          {data && (
            <span className="text-xs text-gray-400">
              v{data.version} · {data.environment}
            </span>
          )}
        </div>
      )}

      {/* Dependency rows */}
      <dl>
        <DepIndicator
          label="PostgreSQL"
          icon={DatabaseIcon}
          status={isLoading ? 'loading' : isError ? 'error' : (data?.dependencies.postgres.status ?? 'error')}
          detail={data?.dependencies.postgres.detail}
        />
        <DepIndicator
          label="Redis"
          icon={ZapIcon}
          status={isLoading ? 'loading' : isError ? 'error' : (data?.dependencies.redis.status ?? 'error')}
          detail={data?.dependencies.redis.detail}
        />
      </dl>

      {/* Live counts */}
      {data?.counts && (
        <div className="mt-4 grid grid-cols-2 gap-3">
          {[
            { label: 'Aktif Hat',     value: data.counts.active_lines },
            { label: 'Aktif Durak',   value: data.counts.active_stops },
            { label: 'Aktif Araç',    value: data.counts.active_vehicles },
            { label: 'Aktif Duyuru',  value: data.counts.active_announcements },
          ].map(({ label, value }) => (
            <div
              key={label}
              className="rounded-lg bg-gray-50 px-3 py-2.5 text-center"
            >
              <p className="text-lg font-bold text-gray-900 tabular-nums">{value}</p>
              <p className="text-xs text-gray-500">{label}</p>
            </div>
          ))}
        </div>
      )}
    </SectionCard>
  )
}

// ---------------------------------------------------------------------------
// API / panel info section
// ---------------------------------------------------------------------------

function AppInfoSection() {
  return (
    <SectionCard title="Uygulama Bilgileri" icon={ServerIcon}>
      <dl className="space-y-0">
        <InfoRow
          label="API Base URL"
          value={
            <span className="font-mono text-xs text-gray-700">
              {import.meta.env.VITE_API_URL ?? '/api/v1'}
            </span>
          }
        />
        <InfoRow
          label="Ortam"
          value={
            <span className={import.meta.env.PROD ? 'badge-green' : 'badge-yellow'}>
              {import.meta.env.PROD ? 'Production' : 'Development'}
            </span>
          }
        />
        <InfoRow
          label="Panel Versiyonu"
          last
          value={
            <span className="font-mono text-xs text-gray-500">v0.1.0</span>
          }
        />
      </dl>
    </SectionCard>
  )
}

// ---------------------------------------------------------------------------
// Reusable password field — module-scoped on purpose. When this lived inside
// `ChangePasswordSection` React saw a fresh component reference on every
// render, unmounted the underlying <input> after each keystroke, and the
// caret got reset to nothing — making the form unusable.
// ---------------------------------------------------------------------------

interface PwdFieldProps {
  label: string
  value: string
  onChange: (v: string) => void
  showPwd: boolean
  onTogglePwd: () => void
  error?: string
  placeholder?: string
}

function PwdField({
  label,
  value,
  onChange,
  showPwd,
  onTogglePwd,
  error,
  placeholder,
}: PwdFieldProps) {
  return (
    <div>
      <label className="label">{label}</label>
      <div className="relative">
        <input
          type={showPwd ? 'text' : 'password'}
          className={clsx('input pr-10', error && 'input-error')}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
        />
        <button
          type="button"
          onClick={onTogglePwd}
          className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
        >
          {showPwd ? <EyeOffIcon className="h-4 w-4" /> : <EyeIcon className="h-4 w-4" />}
        </button>
      </div>
      <FieldError msg={error} />
    </div>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function SettingsPage() {
  return (
    <div className="max-w-2xl space-y-6">
      <PageHeader title="Ayarlar" subtitle="Hesap, oturum ve sistem bilgileri" />
      <ProfileSection />
      <ChangePasswordSection />
      <SessionSection />
      <SystemHealthSection />
      <AppInfoSection />
    </div>
  )
}
