import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  SendIcon,
  SearchIcon,
  CheckSquareIcon,
  SquareIcon,
  BellIcon,
  AlertCircleIcon,
  UsersIcon,
  RouteIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import { pushService } from '@/services/push.service'
import { linesService } from '@/services/lines.service'
import { getApiError } from '@/lib/api'
import { useConfirmStore } from '@/store/confirmStore'
import type { PushSendResult, SendPushRequest } from '@/types'
import PageHeader from '@/components/ui/PageHeader'
import Spinner from '@/components/ui/Spinner'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function FieldError({ msg }: { msg?: string }) {
  if (!msg) return null
  return <p className="mt-1 text-xs text-red-500">{msg}</p>
}

// ---------------------------------------------------------------------------
// Notification preview (mobile mockup)
// ---------------------------------------------------------------------------

function NotificationPreview({ title, body }: { title: string; body: string }) {
  const hasContent = title || body
  return (
    <div className="rounded-2xl border border-gray-200 bg-gray-100 p-4">
      <p className="mb-3 text-center text-xs font-medium uppercase tracking-wider text-gray-400">
        Ön İzleme
      </p>
      <div className="mx-auto max-w-[240px] rounded-2xl border border-gray-300 bg-white p-3 shadow-sm">
        <div
          className={clsx(
            'rounded-xl border border-gray-200 bg-gray-50 p-3 transition-opacity',
            !hasContent && 'opacity-40',
          )}
        >
          <div className="mb-1.5 flex items-center gap-2">
            <div className="flex h-5 w-5 items-center justify-center rounded bg-brand-600">
              <BellIcon className="h-3 w-3 text-white" />
            </div>
            <span className="text-[10px] font-semibold uppercase tracking-wide text-gray-500">
              BitlisCepte
            </span>
            <span className="ml-auto text-[10px] text-gray-400">şimdi</span>
          </div>
          <p className="text-xs font-semibold leading-snug text-gray-900">
            {title || 'Bildirim Başlığı'}
          </p>
          {(body || !title) && (
            <p className="mt-0.5 line-clamp-3 text-[11px] leading-snug text-gray-500">
              {body || 'Bildirim içeriği burada görünecek…'}
            </p>
          )}
        </div>
        <div className="mt-3 flex justify-center">
          <div className="h-1 w-16 rounded-full bg-gray-300" />
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Result banner shown after successful send
// ---------------------------------------------------------------------------

function SendResultBanner({
  result,
  onDismiss,
}: {
  result: PushSendResult
  onDismiss: () => void
}) {
  return (
    <div className="flex items-start justify-between gap-4 rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-4">
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-100">
          <BellIcon className="h-5 w-5 text-emerald-600" />
        </div>
        <div>
          <p className="font-semibold text-emerald-800">Bildirim Gönderildi!</p>
          <p className="mt-0.5 text-sm text-emerald-700">
            <strong>{result.sent.toLocaleString('tr-TR')}</strong> kullanıcının
            zil kutusuna düşürüldü.
            {result.failed > 0 && (
              <span className="ml-1 text-amber-700">
                ({result.failed} kullanıcıya iletilemedi)
              </span>
            )}
          </p>
        </div>
      </div>
      <button
        type="button"
        onClick={onDismiss}
        className="shrink-0 text-sm text-emerald-600 underline hover:text-emerald-800"
      >
        Kapat
      </button>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Send form tab
// ---------------------------------------------------------------------------

function SendFormTab() {
  const [title,         setTitle]         = useState('')
  const [body,          setBody]          = useState('')
  const [useLineFilter, setUseLineFilter] = useState(false)
  const [lineIds,       setLineIds]       = useState<string[]>([])
  const [lineSearch,    setLineSearch]    = useState('')
  const [errors,        setErrors]        = useState<Record<string, string>>({})
  const [sendResult,    setSendResult]    = useState<PushSendResult | null>(null)
  const showConfirm = useConfirmStore((s) => s.show)

  const { data: linesData } = useQuery({
    queryKey: ['lines', { limit: 200 }],
    queryFn:  () => linesService.list({ limit: 200 }),
    staleTime: Infinity,
  })
  const lines = linesData?.items ?? []

  const filteredLines = lines.filter((l) => {
    const q = lineSearch.toLowerCase()
    return l.code.toLowerCase().includes(q) || l.name.toLowerCase().includes(q)
  })

  const sendMutation = useMutation({
    mutationFn: (req: SendPushRequest) => pushService.send(req),
    onSuccess: (result) => {
      setSendResult(result)
      setTitle('')
      setBody('')
      setLineIds([])
      setUseLineFilter(false)
      toast.success(`Bildirim ${result.sent} kullanıcıya iletildi`)
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const validate = (): boolean => {
    const e: Record<string, string> = {}
    if (!title.trim())       e.title = 'Başlık zorunludur'
    if (!body.trim())        e.body  = 'İçerik zorunludur'
    if (title.length > 100)  e.title = 'En fazla 100 karakter olabilir'
    if (body.length  > 500)  e.body  = 'En fazla 500 karakter olabilir'
    if (useLineFilter && lineIds.length === 0)
      e.lines = 'En az bir hat seçin ya da "Tüm Kullanıcılar" modunu seçin'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSend = async () => {
    if (!validate()) return
    const targetLabel = useLineFilter
      ? `${lineIds.length} hattın kullanıcılarına`
      : 'tüm kullanıcılara'
    // Use the in-app ConfirmDialog instead of the browser's native
    // confirm() — matches the rest of the admin's visual language and
    // avoids the "localhost:3000 web sitesinin mesajı" OS prompt.
    const ok = await showConfirm({
      title: 'Bildirimi gönder?',
      message:
        `Bu bildirim ${targetLabel} gönderilecek.\n\n` +
        `Başlık: ${title}\nİçerik: ${body}`,
      confirmLabel: 'Gönder',
    })
    if (!ok) return

    sendMutation.mutate({
      title:    title.trim(),
      body:     body.trim(),
      line_ids: useLineFilter ? lineIds : [],
    })
  }

  const toggleLine = (id: string) =>
    setLineIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )

  const clearErr = (key: string) =>
    errors[key] && setErrors((e) => ({ ...e, [key]: '' }))

  return (
    <div className="space-y-5">
      {sendResult && (
        <SendResultBanner result={sendResult} onDismiss={() => setSendResult(null)} />
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">

        {/* Form */}
        <div className="lg:col-span-3 space-y-5">
          <div className="card p-6 space-y-5">
            {sendMutation.isError && (
              <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                <AlertCircleIcon className="mt-0.5 h-4 w-4 shrink-0" />
                {getApiError(sendMutation.error)}
              </div>
            )}

            {/* Title */}
            <div>
              <div className="mb-1 flex items-center justify-between">
                <label className="label mb-0">
                  Başlık <span className="text-red-500">*</span>
                </label>
                <span className={clsx('text-xs', title.length > 90 ? 'text-amber-500' : 'text-gray-400')}>
                  {title.length}/100
                </span>
              </div>
              <input
                className={clsx('input', errors.title && 'input-error')}
                value={title}
                onChange={(e) => { setTitle(e.target.value); clearErr('title') }}
                placeholder="Örn: Hat 1 güzergahında değişiklik"
                maxLength={100}
                autoFocus
              />
              <FieldError msg={errors.title} />
            </div>

            {/* Body */}
            <div>
              <div className="mb-1 flex items-center justify-between">
                <label className="label mb-0">
                  İçerik <span className="text-red-500">*</span>
                </label>
                <span className={clsx('text-xs', body.length > 450 ? 'text-amber-500' : 'text-gray-400')}>
                  {body.length}/500
                </span>
              </div>
              <textarea
                className={clsx('input min-h-[100px] resize-y', errors.body && 'input-error')}
                value={body}
                onChange={(e) => { setBody(e.target.value); clearErr('body') }}
                placeholder="Kullanıcılara iletmek istediğiniz mesajı yazın…"
                maxLength={500}
              />
              <FieldError msg={errors.body} />
            </div>

            {/* Target */}
            <div>
              <label className="label">Hedef Kitle</label>
              <div className="space-y-2">
                <label className="flex cursor-pointer items-center gap-3 rounded-lg border border-gray-200 px-4 py-3 hover:bg-gray-50">
                  <input
                    type="radio"
                    name="target"
                    checked={!useLineFilter}
                    onChange={() => { setUseLineFilter(false); setLineIds([]) }}
                    className="accent-brand-600"
                  />
                  <div className="flex items-center gap-2">
                    <UsersIcon className="h-4 w-4 text-brand-500" />
                    <div>
                      <p className="text-sm font-medium text-gray-900">Tüm Kullanıcılar</p>
                      <p className="text-xs text-gray-400">Uygulamayı yükleyen herkese gönder</p>
                    </div>
                  </div>
                </label>

                <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-gray-200 px-4 py-3 hover:bg-gray-50">
                  <input
                    type="radio"
                    name="target"
                    checked={useLineFilter}
                    onChange={() => setUseLineFilter(true)}
                    className="mt-0.5 accent-brand-600"
                  />
                  <div className="w-full">
                    <div className="mb-1 flex items-center gap-2">
                      <RouteIcon className="h-4 w-4 text-brand-500" />
                      <div>
                        <p className="text-sm font-medium text-gray-900">Belirli Hat Kullanıcıları</p>
                        <p className="text-xs text-gray-400">Seçilen hatları takip eden kullanıcılara gönder</p>
                      </div>
                    </div>
                    {useLineFilter && (
                      <div className="mt-3 rounded-lg border border-gray-200 bg-white">
                        <div className="relative border-b border-gray-200">
                          <SearchIcon className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-gray-400" />
                          <input
                            type="text"
                            value={lineSearch}
                            onChange={(e) => setLineSearch(e.target.value)}
                            placeholder="Hat ara…"
                            className="w-full bg-transparent py-2 pl-8 pr-3 text-sm outline-none"
                          />
                        </div>
                        <div className="max-h-44 overflow-y-auto p-1">
                          {filteredLines.length === 0 ? (
                            <p className="py-3 text-center text-xs text-gray-400">Sonuç yok</p>
                          ) : (
                            filteredLines.map((l) => {
                              const checked = lineIds.includes(l.id)
                              return (
                                <button
                                  key={l.id}
                                  type="button"
                                  onClick={() => { toggleLine(l.id); clearErr('lines') }}
                                  className={clsx(
                                    'flex w-full items-center gap-2 rounded px-3 py-2 text-left text-sm transition-colors',
                                    checked ? 'bg-brand-50 text-brand-700' : 'text-gray-700 hover:bg-gray-50',
                                  )}
                                >
                                  {checked ? (
                                    <CheckSquareIcon className="h-4 w-4 shrink-0 text-brand-600" />
                                  ) : (
                                    <SquareIcon className="h-4 w-4 shrink-0 text-gray-300" />
                                  )}
                                  <span className="font-medium">Hat {l.code}</span>
                                  <span className="truncate text-xs text-gray-400">{l.name}</span>
                                </button>
                              )
                            })
                          )}
                        </div>
                        {lineIds.length > 0 && (
                          <div className="border-t border-gray-100 px-3 py-2 text-xs font-medium text-brand-600">
                            {lineIds.length} hat seçili
                          </div>
                        )}
                      </div>
                    )}
                    <FieldError msg={errors.lines} />
                  </div>
                </label>
              </div>
            </div>

            {/* Send */}
            <div className="border-t border-gray-100 pt-4">
              <button
                type="button"
                onClick={handleSend}
                disabled={sendMutation.isPending}
                className="btn-primary w-full justify-center py-3 text-base"
              >
                {sendMutation.isPending ? (
                  <span className="flex items-center gap-2">
                    <Spinner size="sm" className="text-white" />
                    Gönderiliyor…
                  </span>
                ) : (
                  <span className="flex items-center gap-2">
                    <SendIcon className="h-5 w-5" />
                    Bildirimi Gönder
                  </span>
                )}
              </button>
              <p className="mt-2 text-center text-xs text-gray-400">
                Göndermeden önce onay ekranı gösterilecek
              </p>
            </div>
          </div>
        </div>

        {/* Right: preview + tips */}
        <div className="lg:col-span-2 space-y-4">
          <NotificationPreview title={title} body={body} />
          <div className="card p-5">
            <h3 className="mb-3 text-sm font-semibold text-gray-700">
              Etkili Bildirim İpuçları
            </h3>
            <ul className="space-y-2 text-xs text-gray-500">
              {[
                'Başlık kısa ve öz olsun (50 karakter altı ideal)',
                'Aksama bildirimleri için hat kodu ve saati belirtin',
                'Acil durumlarda "Tüm Kullanıcılar" hedefini tercih edin',
                'Hat bazlı hedefleme daha az rahatsız edici olur',
                'Gece 22:00 – 07:00 arası bildirimden kaçının',
              ].map((tip) => (
                <li key={tip} className="flex items-start gap-2">
                  <span className="mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-400" />
                  {tip}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}


// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function PushNotificationsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Bildirimler"
        subtitle="Uygulama kullanıcılarının zil kutusuna bildirim düşür"
      />
      <SendFormTab />
    </div>
  )
}
