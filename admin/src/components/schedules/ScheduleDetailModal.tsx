import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ClockIcon,
  PlusIcon,
  Trash2Icon,
  PencilIcon,
  CheckIcon,
  XIcon,
  ListIcon,
  AlertCircleIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import { schedulesService } from '@/services/schedules.service'
import { getApiError } from '@/lib/api'
import type { LineResponse, ScheduleResponse, ScheduleTimeResponse, ScheduleUpdate } from '@/types'
import Modal from '@/components/ui/Modal'
import Spinner from '@/components/ui/Spinner'
import StatusBadge from '@/components/ui/StatusBadge'
import { DAY_TYPE_OPTIONS, DIRECTION_OPTIONS } from '@/components/schedules/ScheduleForm'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const DAY_LABEL: Record<string, string> = {
  weekday: 'Hafta İçi', saturday: 'Cumartesi', sunday: 'Pazar', all: 'Her Gün',
}
const DIR_LABEL: Record<string, string> = { forward: 'Gidiş', backward: 'Dönüş' }

function sortedTimes(times: ScheduleTimeResponse[]): ScheduleTimeResponse[] {
  return [...times].sort((a, b) => a.departure_time.localeCompare(b.departure_time))
}

function parseBulkTimes(raw: string): string[] {
  return raw
    .split(/[\n,;]+/)
    .map((s) => s.trim())
    .filter((s) => /^\d{1,2}:\d{2}$/.test(s))
    .map((s) => {
      const [h, m] = s.split(':')
      return `${h.padStart(2, '0')}:${m}`
    })
}

function FieldError({ msg }: { msg?: string }) {
  if (!msg) return null
  return <p className="mt-1 text-xs text-red-500">{msg}</p>
}

// ---------------------------------------------------------------------------
// Inline edit form for schedule metadata
// ---------------------------------------------------------------------------

interface EditFormProps {
  schedule: ScheduleResponse
  onSave: (data: ScheduleUpdate) => void
  onCancel: () => void
  isPending: boolean
  apiError?: string | null
}

function InlineEditForm({ schedule, onSave, onCancel, isPending, apiError }: EditFormProps) {
  const [name, setName]           = useState(schedule.name)
  const [dayType, setDayType]     = useState(schedule.day_type)
  const [direction, setDirection] = useState(schedule.direction)
  const [validFrom, setValidFrom] = useState(schedule.valid_from ?? '')
  const [validUntil, setValidUntil] = useState(schedule.valid_until ?? '')
  const [errors, setErrors]       = useState<Record<string, string>>({})

  const validate = () => {
    const e: Record<string, string> = {}
    if (!name.trim()) e.name = 'Zorunlu alan'
    if (validFrom && validUntil && validFrom > validUntil)
      e.valid_until = 'Bitiş tarihi başlangıçtan önce olamaz'
    setErrors(e)
    return Object.keys(e).length === 0
  }

  const handleSave = () => {
    if (!validate()) return
    onSave({
      name: name.trim(),
      day_type: dayType,
      direction,
      valid_from: validFrom || null,
      valid_until: validUntil || null,
    })
  }

  return (
    <div className="space-y-3 rounded-lg border border-brand-200 bg-brand-50 p-4">
      {apiError && (
        <p className="text-sm text-red-600">{apiError}</p>
      )}

      <div>
        <label className="label text-xs">Tarife Adı</label>
        <input
          className={clsx('input', errors.name && 'input-error')}
          value={name}
          onChange={(e) => { setName(e.target.value); if (errors.name) setErrors((p) => ({ ...p, name: '' })) }}
        />
        <FieldError msg={errors.name} />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label text-xs">Gün Tipi</label>
          <select className="input" value={dayType} onChange={(e) => setDayType(e.target.value as typeof dayType)}>
            {DAY_TYPE_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </div>
        <div>
          <label className="label text-xs">Yön</label>
          <select className="input" value={direction} onChange={(e) => setDirection(e.target.value as typeof direction)}>
            {DIRECTION_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label text-xs">Geçerlilik Başlangıcı</label>
          <input type="date" className="input" value={validFrom} onChange={(e) => setValidFrom(e.target.value)} />
        </div>
        <div>
          <label className="label text-xs">Geçerlilik Bitişi</label>
          <input
            type="date"
            className={clsx('input', errors.valid_until && 'input-error')}
            value={validUntil}
            onChange={(e) => { setValidUntil(e.target.value); if (errors.valid_until) setErrors((p) => ({ ...p, valid_until: '' })) }}
          />
          <FieldError msg={errors.valid_until} />
        </div>
      </div>

      <div className="flex justify-end gap-2 pt-1">
        <button type="button" onClick={onCancel} disabled={isPending} className="btn-secondary btn-sm">
          İptal
        </button>
        <button type="button" onClick={handleSave} disabled={isPending} className="btn-primary btn-sm">
          {isPending ? 'Kaydediliyor…' : (
            <span className="flex items-center gap-1"><CheckIcon className="h-3.5 w-3.5" />Kaydet</span>
          )}
        </button>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Time row
// ---------------------------------------------------------------------------

interface TimeRowProps {
  time: ScheduleTimeResponse
  onDelete: () => void
  isMutating: boolean
}

function TimeRow({ time, onDelete, isMutating }: TimeRowProps) {
  return (
    <div className="group flex items-center gap-3 rounded-lg px-3 py-2 hover:bg-gray-50">
      <ClockIcon className="h-4 w-4 shrink-0 text-brand-400" />
      <span className="w-16 shrink-0 font-mono text-sm font-semibold text-gray-900">
        {time.departure_time}
      </span>
      <span className="min-w-0 flex-1 truncate text-sm text-gray-500">
        {time.note ?? <span className="text-gray-300">—</span>}
      </span>
      <button
        type="button"
        onClick={onDelete}
        disabled={isMutating}
        title="Saati kaldır"
        className="rounded p-1 text-red-400 opacity-0 hover:bg-red-50 hover:text-red-600 group-hover:opacity-100 disabled:cursor-not-allowed disabled:opacity-30"
      >
        <Trash2Icon className="h-3.5 w-3.5" />
      </button>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Single time add form
// ---------------------------------------------------------------------------

interface AddTimeFormProps {
  onAdd: (time: string, note: string) => void
  isPending: boolean
  onClose: () => void
}

function AddTimeForm({ onAdd, isPending, onClose }: AddTimeFormProps) {
  const [time, setTime] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr]   = useState('')

  const submit = () => {
    if (!time) { setErr('Saat seçin'); return }
    onAdd(time, note)
    setTime('')
    setNote('')
    setErr('')
  }

  return (
    <div className="flex items-end gap-2 rounded-lg border border-dashed border-brand-300 bg-brand-50 p-3">
      <div className="flex-none">
        <label className="label text-xs">Saat</label>
        <input
          type="time"
          className={clsx('input w-32 font-mono', err && 'input-error')}
          value={time}
          onChange={(e) => { setTime(e.target.value); setErr('') }}
        />
        {err && <p className="mt-0.5 text-xs text-red-500">{err}</p>}
      </div>
      <div className="flex-1">
        <label className="label text-xs">Not (isteğe bağlı)</label>
        <input
          type="text"
          className="input"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Örn: Okul seferi"
          maxLength={80}
        />
      </div>
      <button type="button" onClick={submit} disabled={isPending} className="btn-primary shrink-0">
        {isPending ? <Spinner size="sm" className="text-white" /> : <CheckIcon className="h-4 w-4" />}
      </button>
      <button type="button" onClick={onClose} disabled={isPending} className="btn-ghost shrink-0 rounded p-2">
        <XIcon className="h-4 w-4" />
      </button>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Bulk add form
// ---------------------------------------------------------------------------

interface BulkAddFormProps {
  onAdd: (times: string[]) => void
  isPending: boolean
  onClose: () => void
}

function BulkAddForm({ onAdd, isPending, onClose }: BulkAddFormProps) {
  const [raw, setRaw]   = useState('')
  const [err, setErr]   = useState('')

  const parsed = parseBulkTimes(raw)

  const submit = () => {
    if (parsed.length === 0) { setErr('Geçerli saat bulunamadı. Örnek: 07:00'); return }
    onAdd(parsed)
  }

  return (
    <div className="rounded-lg border border-dashed border-amber-300 bg-amber-50 p-3 space-y-2">
      <p className="text-xs font-medium text-amber-800">
        Her satıra bir saat yazın (SS:DD formatında). Virgülle ayırabilirsiniz.
      </p>
      <textarea
        className={clsx('input min-h-[100px] resize-y font-mono text-sm', err && 'input-error')}
        value={raw}
        onChange={(e) => { setRaw(e.target.value); setErr('') }}
        placeholder={'07:00\n07:30\n08:00\n08:30'}
      />
      {err && <p className="text-xs text-red-500">{err}</p>}
      {parsed.length > 0 && (
        <p className="text-xs text-amber-700">
          {parsed.length} geçerli saat bulundu: {parsed.slice(0, 5).join(', ')}{parsed.length > 5 ? ` +${parsed.length - 5} daha` : ''}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onClose} disabled={isPending} className="btn-secondary btn-sm">
          İptal
        </button>
        <button type="button" onClick={submit} disabled={isPending || parsed.length === 0} className="btn-primary btn-sm">
          {isPending ? 'Ekleniyor…' : `${parsed.length} Saati Ekle`}
        </button>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main modal
// ---------------------------------------------------------------------------

interface Props {
  open: boolean
  onClose: () => void
  schedule: ScheduleResponse
  lines: LineResponse[]
}

type AddMode = 'none' | 'single' | 'bulk'

export default function ScheduleDetailModal({ open, onClose, schedule, lines }: Props) {
  const qc = useQueryClient()
  const [editing, setEditing]   = useState(false)
  const [addMode, setAddMode]   = useState<AddMode>('none')

  const lineName = lines.find((l) => l.id === schedule.line_id)

  // ── Fetch full detail with times ──────────────────────────────────────────
  const { data: detail, isLoading, isError } = useQuery({
    queryKey: ['schedule-detail', schedule.id],
    queryFn:  () => schedulesService.getById(schedule.id),
    enabled:  open,
    staleTime: 0,
  })

  const times = detail ? sortedTimes(detail.times) : []
  const firstTime = times[0]?.departure_time ?? null
  const lastTime  = times[times.length - 1]?.departure_time ?? null

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['schedule-detail', schedule.id] })
    qc.invalidateQueries({ queryKey: ['schedules'] })
  }

  // ── Mutations ──────────────────────────────────────────────────────────────
  const updateMutation = useMutation({
    mutationFn: (data: ScheduleUpdate) => schedulesService.update(schedule.id, data),
    onSuccess: () => {
      toast.success('Tarife güncellendi')
      setEditing(false)
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const addTimeMutation = useMutation({
    mutationFn: ({ time, note }: { time: string; note: string }) =>
      schedulesService.addTime(schedule.id, time, note),
    onSuccess: () => {
      toast.success('Saat eklendi')
      setAddMode('none')
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteTimeMutation = useMutation({
    mutationFn: (timeId: string) => schedulesService.deleteTime(schedule.id, timeId),
    onSuccess: () => {
      toast.success('Saat kaldırıldı')
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const anyMutating = updateMutation.isPending || addTimeMutation.isPending || deleteTimeMutation.isPending

  // Bulk add: sequential promises
  const handleBulkAdd = async (timesToAdd: string[]) => {
    let added = 0
    let failed = 0
    for (const t of timesToAdd) {
      try {
        await schedulesService.addTime(schedule.id, t, null)
        added++
      } catch {
        failed++
      }
    }
    if (added > 0) toast.success(`${added} saat eklendi${failed > 0 ? `, ${failed} hatalı` : ''}`)
    else toast.error('Hiçbir saat eklenemedi')
    setAddMode('none')
    invalidate()
  }

  return (
    <Modal open={open} onClose={onClose} title="Tarife Detayı" size="xl">
      <div className="space-y-5">

        {/* ── Schedule info header ──────────────────────────────────────── */}
        {!editing ? (
          <div className="flex items-start justify-between gap-4 rounded-xl border border-gray-200 bg-gray-50 p-4">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2 mb-1">
                <h3 className="text-base font-semibold text-gray-900 truncate">{schedule.name}</h3>
                <StatusBadge active={schedule.is_active} />
              </div>
              {lineName && (
                <p className="text-sm text-gray-500 mb-2">
                  Hat {lineName.code} — {lineName.name}
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <span className="badge-blue">{DAY_LABEL[schedule.day_type] ?? schedule.day_type}</span>
                <span className="badge-gray">{DIR_LABEL[schedule.direction] ?? schedule.direction}</span>
                {schedule.valid_from && schedule.valid_until && (
                  <span className="rounded bg-gray-100 px-2 py-0.5 text-xs text-gray-500">
                    {schedule.valid_from} – {schedule.valid_until}
                  </span>
                )}
              </div>
            </div>
            <button
              type="button"
              onClick={() => setEditing(true)}
              className="btn-secondary btn-sm shrink-0"
            >
              <PencilIcon className="h-3.5 w-3.5" />
              Düzenle
            </button>
          </div>
        ) : (
          <InlineEditForm
            schedule={schedule}
            onSave={(data) => updateMutation.mutate(data)}
            onCancel={() => setEditing(false)}
            isPending={updateMutation.isPending}
            apiError={updateMutation.isError ? getApiError(updateMutation.error) : null}
          />
        )}

        {/* ── Times section ─────────────────────────────────────────────── */}
        <div>
          {/* Section header */}
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <ListIcon className="h-4 w-4 text-gray-400" />
              <span className="text-sm font-semibold text-gray-700">Kalkış Saatleri</span>
              {detail && (
                <span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs font-medium text-brand-700">
                  {times.length}
                </span>
              )}
            </div>
            {addMode === 'none' && (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setAddMode('bulk')}
                  disabled={anyMutating}
                  className="btn-secondary btn-sm"
                >
                  Toplu Ekle
                </button>
                <button
                  type="button"
                  onClick={() => setAddMode('single')}
                  disabled={anyMutating}
                  className="btn-primary btn-sm"
                >
                  <PlusIcon className="h-3.5 w-3.5" />
                  Ekle
                </button>
              </div>
            )}
          </div>

          {/* Add forms */}
          {addMode === 'single' && (
            <div className="mb-3">
              <AddTimeForm
                onAdd={(t, n) => addTimeMutation.mutate({ time: t, note: n })}
                isPending={addTimeMutation.isPending}
                onClose={() => setAddMode('none')}
              />
            </div>
          )}

          {addMode === 'bulk' && (
            <div className="mb-3">
              <BulkAddForm
                onAdd={handleBulkAdd}
                isPending={addTimeMutation.isPending}
                onClose={() => setAddMode('none')}
              />
            </div>
          )}

          {/* Times list */}
          {isLoading ? (
            <div className="flex items-center justify-center py-10">
              <Spinner size="md" />
            </div>
          ) : isError ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              <AlertCircleIcon className="h-4 w-4 shrink-0" />
              Saatler yüklenemedi
            </div>
          ) : times.length === 0 ? (
            <div className="rounded-lg border border-dashed border-gray-300 py-10 text-center text-sm text-gray-400">
              Henüz kalkış saati eklenmemiş
            </div>
          ) : (
            <div className="rounded-lg border border-gray-200 bg-white">
              {/* Summary bar */}
              <div className="flex items-center gap-4 border-b border-gray-100 px-3 py-2 text-xs text-gray-500">
                <span>{times.length} sefer</span>
                {firstTime && <span>İlk: <strong className="text-gray-700">{firstTime}</strong></span>}
                {lastTime  && <span>Son: <strong className="text-gray-700">{lastTime}</strong></span>}
              </div>
              {/* Time rows */}
              <div className="max-h-72 overflow-y-auto p-1">
                {times.map((t) => (
                  <TimeRow
                    key={t.id}
                    time={t}
                    onDelete={() => {
                      if (!confirm(`${t.departure_time} saati kaldırılsın mı?`)) return
                      deleteTimeMutation.mutate(t.id)
                    }}
                    isMutating={anyMutating}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </Modal>
  )
}
