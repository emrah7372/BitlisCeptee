import { forwardRef, useEffect, useMemo, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import {
  ClockIcon,
  PlusIcon,
  XIcon,
  Wand2Icon,
  Trash2Icon,
  RotateCcwIcon,
  ChevronDownIcon,
  CopyIcon,
  ClipboardPasteIcon,
  AlertTriangleIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import { schedulesService } from '@/services/schedules.service'
import { getApiError } from '@/lib/api'
import { useConfirmStore } from '@/store/confirmStore'

// ---------------------------------------------------------------------------
// Types & helpers
// ---------------------------------------------------------------------------

interface Props {
  scheduleId: string
  initialTimes: string[] // sorted "HH:MM"
  onClose: () => void
  onSaved: () => void
}

const TIME_RE = /^(\d{1,2}):(\d{2})(?::\d{2})?$/

function canonicalise(raw: string): string | null {
  const m = TIME_RE.exec(raw.trim())
  if (!m) return null
  const h = parseInt(m[1], 10)
  const mi = parseInt(m[2], 10)
  if (h > 23 || mi > 59) return null
  return `${String(h).padStart(2, '0')}:${String(mi).padStart(2, '0')}`
}

function sortTimes(list: string[]): string[] {
  return [...list].sort()
}

function toMinutes(t: string): number {
  const [h, m] = t.split(':').map(Number)
  return h * 60 + m
}

function fromMinutes(total: number): string {
  const h = Math.floor(total / 60) % 24
  const m = total % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`
}

// Accepts many freeform shapes: "7", "07", "7:5", "07:05", "7.05", "705", "0705"
function coerceLooseTime(raw: string): string | null {
  const s = raw.trim().replace(/[.\s]/g, ':')
  if (s.includes(':')) return canonicalise(s)
  if (/^\d{1,2}$/.test(s)) {
    const h = parseInt(s, 10)
    if (h > 23) return null
    return `${String(h).padStart(2, '0')}:00`
  }
  if (/^\d{3,4}$/.test(s)) {
    const padded = s.padStart(4, '0')
    return canonicalise(`${padded.slice(0, 2)}:${padded.slice(2)}`)
  }
  return null
}

function parseFreeform(text: string): { valid: string[]; invalid: string[] } {
  const tokens = text.split(/[\s,;]+/g).map((t) => t.trim()).filter(Boolean)
  const seen = new Set<string>()
  const valid: string[] = []
  const invalid: string[] = []
  for (const tok of tokens) {
    const c = coerceLooseTime(tok)
    if (!c) {
      invalid.push(tok)
      continue
    }
    if (!seen.has(c)) {
      seen.add(c)
      valid.push(c)
    }
  }
  return { valid: sortTimes(valid), invalid }
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function ScheduleTimesEditor({
  scheduleId,
  initialTimes,
  onClose,
  onSaved,
}: Props) {
  const initialSorted = useMemo(
    () => sortTimes(initialTimes.map((t) => canonicalise(t) ?? t)),
    [initialTimes],
  )
  const [times, setTimes] = useState<string[]>(initialSorted)
  const showConfirm = useConfirmStore((s) => s.show)

  // Which panels are open
  const [rangeOpen, setRangeOpen] = useState(false)
  const [bulkOpen, setBulkOpen] = useState(false)

  // ── Derived state ─────────────────────────────────────────────────────────
  const { added, removed } = useMemo(() => {
    const before = new Set(initialSorted)
    const after = new Set(times)
    const added: string[] = []
    const removed: string[] = []
    for (const t of after) if (!before.has(t)) added.push(t)
    for (const t of before) if (!after.has(t)) removed.push(t)
    added.sort()
    removed.sort()
    return { added, removed }
  }, [initialSorted, times])

  const dirty = added.length > 0 || removed.length > 0

  // ── Mutations ─────────────────────────────────────────────────────────────
  const mutation = useMutation({
    mutationFn: () => schedulesService.replaceTimes(scheduleId, times),
    onSuccess: () => {
      toast.success(`${times.length} sefer saati kaydedildi`)
      onSaved()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // Atomic single-time changes: writes immediately so the user can't lose
  // edits by closing the modal mid-flow. The bulk PUT mutation above is
  // still used by range/import flows, where reviewing a diff before commit
  // is genuinely valuable.
  const autoSave = useMutation({
    mutationFn: ({ next }: { next: string[]; message: string }) =>
      schedulesService.replaceTimes(scheduleId, next),
    onSuccess: (_data, { message }) => {
      toast.success(message, { duration: 1500 })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Mutators ──────────────────────────────────────────────────────────────
  const addOne = (t: string) => {
    if (times.includes(t)) {
      toast(`${t} zaten ekli`, { icon: '⚠️' })
      return
    }
    const next = sortTimes([...times, t])
    setTimes(next)
    autoSave.mutate({ next, message: `${t} eklendi` })
  }

  const removeOne = (t: string) => {
    const next = times.filter((x) => x !== t)
    setTimes(next)
    autoSave.mutate({ next, message: `${t} kaldırıldı` })
  }

  const clearAll = async () => {
    if (times.length === 0) return
    const ok = await showConfirm({
      title: 'Tüm sefer saatleri kaldırılsın mı?',
      message: `${times.length} sefer saati listeden çıkarılacak. Bu değişiklik, "Değişiklikleri Kaydet" butonuna basana kadar kalıcı değildir.`,
      confirmLabel: 'Tümünü Kaldır',
      cancelLabel: 'Vazgeç',
      danger: true,
    })
    if (ok) setTimes([])
  }

  const resetToInitial = () => {
    setTimes(initialSorted)
    toast.success('Başlangıç listesine dönüldü')
  }

  const confirmAndSave = async () => {
    if (!dirty || mutation.isPending) return

    // Build a human-readable summary so the operator sees exactly what will
    // be applied before the PUT request fires.
    const parts: string[] = []
    if (added.length > 0) parts.push(`${added.length} sefer eklenecek`)
    if (removed.length > 0) parts.push(`${removed.length} sefer silinecek`)
    const summary = parts.join(' · ')

    const ok = await showConfirm({
      title: 'Değişiklikleri kaydet?',
      message: `${summary}.\nToplam ${times.length} sefer saati kaydedilecek. Emin misin?`,
      confirmLabel: 'Evet, Kaydet',
      cancelLabel: 'Hayır',
      danger: removed.length > 0,
    })
    if (ok) mutation.mutate()
  }

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-5">
      {/* Top summary strip */}
      <SummaryStrip
        count={times.length}
        added={added.length}
        removed={removed.length}
        dirty={dirty}
      />

      {/* Primary: add single time */}
      <AddTimeStepper onAdd={addOne} existing={times} />

      {/* Primary: times list as chips */}
      <TimesList
        times={times}
        added={new Set(added)}
        onRemove={removeOne}
        onClear={clearAll}
        onReset={resetToInitial}
        canReset={dirty}
      />

      {/* Advanced tools: range generator + bulk paste */}
      <div className="grid gap-3 sm:grid-cols-2">
        <Accordion
          open={rangeOpen}
          onToggle={() => setRangeOpen((v) => !v)}
          title="Aralıktan oluştur"
          icon={<Wand2Icon className="h-4 w-4 text-brand-800" />}
          hint="Örn. 07:00–22:00 her 30 dk"
        >
          <RangeGenerator
            currentCount={times.length}
            onGenerate={(list, mode) => {
              setTimes((prev) => {
                const merged = mode === 'replace'
                  ? list
                  : sortTimes(Array.from(new Set([...prev, ...list])))
                return merged
              })
              toast.success(
                mode === 'replace'
                  ? `${list.length} sefer üretildi (liste değiştirildi)`
                  : `${list.length} sefer üretildi ve eklendi`,
              )
            }}
          />
        </Accordion>

        <Accordion
          open={bulkOpen}
          onToggle={() => setBulkOpen((v) => !v)}
          title="Toplu içe aktar"
          icon={<ClipboardPasteIcon className="h-4 w-4 text-brand-800" />}
          hint="Metin yapıştır, sistem ayrıştırır"
        >
          <BulkImport
            currentTimes={times}
            onApply={(list, mode) => {
              setTimes((prev) => {
                if (mode === 'replace') return list
                return sortTimes(Array.from(new Set([...prev, ...list])))
              })
            }}
          />
        </Accordion>
      </div>

      {/* Diff preview (only when dirty) */}
      {dirty && <DiffPreview added={added} removed={removed} />}

      {/* Footer actions */}
      <div className="flex flex-wrap items-center justify-end gap-2 border-t border-surface-border pt-4">
        <button
          type="button"
          onClick={onClose}
          disabled={mutation.isPending}
          className="btn-secondary"
        >
          Vazgeç
        </button>
        <button
          type="button"
          onClick={confirmAndSave}
          disabled={mutation.isPending || !dirty}
          className={clsx('btn-primary', !dirty && 'opacity-60')}
          title={
            !dirty
              ? 'Herhangi bir değişiklik yok'
              : `${added.length} eklenecek, ${removed.length} silinecek`
          }
        >
          {mutation.isPending
            ? 'Kaydediliyor…'
            : dirty
            ? `Değişiklikleri Kaydet (${times.length} sefer)`
            : 'Değişiklik Yok'}
        </button>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Pieces
// ---------------------------------------------------------------------------

function SummaryStrip({
  count,
  added,
  removed,
  dirty,
}: {
  count: number
  added: number
  removed: number
  dirty: boolean
}) {
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl bg-brand-50 px-3.5 py-3 ring-1 ring-brand-600/15">
      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-white shadow-sm ring-1 ring-brand-600/20">
        <ClockIcon className="h-4 w-4 text-brand-800" />
      </div>
      <div className="mr-auto text-[13px] leading-tight text-brand-900">
        <div className="font-semibold">
          {count} sefer saati
        </div>
        <div className="text-[12px] text-brand-800/80">
          {dirty
            ? `${added > 0 ? `+${added} ekle` : ''}${added > 0 && removed > 0 ? ' · ' : ''}${removed > 0 ? `−${removed} sil` : ''}`
            : 'Liste değiştirilmedi'}
        </div>
      </div>
    </div>
  )
}

// ─── Add single time (stepper + smart input) ──────────────────────────────

function AddTimeStepper({
  onAdd,
  existing,
}: {
  onAdd: (t: string) => void
  existing: string[]
}) {
  const lastTime = existing[existing.length - 1]
  const seed = lastTime
    ? fromMinutes(Math.min(toMinutes(lastTime) + 30, 23 * 60 + 59))
    : '07:00'
  const [hh, setHh] = useState(seed.slice(0, 2))
  const [mm, setMm] = useState(seed.slice(3))
  const hhRef = useRef<HTMLInputElement>(null)
  // Tracks last used step button so auto-advance matches user's rhythm.
  const lastStepRef = useRef(30)
  // Prevents useEffect from overriding submit()'s own advance.
  const justSubmittedRef = useRef(false)

  // Re-seed when times change externally (range/bulk import), not from submit().
  useEffect(() => {
    if (justSubmittedRef.current) {
      justSubmittedRef.current = false
      return
    }
    const last = existing[existing.length - 1]
    const nextSeed = last
      ? fromMinutes(Math.min(toMinutes(last) + 30, 23 * 60 + 59))
      : '07:00'
    setHh(nextSeed.slice(0, 2))
    setMm(nextSeed.slice(3))
  }, [existing.length])

  const canonical =
    /^\d{1,2}$/.test(hh) && /^\d{1,2}$/.test(mm)
      ? canonicalise(`${hh}:${mm}`)
      : null

  const submit = () => {
    if (!canonical) {
      toast.error('Geçersiz saat')
      return
    }
    justSubmittedRef.current = true
    onAdd(canonical)
    // Advance by the same step the user last used (e.g. +5 stays +5, +30 stays +30).
    const advance = Math.abs(lastStepRef.current)
    const next = fromMinutes(Math.min(toMinutes(canonical) + advance, 23 * 60 + 59))
    setHh(next.slice(0, 2))
    setMm(next.slice(3))
    hhRef.current?.focus()
    hhRef.current?.select()
  }

  const step = (delta: number) => {
    if (!canonical) return
    lastStepRef.current = delta
    const next = fromMinutes((toMinutes(canonical) + delta + 24 * 60) % (24 * 60))
    setHh(next.slice(0, 2))
    setMm(next.slice(3))
  }

  return (
    <div className="rounded-xl border border-surface-border bg-white p-3">
      <div className="mb-2.5 text-[11px] font-bold uppercase tracking-widest text-ink-soft">
        Sefer Saati Ekle
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center rounded-lg bg-brand-50 p-1 ring-1 ring-brand-600/15">
          <StepperInput
            ref={hhRef}
            value={hh}
            onChange={setHh}
            max={23}
            placeholder="HH"
            aria-label="Saat"
            onEnter={submit}
          />
          <span className="px-1 font-mono text-lg font-bold text-brand-800">:</span>
          <StepperInput
            value={mm}
            onChange={setMm}
            max={59}
            placeholder="MM"
            aria-label="Dakika"
            onEnter={submit}
          />
        </div>

        <div className="flex items-center gap-1">
          <IconButton title="-5 dk" onClick={() => step(-5)}>−5</IconButton>
          <IconButton title="+5 dk" onClick={() => step(5)}>+5</IconButton>
          <IconButton title="-30 dk" onClick={() => step(-30)}>−30</IconButton>
          <IconButton title="+30 dk" onClick={() => step(30)}>+30</IconButton>
        </div>

        <button
          type="button"
          onClick={submit}
          disabled={!canonical}
          className="btn-primary ml-auto"
        >
          <PlusIcon className="h-4 w-4" />
          Ekle {canonical && <span className="font-mono opacity-80">{canonical}</span>}
        </button>
      </div>
      <p className="mt-2 text-[11.5px] text-ink-soft">
        Enter'a basınca eklenir ve form son kullandığın adım kadar (±5 / ±30 dk) ilerler.
      </p>
    </div>
  )
}

function IconButton({
  children,
  onClick,
  title,
}: {
  children: React.ReactNode
  onClick: () => void
  title: string
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className="rounded-md border border-surface-border bg-white px-2 py-1 font-mono text-[11.5px] font-semibold text-ink hover:bg-brand-50 hover:text-brand-800 hover:border-brand-600/30"
    >
      {children}
    </button>
  )
}

// Native number inputs mishandle leading zeros, so we use a text input and
// clamp to digits + 0..max while typing.
type StepperInputProps = {
  value: string
  onChange: (v: string) => void
  max: number
  placeholder: string
  onEnter?: () => void
  'aria-label': string
}

const StepperInput = forwardRef<HTMLInputElement, StepperInputProps>(
  function StepperInput(
    { value, onChange, max, placeholder, onEnter, 'aria-label': ariaLabel },
    ref,
  ) {
    return (
      <input
        ref={ref}
        value={value}
        onChange={(e) => {
          const digits = e.target.value.replace(/\D/g, '').slice(0, 2)
          if (digits === '' || parseInt(digits, 10) <= max) {
            onChange(digits)
          }
        }}
        onBlur={() => {
          if (value.length === 1) onChange(`0${value}`)
        }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && onEnter) {
            e.preventDefault()
            onEnter()
          }
        }}
        onFocus={(e) => e.currentTarget.select()}
        inputMode="numeric"
        aria-label={ariaLabel}
        placeholder={placeholder}
        className="w-12 bg-transparent px-1 py-1 text-center font-mono text-lg font-bold text-brand-900 outline-none placeholder:text-brand-800/30"
      />
    )
  },
)

// ─── Times list (chip grid) ───────────────────────────────────────────────

function TimesList({
  times,
  added,
  onRemove,
  onClear,
  onReset,
  canReset,
}: {
  times: string[]
  added: Set<string>
  onRemove: (t: string) => void
  onClear: () => void
  onReset: () => void
  canReset: boolean
}) {
  return (
    <div className="rounded-xl border border-surface-border bg-white p-3">
      <div className="mb-2.5 flex items-center gap-2">
        <div className="text-[11px] font-bold uppercase tracking-widest text-ink-soft">
          Sefer Saatleri · {times.length}
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              navigator.clipboard.writeText(times.join('\n'))
              toast.success('Panoya kopyalandı')
            }}
            disabled={times.length === 0}
            className="inline-flex items-center gap-1 rounded-md border border-surface-border px-2 py-1 text-[11.5px] font-semibold text-ink hover:bg-brand-50 hover:text-brand-800 disabled:opacity-40"
            title="Tüm saatleri panoya kopyala"
          >
            <CopyIcon className="h-3 w-3" />
            Kopyala
          </button>
          <button
            type="button"
            onClick={onReset}
            disabled={!canReset}
            className="inline-flex items-center gap-1 rounded-md border border-surface-border px-2 py-1 text-[11.5px] font-semibold text-ink hover:bg-brand-50 hover:text-brand-800 disabled:opacity-40"
            title="Başlangıç listesine dön"
          >
            <RotateCcwIcon className="h-3 w-3" />
            Sıfırla
          </button>
          <button
            type="button"
            onClick={onClear}
            disabled={times.length === 0}
            className="inline-flex items-center gap-1 rounded-md border border-danger/30 bg-danger-soft/50 px-2 py-1 text-[11.5px] font-semibold text-danger hover:bg-danger-soft disabled:opacity-40"
            title="Tümünü kaldır"
          >
            <Trash2Icon className="h-3 w-3" />
            Temizle
          </button>
        </div>
      </div>

      {times.length === 0 ? (
        <div className="rounded-lg bg-surface-subtle px-3 py-6 text-center text-[13px] text-ink-soft">
          Henüz sefer saati yok. Yukarıdan ekleyebilir veya aralıktan üretebilirsin.
        </div>
      ) : (
        <ChipGroups times={times} added={added} onRemove={onRemove} />
      )}
    </div>
  )
}

// Group chips by hour for a scannable layout.
function ChipGroups({
  times,
  added,
  onRemove,
}: {
  times: string[]
  added: Set<string>
  onRemove: (t: string) => void
}) {
  const byHour = useMemo(() => {
    const groups = new Map<string, string[]>()
    for (const t of times) {
      const h = t.slice(0, 2)
      if (!groups.has(h)) groups.set(h, [])
      groups.get(h)!.push(t)
    }
    return Array.from(groups.entries()).sort((a, b) => a[0].localeCompare(b[0]))
  }, [times])

  // Flag unusually-close consecutive pairs (< 3 minutes) as warnings.
  const tooClose = useMemo(() => {
    const set = new Set<string>()
    for (let i = 1; i < times.length; i++) {
      if (toMinutes(times[i]) - toMinutes(times[i - 1]) < 3) {
        set.add(times[i])
        set.add(times[i - 1])
      }
    }
    return set
  }, [times])

  return (
    <div className="space-y-2">
      {byHour.map(([hour, list]) => (
        <div key={hour} className="flex items-start gap-2.5">
          <div className="w-10 shrink-0 rounded-md bg-surface-subtle px-1.5 py-1 text-center font-mono text-[11.5px] font-bold text-ink-soft">
            {hour}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {list.map((t) => (
              <TimeChip
                key={t}
                time={t}
                isNew={added.has(t)}
                warn={tooClose.has(t)}
                onRemove={() => onRemove(t)}
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

function TimeChip({
  time,
  isNew,
  warn,
  onRemove,
}: {
  time: string
  isNew: boolean
  warn: boolean
  onRemove: () => void
}) {
  const [visible, setVisible] = useState(!isNew)

  useEffect(() => {
    if (!isNew) return
    const id = setTimeout(() => setVisible(true), 10)
    return () => clearTimeout(id)
  }, [isNew])

  return (
    <span
      className={clsx(
        'group inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-mono text-[12.5px] font-semibold transition-all duration-300',
        isNew && !visible && 'opacity-0 scale-95',
        isNew
          ? 'border-success/30 bg-success-soft text-success'
          : warn
          ? 'border-warning/40 bg-warning-soft text-accent-700'
          : 'border-brand-600/15 bg-brand-50 text-brand-800',
      )}
      title={
        warn
          ? 'Bir önceki saat ile çok yakın (< 3 dk)'
          : isNew
          ? 'Yeni eklendi (kaydedilmedi)'
          : undefined
      }
    >
      {warn && <AlertTriangleIcon className="h-3 w-3" />}
      {time}
      <button
        type="button"
        onClick={onRemove}
        className="ml-0.5 rounded p-0.5 text-ink-soft hover:bg-white hover:text-danger"
        aria-label={`${time} sefer saatini kaldır`}
      >
        <XIcon className="h-3 w-3" />
      </button>
    </span>
  )
}

// ─── Range generator ──────────────────────────────────────────────────────

function RangeGenerator({
  currentCount,
  onGenerate,
}: {
  currentCount: number
  onGenerate: (list: string[], mode: 'replace' | 'merge') => void
}) {
  const [start, setStart] = useState('07:00')
  const [end, setEnd] = useState('22:00')
  const [step, setStep] = useState(30)
  const showConfirm = useConfirmStore((s) => s.show)

  const preview = useMemo(() => {
    const s = canonicalise(start)
    const e = canonicalise(end)
    if (!s || !e || step <= 0) return { list: [] as string[], error: 'Eksik / hatalı giriş' }
    const sMin = toMinutes(s)
    const eMin = toMinutes(e)
    if (eMin <= sMin) return { list: [], error: 'Bitiş saati başlangıçtan sonra olmalı' }
    if ((eMin - sMin) / step > 500) return { list: [], error: 'Çok fazla sefer (>500)' }
    const out: string[] = []
    for (let m = sMin; m <= eMin; m += step) out.push(fromMinutes(m))
    return { list: out, error: null as string | null }
  }, [start, end, step])

  const hasResult = preview.list.length > 0

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 gap-2">
        <LabeledField label="Başlangıç">
          <TimeTextField value={start} onChange={setStart} />
        </LabeledField>
        <LabeledField label="Bitiş">
          <TimeTextField value={end} onChange={setEnd} />
        </LabeledField>
        <LabeledField label="Aralık (dk)">
          <input
            type="number"
            min={1}
            max={240}
            value={step}
            onChange={(e) => setStep(Math.max(1, parseInt(e.target.value || '1', 10)))}
            className="input h-9 font-mono"
          />
        </LabeledField>
      </div>

      {preview.error ? (
        <div className="rounded-md bg-danger-soft px-2.5 py-1.5 text-[11.5px] font-semibold text-danger">
          {preview.error}
        </div>
      ) : (
        <div className="text-[12px] text-ink-soft">
          <span className="font-semibold text-ink">{preview.list.length}</span> sefer üretilecek
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => onGenerate(preview.list, 'merge')}
          disabled={!hasResult}
          className="btn-secondary btn-sm"
          title="Üretilen saatleri mevcut listeye ekle"
        >
          Mevcutla Birleştir
        </button>
        <button
          type="button"
          onClick={async () => {
            if (currentCount > 0) {
              const ok = await showConfirm({
                title: 'Mevcut liste değiştirilsin mi?',
                message: `${currentCount} sefer saati silinecek, yerine üretilen ${preview.list.length} sefer saati yazılacak. Emin misin?`,
                confirmLabel: 'Evet, Değiştir',
                cancelLabel: 'Hayır',
                danger: true,
              })
              if (!ok) return
            }
            onGenerate(preview.list, 'replace')
          }}
          disabled={!hasResult}
          className="btn-primary btn-sm"
          title="Tüm listeyi üretilen saatlerle değiştir"
        >
          Listeyi Değiştir
        </button>
      </div>
    </div>
  )
}

function LabeledField({
  label,
  children,
}: {
  label: string
  children: React.ReactNode
}) {
  return (
    <div>
      <div className="mb-1 text-[10.5px] font-bold uppercase tracking-wider text-ink-soft">
        {label}
      </div>
      {children}
    </div>
  )
}

function TimeTextField({
  value,
  onChange,
}: {
  value: string
  onChange: (v: string) => void
}) {
  return (
    <input
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onBlur={(e) => {
        const c = coerceLooseTime(e.target.value)
        if (c) onChange(c)
      }}
      placeholder="HH:MM"
      inputMode="numeric"
      className="input h-9 text-center font-mono"
    />
  )
}

// ─── Bulk import ──────────────────────────────────────────────────────────

function BulkImport({
  currentTimes,
  onApply,
}: {
  currentTimes: string[]
  onApply: (list: string[], mode: 'replace' | 'merge') => void
}) {
  const [text, setText] = useState('')
  const parsed = useMemo(() => parseFreeform(text), [text])
  const has = parsed.valid.length > 0
  const showConfirm = useConfirmStore((s) => s.show)

  return (
    <div className="space-y-2.5">
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={'07:00, 07:30, 08:00…\nveya her satıra bir saat'}
        spellCheck={false}
        className="input min-h-[110px] resize-y font-mono text-[12.5px] leading-5"
      />
      <div className="flex flex-wrap items-center gap-1.5 text-[11.5px]">
        {parsed.valid.length > 0 && (
          <span className="rounded-full bg-success-soft px-2 py-0.5 font-semibold text-success ring-1 ring-success/20">
            {parsed.valid.length} geçerli
          </span>
        )}
        {parsed.invalid.length > 0 && (
          <span className="rounded-full bg-danger-soft px-2 py-0.5 font-semibold text-danger ring-1 ring-danger/20">
            {parsed.invalid.length} atlandı: {parsed.invalid.slice(0, 2).join(', ')}
            {parsed.invalid.length > 2 ? '…' : ''}
          </span>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => onApply(parsed.valid, 'merge')}
          disabled={!has}
          className="btn-secondary btn-sm"
        >
          Ekle
        </button>
        <button
          type="button"
          onClick={async () => {
            if (currentTimes.length > 0) {
              const ok = await showConfirm({
                title: 'Mevcut liste değiştirilsin mi?',
                message: `${currentTimes.length} sefer saati silinecek, yerine yapıştırdığın ${parsed.valid.length} sefer saati yazılacak. Emin misin?`,
                confirmLabel: 'Evet, Değiştir',
                cancelLabel: 'Hayır',
                danger: true,
              })
              if (!ok) return
            }
            onApply(parsed.valid, 'replace')
          }}
          disabled={!has}
          className="btn-primary btn-sm"
        >
          Listeyi Değiştir
        </button>
      </div>
    </div>
  )
}

// ─── Diff preview ─────────────────────────────────────────────────────────

function DiffPreview({
  added,
  removed,
}: {
  added: string[]
  removed: string[]
}) {
  return (
    <div className="rounded-xl border border-surface-border bg-surface-subtle/50 p-3">
      <div className="mb-2 text-[11px] font-bold uppercase tracking-widest text-ink-soft">
        Kaydedilecek Değişiklikler
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <DiffColumn
          label={`Eklenecek · ${added.length}`}
          items={added}
          color="success"
          empty="Eklenen sefer yok"
        />
        <DiffColumn
          label={`Silinecek · ${removed.length}`}
          items={removed}
          color="danger"
          empty="Silinen sefer yok"
        />
      </div>
    </div>
  )
}

function DiffColumn({
  label,
  items,
  color,
  empty,
}: {
  label: string
  items: string[]
  color: 'success' | 'danger'
  empty: string
}) {
  const pill =
    color === 'success'
      ? 'bg-success-soft text-success ring-success/20'
      : 'bg-danger-soft text-danger ring-danger/20'
  return (
    <div>
      <div className="mb-1.5 text-[11px] font-bold uppercase tracking-widest text-ink-soft">
        {label}
      </div>
      {items.length === 0 ? (
        <div className="text-[12px] italic text-ink-soft">{empty}</div>
      ) : (
        <div className="flex flex-wrap gap-1">
          {items.map((t) => (
            <span
              key={t}
              className={clsx(
                'rounded-md px-1.5 py-0.5 font-mono text-[11.5px] font-semibold ring-1',
                pill,
              )}
            >
              {t}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

// ─── Accordion ────────────────────────────────────────────────────────────

function Accordion({
  open,
  onToggle,
  title,
  hint,
  icon,
  children,
}: {
  open: boolean
  onToggle: () => void
  title: string
  hint: string
  icon: React.ReactNode
  children: React.ReactNode
}) {
  return (
    <div className="rounded-xl border border-surface-border bg-white">
      <button
        type="button"
        onClick={onToggle}
        className="flex w-full items-center gap-2 px-3 py-2.5 text-left"
      >
        <span className="flex h-7 w-7 items-center justify-center rounded-md bg-brand-50 ring-1 ring-brand-600/15">
          {icon}
        </span>
        <span className="flex-1">
          <span className="block text-[13px] font-semibold text-ink">{title}</span>
          <span className="block text-[11.5px] text-ink-soft">{hint}</span>
        </span>
        <ChevronDownIcon
          className={clsx(
            'h-4 w-4 text-ink-soft transition-transform',
            open && 'rotate-180',
          )}
        />
      </button>
      {open && (
        <div className="border-t border-surface-border px-3 py-3">{children}</div>
      )}
    </div>
  )
}
