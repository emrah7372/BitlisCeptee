import { useState, useMemo } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  RouteIcon,
  CalendarDaysIcon,
  ArrowRightIcon,
  ArrowLeftIcon,
  PlusIcon,
  PencilIcon,
  Trash2Icon,
  LayersIcon,
  CheckIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import { linesService } from '@/services/lines.service'
import { schedulesService } from '@/services/schedules.service'
import { getApiError } from '@/lib/api'
import { useConfirmStore } from '@/store/confirmStore'
import type {
  AdminScheduleItem,
  DayType,
  Direction,
  LineResponse,
  ScheduleCreate,
} from '@/types'
import PageHeader from '@/components/ui/PageHeader'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import Modal from '@/components/ui/Modal'
import Spinner from '@/components/ui/Spinner'
import ScheduleForm from '@/components/schedules/ScheduleForm'
import ScheduleTimesEditor from '@/components/schedules/ScheduleTimesEditor'

// ---------------------------------------------------------------------------
// Day / direction labels and ordering — same order the mobile screen uses
// so operators see the timetable laid out the same way end users do.
// ---------------------------------------------------------------------------

const DAY_LABELS: Record<DayType, string> = {
  weekday:  'Hafta İçi',
  saturday: 'Cumartesi',
  sunday:   'Pazar',
  all:      'Her Gün',
}

const DIRECTION_LABELS: Record<Direction, string> = {
  forward:  'Gidiş',
  backward: 'Dönüş',
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function SchedulesPage() {
  const qc = useQueryClient()
  const showConfirm = useConfirmStore((s) => s.show)

  // ── Line picker state ──────────────────────────────────────────────────
  const [lineId, setLineId] = useState<string | null>(null)

  // ── Filter state (day / direction) ─────────────────────────────────────
  const [dayFilter, setDayFilter] = useState<DayType | 'all_days'>('weekday')
  const [dirFilter, setDirFilter] = useState<Direction>('forward')

  // ── Modal state ────────────────────────────────────────────────────────
  const [createOpen, setCreateOpen] = useState(false)
  const [editTarget, setEditTarget] = useState<AdminScheduleItem | null>(null)
  const [timesTarget, setTimesTarget] = useState<AdminScheduleItem | null>(null)

  // ── Lines for the picker strip ─────────────────────────────────────────
  const { data: linesData, isLoading: linesLoading } = useQuery({
    queryKey: ['lines', 'for-schedules'],
    queryFn:  () => linesService.list({ limit: 200 }),
    staleTime: 5 * 60_000,
  })
  const lines = linesData?.items ?? []

  // Auto-select the first active line once lines load. We do this inside
  // render on purpose — it only runs once because once lineId is set the
  // condition is false. Using a useEffect would cause an extra render.
  if (!lineId && lines.length > 0) {
    const firstActive = lines.find((l) => l.is_active) ?? lines[0]
    setLineId(firstActive.id)
  }

  const selectedLine: LineResponse | undefined = lines.find((l) => l.id === lineId)

  // ── Grouped timetable ─────────────────────────────────────────────────
  const {
    data: timetable,
    isLoading: ttLoading,
    isError: ttError,
    refetch: refetchTt,
  } = useQuery({
    queryKey: ['admin-line-timetable', lineId],
    queryFn: () => schedulesService.getLineTimetable(lineId!),
    enabled: !!lineId,
  })

  // Filtered groups for the active day/direction combo. "Her gün" (all)
  // schedules apply to every weekday-style filter, so we show them alongside
  // the selected bucket.
  const visibleSchedules = useMemo(() => {
    if (!timetable) return []
    return timetable.groups
      .filter((g) => {
        if (g.direction !== dirFilter) return false
        if (dayFilter === 'all_days') return true
        return g.day_type === dayFilter || g.day_type === 'all'
      })
      .flatMap((g) => g.schedules.map((s) => ({ ...s, _dayType: g.day_type })))
  }, [timetable, dayFilter, dirFilter])

  const totalTimesAcrossLine = useMemo(
    () =>
      timetable?.groups.reduce(
        (sum, g) =>
          sum + g.schedules.reduce((s, sc) => s + sc.times.length, 0),
        0,
      ) ?? 0,
    [timetable],
  )

  // ── Mutations ──────────────────────────────────────────────────────────
  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['admin-line-timetable', lineId] })
    qc.invalidateQueries({ queryKey: ['schedules'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const createMutation = useMutation({
    mutationFn: (data: ScheduleCreate) => schedulesService.create(data),
    onSuccess: (created) => {
      toast.success('Sefer planı oluşturuldu')
      setCreateOpen(false)
      // Snap the day/direction filter to whatever the new plan was saved
      // under so the user sees their freshly-created card instead of an
      // empty state when day_type or direction differs from the current
      // filter (a common foot-gun before this autohop).
      if (created.day_type !== dayFilter && dayFilter !== 'all_days') {
        setDayFilter(created.day_type)
      }
      if (created.direction !== dirFilter) {
        setDirFilter(created.direction)
      }
      invalidate()
      // Open the times editor on the freshly-created plan so the user can
      // immediately start adding sefer saatleri without an extra click.
      setTimesTarget({ ...created, times: [] })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Parameters<typeof schedulesService.update>[1] }) =>
      schedulesService.update(id, data),
    onSuccess: () => {
      toast.success('Sefer planı güncellendi')
      setEditTarget(null)
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const toggleStatus = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      schedulesService.setStatus(id, active),
    onSuccess: (s) => {
      toast.success(`Sefer planı ${s.is_active ? 'aktif' : 'pasif'} yapıldı`)
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => schedulesService.delete(id),
    onSuccess: () => {
      toast.success('Sefer planı silindi')
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Handlers ───────────────────────────────────────────────────────────
  const handleDelete = async (sc: AdminScheduleItem) => {
    const ok = await showConfirm({
      title: 'Sefer planını sil',
      message: `"${sc.name}" ve içindeki ${sc.times.length} sefer saati kalıcı olarak silinecek.`,
      confirmLabel: 'Sil',
      danger: true,
    })
    if (ok) deleteMutation.mutate(sc.id)
  }

  // ── Render ─────────────────────────────────────────────────────────────
  return (
    <div>
      <PageHeader
        title="Sefer Saatleri"
        subtitle={
          selectedLine
            ? `Hat ${selectedLine.code} · ${selectedLine.origin_label} → ${selectedLine.destination_label}`
            : 'Hat seç ve sefer planlarını yönet'
        }
        actions={
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            disabled={!lineId}
            className="btn-primary"
          >
            <PlusIcon className="h-4 w-4" />
            Yeni Sefer Planı
          </button>
        }
      />

      {/* ── Line picker strip ────────────────────────────────────────── */}
      {linesLoading ? (
        <div className="mb-6 flex justify-center">
          <Spinner />
        </div>
      ) : lines.length === 0 ? (
        <EmptyState
          icon={RouteIcon}
          title="Henüz hat yok"
          description="Sefer planı oluşturabilmek için önce Hatlar sayfasından bir hat ekle."
        />
      ) : (
        <div className="mb-5 -mx-4 overflow-x-auto px-4 sm:mx-0 sm:px-0">
          <div className="flex gap-2 pb-2">
            {lines.map((l) => {
              const selected = l.id === lineId
              return (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => setLineId(l.id)}
                  className={clsx(
                    'flex shrink-0 items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-semibold transition-all',
                    selected
                      ? 'border-brand-600 bg-white text-brand-700 shadow-soft ring-1 ring-brand-500'
                      : 'border-surface-border bg-white text-ink hover:border-brand-300 hover:bg-surface-card',
                    !l.is_active && 'opacity-55',
                  )}
                >
                  <span
                    className={clsx(
                      'rounded-md px-1.5 py-0.5 text-[11px] font-bold tracking-wide',
                      selected ? 'bg-brand-600 text-white' : 'bg-brand-50 text-brand-800',
                    )}
                  >
                    Hat {l.code}
                  </span>
                  <span className="max-w-[160px] truncate">{l.name}</span>
                  {!l.is_active && (
                    <span className="text-[10px] uppercase tracking-wider text-warning">
                      pasif
                    </span>
                  )}
                </button>
              )
            })}
          </div>
        </div>
      )}

      {lineId && (
        <>
          {/* ── Hero stats ─────────────────────────────────────────── */}
          <div className="mb-5 overflow-hidden rounded-2xl bg-lake-gradient p-5 text-white shadow-medium">
            <div className="flex flex-wrap items-center gap-5">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 ring-1 ring-white/30">
                <CalendarDaysIcon className="h-6 w-6" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-white/70">
                  Sefer Planı
                </p>
                <h2 className="truncate font-display text-2xl font-bold leading-tight">
                  {selectedLine
                    ? `Hat ${selectedLine.code} — ${selectedLine.name}`
                    : 'Seçim bekliyor'}
                </h2>
                {selectedLine && (
                  <p className="mt-0.5 text-sm text-white/85">
                    {selectedLine.origin_label} → {selectedLine.destination_label}
                  </p>
                )}
              </div>
              <div className="flex gap-2">
                <StatChip
                  label="Toplam Sefer"
                  value={String(totalTimesAcrossLine)}
                />
                <StatChip
                  label="Plan Sayısı"
                  value={String(
                    timetable?.groups.reduce(
                      (n, g) => n + g.schedules.length,
                      0,
                    ) ?? 0,
                  )}
                />
              </div>
            </div>
          </div>

          {/* ── Day-type + direction segmented controls ─────────────── */}
          <div className="mb-4 flex flex-wrap items-center gap-3">
            <SegmentControl<DayType | 'all_days'>
              options={[
                { value: 'weekday',  label: 'Hafta İçi' },
                { value: 'saturday', label: 'Cumartesi' },
                { value: 'sunday',   label: 'Pazar' },
                { value: 'all_days', label: 'Tümü' },
              ]}
              value={dayFilter}
              onChange={setDayFilter}
            />

            <SegmentControl<Direction>
              options={[
                {
                  value: 'forward',
                  label: (
                    <>
                      <ArrowRightIcon className="h-3.5 w-3.5" />
                      {DIRECTION_LABELS.forward}
                    </>
                  ),
                },
                {
                  value: 'backward',
                  label: (
                    <>
                      <ArrowLeftIcon className="h-3.5 w-3.5" />
                      {DIRECTION_LABELS.backward}
                    </>
                  ),
                },
              ]}
              value={dirFilter}
              onChange={setDirFilter}
            />
          </div>

          {/* ── Content ─────────────────────────────────────────────── */}
          {ttError ? (
            <QueryError
              message="Sefer planları yüklenemedi"
              onRetry={() => refetchTt()}
            />
          ) : ttLoading ? (
            <div className="flex justify-center py-20">
              <Spinner size="lg" />
            </div>
          ) : visibleSchedules.length === 0 ? (
            <EmptyState
              icon={CalendarDaysIcon}
              title="Bu seçim için plan yok"
              description="Başka bir gün/yön kombinasyonu dene veya yukarıdan yeni bir sefer planı ekle."
            />
          ) : (
            <div className="space-y-5">
              {visibleSchedules.map((sc) => (
                <ScheduleCard
                  key={sc.id}
                  schedule={sc}
                  onEdit={() => setEditTarget(sc)}
                  onEditTimes={() => setTimesTarget(sc)}
                  onToggleStatus={() =>
                    toggleStatus.mutate({ id: sc.id, active: !sc.is_active })
                  }
                  onDelete={() => handleDelete(sc)}
                />
              ))}
            </div>
          )}
        </>
      )}

      {/* ── Modals ─────────────────────────────────────────────────── */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Yeni Sefer Planı"
        size="md"
      >
        <ScheduleForm
          lines={lines}
          initialValues={{
            line_id:   lineId  ?? undefined,
            day_type:  dayFilter === 'all_days' ? 'weekday' : dayFilter,
            direction: dirFilter,
          }}
          onSubmit={(data) => createMutation.mutate(data)}
          onCancel={() => setCreateOpen(false)}
          isPending={createMutation.isPending}
          apiError={
            createMutation.isError ? getApiError(createMutation.error) : null
          }
        />
      </Modal>

      <Modal
        open={!!editTarget}
        onClose={() => setEditTarget(null)}
        title="Sefer Planını Düzenle"
        size="md"
      >
        {editTarget && (
          <ScheduleForm
            key={editTarget.id}
            lines={lines}
            initialValues={{
              line_id:     lineId ?? undefined,
              name:        editTarget.name,
              day_type:
                (dayFilter === 'all_days' ? 'weekday' : dayFilter) as DayType,
              direction:   dirFilter,
              valid_from:  editTarget.valid_from,
              valid_until: editTarget.valid_until,
            }}
            hideLineSelect
            onSubmit={(data) =>
              updateMutation.mutate({
                id: editTarget.id,
                data: {
                  name:        data.name,
                  day_type:    data.day_type,
                  direction:   data.direction,
                  valid_from:  data.valid_from,
                  valid_until: data.valid_until,
                },
              })
            }
            onCancel={() => setEditTarget(null)}
            isPending={updateMutation.isPending}
            apiError={
              updateMutation.isError
                ? getApiError(updateMutation.error)
                : null
            }
          />
        )}
      </Modal>

      <Modal
        open={!!timesTarget}
        onClose={() => setTimesTarget(null)}
        title={
          timesTarget
            ? `${timesTarget.name} · Sefer Saatleri`
            : 'Sefer Saatleri'
        }
        size="lg"
      >
        {timesTarget && (
          <ScheduleTimesEditor
            scheduleId={timesTarget.id}
            initialTimes={timesTarget.times}
            onClose={() => {
              setTimesTarget(null)
              invalidate()
            }}
            onSaved={() => {
              setTimesTarget(null)
              invalidate()
            }}
          />
        )}
      </Modal>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Local presentational pieces
// ---------------------------------------------------------------------------

function StatChip({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-white/15 px-4 py-2 ring-1 ring-white/20">
      <p className="text-[10px] font-bold uppercase tracking-widest text-white/70">
        {label}
      </p>
      <p className="font-display text-xl font-bold">{value}</p>
    </div>
  )
}

function SegmentControl<T extends string>({
  options,
  value,
  onChange,
}: {
  options: { value: T; label: React.ReactNode }[]
  value: T
  onChange: (v: T) => void
}) {
  return (
    <div className="inline-flex rounded-xl border border-surface-border bg-white p-1 shadow-soft">
      {options.map((opt) => (
        <button
          key={opt.value}
          type="button"
          onClick={() => onChange(opt.value)}
          className={clsx(
            'inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-semibold transition-colors',
            value === opt.value
              ? 'bg-brand-600 text-white shadow-soft'
              : 'text-ink-soft hover:bg-surface-card',
          )}
          aria-pressed={value === opt.value}
        >
          {opt.label}
        </button>
      ))}
    </div>
  )
}

function ScheduleCard({
  schedule,
  onEdit,
  onEditTimes,
  onToggleStatus,
  onDelete,
}: {
  schedule: AdminScheduleItem & { _dayType?: DayType }
  onEdit: () => void
  onEditTimes: () => void
  onToggleStatus: () => void
  onDelete: () => void
}) {
  const { morning, noon, evening } = useMemo(
    () => splitByTimeOfDay(schedule.times),
    [schedule.times],
  )
  const dayLabel = schedule._dayType ? DAY_LABELS[schedule._dayType] : ''

  return (
    <section className="card overflow-hidden">
      {/* Header */}
      <header className="flex flex-wrap items-center gap-3 border-b border-surface-border bg-surface-card px-5 py-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-800 ring-1 ring-brand-600/15">
          <LayersIcon className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate font-display text-base font-bold text-ink">
              {schedule.name}
            </h3>
            {dayLabel && (
              <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-800 ring-1 ring-brand-600/15">
                {dayLabel}
              </span>
            )}
            {!schedule.is_active && (
              <span className="rounded-full bg-warning-soft px-2 py-0.5 text-[11px] font-semibold text-accent-700 ring-1 ring-warning/25">
                Taslak
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-ink-soft">
            {schedule.times.length} sefer
            {schedule.valid_from || schedule.valid_until ? (
              <>
                {' · '}
                {schedule.valid_from
                  ? new Date(schedule.valid_from).toLocaleDateString('tr-TR')
                  : '…'}
                {' – '}
                {schedule.valid_until
                  ? new Date(schedule.valid_until).toLocaleDateString('tr-TR')
                  : '…'}
              </>
            ) : null}
          </p>
        </div>
        <div className="flex gap-1">
          <IconButton
            onClick={onEdit}
            title="Plan bilgilerini düzenle"
            icon={<PencilIcon className="h-4 w-4" />}
          />
          <IconButton
            onClick={onToggleStatus}
            title={schedule.is_active ? 'Pasif yap' : 'Aktif yap'}
            icon={<CheckIcon className="h-4 w-4" />}
            active={schedule.is_active}
          />
          <IconButton
            onClick={onDelete}
            title="Sefer planını sil"
            icon={<Trash2Icon className="h-4 w-4" />}
            danger
          />
        </div>
      </header>

      {/* Times grid */}
      {schedule.times.length === 0 ? (
        <div className="px-5 py-10 text-center">
          <p className="text-sm text-ink-soft">
            Henüz sefer saati eklenmedi.
          </p>
          <button
            type="button"
            onClick={onEditTimes}
            className="mt-3 btn-primary btn-sm"
          >
            <PlusIcon className="h-3.5 w-3.5" />
            Sefer Saatleri Ekle
          </button>
        </div>
      ) : (
        <div className="divide-y divide-surface-border">
          <TimesSection label="Sabah" hint="05:00 – 12:00" times={morning} />
          <TimesSection label="Öğle" hint="12:00 – 17:00" times={noon} />
          <TimesSection label="Akşam" hint="17:00 sonrası" times={evening} />
        </div>
      )}

      {/* Footer */}
      <footer className="flex items-center justify-between gap-3 border-t border-surface-border bg-surface px-5 py-3">
        <p className="text-xs text-ink-soft">
          Tüm saatleri toplu değiştirmek, tek tek eklemekten çok daha hızlı.
        </p>
        <button
          type="button"
          onClick={onEditTimes}
          className="btn-primary btn-sm"
        >
          <PencilIcon className="h-3.5 w-3.5" />
          Saatleri Düzenle
        </button>
      </footer>
    </section>
  )
}

function IconButton({
  onClick,
  title,
  icon,
  active,
  danger,
}: {
  onClick: () => void
  title: string
  icon: React.ReactNode
  active?: boolean
  danger?: boolean
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className={clsx(
        'rounded-lg border border-transparent p-2 transition-colors',
        danger && 'text-danger hover:bg-danger-soft',
        active && !danger && 'text-success hover:bg-success-soft',
        !danger && !active && 'text-ink-soft hover:bg-surface-card',
      )}
    >
      {icon}
    </button>
  )
}

function TimesSection({
  label,
  hint,
  times,
}: {
  label: string
  hint: string
  times: string[]
}) {
  if (times.length === 0) return null
  return (
    <div className="px-5 py-4">
      <div className="mb-2 flex items-baseline gap-2">
        <h4 className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-soft">
          {label}
        </h4>
        <span className="text-[10px] text-ink-muted">{hint}</span>
        <span className="ml-auto rounded-full bg-surface-card px-2 py-0.5 text-[10px] font-semibold text-ink-soft">
          {times.length}
        </span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {times.map((t) => (
          <span
            key={t}
            className="rounded-lg bg-brand-50 px-2.5 py-1 font-mono text-[12.5px] font-semibold text-brand-800 ring-1 ring-brand-600/15"
          >
            {t}
          </span>
        ))}
      </div>
    </div>
  )
}

// Split sorted "HH:MM" strings into morning (< 12), noon (12–17), evening (≥17).
function splitByTimeOfDay(times: string[]) {
  const morning: string[] = []
  const noon: string[] = []
  const evening: string[] = []
  for (const t of times) {
    const hour = parseInt(t.slice(0, 2), 10)
    if (hour < 12) morning.push(t)
    else if (hour < 17) noon.push(t)
    else evening.push(t)
  }
  return { morning, noon, evening }
}
