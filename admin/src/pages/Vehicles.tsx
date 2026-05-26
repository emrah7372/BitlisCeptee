import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  PlusIcon,
  SearchIcon,
  PowerIcon,
  TrashIcon,
  PencilIcon,
  BusIcon,
  ActivityIcon,
  PlayIcon,
  RouteIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import { vehiclesService } from '@/services/vehicles.service'
import { linesService } from '@/services/lines.service'
import { getApiError } from '@/lib/api'
import type { VehicleResponse } from '@/types'
import { useConfirmStore } from '@/store/confirmStore'
import PageHeader from '@/components/ui/PageHeader'
import Table, { type Column } from '@/components/ui/Table'
import Pagination from '@/components/ui/Pagination'
import StatusBadge from '@/components/ui/StatusBadge'
import Modal from '@/components/ui/Modal'
import Spinner from '@/components/ui/Spinner'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import { TableSkeleton } from '@/components/dashboard/SkeletonCard'
import VehicleForm from '@/components/vehicles/VehicleForm'
import VehicleTripModal from '@/components/vehicles/VehicleTripModal'
import StartTripModal from '@/components/vehicles/StartTripModal'

const LIMIT = 20

export default function VehiclesPage() {
  const qc = useQueryClient()

  // ── Filter / pagination state ─────────────────────────────────────────────
  const [skip,         setSkip]         = useState(0)
  const [search,       setSearch]       = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  // '' = no line filter; otherwise a line UUID
  const [lineFilter,   setLineFilter]   = useState('')

  // ── Modal state ───────────────────────────────────────────────────────────
  const [createOpen,   setCreateOpen]   = useState(false)
  const [editVehicle,  setEditVehicle]  = useState<VehicleResponse | null>(null)
  const [tripVehicle,  setTripVehicle]  = useState<VehicleResponse | null>(null)
  const [startTrip,    setStartTrip]    = useState<VehicleResponse | null>(null)

  // ── Queries ───────────────────────────────────────────────────────────────
  const listParams = {
    skip,
    limit:     LIMIT,
    search:    search       || undefined,
    is_active: activeFilter === '' ? null : activeFilter === 'true',
    line_id:   lineFilter   || undefined,
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['vehicles', listParams],
    queryFn:  () => vehiclesService.list(listParams),
    placeholderData: (prev) => prev,
  })

  const { data: linesData } = useQuery({
    queryKey: ['lines', { limit: 200 }],
    queryFn:  () => linesService.list({ limit: 200 }),
    staleTime: Infinity,
  })
  const lines = linesData?.items ?? []

  // Active trips — to know if a vehicle already has one running
  const { data: activeTripsData } = useQuery({
    queryKey: ['trips', { status: 'active', limit: 200 }],
    queryFn:  () => vehiclesService.listTrips({ status: 'active', limit: 200 }),
    refetchInterval: 30_000,
  })
  const activeTripByVehicle = new Map(
    (activeTripsData?.items ?? []).map((t) => [t.vehicle_id, t]),
  )

  // Lazy-fetch vehicle detail when edit modal opens
  const { data: vehicleDetail, isLoading: detailLoading } = useQuery({
    queryKey: ['vehicles', editVehicle?.id],
    queryFn:  () => vehiclesService.getById(editVehicle!.id),
    enabled:  !!editVehicle,
    staleTime: 0,
  })

  // ── Mutations ─────────────────────────────────────────────────────────────
  const showConfirm = useConfirmStore((s) => s.show)

  const invalidateVehicles = () => {
    qc.invalidateQueries({ queryKey: ['vehicles'] })
    qc.invalidateQueries({ queryKey: ['trips'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const createMutation = useMutation({
    mutationFn: vehiclesService.create,
    onSuccess: () => {
      toast.success('Araç oluşturuldu')
      invalidateVehicles()
      setCreateOpen(false)
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const editMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Parameters<typeof vehiclesService.update>[1] }) =>
      vehiclesService.update(id, data),
    onSuccess: () => {
      toast.success('Araç güncellendi')
      qc.invalidateQueries({ queryKey: ['vehicles'] })
      setEditVehicle(null)
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const toggleStatus = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      vehiclesService.setStatus(id, active),
    onSuccess: (updated) => {
      toast.success(`Araç ${updated.is_active ? 'aktif' : 'pasif'} yapıldı`)
      invalidateVehicles()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => vehiclesService.delete(id),
    onSuccess: () => {
      toast.success('Araç silindi')
      invalidateVehicles()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const endTripMutation = useMutation({
    mutationFn: (tripId: string) => vehiclesService.endTrip(tripId),
    onSuccess: () => {
      toast.success('Sefer tamamlandı')
      invalidateVehicles()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const cancelTripMutation = useMutation({
    mutationFn: (tripId: string) => vehiclesService.cancelTrip(tripId),
    onSuccess: () => {
      toast.success('Sefer iptal edildi')
      invalidateVehicles()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Edit initial values ───────────────────────────────────────────────────
  const editInitialValues = vehicleDetail
    ? {
        code:            vehicleDetail.code            ?? undefined,
        plate:           vehicleDetail.plate,
        model:           vehicleDetail.model           ?? undefined,
        capacity:        vehicleDetail.capacity        ?? undefined,
        tracker_id:      vehicleDetail.tracker_id      ?? undefined,
        vehicle_type:    vehicleDetail.vehicle_type,
        status:          vehicleDetail.status,
        location_source: vehicleDetail.location_source ?? undefined,
        // Pre-fill the line selector from the current assignment, so edit
        // mode reflects reality instead of always starting with "unassigned".
        line_id:         vehicleDetail.current_line?.id ?? undefined,
      }
    : undefined

  const hasActiveFilters = !!(search || activeFilter || lineFilter)

  // ── Table columns ─────────────────────────────────────────────────────────
  const columns: Column<VehicleResponse>[] = [
    {
      key: 'plate',
      header: 'Plaka',
      render: (r) => {
        const activeTrip = activeTripByVehicle.get(r.id)
        return (
          <div className="flex items-center gap-2">
            <div className="flex flex-col">
              <span className="font-mono text-sm font-bold tracking-widest text-gray-900">
                {r.plate}
              </span>
              {r.code && (
                <span className="font-mono text-[10px] text-gray-400 tracking-wide">
                  {r.code}
                </span>
              )}
            </div>
            {activeTrip && (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                Seferde
              </span>
            )}
          </div>
        )
      },
    },
    {
      key: 'vehicle_type',
      header: 'Tip',
      render: (r) => {
        const labels: Record<string, string> = { bus: 'Otobüs', minibus: 'Minibüs', dolmus: 'Dolmuş' }
        return (
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
            {labels[r.vehicle_type] ?? r.vehicle_type}
          </span>
        )
      },
    },
    {
      key: 'model',
      header: 'Model',
      render: (r) =>
        r.model ? (
          <span className="text-gray-700">{r.model}</span>
        ) : (
          <span className="text-gray-300">—</span>
        ),
    },
    {
      key: 'line',
      header: 'Atanmış Hat',
      render: (r) =>
        r.current_line ? (
          <span
            className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-800 ring-1 ring-inset ring-brand-600/15"
            title={r.current_line.name}
          >
            <RouteIcon className="h-3 w-3" />
            Hat {r.current_line.code}
          </span>
        ) : (
          <span className="text-gray-300">—</span>
        ),
    },
    {
      key: 'capacity',
      header: 'Kapasite',
      render: (r) =>
        r.capacity ? (
          <span className="text-sm text-gray-700">{r.capacity} kişi</span>
        ) : (
          <span className="text-gray-300">—</span>
        ),
    },
    {
      key: 'tracker',
      header: 'GPS Takip',
      render: (r) =>
        r.tracker_id ? (
          <span className="rounded bg-gray-100 px-2 py-0.5 font-mono text-xs text-gray-600">
            {r.tracker_id}
          </span>
        ) : (
          <span className="text-gray-300">—</span>
        ),
    },
    {
      key: 'op_status',
      header: 'Op. Durum',
      render: (r) => {
        const cfg: Record<string, { label: string; cls: string }> = {
          active:      { label: 'Aktif',   cls: 'bg-emerald-100 text-emerald-700 ring-emerald-600/15' },
          idle:        { label: 'Boşta',   cls: 'bg-slate-100   text-slate-700   ring-slate-600/15'   },
          maintenance: { label: 'Bakımda', cls: 'bg-amber-100   text-amber-800   ring-amber-600/15'   },
        }
        const c = cfg[r.status] ?? cfg.idle
        return (
          <span className={clsx(
            'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ring-inset',
            c.cls,
          )}>
            {c.label}
          </span>
        )
      },
    },
    {
      key: 'status',
      header: 'Sistem',
      render: (r) => <StatusBadge active={r.is_active} />,
    },
    {
      key: 'actions',
      header: '',
      headerClassName: 'text-right',
      className: 'text-right',
      render: (r) => {
        const activeTrip = activeTripByVehicle.get(r.id)
        const anyMutating =
          toggleStatus.isPending ||
          deleteMutation.isPending ||
          endTripMutation.isPending ||
          cancelTripMutation.isPending
        return (
          <div className="flex items-center justify-end gap-1">
            {/* Trip history */}
            <button
              onClick={(e) => { e.stopPropagation(); setTripVehicle(r) }}
              title="Sefer Geçmişi"
              className="btn-ghost btn-sm rounded p-1.5"
            >
              <ActivityIcon className="h-4 w-4 text-brand-400" />
            </button>

            {/* Start / End trip */}
            {activeTrip ? (
              <>
                <button
                  onClick={async (e) => {
                    e.stopPropagation()
                    const ok = await showConfirm({
                      title: 'Seferi Tamamla',
                      message: `"${r.plate}" aracının aktif seferi tamamlandı olarak işaretlensin mi?`,
                      confirmLabel: 'Tamamla',
                    })
                    if (ok) endTripMutation.mutate(activeTrip.id)
                  }}
                  disabled={anyMutating}
                  title="Seferi Tamamla"
                  className="btn-ghost btn-sm rounded p-1.5 text-emerald-600 hover:text-emerald-800"
                >
                  <span className="text-xs font-semibold">BİTİR</span>
                </button>
                <button
                  onClick={async (e) => {
                    e.stopPropagation()
                    const ok = await showConfirm({
                      title: 'Seferi İptal Et',
                      message: `"${r.plate}" aracının aktif seferi iptal edilsin mi?`,
                      confirmLabel: 'İptal Et',
                      danger: true,
                    })
                    if (ok) cancelTripMutation.mutate(activeTrip.id)
                  }}
                  disabled={anyMutating}
                  title="Seferi İptal Et"
                  className="btn-ghost btn-sm rounded p-1.5 text-red-400 hover:text-red-600"
                >
                  <span className="text-xs font-semibold">İPTAL</span>
                </button>
              </>
            ) : r.is_active ? (
              <button
                onClick={(e) => { e.stopPropagation(); setStartTrip(r) }}
                title="Sefer Başlat"
                className="btn-ghost btn-sm rounded p-1.5 text-brand-600 hover:text-brand-800"
              >
                <PlayIcon className="h-4 w-4" />
              </button>
            ) : null}

            {/* Edit */}
            <button
              onClick={(e) => { e.stopPropagation(); setEditVehicle(r) }}
              title="Düzenle"
              className="btn-ghost btn-sm rounded p-1.5"
            >
              <PencilIcon className="h-4 w-4 text-gray-400" />
            </button>

            {/* Toggle status */}
            <button
              onClick={(e) => {
                e.stopPropagation()
                toggleStatus.mutate({ id: r.id, active: !r.is_active })
              }}
              disabled={anyMutating || !!activeTrip}
              title={
                activeTrip
                  ? 'Aktif seferi olan araç pasif yapılamaz'
                  : r.is_active
                  ? 'Pasif yap'
                  : 'Aktif yap'
              }
              className={clsx(
                'btn-ghost btn-sm rounded p-1.5',
                activeTrip && 'cursor-not-allowed opacity-30',
              )}
            >
              <PowerIcon
                className={`h-4 w-4 ${r.is_active ? 'text-emerald-500' : 'text-gray-300'}`}
              />
            </button>

            {/* Delete */}
            <button
              onClick={async (e) => {
                e.stopPropagation()
                if (activeTrip) {
                  toast.error('Aktif seferi olan araç silinemez')
                  return
                }
                const ok = await showConfirm({
                  title: 'Aracı Sil',
                  message: `"${r.plate}" plakalı araç kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
                  confirmLabel: 'Sil',
                  danger: true,
                })
                if (ok) deleteMutation.mutate(r.id)
              }}
              title={activeTrip ? 'Aktif seferi olan araç silinemez' : 'Sil'}
              className={clsx(
                'btn-ghost btn-sm rounded p-1.5',
                activeTrip ? 'cursor-not-allowed opacity-30 text-gray-300' : 'text-red-400 hover:text-red-600',
              )}
            >
              <TrashIcon className="h-4 w-4" />
            </button>
          </div>
        )
      },
    },
  ]

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div>
      <PageHeader
        title="Araçlar"
        subtitle={data ? `${data.total} araç` : undefined}
        actions={
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="btn-primary"
          >
            <PlusIcon className="h-4 w-4" />
            Yeni Araç
          </button>
        }
      />

      {/* ── Filters ─────────────────────────────────────────────────────── */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[200px] max-w-xs flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setSkip(0) }}
            placeholder="Plaka ara…"
            className="input pl-9 font-mono"
          />
        </div>

        {/* Line filter — fed by the same `lines` query used for the trip
            modal so there is no extra round-trip. */}
        <div className="relative">
          <RouteIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <select
            value={lineFilter}
            onChange={(e) => { setLineFilter(e.target.value); setSkip(0) }}
            className="input w-auto min-w-[190px] pl-9"
          >
            <option value="">Tüm hatlar</option>
            {lines.map((l) => (
              <option key={l.id} value={l.id}>
                Hat {l.code} — {l.name}
              </option>
            ))}
          </select>
        </div>

        <select
          value={activeFilter}
          onChange={(e) => { setActiveFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm araçlar</option>
          <option value="true">Aktif</option>
          <option value="false">Pasif</option>
        </select>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={() => {
              setSearch('')
              setActiveFilter('')
              setLineFilter('')
              setSkip(0)
            }}
            className="text-sm text-ink-muted underline hover:text-ink"
          >
            Filtreleri temizle
          </button>
        )}
      </div>

      {/* ── Table ───────────────────────────────────────────────────────── */}
      {isError ? (
        <QueryError
          message="Araç listesi yüklenemedi"
          onRetry={() => refetch()}
        />
      ) : isLoading && !data ? (
        <TableSkeleton rows={7} cols={6} />
      ) : (
        <div className="card overflow-hidden">
          {data?.total === 0 ? (
            <EmptyState
              icon={BusIcon}
              title="Araç bulunamadı"
              description={
                hasActiveFilters
                  ? 'Filtreleri değiştirmeyi deneyin.'
                  : 'Filoya araç eklemek için "Yeni Araç" butonunu kullanın.'
              }
              action={
                !hasActiveFilters ? (
                  <button
                    type="button"
                    onClick={() => setCreateOpen(true)}
                    className="btn-primary"
                  >
                    <PlusIcon className="h-4 w-4" />
                    İlk Aracı Ekle
                  </button>
                ) : undefined
              }
            />
          ) : (
            <>
              <Table
                columns={columns}
                data={data?.items ?? []}
                keyExtractor={(r) => r.id}
                loading={isLoading}
                emptyMessage="Araç bulunamadı"
              />
              {data && (
                <Pagination
                  skip={skip}
                  limit={LIMIT}
                  total={data.total}
                  onPageChange={setSkip}
                />
              )}
            </>
          )}
        </div>
      )}

      {/* ── Create modal ────────────────────────────────────────────────── */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Yeni Araç Ekle"
        size="md"
      >
        <VehicleForm
          key={createOpen ? 'open' : 'closed'}
          onSubmit={(data) => createMutation.mutate(data)}
          onCancel={() => setCreateOpen(false)}
          isPending={createMutation.isPending}
          apiError={createMutation.isError ? getApiError(createMutation.error) : null}
        />
      </Modal>

      {/* ── Edit modal ────────────────────────────────────────────────────── */}
      <Modal
        open={!!editVehicle}
        onClose={() => setEditVehicle(null)}
        title="Aracı Düzenle"
        size="md"
      >
        {detailLoading ? (
          <div className="flex items-center justify-center py-12">
            <Spinner size="lg" />
          </div>
        ) : (
          <VehicleForm
            key={editVehicle?.id ?? 'edit'}
            initialValues={editInitialValues}
            onSubmit={(data) =>
              editVehicle && editMutation.mutate({ id: editVehicle.id, data })
            }
            onCancel={() => setEditVehicle(null)}
            isPending={editMutation.isPending}
            apiError={editMutation.isError ? getApiError(editMutation.error) : null}
          />
        )}
      </Modal>

      {/* ── Start trip modal ────────────────────────────────────────────── */}
      {startTrip && (
        <StartTripModal
          key={startTrip.id}
          open={!!startTrip}
          onClose={() => setStartTrip(null)}
          vehicle={startTrip}
          lines={lines}
          onSuccess={() => {
            setStartTrip(null)
            invalidateVehicles()
          }}
        />
      )}

      {/* ── Trip history modal ───────────────────────────────────────────── */}
      {tripVehicle && (
        <VehicleTripModal
          key={tripVehicle.id}
          open={!!tripVehicle}
          onClose={() => setTripVehicle(null)}
          vehicle={tripVehicle}
          lines={lines}
        />
      )}
    </div>
  )
}
