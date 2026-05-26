import { useState } from 'react'
import { clsx } from 'clsx'
import { BusIcon, BuildingIcon, TruckIcon } from 'lucide-react'
import type { StopCreate, StopScope, StopVehicleType } from '@/types'

// ── Props ──────────────────────────────────────────────────────────────────

interface Props {
  /** Pre-filled values for edit mode. Leave undefined for create. */
  initialValues?: Partial<StopCreate>
  onSubmit: (data: StopCreate) => void
  onCancel: () => void
  isPending: boolean
  /** Server-side error to display inside the form (from useMutation). */
  apiError?: string | null
}

// ── Helpers ────────────────────────────────────────────────────────────────

function FieldError({ msg }: { msg?: string }) {
  if (!msg) return null
  return <p className="mt-1 text-xs text-red-500">{msg}</p>
}

// ── Component ──────────────────────────────────────────────────────────────

export default function StopForm({
  initialValues,
  onSubmit,
  onCancel,
  isPending,
  apiError,
}: Props) {
  // Coordinates tracked as strings to avoid NaN showing in inputs.
  // DB stores Numeric(11,8) — always format to 8 decimal places so trailing
  // zeros are visible and the user can see the full stored precision.
  const fmtCoord = (v: number) => v.toFixed(8)

  const [name,       setName]       = useState(initialValues?.name       ?? '')
  const [code,       setCode]       = useState(initialValues?.code       ?? '')
  const [lat,        setLat]        = useState(
    initialValues?.latitude  != null ? fmtCoord(initialValues.latitude)  : ''
  )
  const [lon,        setLon]        = useState(
    initialValues?.longitude != null ? fmtCoord(initialValues.longitude) : ''
  )
  const [isTerminal,   setIsTerminal]   = useState(initialValues?.is_terminal ?? false)
  const [scope,        setScope]        = useState<StopScope>(initialValues?.scope ?? 'city')
  const [vehicleType,  setVehicleType]  = useState<StopVehicleType | null>(
    initialValues?.vehicle_type ?? null,
  )

  const [errors, setErrors] = useState<Record<string, string>>({})

  const clearErr = (k: string) =>
    setErrors((e) => (e[k] ? { ...e, [k]: '' } : e))

  // Handles both period (38.4600584) and comma (38,4600584 — Turkish locale browsers)
  const parseCoord = (s: string) => parseFloat(s.trim().replace(',', '.'))

  const validate = (): boolean => {
    const e: Record<string, string> = {}

    if (!name.trim()) {
      e.name = 'Zorunlu alan'
    }

    const latNum = parseCoord(lat)
    if (!lat.trim() || isNaN(latNum)) {
      e.lat = 'Geçerli bir enlem giriniz'
    } else if (latNum < -90 || latNum > 90) {
      e.lat = '-90 ile 90 arasında olmalı'
    }

    const lonNum = parseCoord(lon)
    if (!lon.trim() || isNaN(lonNum)) {
      e.lon = 'Geçerli bir boylam giriniz'
    } else if (lonNum < -180 || lonNum > 180) {
      e.lon = '-180 ile 180 arasında olmalı'
    }

    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSubmit = () => {
    if (!validate()) return
    onSubmit({
      name:         name.trim(),
      code:         code.trim() || null,
      latitude:     parseCoord(lat),
      longitude:    parseCoord(lon),
      is_terminal:  isTerminal,
      scope,
      vehicle_type: vehicleType,
    })
  }

  const inp = (k: string) => clsx('input', errors[k] && 'input-error')

  return (
    <div className="space-y-4">

      {/* API / server error */}
      {apiError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {apiError}
        </div>
      )}

      {/* Row 0: scope selector */}
      <div>
        <label className="label">Kapsam</label>
        <div className="grid grid-cols-2 gap-2">
          {(
            [
              {
                value: 'city' as const,
                label: 'Şehir İçi',
                hint: 'Bitlis il/ilçe içinde toplu taşıma',
                icon: BusIcon,
              },
              {
                value: 'intercity' as const,
                label: 'Şehirler Arası',
                hint: 'Terminal ve il dışı hatlar',
                icon: BuildingIcon,
              },
            ]
          ).map((opt) => {
            const selected = scope === opt.value
            const Icon = opt.icon
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setScope(opt.value)}
                className={clsx(
                  'flex items-start gap-3 rounded-xl border px-3.5 py-3 text-left transition-all',
                  selected
                    ? 'border-brand-500 bg-brand-50 shadow-soft'
                    : 'border-surface-border bg-white hover:border-brand-300 hover:bg-surface-card',
                )}
                aria-pressed={selected}
              >
                <div
                  className={clsx(
                    'mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg',
                    selected
                      ? 'bg-brand-600 text-white'
                      : 'bg-surface-card text-ink-soft',
                  )}
                >
                  <Icon className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p
                    className={clsx(
                      'text-sm font-bold',
                      selected ? 'text-brand-800' : 'text-ink',
                    )}
                  >
                    {opt.label}
                  </p>
                  <p className="text-xs text-ink-soft">{opt.hint}</p>
                </div>
              </button>
            )
          })}
        </div>
      </div>

      {/* Row 1: name + code */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">
            Durak Adı <span className="text-red-500">*</span>
          </label>
          <input
            className={inp('name')}
            value={name}
            onChange={(e) => { setName(e.target.value); clearErr('name') }}
            placeholder="Bitlis Otogar"
          />
          <FieldError msg={errors.name} />
        </div>
        <div>
          <label className="label">Kod</label>
          <input
            className="input font-mono"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="BTC001"
            maxLength={20}
          />
        </div>
      </div>

      {/* Row 2: latitude + longitude */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">
            Enlem <span className="text-red-500">*</span>
          </label>
          <input
            type="text"
            inputMode="decimal"
            className={inp('lat')}
            value={lat}
            onChange={(e) => { setLat(e.target.value); clearErr('lat') }}
            placeholder="38.46005840"
          />
          <FieldError msg={errors.lat} />
        </div>
        <div>
          <label className="label">
            Boylam <span className="text-red-500">*</span>
          </label>
          <input
            type="text"
            inputMode="decimal"
            className={inp('lon')}
            value={lon}
            onChange={(e) => { setLon(e.target.value); clearErr('lon') }}
            placeholder="42.15102130"
          />
          <FieldError msg={errors.lon} />
        </div>
      </div>

      {/* Row 3: vehicle type */}
      <div>
        <label className="label">Taşıt Türü</label>
        <div className="grid grid-cols-4 gap-2">
          {(
            [
              { value: null,        label: 'Belirtilmemiş', icon: '—',   color: 'bg-gray-100 text-gray-500' },
              { value: 'bus',       label: 'Otobüs',        icon: '🚌',  color: 'bg-blue-50  text-blue-700' },
              { value: 'minibus',   label: 'Minibüs',       icon: '🚐',  color: 'bg-amber-50 text-amber-700' },
              { value: 'dolmus',    label: 'Dolmuş',        icon: '🚕',  color: 'bg-green-50 text-green-700' },
            ] as const
          ).map((opt) => {
            const selected = vehicleType === opt.value
            return (
              <button
                key={String(opt.value)}
                type="button"
                onClick={() => setVehicleType(opt.value)}
                className={clsx(
                  'flex flex-col items-center gap-1.5 rounded-xl border px-2 py-2.5 text-center transition-all',
                  selected
                    ? 'border-brand-500 bg-brand-50 shadow-soft'
                    : 'border-surface-border bg-white hover:border-brand-300 hover:bg-surface-card',
                )}
                aria-pressed={selected}
              >
                <span className={clsx('flex h-8 w-8 items-center justify-center rounded-lg text-base', opt.color)}>
                  {opt.icon}
                </span>
                <span className={clsx('text-xs font-semibold leading-tight', selected ? 'text-brand-800' : 'text-ink')}>
                  {opt.label}
                </span>
              </button>
            )
          })}
        </div>
      </div>

      {/* Row 4: terminal checkbox */}
      <label className="flex cursor-pointer select-none items-center gap-2.5">
        <input
          type="checkbox"
          checked={isTerminal}
          onChange={(e) => setIsTerminal(e.target.checked)}
          className="h-4 w-4 rounded border-gray-300 accent-brand-600"
        />
        <span className="text-sm font-medium text-gray-700">
          Terminal / ana durak
        </span>
        <span className="text-xs text-gray-400">(aktarma noktaları için işaretleyin)</span>
      </label>

      {/* Actions */}
      <div className="flex justify-end gap-2 border-t border-gray-100 pt-4">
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
          onClick={handleSubmit}
          disabled={isPending}
          className="btn-primary"
        >
          {isPending ? 'Kaydediliyor…' : 'Kaydet'}
        </button>
      </div>
    </div>
  )
}
