import { useState } from 'react'
import { clsx } from 'clsx'
import type { LineCreate, LineType } from '@/types'

// ── Props ──────────────────────────────────────────────────────────────────

interface Props {
  /** Pre-filled values for edit mode. Leave undefined for create. */
  initialValues?: Partial<LineCreate>
  types: LineType[]
  onSubmit: (data: LineCreate) => void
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

export default function LineForm({
  initialValues,
  types,
  onSubmit,
  onCancel,
  isPending,
  apiError,
}: Props) {
  const defaultType = types[0]?.code ?? 'city'

  const [form, setForm] = useState<LineCreate>({
    code:              initialValues?.code              ?? '',
    name:              initialValues?.name              ?? '',
    line_type_code:    initialValues?.line_type_code    ?? defaultType,
    origin_label:      initialValues?.origin_label      ?? '',
    destination_label: initialValues?.destination_label ?? '',
    color_hex:         initialValues?.color_hex         ?? null,
    operator_notes:    initialValues?.operator_notes    ?? null,
  })

  const [errors, setErrors] = useState<Record<string, string>>({})

  // Helper: update a single field and clear its error
  const set = <K extends keyof LineCreate>(key: K, value: LineCreate[K]) => {
    setForm((f) => ({ ...f, [key]: value }))
    if (errors[key]) setErrors((e) => ({ ...e, [key]: '' }))
  }

  const validate = (): boolean => {
    const e: Record<string, string> = {}
    if (!form.code.trim())              e.code              = 'Zorunlu alan'
    if (!form.name.trim())              e.name              = 'Zorunlu alan'
    if (!form.origin_label.trim())      e.origin_label      = 'Zorunlu alan'
    if (!form.destination_label.trim()) e.destination_label = 'Zorunlu alan'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSubmit = () => {
    if (!validate()) return
    onSubmit({
      ...form,
      color_hex:      form.color_hex      || null,
      operator_notes: form.operator_notes || null,
    })
  }

  const inp = (key: string) => clsx('input', errors[key] && 'input-error')

  return (
    <div className="space-y-4">

      {/* API / server error */}
      {apiError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {apiError}
        </div>
      )}

      {/* Row 1: code + type */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">
            Hat Kodu <span className="text-red-500">*</span>
          </label>
          <input
            className={inp('code')}
            value={form.code}
            onChange={(e) => set('code', e.target.value)}
            placeholder="1"
            maxLength={20}
          />
          <FieldError msg={errors.code} />
        </div>
        <div>
          <label className="label">
            Hat Tipi <span className="text-red-500">*</span>
          </label>
          <select
            className="input"
            value={form.line_type_code}
            onChange={(e) => set('line_type_code', e.target.value)}
          >
            {types.map((t) => (
              <option key={t.code} value={t.code}>
                {t.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Row 2: name */}
      <div>
        <label className="label">
          Hat Adı <span className="text-red-500">*</span>
        </label>
        <input
          className={inp('name')}
          value={form.name}
          onChange={(e) => set('name', e.target.value)}
          placeholder="Hat 1 — Otogar Merkez"
        />
        <FieldError msg={errors.name} />
      </div>

      {/* Row 3: origin + destination */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">
            Kalkış Noktası <span className="text-red-500">*</span>
          </label>
          <input
            className={inp('origin_label')}
            value={form.origin_label}
            onChange={(e) => set('origin_label', e.target.value)}
            placeholder="Bitlis Otogar"
          />
          <FieldError msg={errors.origin_label} />
        </div>
        <div>
          <label className="label">
            Varış Noktası <span className="text-red-500">*</span>
          </label>
          <input
            className={inp('destination_label')}
            value={form.destination_label}
            onChange={(e) => set('destination_label', e.target.value)}
            placeholder="Merkez"
          />
          <FieldError msg={errors.destination_label} />
        </div>
      </div>

      {/* Row 4: color picker */}
      <div>
        <label className="label">Renk</label>
        <div className="flex items-center gap-2">
          <input
            type="color"
            value={form.color_hex ?? '#2563eb'}
            onChange={(e) => set('color_hex', e.target.value)}
            className="h-9 w-12 cursor-pointer rounded border border-gray-300 p-0.5"
          />
          <input
            className="input flex-1 font-mono text-sm"
            value={form.color_hex ?? ''}
            onChange={(e) => set('color_hex', e.target.value || null)}
            placeholder="#2563eb"
            maxLength={7}
          />
        </div>
      </div>

      {/* Row 5: operator notes */}
      <div>
        <label className="label">Operatör Notları</label>
        <textarea
          className="input min-h-[72px] resize-y"
          value={form.operator_notes ?? ''}
          onChange={(e) => set('operator_notes', e.target.value || null)}
          placeholder="Güzergah hakkında dahili notlar…"
        />
      </div>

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
