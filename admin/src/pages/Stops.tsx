import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  PlusIcon,
  PencilIcon,
  PowerIcon,
  TrashIcon,
  SearchIcon,
  ShieldCheckIcon,
  MapPinIcon,
  RouteIcon,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { clsx } from 'clsx'
import { stopsService } from '@/services/stops.service'
import { linesService } from '@/services/lines.service'
import { getApiError } from '@/lib/api'
import type { StopResponse, StopScope } from '@/types'
import { useConfirmStore } from '@/store/confirmStore'
import PageHeader from '@/components/ui/PageHeader'
import Table, { type Column } from '@/components/ui/Table'
import Pagination from '@/components/ui/Pagination'
import StatusBadge from '@/components/ui/StatusBadge'
import Modal from '@/components/ui/Modal'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import { TableSkeleton } from '@/components/dashboard/SkeletonCard'
import StopForm from '@/components/stops/StopForm'

const LIMIT = 25

export default function StopsPage() {
  const qc = useQueryClient()

  // ── Filter / pagination state ──────────────────────────────────────────
  const [skip,           setSkip]           = useState(0)
  const [search,         setSearch]         = useState('')
  const [terminalFilter, setTerminalFilter] = useState('')
  const [activeFilter,   setActiveFilter]   = useState('')
  // 'all' = both scopes; otherwise one of StopScope
  const [scopeFilter,    setScopeFilter]    = useState<'all' | StopScope>('all')
  // '' = no line filter; otherwise a line UUID
  const [lineFilter,     setLineFilter]     = useState('')

  // ── Modal state ────────────────────────────────────────────────────────
  const [createOpen,  setCreateOpen]  = useState(false)
  const [editTarget,  setEditTarget]  = useState<StopResponse | null>(null)
  const [editOpen,    setEditOpen]    = useState(false)

  // ── Queries ────────────────────────────────────────────────────────────
  const listParams = {
    skip,
    limit: LIMIT,
    search:        search          || undefined,
    terminal_only: terminalFilter === 'true' ? true : undefined,
    is_active:     activeFilter   === ''     ? null : activeFilter === 'true',
    scope:         scopeFilter    === 'all'  ? undefined : scopeFilter,
    line_id:       lineFilter     || undefined,
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['stops', listParams],
    queryFn:  () => stopsService.list(listParams),
    placeholderData: (prev) => prev,
  })

  // Lines for the "Hatta göre filtrele" dropdown — a single cheap lookup,
  // cached for the whole Stops page session.
  const { data: linesData } = useQuery({
    queryKey: ['lines', 'for-stop-filter'],
    queryFn:  () => linesService.list({ is_active: true, limit: 200 }),
    staleTime: 5 * 60_000,
  })
  const lines = linesData?.items ?? []

  // ── Mutations ──────────────────────────────────────────────────────────
  const invalidateStops = () => {
    qc.invalidateQueries({ queryKey: ['stops'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const createMutation = useMutation({
    mutationFn: stopsService.create,
    onSuccess: () => {
      toast.success('Durak oluşturuldu')
      invalidateStops()
      setCreateOpen(false)
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const editMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Parameters<typeof stopsService.update>[1] }) =>
      stopsService.update(id, data),
    onSuccess: () => {
      toast.success('Durak güncellendi')
      invalidateStops()
      closeEdit()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const toggleStatus = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      stopsService.setStatus(id, active),
    onSuccess: (updated) => {
      toast.success(`Durak ${updated.is_active ? 'aktif' : 'pasif'} yapıldı`)
      invalidateStops()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteMutation = useMutation({
    mutationFn: stopsService.delete,
    onSuccess: () => {
      toast.success('Durak silindi')
      invalidateStops()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Helpers ────────────────────────────────────────────────────────────
  const showConfirm = useConfirmStore((s) => s.show)

  const closeEdit = () => { setEditOpen(false); setEditTarget(null) }

  const openEdit = (row: StopResponse) => {
    setEditTarget(row)
    setEditOpen(true)
  }

  const resetFilters = () => {
    setSearch('')
    setTerminalFilter('')
    setActiveFilter('')
    setScopeFilter('all')
    setLineFilter('')
    setSkip(0)
  }

  const hasActiveFilters =
    !!(search || terminalFilter || activeFilter || lineFilter) ||
    scopeFilter !== 'all'

  // ── Table columns ──────────────────────────────────────────────────────
  const columns: Column<StopResponse>[] = [
    {
      key: 'name',
      header: 'Durak Adı',
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <span className="font-medium text-gray-900">{r.name}</span>
          {r.is_terminal && (
            <span title="Terminal / ana durak" className="inline-flex">
              <ShieldCheckIcon className="h-3.5 w-3.5 text-brand-500" aria-hidden="true" />
            </span>
          )}
        </div>
      ),
    },
    {
      key: 'code',
      header: 'Kod',
      render: (r) => (
        <span className="font-mono text-xs text-gray-500">{r.code ?? '—'}</span>
      ),
    },
    {
      key: 'coords',
      header: 'Koordinat',
      render: (r) => (
        <span className="font-mono text-xs text-gray-400">
          {r.latitude.toFixed(6)}, {r.longitude.toFixed(6)}
        </span>
      ),
    },
    {
      key: 'scope',
      header: 'Kapsam',
      render: (r) =>
        r.scope === 'intercity' ? (
          <span className="badge-purple">Şehirler Arası</span>
        ) : (
          <span className="badge-blue">Şehir İçi</span>
        ),
    },
    {
      key: 'vehicle_type',
      header: 'Taşıt',
      render: (r) => {
        const map = {
          bus:     { label: 'Otobüs',  icon: '🚌', cls: 'badge-blue'   },
          minibus: { label: 'Minibüs', icon: '🚐', cls: 'badge-purple' },
          dolmus:  { label: 'Dolmuş',  icon: '🚕', cls: 'badge-gray'  },
        } as const
        if (!r.vehicle_type) return <span className="text-xs text-gray-300">—</span>
        const v = map[r.vehicle_type as keyof typeof map]
        return <span className={v.cls}>{v.icon} {v.label}</span>
      },
    },
    {
      key: 'terminal',
      header: 'Tür',
      render: (r) => (
        r.is_terminal
          ? <span className="badge-blue">Terminal</span>
          : <span className="badge-gray">Normal</span>
      ),
    },
    {
      key: 'updated',
      header: 'Güncelleme',
      render: (r) => (
        <span className="text-xs text-gray-400">
          {new Date(r.updated_at).toLocaleDateString('tr-TR')}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Durum',
      render: (r) => <StatusBadge active={r.is_active} />,
    },
    {
      key: 'actions',
      header: '',
      headerClassName: 'text-right',
      className: 'text-right',
      render: (r) => (
        <div className="flex items-center justify-end gap-1">
          <button
            onClick={(e) => { e.stopPropagation(); openEdit(r) }}
            title="Düzenle"
            className="btn-ghost btn-sm rounded p-1.5"
          >
            <PencilIcon className="h-4 w-4 text-gray-400" />
          </button>
          <button
            onClick={(e) => { e.stopPropagation(); toggleStatus.mutate({ id: r.id, active: !r.is_active }) }}
            title={r.is_active ? 'Pasif yap' : 'Aktif yap'}
            className="btn-ghost btn-sm rounded p-1.5"
          >
            <PowerIcon className={`h-4 w-4 ${r.is_active ? 'text-emerald-500' : 'text-gray-300'}`} />
          </button>
          <button
            onClick={async (e) => {
              e.stopPropagation()
              const ok = await showConfirm({
                title: 'Durağı Sil',
                message: `"${r.name}" kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
                confirmLabel: 'Sil',
                danger: true,
              })
              if (ok) deleteMutation.mutate(r.id)
            }}
            title="Sil"
            className="btn-ghost btn-sm rounded p-1.5 text-red-400 hover:text-red-600"
          >
            <TrashIcon className="h-4 w-4" />
          </button>
        </div>
      ),
    },
  ]

  // ── Render ─────────────────────────────────────────────────────────────
  return (
    <div>
      <PageHeader
        title="Duraklar"
        subtitle={
          data
            ? lineFilter && lines.length > 0
              ? `${data.total} durak · Hat ${
                  lines.find((l) => l.id === lineFilter)?.code ?? ''
                } · Sefer sırasına göre sıralandı`
              : `${data.total} kayıt`
            : undefined
        }
        actions={
          <button onClick={() => setCreateOpen(true)} className="btn-primary">
            <PlusIcon className="h-4 w-4" />
            Yeni Durak
          </button>
        }
      />

      {/* ── Scope segmented control ─────────────────────────────────── */}
      <div className="mb-4 inline-flex rounded-xl border border-surface-border bg-white p-1 shadow-soft">
        {(
          [
            { value: 'all',       label: 'Tümü' },
            { value: 'city',      label: 'Şehir İçi' },
            { value: 'intercity', label: 'Şehirler Arası' },
          ] as const
        ).map((opt) => (
          <button
            key={opt.value}
            type="button"
            onClick={() => { setScopeFilter(opt.value); setSkip(0) }}
            className={clsx(
              'rounded-lg px-3.5 py-1.5 text-sm font-semibold transition-colors',
              scopeFilter === opt.value
                ? 'bg-brand-600 text-white shadow-soft'
                : 'text-ink-soft hover:bg-surface-card',
            )}
            aria-pressed={scopeFilter === opt.value}
          >
            {opt.label}
          </button>
        ))}
      </div>

      {/* ── Filters ───────────────────────────────────────────────────── */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[200px] max-w-xs flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setSkip(0) }}
            placeholder="İsim veya kod ara…"
            className="input pl-9"
          />
        </div>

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
          value={terminalFilter}
          onChange={(e) => { setTerminalFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm duraklar</option>
          <option value="true">Sadece terminal</option>
        </select>

        <select
          value={activeFilter}
          onChange={(e) => { setActiveFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm durumlar</option>
          <option value="true">Aktif</option>
          <option value="false">Pasif</option>
        </select>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={resetFilters}
            className="text-sm text-ink-muted hover:text-ink underline"
          >
            Filtreleri temizle
          </button>
        )}
      </div>

      {/* ── Content ───────────────────────────────────────────────────── */}
      {isError ? (
        <QueryError message="Durak listesi yüklenemedi" onRetry={() => refetch()} />
      ) : isLoading && !data ? (
        <TableSkeleton rows={7} cols={7} />
      ) : (
        <div className="card overflow-hidden">
          {data?.total === 0 ? (
            <EmptyState
              icon={MapPinIcon}
              title={hasActiveFilters ? 'Filtrelere uygun durak bulunamadı' : 'Henüz durak oluşturulmadı'}
              description={
                hasActiveFilters
                  ? 'Farklı filtreler deneyin veya yeni durak oluşturun.'
                  : 'Hat güzergahlarında kullanmak için durak ekleyin.'
              }
              action={
                !hasActiveFilters ? (
                  <button onClick={() => setCreateOpen(true)} className="btn-primary">
                    <PlusIcon className="h-4 w-4" />
                    İlk Durağı Oluştur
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
                emptyMessage="Kayıt bulunamadı"
              />
              {data && (
                <Pagination skip={skip} limit={LIMIT} total={data.total} onPageChange={setSkip} />
              )}
            </>
          )}
        </div>
      )}

      {/* ── Create modal ──────────────────────────────────────────────── */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Yeni Durak Oluştur" size="md">
        <StopForm
          onSubmit={(data) => createMutation.mutate(data)}
          onCancel={() => setCreateOpen(false)}
          isPending={createMutation.isPending}
          apiError={createMutation.isError ? getApiError(createMutation.error) : null}
        />
      </Modal>

      {/* ── Edit modal ────────────────────────────────────────────────── */}
      <Modal open={editOpen} onClose={closeEdit} title="Durağı Düzenle" size="md">
        <StopForm
          key={editTarget?.id ?? 'edit'}
          initialValues={editTarget ?? undefined}
          onSubmit={(data) => editTarget && editMutation.mutate({ id: editTarget.id, data })}
          onCancel={closeEdit}
          isPending={editMutation.isPending}
          apiError={editMutation.isError ? getApiError(editMutation.error) : null}
        />
      </Modal>
    </div>
  )
}
