import { useState } from 'react'
import { clsx } from 'clsx'
import { useQuery } from '@tanstack/react-query'
import { RouteIcon } from 'lucide-react'
import { linesService } from '@/services/lines.service'
import type { VehicleCreate, VehicleType, VehicleStatus, LocationSource } from '@/types'

const VEHICLE_TYPE_OPTIONS: { value: VehicleType; label: string }[] = [
  { value: 'bus',     label: 'Otobüs' },
  { value: 'minibus', label: 'Minibüs' },
  { value: 'dolmus',  label: 'Dolmuş' },
]

const VEHICLE_STATUS_OPTIONS: { value: VehicleStatus; label: string; hint: string }[] = [
  { value: 'idle',        label: 'Boşta',    hint: 'Sefere hazır, atanabilir' },
  { value: 'active',      label: 'Aktif',    hint: 'Şu anda bir seferde' },
  { value: 'maintenance', label: 'Bakımda',  hint: 'Park halinde, atanmaz' },
]

const LOCATION_SOURCE_OPTIONS: { value: '' | LocationSource; label: string }[] = [
  { value: '',          label: '— Yapılandırılmamış —' },
  { value: 'phone',     label: 'Telefon (sürücü uygulaması)' },
  { value: 'simulator', label: 'Simülatör (test)' },
  { value: 'real_gps',  label: 'GPS Cihazı (donanım)' },
]

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  initialValues?: Partial<VehicleCreate>
  onSubmit: (data: VehicleCreate) => void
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

export default function VehicleForm({
  initialValues,
  onSubmit,
  onCancel,
  isPending,
  apiError,
}: Props) {
  const [form, setForm] = useState({
    code:            initialValues?.code            ?? '',
    plate:           initialValues?.plate           ?? '',
    model:           initialValues?.model           ?? '',
    capacity:        initialValues?.capacity        ?? '',
    tracker_id:      initialValues?.tracker_id      ?? '',
    vehicle_type:    (initialValues?.vehicle_type   ?? 'bus') as VehicleType,
    status:          (initialValues?.status         ?? 'idle') as VehicleStatus,
    location_source: (initialValues?.location_source ?? '') as '' | LocationSource,
    // "" → unassigned / "leave as is in edit mode" sentinel
    line_id:         initialValues?.line_id         ?? '',
  })

  const [errors, setErrors] = useState<Record<string, string>>({})

  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K] | string) => {
    setForm((f) => ({ ...f, [key]: value as (typeof form)[K] }))
    if (errors[key]) setErrors((e) => ({ ...e, [key]: '' }))
  }

  // Lines for the "Atanacak Hat" dropdown. Active only — an inactive line
  // would be rejected by the backend anyway.
  const { data: linesData, isLoading: linesLoading } = useQuery({
    queryKey: ['lines', 'for-vehicle-form'],
    queryFn: () => linesService.list({ is_active: true, limit: 200 }),
    staleTime: 5 * 60_000,
  })
  const lines = linesData?.items ?? []

  const validate = (): boolean => {
    const e: Record<string, string> = {}
    if (!form.plate.trim())          e.plate    = 'Plaka zorunludur'
    if (form.capacity !== '' && (isNaN(Number(form.capacity)) || Number(form.capacity) < 1)) {
      e.capacity = 'Geçerli bir kapasite girin (min 1)'
    }
    if (form.code.trim().length > 20) {
      e.code = 'Kod en fazla 20 karakter olabilir'
    }
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSubmit = () => {
    if (!validate()) return
    // The three-state mapping for the backend:
    //   "" → null (unassigned / explicit clear on edit)
    //   uuid → assign to that line
    onSubmit({
      code:            form.code.trim().toUpperCase() || null,
      plate:           form.plate.trim().toUpperCase(),
      model:           form.model.trim()              || null,
      capacity:        form.capacity !== ''           ? parseInt(String(form.capacity)) : null,
      tracker_id:      form.tracker_id.trim()         || null,
      vehicle_type:    form.vehicle_type,
      status:          form.status,
      location_source: form.location_source           || null,
      line_id:         form.line_id                   || null,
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

      {/* Code + Plate */}
      <div className="grid grid-cols-[140px_1fr] gap-4">
        <div>
          <label className="label">Kod</label>
          <input
            className={clsx(inp('code'), 'font-mono uppercase tracking-widest')}
            value={form.code}
            onChange={(e) => set('code', e.target.value.toUpperCase())}
            placeholder="BUS-01"
            maxLength={20}
          />
          <FieldError msg={errors.code} />
          <p className="mt-1 text-xs text-gray-400">Kısa tanımlayıcı (ops.)</p>
        </div>
        <div>
          <label className="label">
            Plaka <span className="text-red-500">*</span>
          </label>
          <input
            className={clsx(inp('plate'), 'font-mono uppercase tracking-widest')}
            value={form.plate}
            onChange={(e) => set('plate', e.target.value.toUpperCase())}
            placeholder="13 BC 001"
            maxLength={12}
            autoFocus
          />
          <FieldError msg={errors.plate} />
        </div>
      </div>

      {/* Vehicle type */}
      <div>
        <label className="label">Araç Tipi</label>
        <div className="grid grid-cols-3 gap-2">
          {VEHICLE_TYPE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => set('vehicle_type', opt.value)}
              className={clsx(
                'rounded-lg border px-3 py-2 text-sm font-medium transition',
                form.vehicle_type === opt.value
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Model + Capacity */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">Model</label>
          <input
            className="input"
            value={form.model}
            onChange={(e) => set('model', e.target.value)}
            placeholder="Mercedes Sprinter"
          />
        </div>
        <div>
          <label className="label">Kapasite (kişi)</label>
          <input
            type="number"
            className={inp('capacity')}
            value={form.capacity}
            onChange={(e) => set('capacity', e.target.value)}
            placeholder="20"
            min={1}
            max={500}
          />
          <FieldError msg={errors.capacity} />
        </div>
      </div>

      {/* Status */}
      <div>
        <label className="label">Operasyonel Durum</label>
        <div className="grid grid-cols-3 gap-2">
          {VEHICLE_STATUS_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => set('status', opt.value)}
              className={clsx(
                'rounded-lg border px-3 py-2 text-left text-sm font-medium transition',
                form.status === opt.value
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
              )}
            >
              <div>{opt.label}</div>
              <div className="text-[10px] font-normal text-gray-400 leading-tight mt-0.5">
                {opt.hint}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Tracker ID + Location source */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">GPS Takip ID</label>
          <input
            className="input font-mono"
            value={form.tracker_id}
            onChange={(e) => set('tracker_id', e.target.value)}
            placeholder="TRK-001"
          />
          <p className="mt-1 text-xs text-gray-400">
            Cihazın benzersiz kimliği (ops.)
          </p>
        </div>
        <div>
          <label className="label">Konum Kaynağı</label>
          <select
            className="input"
            value={form.location_source}
            onChange={(e) => set('location_source', e.target.value)}
          >
            {LOCATION_SOURCE_OPTIONS.map((opt) => (
              <option key={opt.value || 'none'} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
          <p className="mt-1 text-xs text-gray-400">
            GPS verisinin geldiği kaynak
          </p>
        </div>
      </div>

      {/* Line assignment */}
      <div>
        <label className="label">Atanacak Hat</label>
        <div className="relative">
          <RouteIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <select
            className="input pl-9"
            value={form.line_id}
            onChange={(e) => set('line_id', e.target.value)}
            disabled={linesLoading}
          >
            <option value="">— Hat atama (boş bırak) —</option>
            {lines.map((l) => (
              <option key={l.id} value={l.id}>
                Hat {l.code} — {l.name}
              </option>
            ))}
          </select>
        </div>
        <p className="mt-1 text-xs text-gray-400">
          Seçersen araç bu hatta atanır; boş bırakılırsa araç atamasız oluşturulur.
        </p>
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
