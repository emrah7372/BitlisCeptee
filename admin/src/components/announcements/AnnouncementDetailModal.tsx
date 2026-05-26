import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  PencilIcon,
  SendIcon,
  EyeOffIcon,
  CalendarIcon,
  StarIcon,
  RouteIcon,
  PinIcon,
  ImageIcon,
} from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { tr } from 'date-fns/locale'
import toast from 'react-hot-toast'
import { announcementsService } from '@/services/announcements.service'
import { getApiError } from '@/lib/api'
import type { AnnouncementCreate, AnnouncementResponse, AnnouncementUpdate, LineResponse } from '@/types'
import Modal from '@/components/ui/Modal'
import { AnnouncementTypeBadge, PublishedBadge } from '@/components/ui/StatusBadge'
import AnnouncementForm from '@/components/announcements/AnnouncementForm'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function InfoRow({
  icon: Icon,
  label,
  children,
}: {
  icon: typeof CalendarIcon
  label: string
  children: React.ReactNode
}) {
  return (
    <div className="flex items-start gap-2 text-sm">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-gray-400" />
      <span className="w-28 shrink-0 text-gray-500">{label}</span>
      <span className="text-gray-900">{children}</span>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  open: boolean
  onClose: () => void
  announcement: AnnouncementResponse
  lines: LineResponse[]
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function AnnouncementDetailModal({
  open,
  onClose,
  announcement,
  lines,
}: Props) {
  const qc = useQueryClient()
  const [editing, setEditing] = useState(false)

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['announcements'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  // ── Mutations ──────────────────────────────────────────────────────────────
  const updateMutation = useMutation({
    mutationFn: (data: AnnouncementUpdate) =>
      announcementsService.update(announcement.id, data),
    onSuccess: () => {
      toast.success('Duyuru güncellendi')
      setEditing(false)
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const publishMutation = useMutation({
    mutationFn: () => announcementsService.publish(announcement.id),
    onSuccess: () => {
      toast.success('Duyuru yayınlandı')
      invalidate()
      onClose()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const unpublishMutation = useMutation({
    mutationFn: () => announcementsService.unpublish(announcement.id),
    onSuccess: () => {
      toast.success('Duyuru yayından kaldırıldı')
      invalidate()
      onClose()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const anyMutating =
    updateMutation.isPending || publishMutation.isPending || unpublishMutation.isPending

  // ── Linked lines lookup ───────────────────────────────────────────────────
  const linkedLines = lines.filter((l) => announcement.line_ids.includes(l.id))

  // ── Initial values for edit form ─────────────────────────────────────────
  const editInitial: Partial<AnnouncementCreate> = {
    title:      announcement.title,
    body:       announcement.body,
    type:       announcement.type,
    priority:   announcement.priority,
    is_pinned:  announcement.is_pinned,
    image_url:  announcement.image_url,
    line_ids:   announcement.line_ids,
    expires_at: announcement.expires_at,
  }

  return (
    <Modal
      open={open}
      onClose={() => { setEditing(false); onClose() }}
      title={editing ? 'Duyuruyu Düzenle' : 'Duyuru Detayı'}
      size="lg"
    >
      {editing ? (
        /* ── Edit mode ────────────────────────────────────────────────────── */
        <AnnouncementForm
          key="edit"
          lines={lines}
          initialValues={editInitial}
          // Edit mode doesn't offer "Kaydet ve Yayınla" — publish state
          // is managed by the row-level Publish / Unpublish actions so
          // operators don't accidentally flip an unrelated announcement's
          // state by editing its copy.
          hidePublishAction
          onSubmit={(data) => updateMutation.mutate(data)}
          onCancel={() => setEditing(false)}
          isPending={updateMutation.isPending}
          apiError={updateMutation.isError ? getApiError(updateMutation.error) : null}
        />
      ) : (
        /* ── View mode ────────────────────────────────────────────────────── */
        <div className="space-y-5">
          {/* Header row: badges + actions */}
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <AnnouncementTypeBadge type={announcement.type} />
              <PublishedBadge published={announcement.is_published} />
              {announcement.is_pinned && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-700 ring-1 ring-amber-200">
                  <PinIcon className="h-3 w-3 fill-current" />
                  Sabitlendi
                </span>
              )}
            </div>
            <div className="flex items-center gap-2">
              {/* Publish / Unpublish */}
              {announcement.is_published ? (
                <button
                  type="button"
                  onClick={() => unpublishMutation.mutate()}
                  disabled={anyMutating}
                  className="btn-secondary btn-sm"
                >
                  <EyeOffIcon className="h-3.5 w-3.5" />
                  Yayından Kaldır
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => publishMutation.mutate()}
                  disabled={anyMutating}
                  className="btn-primary btn-sm"
                >
                  <SendIcon className="h-3.5 w-3.5" />
                  Yayınla
                </button>
              )}
              {/* Edit */}
              <button
                type="button"
                onClick={() => setEditing(true)}
                disabled={anyMutating}
                className="btn-secondary btn-sm"
              >
                <PencilIcon className="h-3.5 w-3.5" />
                Düzenle
              </button>
            </div>
          </div>

          {/* Title */}
          <div>
            <h3 className="text-lg font-semibold leading-snug text-gray-900">
              {announcement.title}
            </h3>
            <p className="mt-0.5 text-xs text-gray-400">
              {formatDistanceToNow(new Date(announcement.created_at), {
                addSuffix: true,
                locale: tr,
              })}
              {announcement.published_at && (
                <> · Yayınlandı: {new Date(announcement.published_at).toLocaleDateString('tr-TR')}</>
              )}
            </p>
          </div>

          {/* Cover image */}
          {announcement.image_url && (
            <div className="overflow-hidden rounded-lg border border-gray-200 bg-gray-50">
              <img
                src={announcement.image_url}
                alt="Kapak görseli"
                className="max-h-64 w-full object-cover"
                onError={(e) => {
                  const wrap = (e.currentTarget as HTMLImageElement).parentElement
                  if (wrap) wrap.style.display = 'none'
                }}
              />
            </div>
          )}

          {/* Body */}
          <div className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-4">
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-gray-800">
              {announcement.body}
            </p>
          </div>

          {/* Meta info */}
          <div className="space-y-2 rounded-lg border border-gray-100 px-4 py-3">
            <InfoRow icon={StarIcon} label="Öncelik">
              <span
                className={
                  announcement.priority >= 8
                    ? 'font-bold text-red-600'
                    : announcement.priority >= 4
                    ? 'font-medium text-amber-600'
                    : 'text-gray-600'
                }
              >
                {announcement.priority} / 10
              </span>
            </InfoRow>

            <InfoRow icon={PinIcon} label="Sabitlendi">
              <span
                className={
                  announcement.is_pinned
                    ? 'font-semibold text-amber-700'
                    : 'text-gray-400'
                }
              >
                {announcement.is_pinned ? 'Evet (listede en üstte)' : 'Hayır'}
              </span>
            </InfoRow>

            <InfoRow icon={ImageIcon} label="Kapak Görseli">
              {announcement.image_url ? (
                <a
                  href={announcement.image_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="max-w-[320px] truncate text-brand-600 hover:underline"
                  title={announcement.image_url}
                >
                  {announcement.image_url}
                </a>
              ) : (
                <span className="text-gray-400">Yok</span>
              )}
            </InfoRow>

            <InfoRow icon={CalendarIcon} label="Bitiş Tarihi">
              {announcement.expires_at ? (
                <span>
                  {new Date(announcement.expires_at).toLocaleString('tr-TR', {
                    day: '2-digit',
                    month: 'long',
                    year: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </span>
              ) : (
                <span className="text-gray-400">Süresiz</span>
              )}
            </InfoRow>

            <InfoRow icon={RouteIcon} label="İlgili Hatlar">
              {linkedLines.length === 0 ? (
                <span className="text-gray-400">Tüm hatlar</span>
              ) : (
                <div className="flex flex-wrap gap-1">
                  {linkedLines.map((l) => (
                    <span key={l.id} className="badge-blue">
                      Hat {l.code}
                    </span>
                  ))}
                </div>
              )}
            </InfoRow>
          </div>
        </div>
      )}
    </Modal>
  )
}
