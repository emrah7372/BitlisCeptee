import { useState } from 'react'
import { clsx } from 'clsx'
import type { DayType, Direction, LineResponse, ScheduleCreate } from '@/types'

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

export const DAY_TYPE_OPTIONS: { value: DayType; label: string }[] = [
  { value: 'weekday',  label: 'Hafta İçi (Pzt–Cum)' },
  { value: 'saturday', label: 'Cumartesi' },
  { value: 'sunday',   label: 'Pazar' },
  { value: 'all',      label: 'Her Gün' },
]

export const DIRECTION_OPTIONS: { value: Direction; label: string }[] = [
  { value: 'forward',  label: 'Gidiş' },
  { value: 'backward', label: 'Dönüş' },
]

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  lines: LineResponse[]
  initialValues?: Partial<ScheduleCreate>
  /** When true, the line selector is hidden (edit mode keeps existing line) */
  hideLineSelect?: boolean
  onSubmit: (data: ScheduleCreate) => void
  onCancel: () => void
  isPending: boolean
  apiError?: string | null
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function FieldError({ msg }: { msg?: string }) {
  if (!msg) return null
  return <p className="mt-1 text-xs text-red-500">{msg}</p>
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function ScheduleForm({
  lines,
  initialValues,
  hideLineSelect = false,
  onSubmit,
  onCancel,
  isPending,
  apiError,
}: Props) {
  const [form, setForm] = useState<ScheduleCreate>({
    line_id:    initialValues?.line_id    ?? '',
    name:       initialValues?.name       ?? '',
    day_type:   initialValues?.day_type   ?? 'weekday',
    direction:  initialValues?.direction  ?? 'forward',
    valid_from: initialValues?.valid_from ?? null,
    valid_until: initialValues?.valid_until ?? null,
  })

  const [errors, setErrors] = useState<Record<string, string>>({})

  const set = <K extends keyof ScheduleCreate>(key: K, value: ScheduleCreate[K]) => {
    setForm((f) => ({ ...f, [key]: value }))
    if (errors[key]) setErrors((e) => ({ ...e, [key]: '' }))
  }

  const validate = (): boolean => {
    const e: Record<string, string> = {}
    if (!hideLineSelect && !form.line_id) e.line_id = 'Hat seçin'
    if (!form.name.trim())               e.name    = 'Zorunlu alan'
    if (form.valid_from && form.valid_until && form.valid_from > form.valid_until) {
      e.valid_until = 'Bitiş tarihi başlangıçtan önce olamaz'
    }
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSubmit = () => {
    if (!validate()) return
    onSubmit({
      ...form,
      valid_from:  form.valid_from  || null,
      valid_until: form.valid_until || null,
    })
  }

  const inp = (key: string) => clsx('input', errors[key] && 'input-error')

  return (
    <div className="space-y-4">
      {/* API error */}
      {apiError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {apiError}
        </div>
      )}

      {/* Line selector */}
      {!hideLineSelect && (
        <div>
          <label className="label">
            Hat <span className="text-red-500">*</span>
          </label>
          <select
            className={inp('line_id')}
            value={form.line_id}
            onChange={(e) => set('line_id', e.target.value)}
          >
            <option value="">— Hat seçin —</option>
            {lines.map((l) => (
              <option key={l.id} value={l.id}>
                Hat {l.code} — {l.name}
              </option>
            ))}
          </select>
          <FieldError msg={errors.line_id} />
        </div>
      )}

      {/* Tarife adı */}
      <div>
        <label className="label">
          Tarife Adı <span className="text-red-500">*</span>
        </label>
        <input
          className={inp('name')}
          value={form.name}
          onChange={(e) => set('name', e.target.value)}
          placeholder="Örn: Hafta İçi Gidiş Tarifesi"
        />
        <FieldError msg={errors.name} />
      </div>

      {/* Day type + Direction */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">
            Gün Tipi <span className="text-red-500">*</span>
          </label>
          <select
            className="input"
            value={form.day_type}
            onChange={(e) => set('day_type', e.target.value as DayType)}
          >
            {DAY_TYPE_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">
            Yön <span className="text-red-500">*</span>
          </label>
          <select
            className="input"
            value={form.direction}
            onChange={(e) => set('direction', e.target.value as Direction)}
          >
            {DIRECTION_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Validity range */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">Geçerlilik Başlangıcı</label>
          <input
            type="date"
            className={inp('valid_from')}
            value={form.valid_from ?? ''}
            onChange={(e) => set('valid_from', e.target.value || null)}
          />
          <FieldError msg={errors.valid_from} />
        </div>
        <div>
          <label className="label">Geçerlilik Bitişi</label>
          <input
            type="date"
            className={inp('valid_until')}
            value={form.valid_until ?? ''}
            onChange={(e) => set('valid_until', e.target.value || null)}
          />
          <FieldError msg={errors.valid_until} />
        </div>
      </div>

      {/* Actions */}
      <div className="flex justify-end gap-2 border-t border-gray-100 pt-4">
        <button type="button" onClick={onCancel} disabled={isPending} className="btn-secondary">
          İptal
        </button>
        <button type="button" onClick={handleSubmit} disabled={isPending} className="btn-primary">
          {isPending ? 'Kaydediliyor…' : 'Kaydet'}
        </button>
      </div>
    </div>
  )
}
