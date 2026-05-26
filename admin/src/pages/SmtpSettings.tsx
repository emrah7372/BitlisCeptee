import { useEffect, useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  MailIcon,
  ServerIcon,
  ShieldCheckIcon,
  SendIcon,
  CheckCircle2Icon,
  AlertCircleIcon,
  EyeIcon,
  EyeOffIcon,
  ZapIcon,
  ClockIcon,
  InfoIcon,
  RefreshCwIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import { smtpService, type EncryptionType, type SmtpSettingsUpdate } from '@/services/smtp.service'
import { getApiError } from '@/lib/api'
import PageHeader from '@/components/ui/PageHeader'
import SectionCard from '@/components/ui/SectionCard'
import Spinner from '@/components/ui/Spinner'

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface FormState {
  host: string
  port: string
  username: string
  password: string
  from_email: string
  from_name: string
  reply_to: string
  encryption: EncryptionType
  timeout: string
}

interface TestState {
  loading: boolean
  result: { success: boolean; message: string; latency_ms: number | null } | null
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function FieldError({ msg }: { msg?: string }) {
  if (!msg) return null
  return <p className="mt-1 text-xs text-red-500">{msg}</p>
}

function Label({ children, required }: { children: React.ReactNode; required?: boolean }) {
  return (
    <label className="label flex items-center gap-1">
      {children}
      {required && <span className="text-red-400">*</span>}
    </label>
  )
}

const PROVIDER_PRESETS: Array<{
  name: string
  host: string
  port: number
  encryption: EncryptionType
}> = [
  { name: 'Gmail',     host: 'smtp.gmail.com',     port: 587, encryption: 'starttls' },
  { name: 'Outlook',   host: 'smtp.office365.com',  port: 587, encryption: 'starttls' },
  { name: 'SendGrid',  host: 'smtp.sendgrid.net',   port: 587, encryption: 'starttls' },
  { name: 'Mailgun',   host: 'smtp.mailgun.org',    port: 587, encryption: 'starttls' },
  { name: 'Resend',    host: 'smtp.resend.com',     port: 587, encryption: 'starttls' },
]

// ---------------------------------------------------------------------------
// Connection test result badge
// ---------------------------------------------------------------------------

function TestResultBadge({
  result,
}: {
  result: { success: boolean; message: string; latency_ms: number | null } | null
}) {
  if (!result) return null

  return (
    <div
      className={clsx(
        'flex items-start gap-2 rounded-lg border px-4 py-3 text-sm',
        result.success
          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
          : 'border-red-200 bg-red-50 text-red-800',
      )}
    >
      {result.success ? (
        <CheckCircle2Icon className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
      ) : (
        <AlertCircleIcon className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />
      )}
      <div className="min-w-0">
        <p className="font-semibold">{result.success ? 'Başarılı' : 'Başarısız'}</p>
        <p className="mt-0.5 break-words text-xs opacity-80">{result.message}</p>
        {result.success && result.latency_ms !== null && (
          <p className="mt-1 text-xs opacity-60">{result.latency_ms} ms yanıt süresi</p>
        )}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Provider preset selector
// ---------------------------------------------------------------------------

function ProviderPresets({
  onSelect,
}: {
  onSelect: (host: string, port: number, encryption: EncryptionType) => void
}) {
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-400">
        Hızlı Seçim
      </p>
      <div className="flex flex-wrap gap-2">
        {PROVIDER_PRESETS.map((p) => (
          <button
            key={p.name}
            type="button"
            onClick={() => onSelect(p.host, p.port, p.encryption)}
            className="rounded-lg border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-gray-600
                       shadow-sm transition hover:border-teal-400 hover:bg-teal-50 hover:text-teal-700"
          >
            {p.name}
          </button>
        ))}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

export default function SmtpSettingsPage() {
  const [form, setForm] = useState<FormState>({
    host: '',
    port: '587',
    username: '',
    password: '',
    from_email: '',
    from_name: '',
    reply_to: '',
    encryption: 'starttls',
    timeout: '10',
  })
  const [showPassword, setShowPassword] = useState(false)
  const [errors, setErrors] = useState<Partial<Record<keyof FormState, string>>>({})
  const [connectionTest, setConnectionTest] = useState<TestState>({ loading: false, result: null })
  const [emailTestAddr, setEmailTestAddr] = useState('')
  const [emailTest, setEmailTest] = useState<TestState>({ loading: false, result: null })

  // -------------------------------------------------------------------------
  // Load current settings
  // -------------------------------------------------------------------------

  const { data: saved, isLoading } = useQuery({
    queryKey: ['smtp-settings'],
    queryFn: smtpService.getSettings,
    staleTime: 30_000,
  })

  useEffect(() => {
    if (!saved) return
    setForm({
      host: saved.host,
      port: String(saved.port),
      username: saved.username,
      password: '',            // never pre-fill the password field
      from_email: saved.from_email,
      from_name: saved.from_name,
      reply_to: saved.reply_to ?? '',
      encryption: saved.encryption,
      timeout: String(saved.timeout),
    })
  }, [saved])

  // -------------------------------------------------------------------------
  // Save mutation
  // -------------------------------------------------------------------------

  const saveMutation = useMutation({
    mutationFn: (payload: SmtpSettingsUpdate) => smtpService.saveSettings(payload),
    onSuccess: () => {
      toast.success('SMTP ayarları kaydedildi')
      setForm((f) => ({ ...f, password: '' }))
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // -------------------------------------------------------------------------
  // Helpers
  // -------------------------------------------------------------------------

  const set = (key: keyof FormState) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setForm((f) => ({ ...f, [key]: e.target.value }))
    if (errors[key]) setErrors((prev) => ({ ...prev, [key]: undefined }))
  }

  const applyPreset = (host: string, port: number, encryption: EncryptionType) => {
    setForm((f) => ({ ...f, host, port: String(port), encryption }))
  }

  const validate = (): boolean => {
    const e: Partial<Record<keyof FormState, string>> = {}
    if (!form.host.trim()) e.host = 'SMTP sunucu adresi zorunludur'
    const port = Number(form.port)
    if (!form.port || isNaN(port) || port < 1 || port > 65535)
      e.port = '1–65535 arası geçerli bir port girin'
    if (!form.from_email.trim()) e.from_email = 'Gönderici e-posta adresi zorunludur'
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.from_email))
      e.from_email = 'Geçerli bir e-posta adresi girin'
    if (form.reply_to && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.reply_to))
      e.reply_to = 'Geçerli bir e-posta adresi girin'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSave = () => {
    if (!validate()) return
    saveMutation.mutate({
      host: form.host.trim(),
      port: Number(form.port),
      username: form.username.trim(),
      password: form.password || null,
      from_email: form.from_email.trim(),
      from_name: form.from_name.trim(),
      reply_to: form.reply_to.trim() || null,
      encryption: form.encryption,
      timeout: Number(form.timeout) || 10,
    })
  }

  // -------------------------------------------------------------------------
  // Test connection
  // -------------------------------------------------------------------------

  const handleTestConnection = async () => {
    if (!form.host) {
      toast.error('SMTP sunucu adresi giriniz')
      return
    }
    setConnectionTest({ loading: true, result: null })
    try {
      const res = await smtpService.testConnection({
        host: form.host,
        port: Number(form.port) || 587,
        username: form.username,
        password: form.password || undefined,
        encryption: form.encryption,
        timeout: Number(form.timeout) || 10,
        use_saved_password: !form.password && Boolean(saved?.has_password),
      })
      setConnectionTest({ loading: false, result: res })
    } catch (e) {
      setConnectionTest({
        loading: false,
        result: { success: false, message: getApiError(e), latency_ms: null },
      })
    }
  }

  // -------------------------------------------------------------------------
  // Send test email
  // -------------------------------------------------------------------------

  const handleSendTestEmail = async () => {
    if (!emailTestAddr.trim()) {
      toast.error('Test e-posta adresi giriniz')
      return
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailTestAddr)) {
      toast.error('Geçerli bir e-posta adresi giriniz')
      return
    }
    setEmailTest({ loading: true, result: null })
    try {
      const res = await smtpService.sendTestEmail({ to_email: emailTestAddr.trim() })
      setEmailTest({ loading: false, result: res })
      if (res.success) toast.success('Test e-postası gönderildi!')
    } catch (e) {
      setEmailTest({
        loading: false,
        result: { success: false, message: getApiError(e), latency_ms: null },
      })
    }
  }

  // -------------------------------------------------------------------------
  // Render
  // -------------------------------------------------------------------------

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Spinner />
      </div>
    )
  }

  return (
    <div className="max-w-2xl space-y-6">
      <PageHeader
        title="Mail Sunucu Ayarları"
        subtitle="Platform genelinde kullanılan SMTP yapılandırması"
      />

      {/* Status banner */}
      {saved && (
        <div
          className={clsx(
            'flex items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium',
            saved.is_configured
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-amber-200 bg-amber-50 text-amber-800',
          )}
        >
          {saved.is_configured ? (
            <CheckCircle2Icon className="h-4 w-4 shrink-0 text-emerald-500" />
          ) : (
            <AlertCircleIcon className="h-4 w-4 shrink-0 text-amber-500" />
          )}
          {saved.is_configured
            ? `SMTP yapılandırılmış — ${saved.host}:${saved.port}`
            : 'SMTP henüz yapılandırılmamış. E-posta gönderimi devre dışı.'}
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* Server configuration                                               */}
      {/* ----------------------------------------------------------------- */}
      <SectionCard title="Sunucu Bağlantısı" icon={ServerIcon}>
        <div className="space-y-5">
          <ProviderPresets onSelect={applyPreset} />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <Label required>SMTP Sunucu (Host)</Label>
              <input
                className={clsx('input', errors.host && 'input-error')}
                value={form.host}
                onChange={set('host')}
                placeholder="smtp.example.com"
              />
              <FieldError msg={errors.host} />
            </div>
            <div>
              <Label required>Port</Label>
              <input
                type="number"
                className={clsx('input', errors.port && 'input-error')}
                value={form.port}
                onChange={set('port')}
                placeholder="587"
                min={1}
                max={65535}
              />
              <FieldError msg={errors.port} />
            </div>
          </div>

          {/* Encryption */}
          <div>
            <Label>Şifreleme Türü</Label>
            <div className="mt-1 grid grid-cols-3 gap-2">
              {(
                [
                  { value: 'starttls', label: 'STARTTLS', desc: 'Port 587 (önerilen)' },
                  { value: 'ssl',      label: 'SSL/TLS',  desc: 'Port 465' },
                  { value: 'none',     label: 'Şifresiz', desc: 'Yalnızca dahili' },
                ] as const
              ).map(({ value, label, desc }) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setForm((f) => ({ ...f, encryption: value }))}
                  className={clsx(
                    'flex flex-col items-center rounded-xl border-2 px-3 py-3 text-sm font-medium transition',
                    form.encryption === value
                      ? 'border-teal-500 bg-teal-50 text-teal-700'
                      : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300 hover:bg-gray-50',
                  )}
                >
                  <span>{label}</span>
                  <span className="mt-0.5 text-[10px] opacity-60">{desc}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Timeout */}
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div>
              <Label>
                <ClockIcon className="h-3.5 w-3.5 text-gray-400" />
                Zaman Aşımı (s)
              </Label>
              <input
                type="number"
                className="input"
                value={form.timeout}
                onChange={set('timeout')}
                min={1}
                max={120}
                placeholder="10"
              />
            </div>
          </div>
        </div>
      </SectionCard>

      {/* ----------------------------------------------------------------- */}
      {/* Authentication                                                     */}
      {/* ----------------------------------------------------------------- */}
      <SectionCard title="Kimlik Doğrulama" icon={ShieldCheckIcon}>
        <div className="space-y-4">
          <div>
            <Label>Kullanıcı Adı</Label>
            <input
              className="input"
              value={form.username}
              onChange={set('username')}
              placeholder="user@example.com"
              autoComplete="off"
            />
          </div>

          <div>
            <Label>Şifre</Label>
            {saved?.has_password && !form.password && (
              <p className="mb-1 flex items-center gap-1 text-xs text-gray-400">
                <InfoIcon className="h-3 w-3" />
                Kayıtlı şifre korunuyor — değiştirmek için yeni şifre girin
              </p>
            )}
            <div className="relative">
              <input
                type={showPassword ? 'text' : 'password'}
                className="input pr-10"
                value={form.password}
                onChange={set('password')}
                placeholder={saved?.has_password ? '••••••••  (değiştirmek için girin)' : '••••••••'}
                autoComplete="new-password"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
              >
                {showPassword ? (
                  <EyeOffIcon className="h-4 w-4" />
                ) : (
                  <EyeIcon className="h-4 w-4" />
                )}
              </button>
            </div>
          </div>
        </div>
      </SectionCard>

      {/* ----------------------------------------------------------------- */}
      {/* Sender identity                                                    */}
      {/* ----------------------------------------------------------------- */}
      <SectionCard title="Gönderici Bilgileri" icon={MailIcon}>
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <Label required>Gönderici E-posta</Label>
              <input
                type="email"
                className={clsx('input', errors.from_email && 'input-error')}
                value={form.from_email}
                onChange={set('from_email')}
                placeholder="noreply@bitliscepte.com"
              />
              <FieldError msg={errors.from_email} />
            </div>
            <div>
              <Label>Gönderici Adı</Label>
              <input
                className="input"
                value={form.from_name}
                onChange={set('from_name')}
                placeholder="BitlisCepte"
              />
            </div>
          </div>

          <div>
            <Label>Yanıt Adresi (Reply-To)</Label>
            <input
              type="email"
              className={clsx('input', errors.reply_to && 'input-error')}
              value={form.reply_to}
              onChange={set('reply_to')}
              placeholder="destek@bitliscepte.com (isteğe bağlı)"
            />
            <FieldError msg={errors.reply_to} />
          </div>
        </div>
      </SectionCard>

      {/* ----------------------------------------------------------------- */}
      {/* Test connection                                                    */}
      {/* ----------------------------------------------------------------- */}
      <SectionCard title="Bağlantı Testi" icon={ZapIcon}>
        <div className="space-y-4">
          <p className="text-sm text-gray-500">
            Form üzerindeki mevcut ayarlarla gerçek bir SMTP bağlantısı dener.
            Kayıtlı şifre varsa ve yeni şifre girilmediyse otomatik kullanılır.
          </p>

          <button
            type="button"
            onClick={handleTestConnection}
            disabled={connectionTest.loading || !form.host}
            className="btn-secondary flex items-center gap-2"
          >
            {connectionTest.loading ? (
              <Spinner size="sm" />
            ) : (
              <RefreshCwIcon className="h-4 w-4" />
            )}
            {connectionTest.loading ? 'Test ediliyor…' : 'Bağlantıyı Test Et'}
          </button>

          <TestResultBadge result={connectionTest.result} />
        </div>
      </SectionCard>

      {/* ----------------------------------------------------------------- */}
      {/* Send test email                                                    */}
      {/* ----------------------------------------------------------------- */}
      <SectionCard title="Test E-postası Gönder" icon={SendIcon}>
        <div className="space-y-4">
          <p className="text-sm text-gray-500">
            Kaydedilmiş SMTP yapılandırması üzerinden gerçek bir e-posta gönderir.
          </p>

          <div className="flex gap-3">
            <input
              type="email"
              className="input flex-1"
              value={emailTestAddr}
              onChange={(e) => setEmailTestAddr(e.target.value)}
              placeholder="test@example.com"
            />
            <button
              type="button"
              onClick={handleSendTestEmail}
              disabled={emailTest.loading || !saved?.is_configured}
              className="btn-secondary flex shrink-0 items-center gap-2"
            >
              {emailTest.loading ? <Spinner size="sm" /> : <SendIcon className="h-4 w-4" />}
              {emailTest.loading ? 'Gönderiliyor…' : 'Gönder'}
            </button>
          </div>

          {!saved?.is_configured && (
            <p className="flex items-center gap-1.5 text-xs text-amber-600">
              <AlertCircleIcon className="h-3.5 w-3.5" />
              Test e-postası göndermek için önce SMTP ayarlarını kaydediniz.
            </p>
          )}

          <TestResultBadge result={emailTest.result} />
        </div>
      </SectionCard>

      {/* ----------------------------------------------------------------- */}
      {/* Save button                                                        */}
      {/* ----------------------------------------------------------------- */}
      <div className="flex justify-end pb-6">
        <button
          type="button"
          onClick={handleSave}
          disabled={saveMutation.isPending}
          className="btn-primary flex items-center gap-2 px-8"
        >
          {saveMutation.isPending ? (
            <>
              <Spinner size="sm" />
              Kaydediliyor…
            </>
          ) : (
            <>
              <CheckCircle2Icon className="h-4 w-4" />
              Ayarları Kaydet
            </>
          )}
        </button>
      </div>
    </div>
  )
}
