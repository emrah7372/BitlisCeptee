import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  PlusIcon,
  PencilIcon,
  PowerIcon,
  TrashIcon,
  SearchIcon,
  MapIcon,
  RouteIcon,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { linesService } from '@/services/lines.service'
import { getApiError } from '@/lib/api'
import type { LineResponse } from '@/types'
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
import LineForm from '@/components/lines/LineForm'

const LIMIT = 20

export default function LinesPage() {
  const qc = useQueryClient()
  const navigate = useNavigate()

  // ── Filter / pagination state ──────────────────────────────────────────
  const [skip,         setSkip]         = useState(0)
  const [search,       setSearch]       = useState('')
  const [typeFilter,   setTypeFilter]   = useState('')
  const [activeFilter, setActiveFilter] = useState('')

  // ── Modal state ────────────────────────────────────────────────────────
  const [createOpen, setCreateOpen] = useState(false)
  const [editId,     setEditId]     = useState<string | null>(null)
  const [editOpen,   setEditOpen]   = useState(false)

  // ── Queries ────────────────────────────────────────────────────────────
  const listParams = {
    skip,
    limit: LIMIT,
    search:    search      || undefined,
    type:      typeFilter  || undefined,
    is_active: activeFilter === '' ? null : activeFilter === 'true',
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['lines', listParams],
    queryFn:  () => linesService.list(listParams),
    placeholderData: (prev) => prev,
  })

  const { data: types } = useQuery({
    queryKey: ['line-types'],
    queryFn:  linesService.getTypes,
    staleTime: Infinity,
  })

  const { data: lineDetail, isLoading: detailLoading } = useQuery({
    queryKey: ['lines', editId],
    queryFn:  () => linesService.getById(editId!),
    enabled:  !!editId && editOpen,
    staleTime: 0,
  })

  // ── Mutations ──────────────────────────────────────────────────────────
  const invalidateLines = () => {
    qc.invalidateQueries({ queryKey: ['lines'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const createMutation = useMutation({
    mutationFn: linesService.create,
    onSuccess: () => {
      toast.success('Hat oluşturuldu')
      invalidateLines()
      setCreateOpen(false)
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const editMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Parameters<typeof linesService.update>[1] }) =>
      linesService.update(id, data),
    onSuccess: () => {
      toast.success('Hat güncellendi')
      invalidateLines()
      closeEdit()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const toggleStatus = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      linesService.setStatus(id, active),
    onSuccess: (updated) => {
      toast.success(`Hat ${updated.is_active ? 'aktif' : 'pasif'} yapıldı`)
      invalidateLines()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteMutation = useMutation({
    mutationFn: linesService.delete,
    onSuccess: () => {
      toast.success('Hat silindi')
      invalidateLines()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Helpers ────────────────────────────────────────────────────────────
  const showConfirm = useConfirmStore((s) => s.show)

  const closeEdit = () => { setEditOpen(false); setEditId(null) }

  const openEdit = (row: LineResponse) => {
    setEditId(row.id)
    setEditOpen(true)
  }

  const resetFilters = () => { setSearch(''); setTypeFilter(''); setActiveFilter(''); setSkip(0) }

  const hasActiveFilters = !!(search || typeFilter || activeFilter)

  const editInitialValues = lineDetail
    ? {
        code:              lineDetail.code,
        name:              lineDetail.name,
        line_type_code:    lineDetail.line_type?.code ?? (types?.[0]?.code ?? 'city'),
        origin_label:      lineDetail.origin_label,
        destination_label: lineDetail.destination_label,
        color_hex:         lineDetail.color_hex,
        operator_notes:    lineDetail.operator_notes,
      }
    : undefined

  // ── Table columns ──────────────────────────────────────────────────────
  const columns: Column<LineResponse>[] = [
    {
      key: 'code',
      header: 'Kod',
      render: (row) => (
        <div className="flex items-center gap-2">
          {row.color_hex && (
            <span
              className="h-3 w-3 shrink-0 rounded-full border border-gray-200"
              style={{ backgroundColor: row.color_hex }}
            />
          )}
          <span className="font-semibold text-gray-900">Hat {row.code}</span>
        </div>
      ),
    },
    {
      key: 'name',
      header: 'Hat Adı',
      render: (row) => <span className="text-gray-700">{row.name}</span>,
    },
    {
      key: 'route',
      header: 'Güzergah',
      render: (row) => (
        <span className="text-xs text-gray-500">
          {row.origin_label} → {row.destination_label}
        </span>
      ),
    },
    {
      key: 'type',
      header: 'Tip',
      render: (row) => (
        <span className="badge-blue">{row.line_type?.label ?? '—'}</span>
      ),
    },
    {
      key: 'updated',
      header: 'Güncelleme',
      render: (row) => (
        <span className="text-xs text-gray-400">
          {new Date(row.updated_at).toLocaleDateString('tr-TR')}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Durum',
      render: (row) => <StatusBadge active={row.is_active} />,
    },
    {
      key: 'actions',
      header: '',
      headerClassName: 'text-right',
      className: 'text-right',
      render: (row) => (
        <div className="flex items-center justify-end gap-1">
          <button
            onClick={(e) => { e.stopPropagation(); navigate(`/lines/${row.id}/route`) }}
            title="Güzergahı Yönet"
            className="btn-ghost btn-sm rounded p-1.5"
          >
            <MapIcon className="h-4 w-4 text-brand-500" />
          </button>
          <button
            onClick={(e) => { e.stopPropagation(); openEdit(row) }}
            title="Düzenle"
            className="btn-ghost btn-sm rounded p-1.5"
          >
            <PencilIcon className="h-4 w-4 text-gray-400" />
          </button>
          <button
            onClick={(e) => { e.stopPropagation(); toggleStatus.mutate({ id: row.id, active: !row.is_active }) }}
            title={row.is_active ? 'Pasif yap' : 'Aktif yap'}
            className="btn-ghost btn-sm rounded p-1.5"
          >
            <PowerIcon className={`h-4 w-4 ${row.is_active ? 'text-emerald-500' : 'text-gray-300'}`} />
          </button>
          <button
            onClick={async (e) => {
              e.stopPropagation()
              const ok = await showConfirm({
                title: 'Hattı Sil',
                message: `"Hat ${row.code}" kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
                confirmLabel: 'Sil',
                danger: true,
              })
              if (ok) deleteMutation.mutate(row.id)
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
        title="Hatlar"
        subtitle={data ? `${data.total} kayıt` : undefined}
        actions={
          <button onClick={() => setCreateOpen(true)} className="btn-primary">
            <PlusIcon className="h-4 w-4" />
            Yeni Hat
          </button>
        }
      />

      {/* ── Filters ───────────────────────────────────────────────────── */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[200px] max-w-xs flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setSkip(0) }}
            placeholder="Kod veya isim ara…"
            className="input pl-9"
          />
        </div>

        <select
          value={typeFilter}
          onChange={(e) => { setTypeFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm tipler</option>
          {types?.map((t) => (
            <option key={t.code} value={t.code}>{t.label}</option>
          ))}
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
            className="text-sm text-gray-400 hover:text-gray-700 underline"
          >
            Filtreleri temizle
          </button>
        )}
      </div>

      {/* ── Content ───────────────────────────────────────────────────── */}
      {isError ? (
        <QueryError message="Hat listesi yüklenemedi" onRetry={() => refetch()} />
      ) : isLoading && !data ? (
        <TableSkeleton rows={6} cols={7} />
      ) : (
        <div className="card overflow-hidden">
          {data?.total === 0 ? (
            <EmptyState
              icon={RouteIcon}
              title={hasActiveFilters ? 'Filtrelere uygun hat bulunamadı' : 'Henüz hat oluşturulmadı'}
              description={
                hasActiveFilters
                  ? 'Farklı filtreler deneyin veya yeni hat oluşturun.'
                  : 'Uygulama kullanıcılarına hat tanımlamak için yeni hat ekleyin.'
              }
              action={
                !hasActiveFilters ? (
                  <button onClick={() => setCreateOpen(true)} className="btn-primary">
                    <PlusIcon className="h-4 w-4" />
                    İlk Hattı Oluştur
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
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Yeni Hat Oluştur" size="lg">
        <LineForm
          types={types ?? []}
          onSubmit={(data) => createMutation.mutate(data)}
          onCancel={() => setCreateOpen(false)}
          isPending={createMutation.isPending}
          apiError={createMutation.isError ? getApiError(createMutation.error) : null}
        />
      </Modal>

      {/* ── Edit modal ────────────────────────────────────────────────── */}
      <Modal open={editOpen} onClose={closeEdit} title="Hattı Düzenle" size="lg">
        {detailLoading ? (
          <div className="flex items-center justify-center py-12">
            <Spinner size="lg" />
          </div>
        ) : (
          <LineForm
            key={editId ?? 'edit'}
            types={types ?? []}
            initialValues={editInitialValues}
            onSubmit={(data) => editId && editMutation.mutate({ id: editId, data })}
            onCancel={closeEdit}
            isPending={editMutation.isPending}
            apiError={editMutation.isError ? getApiError(editMutation.error) : null}
          />
        )}
      </Modal>
    </div>
  )
}
