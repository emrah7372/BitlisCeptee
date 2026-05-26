import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  PlusIcon,
  TrashIcon,
  SendIcon,
  EyeOffIcon,
  MegaphoneIcon,
  ChevronRightIcon,
  PinIcon,
  ImageIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'
import { tr } from 'date-fns/locale'
import toast from 'react-hot-toast'
import { useConfirmStore } from '@/store/confirmStore'
import { announcementsService } from '@/services/announcements.service'
import { linesService } from '@/services/lines.service'
import { getApiError } from '@/lib/api'
import type { AnnouncementResponse } from '@/types'
import PageHeader from '@/components/ui/PageHeader'
import Table, { type Column } from '@/components/ui/Table'
import Pagination from '@/components/ui/Pagination'
import Modal from '@/components/ui/Modal'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import { TableSkeleton } from '@/components/dashboard/SkeletonCard'
import { AnnouncementTypeBadge, PublishedBadge } from '@/components/ui/StatusBadge'
import AnnouncementForm from '@/components/announcements/AnnouncementForm'
import AnnouncementDetailModal from '@/components/announcements/AnnouncementDetailModal'

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const LIMIT = 20

const PRIORITY_CLASS = (p: number) =>
  p >= 8 ? 'badge-red' : p >= 4 ? 'badge-yellow' : 'badge-gray'

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function AnnouncementsPage() {
  const qc = useQueryClient()

  // ── Filter / pagination state ─────────────────────────────────────────────
  const [skip,            setSkip]            = useState(0)
  const [lineFilter,      setLineFilter]      = useState('')
  const [publishedFilter, setPublishedFilter] = useState('')
  const [activeFilter,    setActiveFilter]    = useState('')

  // ── Modal state ───────────────────────────────────────────────────────────
  const [createOpen,   setCreateOpen]   = useState(false)
  const [detailItem,   setDetailItem]   = useState<AnnouncementResponse | null>(null)

  // ── Lines query (for filter dropdown) ────────────────────────────────────
  const { data: linesData } = useQuery({
    queryKey: ['lines', { limit: 200 }],
    queryFn:  () => linesService.list({ limit: 200 }),
    staleTime: Infinity,
  })
  const lines = linesData?.items ?? []

  // ── Announcements query ───────────────────────────────────────────────────
  const listParams = {
    skip,
    limit:        LIMIT,
    line_id:      lineFilter       || undefined,
    is_published: publishedFilter === '' ? undefined : publishedFilter === 'true',
    is_active:    activeFilter    === '' ? undefined : activeFilter    === 'true',
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['announcements', listParams],
    queryFn:  () => announcementsService.list(listParams),
    placeholderData: (prev) => prev,
  })

  // ── Mutations ─────────────────────────────────────────────────────────────
  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ['announcements'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  /**
   * Create-then-optionally-publish in one shot.
   *
   * The form surfaces two primary actions ("Taslak Olarak Kaydet" and
   * "Kaydet ve Yayınla"). The backend doesn't combine these, so we chain
   * POST /admin/announcements → PATCH /admin/announcements/{id}/publish.
   * One toast at the end tells the operator which happened.
   */
  const createMutation = useMutation({
    mutationFn: async (args: {
      data: Parameters<typeof announcementsService.create>[0]
      publish: boolean
    }) => {
      const created = await announcementsService.create(args.data)
      if (args.publish) {
        await announcementsService.publish(created.id)
      }
      return { created, published: args.publish }
    },
    onSuccess: ({ published }) => {
      toast.success(
        published ? 'Duyuru oluşturuldu ve yayınlandı' : 'Duyuru taslak olarak kaydedildi',
      )
      invalidateAll()
      setCreateOpen(false)
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const publishMutation = useMutation({
    mutationFn: (id: string) => announcementsService.publish(id),
    onSuccess: () => {
      toast.success('Duyuru yayınlandı')
      invalidateAll()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const unpublishMutation = useMutation({
    mutationFn: (id: string) => announcementsService.unpublish(id),
    onSuccess: () => {
      toast.success('Duyuru yayından kaldırıldı')
      invalidateAll()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => announcementsService.delete(id),
    onSuccess: () => {
      toast.success('Duyuru silindi')
      invalidateAll()
      if (detailItem && deleteMutation.variables === detailItem.id) {
        setDetailItem(null)
      }
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Filter reset helper ───────────────────────────────────────────────────
  const resetFilters = () => {
    setLineFilter('')
    setPublishedFilter('')
    setActiveFilter('')
    setSkip(0)
  }

  const hasActiveFilters = lineFilter || publishedFilter || activeFilter

  // ── Table columns ─────────────────────────────────────────────────────────
  const columns: Column<AnnouncementResponse>[] = [
    {
      key: 'title',
      header: 'Başlık',
      render: (r) => (
        <div className="flex min-w-0 max-w-sm items-center gap-3">
          {/* Thumbnail / placeholder */}
          {r.image_url ? (
            <img
              src={r.image_url}
              alt=""
              className="h-10 w-10 flex-shrink-0 rounded-md object-cover ring-1 ring-gray-200"
              onError={(e) => {
                // Hide broken image — placeholder reappears via the absent src.
                (e.currentTarget as HTMLImageElement).style.display = 'none'
              }}
            />
          ) : (
            <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-md bg-gray-100 text-gray-300">
              <ImageIcon className="h-4 w-4" />
            </div>
          )}
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              {r.is_pinned && (
                <PinIcon
                  className="h-3.5 w-3.5 flex-shrink-0 fill-amber-500 text-amber-500"
                  aria-label="Sabitlenmiş"
                />
              )}
              <p className="truncate font-medium text-gray-900">{r.title}</p>
            </div>
            <p className="mt-0.5 truncate text-xs text-gray-400">
              {formatDistanceToNow(new Date(r.created_at), {
                addSuffix: true,
                locale: tr,
              })}
              {r.line_ids.length > 0 && (
                <span className="ml-2 text-brand-500">
                  · {r.line_ids.length} hat
                </span>
              )}
            </p>
          </div>
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Tür',
      render: (r) => <AnnouncementTypeBadge type={r.type} />,
    },
    {
      key: 'priority',
      header: 'Öncelik',
      render: (r) => (
        <span className={clsx('badge', PRIORITY_CLASS(r.priority))}>
          {r.priority}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Durum',
      render: (r) => <PublishedBadge published={r.is_published} />,
    },
    {
      key: 'expires',
      header: 'Bitiş',
      render: (r) =>
        r.expires_at ? (
          <span className={clsx(
            'text-xs',
            new Date(r.expires_at) < new Date() ? 'text-red-400' : 'text-gray-500',
          )}>
            {new Date(r.expires_at).toLocaleDateString('tr-TR')}
          </span>
        ) : (
          <span className="text-xs text-gray-300">Süresiz</span>
        ),
    },
    {
      key: 'actions',
      header: '',
      headerClassName: 'text-right',
      className: 'text-right',
      render: (r) => (
        <div className="flex items-center justify-end gap-1">
          {/* Detail */}
          <button
            onClick={(e) => { e.stopPropagation(); setDetailItem(r) }}
            title="Detay / Düzenle"
            className="btn-ghost btn-sm rounded p-1.5"
          >
            <ChevronRightIcon className="h-4 w-4 text-brand-400" />
          </button>

          {/* Publish / Unpublish */}
          {r.is_published ? (
            <button
              onClick={(e) => { e.stopPropagation(); unpublishMutation.mutate(r.id) }}
              title="Yayından kaldır"
              className="btn-ghost btn-sm rounded p-1.5 text-amber-500 hover:text-amber-700"
            >
              <EyeOffIcon className="h-4 w-4" />
            </button>
          ) : (
            <button
              onClick={(e) => { e.stopPropagation(); publishMutation.mutate(r.id) }}
              title="Yayınla"
              className="btn-ghost btn-sm rounded p-1.5 text-brand-600 hover:text-brand-800"
            >
              <SendIcon className="h-4 w-4" />
            </button>
          )}

          {/* Delete */}
          <button
            onClick={async (e) => {
              e.stopPropagation()
              const ok = await useConfirmStore.getState().show({
                title: 'Duyuruyu Sil',
                message: `"${r.title}" kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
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

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div>
      <PageHeader
        title="Duyurular"
        subtitle={data ? `${data.total} kayıt` : undefined}
        actions={
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="btn-primary"
          >
            <PlusIcon className="h-4 w-4" />
            Yeni Duyuru
          </button>
        }
      />

      {/* ── Filters ─────────────────────────────────────────────────────── */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        {/* Line filter */}
        <select
          value={lineFilter}
          onChange={(e) => { setLineFilter(e.target.value); setSkip(0) }}
          className="input w-auto min-w-[200px]"
        >
          <option value="">Tüm hatlar</option>
          {lines.map((l) => (
            <option key={l.id} value={l.id}>
              Hat {l.code} — {l.name}
            </option>
          ))}
        </select>

        {/* Published filter */}
        <select
          value={publishedFilter}
          onChange={(e) => { setPublishedFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm yayın durumları</option>
          <option value="true">Yayında</option>
          <option value="false">Taslak</option>
        </select>

        {/* Active filter (published & not expired) */}
        <select
          value={activeFilter}
          onChange={(e) => { setActiveFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm geçerlilik</option>
          <option value="true">Aktif (yayında & süresi dolmamış)</option>
          <option value="false">Pasif (taslak veya süresi dolmuş)</option>
        </select>

        {/* Reset */}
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

      {/* ── Table ───────────────────────────────────────────────────────── */}
      {isError ? (
        <QueryError
          message="Duyuru listesi yüklenemedi"
          onRetry={() => refetch()}
        />
      ) : isLoading && !data ? (
        <TableSkeleton rows={6} cols={6} />
      ) : (
        <div className="card overflow-hidden">
          {data?.total === 0 ? (
            <EmptyState
              icon={MegaphoneIcon}
              title={hasActiveFilters ? 'Filtrelere uygun duyuru yok' : 'Henüz duyuru oluşturulmadı'}
              description={
                hasActiveFilters
                  ? 'Farklı filtreler deneyin veya yeni duyuru oluşturun.'
                  : 'Uygulama kullanıcılarına bildirim göndermek için duyuru oluşturun.'
              }
              action={
                !hasActiveFilters ? (
                  <button
                    type="button"
                    onClick={() => setCreateOpen(true)}
                    className="btn-primary"
                  >
                    <PlusIcon className="h-4 w-4" />
                    İlk Duyuruyu Oluştur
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
                onRowClick={(r) => setDetailItem(r)}
                emptyMessage="Duyuru bulunamadı"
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
        title="Yeni Duyuru Oluştur"
        size="lg"
      >
        <AnnouncementForm
          key={createOpen ? 'open' : 'closed'}
          lines={lines}
          onSubmit={(data, { publish }) => createMutation.mutate({ data, publish })}
          onCancel={() => setCreateOpen(false)}
          isPending={createMutation.isPending}
          apiError={createMutation.isError ? getApiError(createMutation.error) : null}
        />
      </Modal>

      {/* ── Detail / edit modal ──────────────────────────────────────────── */}
      {detailItem && (
        <AnnouncementDetailModal
          key={detailItem.id}
          open={!!detailItem}
          onClose={() => setDetailItem(null)}
          announcement={detailItem}
          lines={lines}
        />
      )}
    </div>
  )
}
