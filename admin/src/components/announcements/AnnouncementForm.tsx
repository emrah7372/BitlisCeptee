import { useState } from 'react'
import { clsx } from 'clsx'
import {
  SearchIcon,
  CheckSquareIcon,
  SquareIcon,
  PinIcon,
  ImageIcon,
  UploadCloudIcon,
  Link2Icon,
  Trash2Icon,
  Loader2Icon,
} from 'lucide-react'
import { announcementsService } from '@/services/announcements.service'
import { getApiError } from '@/lib/api'
import toast from 'react-hot-toast'
import type { AnnouncementCreate, AnnouncementType, LineResponse } from '@/types'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function FieldError({ msg }: { msg?: string }) {
  if (!msg) return null
  return <p className="mt-1 text-xs text-red-500">{msg}</p>
}

/** Convert datetime-local string (local) → ISO string or null */
function toIso(local: string): string | null {
  if (!local) return null
  return new Date(local).toISOString()
}

/** Convert ISO string → datetime-local string for <input type="datetime-local"> */
function toLocal(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  // datetime-local expects "YYYY-MM-DDTHH:MM"
  const pad = (n: number) => String(n).padStart(2, '0')
  return (
    `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}` +
    `T${pad(d.getHours())}:${pad(d.getMinutes())}`
  )
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  lines: LineResponse[]
  initialValues?: Partial<AnnouncementCreate>
  /**
   * Called with the form data plus a `publish` flag indicating which
   * button the operator pressed. The parent decides what to do with it
   * (create-then-publish, create-only, etc.) — the form itself stays
   * dumb about mutation order.
   */
  onSubmit: (data: AnnouncementCreate, opts: { publish: boolean }) => void
  onCancel: () => void
  isPending: boolean
  apiError?: string | null
  /**
   * In edit mode the "publish" button is pointless (publish/unpublish is
   * handled by separate admin actions on the row). Callers that edit an
   * existing announcement set this to hide the secondary button.
   */
  hidePublishAction?: boolean
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function AnnouncementForm({
  lines,
  initialValues,
  onSubmit,
  onCancel,
  hidePublishAction = false,
  isPending,
  apiError,
}: Props) {
  const [title,      setTitle]      = useState(initialValues?.title      ?? '')
  const [body,       setBody]       = useState(initialValues?.body       ?? '')
  const [type,       setType]       = useState<AnnouncementType>(initialValues?.type ?? 'general')
  const [priority,   setPriority]   = useState(initialValues?.priority   ?? 0)
  const [isPinned,   setIsPinned]   = useState(initialValues?.is_pinned  ?? false)
  const [imageUrl,   setImageUrl]   = useState(initialValues?.image_url  ?? '')
  const [uploading,  setUploading]  = useState(false)
  const [isDragging, setIsDragging] = useState(false)
  const [urlMode,    setUrlMode]    = useState(false)  // toggle manual URL input
  const [expiresAt,  setExpiresAt]  = useState(toLocal(initialValues?.expires_at))
  const [lineIds,    setLineIds]    = useState<string[]>(initialValues?.line_ids ?? [])
  const [lineSearch, setLineSearch] = useState('')

  const [errors, setErrors] = useState<Record<string, string>>({})

  /**
   * Handle a file dropped on the picker or chosen via the <input type=file>.
   * We validate client-side (mime + size) before the network call so the
   * operator gets immediate feedback instead of waiting for the server.
   */
  const handleFile = async (file: File | null) => {
    if (!file) return
    const ALLOWED = ['image/jpeg', 'image/png', 'image/webp']
    const MAX_BYTES = 8 * 1024 * 1024 // keep in sync with backend upload_max_bytes
    if (!ALLOWED.includes(file.type)) {
      toast.error('Sadece JPEG, PNG veya WebP görselleri yükleyebilirsin.')
      return
    }
    if (file.size > MAX_BYTES) {
      toast.error('Görsel 8 MB sınırını aşıyor. Önce boyutunu küçültmeyi dene.')
      return
    }
    setUploading(true)
    clearErr('image_url')
    try {
      const url = await announcementsService.uploadCoverImage(file)
      setImageUrl(url)
      toast.success('Kapak görseli yüklendi')
    } catch (err) {
      toast.error(getApiError(err))
    } finally {
      setUploading(false)
    }
  }

  const clearErr = (key: string) =>
    errors[key] && setErrors((e) => ({ ...e, [key]: '' }))

  const validate = (): boolean => {
    const e: Record<string, string> = {}
    if (!title.trim()) e.title = 'Başlık zorunludur'
    if (!body.trim())  e.body  = 'İçerik zorunludur'
    const trimmedUrl = imageUrl.trim()
    // Accept:
    //   - absolute http(s):// URLs pasted manually
    //   - server-relative /media/... URLs returned by our uploader
    // Anything else is a typo (e.g. "example.com" without scheme).
    if (
      trimmedUrl &&
      !/^https?:\/\//i.test(trimmedUrl) &&
      !trimmedUrl.startsWith('/media/')
    ) {
      e.image_url = 'Geçerli bir URL (http://, https:// veya /media/…)'
    }
    if (trimmedUrl.length > 512) {
      e.image_url = 'URL 512 karakteri geçemez'
    }
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const submit = (publish: boolean) => {
    if (!validate()) return
    onSubmit(
      {
        title:      title.trim(),
        body:       body.trim(),
        type,
        priority,
        is_pinned:  isPinned,
        image_url:  imageUrl.trim() || null,
        line_ids:   lineIds,
        expires_at: toIso(expiresAt),
      },
      { publish },
    )
  }

  // ── Line multi-select ──────────────────────────────────────────────────
  const filteredLines = lines.filter((l) => {
    const q = lineSearch.toLowerCase()
    return (
      l.code.toLowerCase().includes(q) ||
      l.name.toLowerCase().includes(q)
    )
  })

  const toggleLine = (id: string) =>
    setLineIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )

  const toggleAll = () => {
    if (lineIds.length === lines.length) setLineIds([])
    else setLineIds(lines.map((l) => l.id))
  }

  // Priority badge preview
  const priorityClass =
    priority >= 8 ? 'badge-red' : priority >= 4 ? 'badge-yellow' : 'badge-gray'

  const inp = (key: string) => clsx('input', errors[key] && 'input-error')

  return (
    <div className="space-y-4">
      {/* API error */}
      {apiError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {apiError}
        </div>
      )}

      {/* Title */}
      <div>
        <label className="label">
          Başlık <span className="text-red-500">*</span>
        </label>
        <input
          className={inp('title')}
          value={title}
          onChange={(e) => { setTitle(e.target.value); clearErr('title') }}
          placeholder="Duyuru başlığı"
          maxLength={150}
          autoFocus
        />
        <div className="mt-1 flex items-center justify-between">
          <FieldError msg={errors.title} />
          <span className="ml-auto text-xs text-gray-400">{title.length}/150</span>
        </div>
      </div>

      {/* Body */}
      <div>
        <label className="label">
          İçerik <span className="text-red-500">*</span>
        </label>
        <textarea
          className={clsx(inp('body'), 'min-h-[120px] resize-y')}
          value={body}
          onChange={(e) => { setBody(e.target.value); clearErr('body') }}
          placeholder="Duyuru detaylarını buraya yazın…"
        />
        <FieldError msg={errors.body} />
      </div>

      {/* Type + Priority */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">Tür</label>
          <select
            className="input"
            value={type}
            onChange={(e) => setType(e.target.value as AnnouncementType)}
          >
            <option value="general">Genel</option>
            <option value="disruption">Aksama</option>
            <option value="info">Bilgi</option>
          </select>
        </div>
        <div>
          <label className="label">
            Öncelik{' '}
            <span className={clsx('ml-1 rounded px-1.5 py-0.5 text-xs', priorityClass)}>
              {priority}
            </span>
          </label>
          <input
            type="range"
            min={0}
            max={10}
            step={1}
            value={priority}
            onChange={(e) => setPriority(Number(e.target.value))}
            className="mt-2 w-full accent-brand-600"
          />
          <div className="flex justify-between text-xs text-gray-400">
            <span>0 (Düşük)</span>
            <span>10 (Kritik)</span>
          </div>
        </div>
      </div>

      {/* Pin + Expires at */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-[auto,1fr]">
        <div>
          <label className="label">Sabitle</label>
          <button
            type="button"
            onClick={() => setIsPinned((v) => !v)}
            className={clsx(
              'flex h-[42px] w-full items-center justify-center gap-2 rounded-lg border px-3 text-sm font-medium transition-colors',
              isPinned
                ? 'border-brand-600 bg-brand-50 text-brand-700'
                : 'border-gray-200 bg-white text-gray-500 hover:bg-gray-50',
            )}
            title="Sabitlenen duyurular öncelik değerinden bağımsız olarak listenin en üstünde görünür"
          >
            <PinIcon className={clsx('h-4 w-4', isPinned && 'fill-current')} />
            {isPinned ? 'Sabitlendi' : 'Sabitle'}
          </button>
        </div>
        <div>
          <label className="label">Yayın Bitiş Tarihi (isteğe bağlı)</label>
          <input
            type="datetime-local"
            className="input"
            value={expiresAt}
            onChange={(e) => setExpiresAt(e.target.value)}
          />
          <p className="mt-1 text-xs text-gray-400">
            Boş bırakılırsa duyuru süresiz yayında kalır.
          </p>
        </div>
      </div>

      {/* Cover image — upload-first UI */}
      <div>
        <div className="flex items-center justify-between mb-1">
          <label className="label mb-0">Kapak Görseli (isteğe bağlı)</label>
          <div className="flex items-center gap-3 text-xs">
            {imageUrl.trim() && !uploading && (
              <button
                type="button"
                onClick={() => { setImageUrl(''); clearErr('image_url') }}
                className="inline-flex items-center gap-1 text-danger hover:underline"
                title="Kapak görselini kaldır"
              >
                <Trash2Icon className="h-3 w-3" />
                Kaldır
              </button>
            )}
            <button
              type="button"
              onClick={() => setUrlMode((v) => !v)}
              className="inline-flex items-center gap-1 text-ink-muted hover:text-ink-soft hover:underline"
            >
              <Link2Icon className="h-3 w-3" />
              {urlMode ? 'Yüklemeye dön' : 'URL ile ekle'}
            </button>
          </div>
        </div>

        {/* Preview (if we have an image) */}
        {imageUrl.trim() && !errors.image_url && (
          <div className="mb-2 overflow-hidden rounded-lg border border-surface-border bg-surface-card">
            <img
              src={imageUrl.trim()}
              alt="Kapak önizleme"
              className="h-40 w-full object-cover"
              onError={(e) => {
                (e.currentTarget as HTMLImageElement).style.display = 'none'
              }}
            />
          </div>
        )}

        {urlMode ? (
          /* Manual URL entry (secondary path) */
          <div className="relative">
            <ImageIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
            <input
              type="url"
              className={clsx(inp('image_url'), 'pl-9')}
              value={imageUrl}
              onChange={(e) => { setImageUrl(e.target.value); clearErr('image_url') }}
              placeholder="https://…/kapak.jpg"
              maxLength={512}
            />
          </div>
        ) : (
          /* Drag-and-drop / click-to-upload dropzone */
          <label
            htmlFor="cover-file-input"
            onDragOver={(e) => {
              e.preventDefault()
              if (!uploading) setIsDragging(true)
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(e) => {
              e.preventDefault()
              setIsDragging(false)
              if (uploading) return
              const file = e.dataTransfer.files?.[0] ?? null
              handleFile(file)
            }}
            className={clsx(
              'flex cursor-pointer flex-col items-center justify-center gap-1.5 rounded-lg border-2 border-dashed px-4 py-6 text-center transition-colors',
              uploading && 'pointer-events-none opacity-60',
              isDragging
                ? 'border-brand-500 bg-brand-50'
                : 'border-surface-border bg-surface-card hover:border-brand-400 hover:bg-brand-50/50',
            )}
          >
            {uploading ? (
              <>
                <Loader2Icon className="h-5 w-5 animate-spin text-brand-700" />
                <p className="text-sm font-semibold text-ink">Yükleniyor…</p>
              </>
            ) : (
              <>
                <UploadCloudIcon className="h-6 w-6 text-brand-700" />
                <p className="text-sm font-semibold text-ink">
                  Görseli buraya sürükle ya da{' '}
                  <span className="text-brand-700 underline">seç</span>
                </p>
                <p className="text-xs text-ink-muted">
                  JPEG · PNG · WebP, en fazla 8 MB
                </p>
              </>
            )}
            <input
              id="cover-file-input"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={(e) => {
                handleFile(e.target.files?.[0] ?? null)
                // Allow re-selecting the same file if the user removes + re-picks.
                e.currentTarget.value = ''
              }}
            />
          </label>
        )}

        <FieldError msg={errors.image_url} />
      </div>

      {/* Line multi-select */}
      <div>
        <div className="flex items-center justify-between mb-1">
          <label className="label mb-0">İlgili Hatlar</label>
          <div className="flex items-center gap-3">
            {lineIds.length > 0 && (
              <span className="text-xs text-brand-600 font-medium">
                {lineIds.length} hat seçili
              </span>
            )}
            <button
              type="button"
              onClick={toggleAll}
              className="text-xs text-gray-400 hover:text-gray-700 underline"
            >
              {lineIds.length === lines.length ? 'Tümünü kaldır' : 'Tümünü seç'}
            </button>
          </div>
        </div>

        {lines.length === 0 ? (
          <p className="text-xs text-gray-400 italic">Hat bulunamadı</p>
        ) : (
          <div className="rounded-lg border border-gray-200 bg-gray-50">
            {/* Search inside list */}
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
            <div className="max-h-40 overflow-y-auto p-1">
              {filteredLines.length === 0 ? (
                <p className="py-3 text-center text-xs text-gray-400">Sonuç yok</p>
              ) : (
                filteredLines.map((l) => {
                  const checked = lineIds.includes(l.id)
                  return (
                    <button
                      key={l.id}
                      type="button"
                      onClick={() => toggleLine(l.id)}
                      className={clsx(
                        'flex w-full items-center gap-2 rounded px-3 py-1.5 text-left text-sm transition-colors',
                        checked
                          ? 'bg-brand-50 text-brand-700'
                          : 'text-gray-700 hover:bg-white',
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
          </div>
        )}
      </div>

      {/* Actions.
          Two-button footer is intentional: in the field, operators almost
          always want to publish immediately but occasionally prepare a
          draft. Giving both as first-class options is faster than toggling
          a checkbox and preserves a guard-rail against accidental publish. */}
      <div className="flex flex-wrap justify-end gap-2 border-t border-gray-100 pt-4">
        <button
          type="button"
          onClick={onCancel}
          disabled={isPending}
          className="btn-secondary"
        >
          İptal
        </button>
        <button
          type="button"
          onClick={() => submit(false)}
          disabled={isPending}
          className="btn-secondary"
          title="Taslak olarak kaydet — kullanıcılara gitmez, daha sonra yayınlayabilirsin"
        >
          {isPending ? 'Kaydediliyor…' : 'Taslak Olarak Kaydet'}
        </button>
        {!hidePublishAction && (
          <button
            type="button"
            onClick={() => submit(true)}
            disabled={isPending}
            className="btn-primary"
            title="Kaydet ve hemen tüm kullanıcılara yayınla"
          >
            {isPending ? 'Kaydediliyor…' : 'Kaydet ve Yayınla'}
          </button>
        )}
      </div>
    </div>
  )
}
