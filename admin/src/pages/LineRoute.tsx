import { useState, useCallback } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  DndContext,
  DragEndEvent,
  KeyboardSensor,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import {
  SortableContext,
  arrayMove,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import {
  ArrowLeftIcon,
  PlusIcon,
  Trash2Icon,
  ChevronUpIcon,
  ChevronDownIcon,
  MapPinIcon,
  RouteIcon,
  CheckIcon,
  GripVerticalIcon,
  AlertCircleIcon,
} from 'lucide-react'
import { useConfirmStore } from '@/store/confirmStore'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import {
  lineRouteService,
  type RouteDirection,
} from '@/services/lineRoute.service'
import { getApiError } from '@/lib/api'
import type { LineStopItem, LineStopReorderItem, StopResponse } from '@/types'
import Spinner, { FullPageSpinner } from '@/components/ui/Spinner'
import StatusBadge from '@/components/ui/StatusBadge'
import EmptyState from '@/components/ui/EmptyState'
import StopPickerModal from '@/components/lineRoute/StopPickerModal'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatDistance(meters: number | null): string {
  if (meters === null) return '—'
  if (meters < 1000) return `${meters} m`
  return `${(meters / 1000).toFixed(1)} km`
}

function formatDuration(secs: number | null): string {
  if (secs === null) return '—'
  const m = Math.floor(secs / 60)
  const s = secs % 60
  if (m === 0) return `${s}s`
  return s > 0 ? `${m}d ${s}s` : `${m}d`
}

// ---------------------------------------------------------------------------
// Stop row (pure display, no DnD awareness)
// ---------------------------------------------------------------------------

interface StopRowProps {
  stop: LineStopItem
  index: number
  total: number
  onMoveUp: () => void
  onMoveDown: () => void
  onRemove: () => void
  isMutating: boolean
  isDragging?: boolean
  dragHandleProps?: React.HTMLAttributes<HTMLButtonElement>
}

function StopRow({
  stop,
  index,
  total,
  onMoveUp,
  onMoveDown,
  onRemove,
  isMutating,
  isDragging = false,
  dragHandleProps,
}: StopRowProps) {
  const isFirst = index === 0
  const isLast  = index === total - 1

  return (
    <div
      className={clsx(
        'group flex items-center gap-3 rounded-xl border bg-white px-4 py-3 shadow-sm transition-all',
        isDragging
          ? 'scale-[1.02] border-brand-300 shadow-lg ring-2 ring-brand-200'
          : stop.is_terminal
            ? 'border-amber-200 hover:shadow-md'
            : 'border-gray-200 hover:shadow-md',
      )}
    >
      {/* Drag handle */}
      <button
        type="button"
        title="Sürükle"
        className={clsx(
          'shrink-0 cursor-grab rounded p-0.5 text-gray-300 transition-colors active:cursor-grabbing',
          'hover:text-gray-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400',
          isMutating && 'pointer-events-none opacity-30',
        )}
        {...dragHandleProps}
      >
        <GripVerticalIcon className="h-4 w-4" />
      </button>

      {/* Sequence badge */}
      <div
        className={clsx(
          'flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold',
          isFirst || isLast ? 'bg-brand-600 text-white' : 'bg-gray-100 text-gray-600',
        )}
      >
        {stop.sequence_order}
      </div>

      {/* Connector line (visual) */}
      <div className="flex shrink-0 flex-col items-center self-stretch py-1">
        {!isFirst && <div className="w-px flex-1 bg-gray-200" />}
        <MapPinIcon
          className={clsx(
            'h-3.5 w-3.5',
            stop.is_terminal ? 'text-amber-500' : 'text-brand-400',
          )}
        />
        {!isLast && <div className="w-px flex-1 bg-gray-200" />}
      </div>

      {/* Stop info */}
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="truncate text-sm font-semibold text-gray-900">{stop.name}</span>
          {stop.is_terminal && (
            <span className="shrink-0 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700">
              Terminal
            </span>
          )}
        </div>
        <div className="mt-0.5 flex items-center gap-3 text-xs text-gray-400">
          {stop.code && <span>#{stop.code}</span>}
          <span>{formatDistance(stop.distance_from_origin_m)}</span>
          <span>{formatDuration(stop.estimated_duration_sec)}</span>
          <span className="font-mono text-[10px]">
            {stop.latitude.toFixed(5)}, {stop.longitude.toFixed(5)}
          </span>
        </div>
      </div>

      {/* Move buttons + remove (keyboard fallback / always visible on mobile) */}
      <div className="flex shrink-0 items-center gap-0.5 opacity-0 transition-opacity group-hover:opacity-100">
        <button
          type="button"
          onClick={onMoveUp}
          disabled={isFirst || isMutating}
          title="Yukarı taşı"
          className="rounded p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-700 disabled:cursor-not-allowed disabled:opacity-30"
        >
          <ChevronUpIcon className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={onMoveDown}
          disabled={isLast || isMutating}
          title="Aşağı taşı"
          className="rounded p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-700 disabled:cursor-not-allowed disabled:opacity-30"
        >
          <ChevronDownIcon className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={onRemove}
          disabled={isMutating}
          title="Güzergahtan kaldır"
          className="rounded p-1.5 text-red-400 hover:bg-red-50 hover:text-red-600 disabled:cursor-not-allowed disabled:opacity-30"
        >
          <Trash2Icon className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Sortable wrapper (adds DnD behaviour to StopRow)
// ---------------------------------------------------------------------------

interface SortableStopRowProps extends Omit<StopRowProps, 'isDragging' | 'dragHandleProps'> {}

function SortableStopRow(props: SortableStopRowProps) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: props.stop.line_stop_id })

  const style: React.CSSProperties = {
    transform: CSS.Transform.toString(transform),
    transition,
    zIndex: isDragging ? 10 : undefined,
    position: isDragging ? 'relative' : undefined,
  }

  return (
    <div ref={setNodeRef} style={style} {...attributes}>
      <StopRow
        {...props}
        isDragging={isDragging}
        dragHandleProps={listeners as React.HTMLAttributes<HTMLButtonElement>}
      />
    </div>
  )
}

// ---------------------------------------------------------------------------
// Route summary header
// ---------------------------------------------------------------------------

interface RouteSummaryProps {
  stopCount: number
  terminalCount: number
  originLabel: string
  destinationLabel: string
}

function RouteSummary({ stopCount, terminalCount, originLabel, destinationLabel }: RouteSummaryProps) {
  return (
    <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
      {[
        { label: 'Toplam Durak', value: stopCount },
        { label: 'Terminal Durak', value: terminalCount },
        { label: 'Kalkış', value: originLabel },
        { label: 'Varış', value: destinationLabel },
      ].map(({ label, value }) => (
        <div key={label} className="card p-4">
          <p className="text-xs font-medium uppercase tracking-wider text-gray-400">{label}</p>
          <p className="mt-1 truncate text-lg font-bold text-gray-900">{value}</p>
        </div>
      ))}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

export default function LineRoutePage() {
  const { lineId } = useParams<{ lineId: string }>()
  const navigate = useNavigate()
  const qc = useQueryClient()

  const [pickerOpen, setPickerOpen] = useState(false)
  const [localStops, setLocalStops] = useState<LineStopItem[] | null>(null)
  const [hasUnsaved, setHasUnsaved] = useState(false)
  // Active route leg. Defaults to 'forward' to match the historical
  // single-direction view; switching legs reloads the stop list and
  // every mutation below scopes itself to the active leg.
  const [direction, setDirection] = useState<RouteDirection>('forward')

  const showConfirm = useConfirmStore((s) => s.show)

  // ── DnD sensors ───────────────────────────────────────────────────────────
  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 5 },
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    }),
  )

  // ── Fetch line detail ──────────────────────────────────────────────────────
  const {
    data: line,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ['line-route', lineId, direction],
    queryFn: () => lineRouteService.getLineDetail(lineId!, direction),
    enabled: !!lineId,
    placeholderData: (prev) => prev,
  })

  const displayedStops: LineStopItem[] = localStops ?? (line?.stops ?? [])
  const assignedStopIds = new Set(displayedStops.map((s) => s.stop_id))

  // ── Mutations ──────────────────────────────────────────────────────────────

  const addStopMutation = useMutation({
    mutationFn: ({ stop }: { stop: StopResponse }) => {
      // `length + 1` is unsafe — the backend keeps gaps when stops are
      // removed ("sequence gaps are left intact"), so a list of length 3
      // could legitimately have sequences [1, 2, 5]. Compute the next slot
      // from the max actually present.
      const nextSeq =
        displayedStops.length === 0
          ? 1
          : Math.max(...displayedStops.map((s) => s.sequence_order)) + 1
      return lineRouteService.addStop(
        lineId!,
        {
          stop_id:        stop.id,
          sequence_order: nextSeq,
        },
        direction,
      )
    },
    onSuccess: () => {
      toast.success('Durak güzergaha eklendi')
      setPickerOpen(false)
      setLocalStops(null)
      setHasUnsaved(false)
      qc.invalidateQueries({ queryKey: ['line-route', lineId] })
      qc.invalidateQueries({ queryKey: ['lines', lineId] })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const removeStopMutation = useMutation({
    mutationFn: (stopId: string) =>
      lineRouteService.removeStop(lineId!, stopId, direction),
    onSuccess: () => {
      toast.success('Durak güzergahtan kaldırıldı')
      setLocalStops(null)
      setHasUnsaved(false)
      qc.invalidateQueries({ queryKey: ['line-route', lineId] })
      qc.invalidateQueries({ queryKey: ['lines', lineId] })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const reorderMutation = useMutation({
    mutationFn: (items: LineStopReorderItem[]) =>
      lineRouteService.reorderStops(lineId!, { items }, direction),
    onSuccess: () => {
      toast.success('Sıralama kaydedildi')
      setHasUnsaved(false)
      qc.invalidateQueries({ queryKey: ['line-route', lineId] })
      qc.invalidateQueries({ queryKey: ['lines', lineId] })
      setLocalStops(null)
    },
    onError: (e) => {
      toast.error(getApiError(e))
      setLocalStops(null)
      setHasUnsaved(false)
    },
  })

  // ── Reorder helpers ────────────────────────────────────────────────────────

  const applyNewOrder = useCallback((newList: LineStopItem[]) => {
    // Re-assign sequence_order to match visual position (1-based)
    const reindexed = newList.map((s, i) => ({ ...s, sequence_order: i + 1 }))
    setLocalStops(reindexed)
    setHasUnsaved(true)
  }, [])

  // Drag-and-drop end handler
  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event
    if (!over || active.id === over.id) return

    const base = localStops ?? (line?.stops ?? [])
    const oldIndex = base.findIndex((s) => s.line_stop_id === active.id)
    const newIndex = base.findIndex((s) => s.line_stop_id === over.id)
    if (oldIndex === -1 || newIndex === -1) return

    applyNewOrder(arrayMove(base, oldIndex, newIndex))
  }

  // Arrow-button swap (keyboard fallback)
  const swapStops = useCallback(
    (indexA: number, indexB: number) => {
      const base = localStops ?? (line?.stops ?? [])
      const next = [...base]
      ;[next[indexA], next[indexB]] = [next[indexB], next[indexA]]
      applyNewOrder(next)
    },
    [localStops, line, applyNewOrder],
  )

  const saveReorder = () => {
    if (!localStops) return
    const items: LineStopReorderItem[] = localStops.map((s) => ({
      line_stop_id:   s.line_stop_id,
      sequence_order: s.sequence_order,
    }))
    reorderMutation.mutate(items)
  }

  const discardReorder = () => {
    setLocalStops(null)
    setHasUnsaved(false)
  }

  const handleRemove = async (stop: LineStopItem) => {
    if (hasUnsaved) {
      toast.error('Önce sıralama değişikliklerini kaydedin veya iptal edin.')
      return
    }
    const ok = await showConfirm({
      title: 'Durağı Kaldır',
      message: `"${stop.name}" durağı güzergahtan kaldırılsın mı?`,
      confirmLabel: 'Kaldır',
      danger: true,
    })
    if (ok) removeStopMutation.mutate(stop.stop_id)
  }

  const anyMutating =
    addStopMutation.isPending || removeStopMutation.isPending || reorderMutation.isPending

  // ── Render ─────────────────────────────────────────────────────────────────

  if (isLoading) return <FullPageSpinner />

  if (isError || !line) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <AlertCircleIcon className="mb-3 h-10 w-10 text-red-400" />
        <p className="text-sm font-medium text-gray-800">Hat yüklenemedi</p>
        <p className="mt-1 text-xs text-gray-500">{getApiError(error)}</p>
        <button onClick={() => navigate('/lines')} className="btn-secondary mt-4">
          Hatlar listesine dön
        </button>
      </div>
    )
  }

  return (
    <div>
      {/* ── Page header ─────────────────────────────────────────────────── */}
      <div className="mb-6">
        <Link
          to="/lines"
          className="mb-3 inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-800"
        >
          <ArrowLeftIcon className="h-3.5 w-3.5" />
          Hatlar
        </Link>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              {line.color_hex && (
                <span
                  className="h-4 w-4 shrink-0 rounded-full border border-gray-200"
                  style={{ backgroundColor: line.color_hex }}
                />
              )}
              <span className="text-xs font-semibold uppercase tracking-widest text-gray-400">
                Hat {line.code}
              </span>
              <StatusBadge active={line.is_active} />
            </div>
            <h1 className="mt-1 text-xl font-semibold text-gray-900">{line.name}</h1>
            <p className="mt-0.5 text-sm text-gray-500">
              {line.origin_label} → {line.destination_label}
            </p>
            {line.line_type && (
              <span className="mt-1.5 inline-block badge-blue">{line.line_type.label}</span>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {hasUnsaved && (
              <>
                <button
                  type="button"
                  onClick={discardReorder}
                  disabled={anyMutating}
                  className="btn-secondary"
                >
                  İptal
                </button>
                <button
                  type="button"
                  onClick={saveReorder}
                  disabled={anyMutating}
                  className="btn-primary"
                >
                  {reorderMutation.isPending ? (
                    <span className="flex items-center gap-2">
                      <Spinner size="sm" className="text-white" />
                      Kaydediliyor…
                    </span>
                  ) : (
                    <span className="flex items-center gap-2">
                      <CheckIcon className="h-4 w-4" />
                      Sıralamayı Kaydet
                    </span>
                  )}
                </button>
              </>
            )}
            <button
              type="button"
              onClick={() => setPickerOpen(true)}
              disabled={anyMutating}
              className="btn-primary"
            >
              <PlusIcon className="h-4 w-4" />
              Durak Ekle
            </button>
          </div>
        </div>
      </div>

      {/* ── Direction tabs ────────────────────────────────────────────────── */}
      <div className="mb-4 inline-flex rounded-lg bg-surface-subtle p-1 ring-1 ring-surface-border">
        {(
          [
            { key: 'forward',  label: 'Gidiş Yönü', hint: 'Origin → Destination' },
            { key: 'backward', label: 'Dönüş Yönü', hint: 'Destination → Origin' },
          ] as const
        ).map((opt) => {
          const active = direction === opt.key
          return (
            <button
              key={opt.key}
              type="button"
              onClick={() => {
                if (hasUnsaved) {
                  toast(
                    'Önce mevcut sıralama değişikliklerini kaydet veya iptal et.',
                    { icon: '⚠️' },
                  )
                  return
                }
                setDirection(opt.key)
                setLocalStops(null)
              }}
              title={opt.hint}
              className={clsx(
                'flex items-center gap-2 rounded-md px-4 py-2 text-sm font-semibold transition',
                active
                  ? 'bg-white text-brand-800 shadow-sm ring-1 ring-brand-600/20'
                  : 'text-ink-soft hover:text-ink',
              )}
            >
              {opt.label}
              {active && (
                <span className="rounded-full bg-brand-50 px-1.5 py-0.5 font-mono text-[10px] text-brand-800">
                  {displayedStops.length}
                </span>
              )}
            </button>
          )
        })}
      </div>

      {/* ── Unsaved changes banner ────────────────────────────────────────── */}
      {hasUnsaved && (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <AlertCircleIcon className="h-4 w-4 shrink-0" />
          Kaydedilmemiş sıralama değişiklikleriniz var. Sürükleyerek veya ok tuşlarıyla sıralayabilirsiniz.
        </div>
      )}

      {/* ── Route summary ────────────────────────────────────────────────── */}
      <RouteSummary
        stopCount={displayedStops.length}
        terminalCount={displayedStops.filter((s) => s.is_terminal).length}
        originLabel={line.origin_label}
        destinationLabel={line.destination_label}
      />

      {/* ── Stop list ────────────────────────────────────────────────────── */}
      {displayedStops.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={RouteIcon}
            title="Güzergah boş"
            description="Bu hatta henüz durak eklenmemiş. Güzergah oluşturmak için durak ekleyin."
            action={
              <button type="button" onClick={() => setPickerOpen(true)} className="btn-primary">
                <PlusIcon className="h-4 w-4" />
                İlk Durağı Ekle
              </button>
            }
          />
        </div>
      ) : (
        <>
          {/* Remove loading overlay */}
          {removeStopMutation.isPending && (
            <div className="mb-3 flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-700">
              <Spinner size="sm" />
              Durak kaldırılıyor…
            </div>
          )}

          <DndContext
            sensors={sensors}
            collisionDetection={closestCenter}
            onDragEnd={handleDragEnd}
          >
            <SortableContext
              items={displayedStops.map((s) => s.line_stop_id)}
              strategy={verticalListSortingStrategy}
            >
              <div className="space-y-2">
                {displayedStops.map((stop, index) => (
                  <SortableStopRow
                    key={stop.line_stop_id}
                    stop={stop}
                    index={index}
                    total={displayedStops.length}
                    onMoveUp={() => swapStops(index, index - 1)}
                    onMoveDown={() => swapStops(index, index + 1)}
                    onRemove={() => handleRemove(stop)}
                    isMutating={anyMutating}
                  />
                ))}

                {/* Route end cap */}
                <div className="flex items-center gap-3 px-4 py-2">
                  <div className="h-px flex-1 bg-gray-200" />
                  <span className="text-xs text-gray-400">{displayedStops.length} durak</span>
                  <div className="h-px flex-1 bg-gray-200" />
                </div>
              </div>
            </SortableContext>
          </DndContext>
        </>
      )}

      {/* ── Operator notes ────────────────────────────────────────────────── */}
      {line.operator_notes && (
        <div className="mt-6 card p-4">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-gray-400">
            Operatör Notları
          </p>
          <p className="text-sm text-gray-700">{line.operator_notes}</p>
        </div>
      )}

      {/* ── Stop Picker Modal ─────────────────────────────────────────────── */}
      <StopPickerModal
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        onSelect={(stop) => addStopMutation.mutate({ stop })}
        assignedStopIds={assignedStopIds}
        isPending={addStopMutation.isPending}
      />
    </div>
  )
}
