import { useCallback, useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  BellIcon,
  CheckCircleIcon,
  CircleIcon,
  MailIcon,
  MegaphoneIcon,
  SearchIcon,
  SendIcon,
  ShieldAlertIcon,
  SmartphoneIcon,
  SparklesIcon,
  Trash2Icon,
  UsersIcon,
  XIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'
import { tr } from 'date-fns/locale'
import toast from 'react-hot-toast'

import { getApiError } from '@/lib/api'
import {
  notificationsService,
  type AdminNotificationItem,
  type AdminNotificationSend,
  type NotificationChannel,
  type NotificationType,
  type UserSearchResult,
} from '@/services/notifications.service'
import { linesService } from '@/services/lines.service'
import PageHeader from '@/components/ui/PageHeader'
import Table, { type Column } from '@/components/ui/Table'
import Pagination from '@/components/ui/Pagination'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import { TableSkeleton } from '@/components/dashboard/SkeletonCard'
import Modal from '@/components/ui/Modal'

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const LIMIT = 25

const TYPE_META: Record<
  NotificationType,
  { label: string; icon: typeof BellIcon; tone: string; accent: string }
> = {
  system:       { label: 'Sistem',   icon: BellIcon,        tone: 'bg-slate-100 text-slate-700',  accent: '#4f46e5' },
  alert:        { label: 'Uyarı',    icon: ShieldAlertIcon, tone: 'bg-rose-100 text-rose-700',    accent: '#dc2626' },
  promo:        { label: 'Kampanya', icon: SparklesIcon,    tone: 'bg-amber-100 text-amber-800',  accent: '#d97706' },
  announcement: { label: 'Duyuru',   icon: MegaphoneIcon,   tone: 'bg-brand-50 text-brand-800',   accent: '#0891b2' },
}

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------

function TypePill({ type }: { type: string }) {
  const meta = TYPE_META[type as NotificationType] ?? TYPE_META.system
  const Icon = meta.icon
  return (
    <span className={clsx('inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold', meta.tone)}>
      <Icon className="h-3 w-3" />
      {meta.label}
    </span>
  )
}

function ChannelBadge({ channel }: { channel: string }) {
  if (channel === 'email') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-2 py-0.5 text-xs font-semibold text-sky-700">
        <MailIcon className="h-3 w-3" />
        E-posta
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-violet-100 px-2 py-0.5 text-xs font-semibold text-violet-700">
      <SmartphoneIcon className="h-3 w-3" />
      Uygulama
    </span>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function NotificationsPage() {
  const qc = useQueryClient()

  const [skip, setSkip] = useState(0)
  const [typeFilter, setTypeFilter] = useState<'' | NotificationType>('')
  const [channelFilter, setChannelFilter] = useState<'' | NotificationChannel>('')
  const [readFilter, setReadFilter] = useState<'' | 'read' | 'unread'>('')
  const [userSearch, setUserSearch] = useState('')

  const [detailItem, setDetailItem] = useState<AdminNotificationItem | null>(null)
  const [sendOpen, setSendOpen] = useState(false)
  const [deleteId, setDeleteId] = useState<string | null>(null)

  const listParams = {
    skip,
    limit: LIMIT,
    type: typeFilter || undefined,
    channel: channelFilter || undefined,
    is_read: readFilter === '' ? undefined : readFilter === 'read',
    user_search: userSearch.trim() || undefined,
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['admin-notifications', listParams],
    queryFn: () => notificationsService.list(listParams),
    placeholderData: (prev) => prev,
  })

  const sendMutation = useMutation({
    mutationFn: (payload: AdminNotificationSend) => notificationsService.send(payload),
    onSuccess: (res) => {
      const parts: string[] = []
      if (res.delivered > 0) parts.push(`${res.delivered} uygulama içi`)
      if (res.recipients > 0 && res.delivered === 0) parts.push(`${res.recipients} e-posta kuyruğa alındı`)
      toast.success(parts.length ? `Gönderildi: ${parts.join(' + ')}` : `${res.recipients} alıcıya iletildi`)
      setSendOpen(false)
      qc.invalidateQueries({ queryKey: ['admin-notifications'] })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => notificationsService.adminDelete(id),
    onSuccess: () => {
      toast.success('Bildirim silindi.')
      setDeleteId(null)
      qc.invalidateQueries({ queryKey: ['admin-notifications'] })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const items = data?.items ?? []
  const total = data?.total ?? 0

  const columns: Column<AdminNotificationItem>[] = [
    {
      key: 'is_read',
      header: '',
      width: '40px',
      render: (n) =>
        n.is_read
          ? <CheckCircleIcon className="h-4 w-4 text-emerald-500" />
          : <CircleIcon className="h-4 w-4 text-brand-500" />,
    },
    {
      key: 'title',
      header: 'Başlık',
      render: (n) => (
        <div className="min-w-0">
          <p className={clsx('truncate text-sm', n.is_read ? 'text-gray-700' : 'font-semibold text-gray-900')}>
            {n.title}
          </p>
          <p className="truncate text-xs text-gray-400">{n.body}</p>
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Tip',
      width: '110px',
      render: (n) => <TypePill type={n.type} />,
    },
    {
      key: 'channel',
      header: 'Kanal',
      width: '110px',
      render: (n) => <ChannelBadge channel={n.channel} />,
    },
    {
      key: 'user',
      header: 'Alıcı',
      render: (n) => (
        <div className="min-w-0">
          <p className="truncate text-sm text-gray-900">{n.user_full_name || '—'}</p>
          <p className="truncate text-xs text-gray-400">
            {n.user_email || n.user_id.slice(0, 8) + '…'}
          </p>
        </div>
      ),
    },
    {
      key: 'created_at',
      header: 'Tarih',
      width: '140px',
      render: (n) => (
        <span className="text-xs text-gray-500">
          {formatDistanceToNow(new Date(n.created_at), { addSuffix: true, locale: tr })}
        </span>
      ),
    },
    {
      key: 'actions' as keyof AdminNotificationItem,
      header: '',
      width: '48px',
      render: (n) => (
        <button
          type="button"
          onClick={(e) => { e.stopPropagation(); setDeleteId(n.id) }}
          className="rounded p-1 text-gray-400 hover:bg-red-50 hover:text-red-600 transition-colors"
          title="Sil"
        >
          <Trash2Icon className="h-4 w-4" />
        </button>
      ),
    },
  ]

  return (
    <div className="space-y-4">
      <PageHeader
        title="Bildirimler"
        subtitle="Kullanıcılara gönderilen bildirim ve e-posta geçmişi."
        actions={
          <button
            type="button"
            onClick={() => setSendOpen(true)}
            className="btn-primary inline-flex items-center gap-2"
          >
            <SendIcon className="h-4 w-4" />
            Yeni Bildirim / E-posta
          </button>
        }
      />

      {/* Filters */}
      <div className="card p-3">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
          <div className="relative md:col-span-2">
            <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              value={userSearch}
              onChange={(e) => { setSkip(0); setUserSearch(e.target.value) }}
              placeholder="Alıcı e-posta veya ad ara…"
              className="input pl-9"
            />
          </div>
          <select
            value={typeFilter}
            onChange={(e) => { setSkip(0); setTypeFilter(e.target.value as '' | NotificationType) }}
            className="input"
          >
            <option value="">Tüm tipler</option>
            <option value="system">Sistem</option>
            <option value="alert">Uyarı</option>
            <option value="promo">Kampanya</option>
            <option value="announcement">Duyuru</option>
          </select>
          <select
            value={channelFilter}
            onChange={(e) => { setSkip(0); setChannelFilter(e.target.value as '' | NotificationChannel) }}
            className="input"
          >
            <option value="">Tüm kanallar</option>
            <option value="inapp">Uygulama içi</option>
            <option value="email">E-posta</option>
          </select>
          <select
            value={readFilter}
            onChange={(e) => { setSkip(0); setReadFilter(e.target.value as '' | 'read' | 'unread') }}
            className="input"
          >
            <option value="">Tümü</option>
            <option value="unread">Sadece okunmamış</option>
            <option value="read">Sadece okunmuş</option>
          </select>
        </div>
      </div>

      {/* List */}
      {isLoading && !data ? (
        <TableSkeleton rows={6} />
      ) : isError ? (
        <QueryError onRetry={refetch} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={MailIcon}
          title="Bildirim bulunmuyor"
          description="Filtreleri değiştir veya yeni bir bildirim gönder."
        />
      ) : (
        <>
          <Table
            data={items}
            columns={columns}
            keyExtractor={(n) => n.id}
            onRowClick={(n) => setDetailItem(n)}
          />
          <Pagination skip={skip} limit={LIMIT} total={total} onPageChange={setSkip} />
        </>
      )}

      {/* Detail modal */}
      {detailItem && (
        <Modal open onClose={() => setDetailItem(null)} title="Bildirim Detayı" size="md">
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h3 className="text-base font-semibold text-gray-900">{detailItem.title}</h3>
                <p className="mt-1 text-xs text-gray-500">
                  {new Date(detailItem.created_at).toLocaleString('tr-TR')}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <TypePill type={detailItem.type} />
                <ChannelBadge channel={detailItem.channel} />
              </div>
            </div>
            <p className="whitespace-pre-wrap rounded-lg bg-gray-50 p-3 text-sm text-gray-700">
              {detailItem.body}
            </p>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <dt className="text-gray-400">Alıcı</dt>
                <dd className="text-gray-700">{detailItem.user_full_name || '—'}</dd>
                <dd className="text-gray-500">{detailItem.user_email}</dd>
              </div>
              <div>
                <dt className="text-gray-400">Durum</dt>
                <dd className="text-gray-700">
                  {detailItem.channel === 'email'
                    ? 'E-posta kuyruğa alındı'
                    : detailItem.is_read
                      ? `Okundu${detailItem.read_at ? ' — ' + new Date(detailItem.read_at).toLocaleString('tr-TR') : ''}`
                      : 'Okunmadı'}
                </dd>
              </div>
              {detailItem.source_type && (
                <div className="col-span-2">
                  <dt className="text-gray-400">Kaynak</dt>
                  <dd className="text-gray-700">
                    {detailItem.source_type}
                    {detailItem.source_id ? ` · ${detailItem.source_id}` : ''}
                  </dd>
                </div>
              )}
            </dl>
          </div>
        </Modal>
      )}

      {/* Compose modal */}
      {sendOpen && (
        <ComposeModal
          isPending={sendMutation.isPending}
          onClose={() => setSendOpen(false)}
          onSubmit={(payload) => sendMutation.mutate(payload)}
        />
      )}

      {/* Delete confirm modal */}
      {deleteId && (
        <Modal open onClose={() => setDeleteId(null)} title="Bildirimi Sil" size="sm">
          <p className="text-sm text-gray-700">Bu bildirimi kalıcı olarak silmek istediğinden emin misin?</p>
          <div className="mt-4 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setDeleteId(null)}
              disabled={deleteMutation.isPending}
              className="btn-secondary"
            >
              Vazgeç
            </button>
            <button
              type="button"
              onClick={() => deleteMutation.mutate(deleteId)}
              disabled={deleteMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700 disabled:opacity-50"
            >
              <Trash2Icon className="h-4 w-4" />
              {deleteMutation.isPending ? 'Siliniyor…' : 'Sil'}
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Compose modal
// ---------------------------------------------------------------------------

type AudienceMode = 'all' | 'users' | 'lines'

interface ComposeModalProps {
  isPending: boolean
  onClose: () => void
  onSubmit: (data: AdminNotificationSend) => void
}

function ComposeModal({ isPending, onClose, onSubmit }: ComposeModalProps) {
  // Content
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [type, setType] = useState<NotificationType>('system')

  // Channels
  const [channelInapp, setChannelInapp] = useState(true)
  const [channelEmail, setChannelEmail] = useState(false)

  // Audience
  const [audienceMode, setAudienceMode] = useState<AudienceMode>('all')
  const [respectSettings, setRespectSettings] = useState(true)

  // Specific users
  const [userChips, setUserChips] = useState<UserSearchResult[]>([])
  const [userQuery, setUserQuery] = useState('')
  const [userResults, setUserResults] = useState<UserSearchResult[]>([])
  const [userSearching, setUserSearching] = useState(false)
  const userDebounce = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Lines
  const { data: linesData } = useQuery({
    queryKey: ['lines-all'],
    queryFn: () => linesService.list({ limit: 200, is_active: true }),
    enabled: audienceMode === 'lines',
  })
  const [selectedLines, setSelectedLines] = useState<string[]>([])

  const searchUsers = useCallback((q: string) => {
    if (!q.trim()) { setUserResults([]); return }
    setUserSearching(true)
    notificationsService.searchUsers(q)
      .then(setUserResults)
      .catch(() => setUserResults([]))
      .finally(() => setUserSearching(false))
  }, [])

  const onUserQueryChange = (q: string) => {
    setUserQuery(q)
    if (userDebounce.current) clearTimeout(userDebounce.current)
    userDebounce.current = setTimeout(() => searchUsers(q), 300)
  }

  useEffect(() => () => { if (userDebounce.current) clearTimeout(userDebounce.current) }, [])

  const addUserChip = (u: UserSearchResult) => {
    if (!userChips.find((c) => c.id === u.id)) setUserChips((prev) => [...prev, u])
    setUserQuery('')
    setUserResults([])
  }

  const removeUserChip = (id: string) => setUserChips((prev) => prev.filter((c) => c.id !== id))

  const toggleLine = (id: string) =>
    setSelectedLines((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!title.trim() || !body.trim()) {
      toast.error('Başlık ve içerik zorunlu.')
      return
    }
    if (!channelInapp && !channelEmail) {
      toast.error('En az bir kanal seçmelisiniz.')
      return
    }
    if (audienceMode === 'users' && userChips.length === 0) {
      toast.error('En az bir kullanıcı ekleyin.')
      return
    }
    if (audienceMode === 'lines' && selectedLines.length === 0) {
      toast.error('En az bir hat seçin.')
      return
    }

    const channels: NotificationChannel[] = [
      ...(channelInapp ? ['inapp' as const] : []),
      ...(channelEmail ? ['email' as const] : []),
    ]

    onSubmit({
      title: title.trim(),
      body: body.trim(),
      type,
      channels,
      target_user_ids: audienceMode === 'users' ? userChips.map((c) => c.id) : undefined,
      target_line_ids: audienceMode === 'lines' ? selectedLines : undefined,
      respect_user_settings: respectSettings,
    })
  }

  const meta = TYPE_META[type]

  return (
    <Modal open onClose={onClose} title="Yeni Bildirim / E-posta" size="lg">
      <div className="flex gap-6">
        {/* Form */}
        <form onSubmit={submit} className="flex-1 min-w-0 space-y-4">

          {/* Title */}
          <div>
            <label className="mb-1 block text-xs font-semibold text-gray-700">Başlık</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Kısa ve dikkat çekici…"
              maxLength={160}
              className="input"
              autoFocus
            />
            <p className="mt-0.5 text-right text-[10px] text-gray-400">{title.length}/160</p>
          </div>

          {/* Body */}
          <div>
            <label className="mb-1 block text-xs font-semibold text-gray-700">İçerik</label>
            <textarea
              value={body}
              onChange={(e) => setBody(e.target.value)}
              rows={4}
              maxLength={2000}
              placeholder="Mesajın detayları…"
              className="input resize-none"
            />
            <p className="mt-0.5 text-right text-[10px] text-gray-400">{body.length}/2000</p>
          </div>

          {/* Type */}
          <div>
            <label className="mb-1 block text-xs font-semibold text-gray-700">Bildirim tipi</label>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {(Object.keys(TYPE_META) as NotificationType[]).map((t) => {
                const m = TYPE_META[t]
                const Icon = m.icon
                return (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setType(t)}
                    className={clsx(
                      'flex items-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-semibold transition-all',
                      type === t
                        ? `${m.tone} border-transparent ring-2 ring-offset-1`
                        : 'border-gray-200 text-gray-500 hover:border-gray-300',
                    )}
                    style={type === t ? { '--tw-ring-color': m.accent } as React.CSSProperties : {}}
                  >
                    <Icon className="h-3.5 w-3.5 shrink-0" />
                    {m.label}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Channels */}
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-gray-700">Gönderim kanalı</label>
            <div className="flex flex-wrap gap-3">
              <ChannelToggle
                icon={SmartphoneIcon}
                label="Uygulama içi"
                sub="Zil ikonu"
                checked={channelInapp}
                color="violet"
                onChange={setChannelInapp}
              />
              <ChannelToggle
                icon={MailIcon}
                label="E-posta"
                sub="SMTP ile gönderim"
                checked={channelEmail}
                color="sky"
                onChange={setChannelEmail}
              />
            </div>
          </div>

          {/* Audience */}
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-gray-700">Hedef kitle</label>
            <div className="flex gap-2">
              {(['all', 'users', 'lines'] as AudienceMode[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setAudienceMode(m)}
                  className={clsx(
                    'rounded-lg border px-3 py-1.5 text-xs font-semibold transition-all',
                    audienceMode === m
                      ? 'border-brand-500 bg-brand-50 text-brand-700'
                      : 'border-gray-200 text-gray-500 hover:border-gray-300',
                  )}
                >
                  {m === 'all' && 'Tüm kullanıcılar'}
                  {m === 'users' && 'Belirli kullanıcılar'}
                  {m === 'lines' && 'Hat takipçileri'}
                </button>
              ))}
            </div>

            {/* Users picker */}
            {audienceMode === 'users' && (
              <div className="mt-2 space-y-2">
                <div className="relative">
                  <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                  <input
                    type="text"
                    value={userQuery}
                    onChange={(e) => onUserQueryChange(e.target.value)}
                    placeholder="E-posta veya ad ile ara…"
                    className="input pl-9 text-sm"
                  />
                  {userResults.length > 0 && (
                    <div className="absolute z-10 mt-1 w-full rounded-lg border border-gray-200 bg-white shadow-lg">
                      {userResults.map((u) => (
                        <button
                          key={u.id}
                          type="button"
                          onClick={() => addUserChip(u)}
                          className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-gray-50"
                        >
                          <UsersIcon className="h-4 w-4 shrink-0 text-gray-400" />
                          <div className="min-w-0">
                            <p className="truncate font-medium text-gray-900">{u.full_name || u.email}</p>
                            {u.full_name && <p className="truncate text-xs text-gray-400">{u.email}</p>}
                          </div>
                        </button>
                      ))}
                      {userSearching && (
                        <p className="px-3 py-2 text-xs text-gray-400">Aranıyor…</p>
                      )}
                    </div>
                  )}
                </div>
                {userChips.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {userChips.map((u) => (
                      <span
                        key={u.id}
                        className="inline-flex items-center gap-1 rounded-full bg-brand-100 px-2.5 py-1 text-xs font-medium text-brand-800"
                      >
                        {u.full_name || u.email}
                        <button
                          type="button"
                          onClick={() => removeUserChip(u.id)}
                          className="ml-0.5 hover:text-brand-600"
                        >
                          <XIcon className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Lines picker */}
            {audienceMode === 'lines' && (
              <div className="mt-2">
                {linesData?.items.length ? (
                  <div className="max-h-36 overflow-y-auto rounded-lg border border-gray-200 p-2">
                    <div className="flex flex-wrap gap-1.5">
                      {linesData.items.map((line) => (
                        <button
                          key={line.id}
                          type="button"
                          onClick={() => toggleLine(line.id)}
                          className={clsx(
                            'rounded-full border px-2.5 py-1 text-xs font-semibold transition-all',
                            selectedLines.includes(line.id)
                              ? 'border-brand-500 bg-brand-50 text-brand-700'
                              : 'border-gray-200 text-gray-600 hover:border-gray-300',
                          )}
                        >
                          {line.code} – {line.name}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  <p className="mt-1 text-xs text-gray-400">Aktif hat yükleniyor…</p>
                )}
              </div>
            )}
          </div>

          {/* Respect settings */}
          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={respectSettings}
              onChange={(e) => setRespectSettings(e.target.checked)}
              className="mt-0.5"
            />
            <span className="text-gray-700">
              Kullanıcı bildirim tercihlerine saygı duy
              <span className="block text-xs text-gray-400">
                Kapatırsan bildirimleri kapatmış kullanıcılara da gider.
              </span>
            </span>
          </label>

          <div className="flex justify-end gap-2 pt-1">
            <button type="button" onClick={onClose} disabled={isPending} className="btn-secondary">
              Vazgeç
            </button>
            <button type="submit" disabled={isPending} className="btn-primary inline-flex items-center gap-2">
              <SendIcon className="h-4 w-4" />
              {isPending ? 'Gönderiliyor…' : 'Gönder'}
            </button>
          </div>
        </form>

        {/* Live preview */}
        <div className="hidden w-64 shrink-0 lg:block">
          <p className="mb-2 text-xs font-semibold text-gray-500">Önizleme</p>
          <NotificationPreview title={title} body={body} type={type} />
        </div>
      </div>
    </Modal>
  )
}

// ---------------------------------------------------------------------------
// Channel toggle button
// ---------------------------------------------------------------------------

interface ChannelToggleProps {
  icon: typeof MailIcon
  label: string
  sub: string
  checked: boolean
  color: 'violet' | 'sky'
  onChange: (v: boolean) => void
}

function ChannelToggle({ icon: Icon, label, sub, checked, color, onChange }: ChannelToggleProps) {
  const active = {
    violet: 'border-violet-500 bg-violet-50 text-violet-700',
    sky: 'border-sky-500 bg-sky-50 text-sky-700',
  }[color]

  return (
    <button
      type="button"
      onClick={() => onChange(!checked)}
      className={clsx(
        'flex items-center gap-2 rounded-xl border px-3 py-2 text-left transition-all',
        checked ? active : 'border-gray-200 text-gray-500 hover:border-gray-300',
      )}
    >
      <div className={clsx('rounded-lg p-1.5', checked ? (color === 'violet' ? 'bg-violet-100' : 'bg-sky-100') : 'bg-gray-100')}>
        <Icon className="h-4 w-4" />
      </div>
      <div>
        <p className="text-xs font-semibold">{label}</p>
        <p className="text-[10px] text-gray-400">{sub}</p>
      </div>
    </button>
  )
}

// ---------------------------------------------------------------------------
// Notification preview card
// ---------------------------------------------------------------------------

function NotificationPreview({ title, body, type }: { title: string; body: string; type: NotificationType }) {
  const meta = TYPE_META[type]
  const Icon = meta.icon

  return (
    <div className="rounded-2xl bg-gray-900 p-3 shadow-xl">
      {/* Fake status bar */}
      <div className="mb-3 flex items-center justify-between px-1">
        <span className="text-[10px] text-white/60">9:41</span>
        <div className="flex gap-1">
          <div className="h-1.5 w-4 rounded-full bg-white/40" />
          <div className="h-1.5 w-4 rounded-full bg-white/40" />
          <div className="h-1.5 w-4 rounded-full bg-white/40" />
        </div>
      </div>

      {/* Notification toast */}
      <div className="rounded-xl bg-white/10 p-3 backdrop-blur-md">
        <div className="flex items-start gap-2">
          <div
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg"
            style={{ backgroundColor: meta.accent }}
          >
            <Icon className="h-4 w-4 text-white" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center justify-between gap-1">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-white/60">
                BitlisCepte
              </p>
              <p className="text-[10px] text-white/40">şimdi</p>
            </div>
            <p className="truncate text-xs font-semibold text-white">
              {title || 'Bildirim başlığı'}
            </p>
            <p className="mt-0.5 line-clamp-2 text-[11px] text-white/70">
              {body || 'Mesaj içeriği burada görünecek…'}
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
