import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  PlusIcon,
  SmartphoneIcon,
  RouteIcon,
  TrashIcon,
  PencilIcon,
  KeyRoundIcon,
  CopyIcon,
  CheckIcon,
  RadioIcon,
  PowerIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import toast from 'react-hot-toast'
import { devicesService } from '@/services/devices.service'
import { vehiclesService } from '@/services/vehicles.service'
import { getApiError } from '@/lib/api'
import type {
  DeviceCreatedResponse,
  DeviceResponse,
  DeviceTokenRotateResponse,
  DeviceType,
} from '@/types'
import { useConfirmStore } from '@/store/confirmStore'
import PageHeader from '@/components/ui/PageHeader'
import Table, { type Column } from '@/components/ui/Table'
import Pagination from '@/components/ui/Pagination'
import Modal from '@/components/ui/Modal'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import { TableSkeleton } from '@/components/dashboard/SkeletonCard'

const LIMIT = 20

const DEVICE_TYPE_OPTIONS: { value: DeviceType; label: string; hint: string }[] = [
  { value: 'phone',     label: 'Telefon',    hint: 'Sürücünün telefonu' },
  { value: 'tracker',   label: 'GPS Cihazı', hint: 'Donanım takip cihazı' },
  { value: 'simulator', label: 'Simülatör',  hint: 'Test/demo amaçlı' },
]

const DEVICE_TYPE_LABEL: Record<DeviceType, string> = {
  phone:     'Telefon',
  tracker:   'GPS Cihazı',
  simulator: 'Simülatör',
}

// ---------------------------------------------------------------------------
// Last-seen formatter
// ---------------------------------------------------------------------------

function formatLastSeen(iso: string | null): { label: string; cls: string } {
  if (!iso) return { label: 'Hiç', cls: 'text-gray-400' }
  const ts = new Date(iso).getTime()
  const ageSec = Math.floor((Date.now() - ts) / 1000)
  if (ageSec < 60)        return { label: `${ageSec}s önce`,             cls: 'text-emerald-600' }
  if (ageSec < 3600)      return { label: `${Math.floor(ageSec / 60)} dk önce`, cls: 'text-emerald-600' }
  if (ageSec < 24 * 3600) return { label: `${Math.floor(ageSec / 3600)} sa önce`, cls: 'text-amber-600' }
  return { label: `${Math.floor(ageSec / 86400)} gün önce`, cls: 'text-red-500' }
}

// ===========================================================================
// Page
// ===========================================================================

export default function DevicesPage() {
  const qc = useQueryClient()

  // ── Filter / pagination state ─────────────────────────────────────────────
  const [skip,         setSkip]         = useState(0)
  const [activeFilter, setActiveFilter] = useState('')
  // '' = no vehicle filter; otherwise a vehicle UUID
  const [vehicleFilter, setVehicleFilter] = useState('')

  // ── Modal state ───────────────────────────────────────────────────────────
  const [createOpen, setCreateOpen] = useState(false)
  const [editing,    setEditing]    = useState<DeviceResponse | null>(null)
  // Token-reveal modal — populated after create or rotate
  const [tokenReveal, setTokenReveal] = useState<{
    title: string
    token: string
    name: string
  } | null>(null)

  // ── Queries ───────────────────────────────────────────────────────────────
  const listParams = {
    skip,
    limit:      LIMIT,
    is_active:  activeFilter === '' ? null : activeFilter === 'true',
    vehicle_id: vehicleFilter || undefined,
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['devices', listParams],
    queryFn:  () => devicesService.list(listParams),
    placeholderData: (prev) => prev,
    // Auto-refresh so the "last seen" column stays fresh during tracking
    refetchInterval: 15_000,
  })

  const { data: vehiclesData } = useQuery({
    queryKey: ['vehicles', { for: 'devices', limit: 200 }],
    queryFn:  () => vehiclesService.list({ limit: 200 }),
    staleTime: 60_000,
  })
  const vehicles = vehiclesData?.items ?? []

  // ── Mutations ─────────────────────────────────────────────────────────────
  const showConfirm = useConfirmStore((s) => s.show)

  const invalidate = () => qc.invalidateQueries({ queryKey: ['devices'] })

  const createMutation = useMutation({
    mutationFn: devicesService.create,
    onSuccess: (res: DeviceCreatedResponse) => {
      toast.success('Cihaz oluşturuldu')
      invalidate()
      setCreateOpen(false)
      setTokenReveal({
        title: 'Yeni cihaz tokenı',
        token: res.token,
        name:  res.name,
      })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Parameters<typeof devicesService.update>[1] }) =>
      devicesService.update(id, data),
    onSuccess: () => {
      toast.success('Cihaz güncellendi')
      invalidate()
      setEditing(null)
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const toggleActiveMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      devicesService.update(id, { is_active }),
    onSuccess: (d) => {
      toast.success(d.is_active ? 'Cihaz aktifleştirildi' : 'Cihaz devre dışı bırakıldı')
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => devicesService.delete(id),
    onSuccess: () => {
      toast.success('Cihaz silindi')
      invalidate()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const rotateMutation = useMutation({
    mutationFn: (id: string) => devicesService.rotateToken(id),
    onSuccess: (res: DeviceTokenRotateResponse, id) => {
      const dev = data?.items.find((d) => d.id === id)
      toast.success('Token yenilendi — yeni token tek sefer gösteriliyor')
      invalidate()
      setTokenReveal({
        title: 'Yenilenmiş cihaz tokenı',
        token: res.token,
        name:  dev?.name ?? 'Cihaz',
      })
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Table columns ─────────────────────────────────────────────────────────
  const columns: Column<DeviceResponse>[] = [
    {
      key: 'name',
      header: 'Cihaz',
      render: (r) => (
        <div className="flex items-start gap-2">
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-slate-100">
            <SmartphoneIcon className="h-3.5 w-3.5 text-slate-500" />
          </div>
          <div className="flex flex-col">
            <span className="font-medium text-gray-900">{r.name}</span>
            <span className="text-[11px] text-gray-400">
              {DEVICE_TYPE_LABEL[r.device_type]}
            </span>
          </div>
        </div>
      ),
    },
    {
      key: 'vehicle',
      header: 'Eşleşen Araç',
      render: (r) =>
        r.vehicle ? (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-800 ring-1 ring-inset ring-brand-600/15">
            <RouteIcon className="h-3 w-3" />
            {r.vehicle.code ?? r.vehicle.plate}
          </span>
        ) : (
          <span className="text-gray-300">— eşsiz —</span>
        ),
    },
    {
      key: 'token_prefix',
      header: 'Token',
      render: (r) => (
        <span className="rounded bg-gray-100 px-2 py-0.5 font-mono text-xs text-gray-700">
          {r.token_prefix}…
        </span>
      ),
    },
    {
      key: 'last_seen',
      header: 'Son Sinyal',
      render: (r) => {
        const f = formatLastSeen(r.last_seen_at)
        return (
          <div className="flex items-center gap-1.5">
            {r.last_seen_at ? (
              <RadioIcon className={clsx('h-3.5 w-3.5', f.cls)} />
            ) : (
              <span className="h-2 w-2 rounded-full bg-gray-300" />
            )}
            <span className={clsx('text-xs font-medium', f.cls)}>{f.label}</span>
          </div>
        )
      },
    },
    {
      key: 'is_active',
      header: 'Durum',
      render: (r) =>
        r.is_active ? (
          <span className="inline-flex items-center rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
            Aktif
          </span>
        ) : (
          <span className="inline-flex items-center rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600 ring-1 ring-inset ring-slate-600/15">
            Devre dışı
          </span>
        ),
    },
    {
      key: 'actions',
      header: '',
      headerClassName: 'text-right',
      className: 'text-right',
      render: (r) => {
        const anyMutating =
          updateMutation.isPending ||
          deleteMutation.isPending ||
          rotateMutation.isPending ||
          toggleActiveMutation.isPending

        return (
          <div className="flex items-center justify-end gap-1">
            {/* Rotate token */}
            <button
              onClick={async (e) => {
                e.stopPropagation()
                const ok = await showConfirm({
                  title: 'Tokenı Yenile',
                  message: `"${r.name}" cihazının tokenı yenilensin mi? Mevcut token derhal geçersiz olur.`,
                  confirmLabel: 'Yenile',
                  danger: true,
                })
                if (ok) rotateMutation.mutate(r.id)
              }}
              disabled={anyMutating}
              title="Tokenı yenile"
              className="btn-ghost btn-sm rounded p-1.5 text-amber-500 hover:text-amber-700"
            >
              <KeyRoundIcon className="h-4 w-4" />
            </button>

            {/* Edit */}
            <button
              onClick={(e) => { e.stopPropagation(); setEditing(r) }}
              title="Düzenle"
              className="btn-ghost btn-sm rounded p-1.5"
            >
              <PencilIcon className="h-4 w-4 text-gray-400" />
            </button>

            {/* Toggle active */}
            <button
              onClick={(e) => {
                e.stopPropagation()
                toggleActiveMutation.mutate({ id: r.id, is_active: !r.is_active })
              }}
              disabled={anyMutating}
              title={r.is_active ? 'Devre dışı bırak' : 'Aktifleştir'}
              className="btn-ghost btn-sm rounded p-1.5"
            >
              <PowerIcon
                className={clsx('h-4 w-4', r.is_active ? 'text-emerald-500' : 'text-gray-300')}
              />
            </button>

            {/* Delete */}
            <button
              onClick={async (e) => {
                e.stopPropagation()
                const ok = await showConfirm({
                  title: 'Cihazı Sil',
                  message: `"${r.name}" cihazı kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
                  confirmLabel: 'Sil',
                  danger: true,
                })
                if (ok) deleteMutation.mutate(r.id)
              }}
              disabled={anyMutating}
              title="Sil"
              className="btn-ghost btn-sm rounded p-1.5 text-red-400 hover:text-red-600"
            >
              <TrashIcon className="h-4 w-4" />
            </button>
          </div>
        )
      },
    },
  ]

  const hasActiveFilters = !!(activeFilter || vehicleFilter)

  return (
    <div>
      <PageHeader
        title="Cihazlar"
        subtitle={
          data
            ? `${data.total} cihaz · canlı takip için tokenlı eşleştirmeler`
            : 'Canlı takip için tokenlı eşleştirmeler'
        }
        actions={
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="btn-primary"
          >
            <PlusIcon className="h-4 w-4" />
            Yeni Cihaz
          </button>
        }
      />

      {/* ── Filters ─────────────────────────────────────────────────────── */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative">
          <RouteIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <select
            value={vehicleFilter}
            onChange={(e) => { setVehicleFilter(e.target.value); setSkip(0) }}
            className="input w-auto min-w-[220px] pl-9"
          >
            <option value="">Tüm araçlar</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.code ? `${v.code} — ${v.plate}` : v.plate}
              </option>
            ))}
          </select>
        </div>

        <select
          value={activeFilter}
          onChange={(e) => { setActiveFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm cihazlar</option>
          <option value="true">Aktif</option>
          <option value="false">Devre dışı</option>
        </select>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={() => { setActiveFilter(''); setVehicleFilter(''); setSkip(0) }}
            className="text-sm text-ink-muted underline hover:text-ink"
          >
            Filtreleri temizle
          </button>
        )}
      </div>

      {/* ── Table ───────────────────────────────────────────────────────── */}
      {isError ? (
        <QueryError
          message="Cihaz listesi yüklenemedi"
          onRetry={() => refetch()}
        />
      ) : isLoading && !data ? (
        <TableSkeleton rows={6} cols={6} />
      ) : (
        <div className="card overflow-hidden">
          {data?.total === 0 ? (
            <EmptyState
              icon={SmartphoneIcon}
              title="Henüz cihaz yok"
              description={
                hasActiveFilters
                  ? 'Filtreleri değiştirmeyi deneyin.'
                  : 'Sürücülerin telefonu veya GPS cihazlarını eklemek için "Yeni Cihaz" butonunu kullanın.'
              }
              action={
                !hasActiveFilters ? (
                  <button
                    type="button"
                    onClick={() => setCreateOpen(true)}
                    className="btn-primary"
                  >
                    <PlusIcon className="h-4 w-4" />
                    İlk Cihazı Ekle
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
                emptyMessage="Cihaz bulunamadı"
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
        title="Yeni Cihaz Ekle"
        size="md"
      >
        <DeviceForm
          key={createOpen ? 'open' : 'closed'}
          vehicles={vehicles}
          onSubmit={(data) => createMutation.mutate(data)}
          onCancel={() => setCreateOpen(false)}
          isPending={createMutation.isPending}
          apiError={createMutation.isError ? getApiError(createMutation.error) : null}
        />
      </Modal>

      {/* ── Edit modal ──────────────────────────────────────────────────── */}
      <Modal
        open={!!editing}
        onClose={() => setEditing(null)}
        title="Cihazı Düzenle"
        size="md"
      >
        {editing && (
          <DeviceForm
            key={editing.id}
            vehicles={vehicles}
            initialValues={{
              name:        editing.name,
              device_type: editing.device_type,
              vehicle_id:  editing.vehicle?.id ?? null,
            }}
            onSubmit={(data) => updateMutation.mutate({ id: editing.id, data })}
            onCancel={() => setEditing(null)}
            isPending={updateMutation.isPending}
            apiError={updateMutation.isError ? getApiError(updateMutation.error) : null}
          />
        )}
      </Modal>

      {/* ── Token reveal modal ──────────────────────────────────────────── */}
      {tokenReveal && (
        <TokenRevealModal
          {...tokenReveal}
          onClose={() => setTokenReveal(null)}
        />
      )}
    </div>
  )
}

// ===========================================================================
// DeviceForm — used by both create and edit modals
// ===========================================================================

interface FormProps {
  initialValues?: {
    name?:        string
    device_type?: DeviceType
    vehicle_id?:  string | null
  }
  vehicles: { id: string; code: string | null; plate: string }[]
  onSubmit: (data: { name: string; device_type: DeviceType; vehicle_id: string | null }) => void
  onCancel: () => void
  isPending: boolean
  apiError?: string | null
}

function DeviceForm({ initialValues, vehicles, onSubmit, onCancel, isPending, apiError }: FormProps) {
  const [name, setName] = useState(initialValues?.name ?? '')
  const [deviceType, setDeviceType] = useState<DeviceType>(initialValues?.device_type ?? 'phone')
  const [vehicleId, setVehicleId] = useState<string>(initialValues?.vehicle_id ?? '')
  const [error, setError] = useState<string>('')

  const handleSubmit = () => {
    const trimmed = name.trim()
    if (!trimmed) {
      setError('Cihaz adı zorunlu')
      return
    }
    setError('')
    onSubmit({
      name:        trimmed,
      device_type: deviceType,
      vehicle_id:  vehicleId || null,
    })
  }

  return (
    <div className="space-y-4">
      {apiError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {apiError}
        </div>
      )}

      {/* Name */}
      <div>
        <label className="label">
          Cihaz Adı <span className="text-red-500">*</span>
        </label>
        <input
          className={clsx('input', error && 'input-error')}
          value={name}
          onChange={(e) => { setName(e.target.value); if (error) setError('') }}
          placeholder="BUS-01 sürücü telefonu"
          maxLength={80}
          autoFocus
        />
        {error && <p className="mt-1 text-xs text-red-500">{error}</p>}
      </div>

      {/* Device type */}
      <div>
        <label className="label">Cihaz Tipi</label>
        <div className="grid grid-cols-3 gap-2">
          {DEVICE_TYPE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => setDeviceType(opt.value)}
              className={clsx(
                'rounded-lg border px-3 py-2 text-left text-sm font-medium transition',
                deviceType === opt.value
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300',
              )}
            >
              <div>{opt.label}</div>
              <div className="text-[10px] font-normal text-gray-400 leading-tight mt-0.5">
                {opt.hint}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Vehicle pairing */}
      <div>
        <label className="label">Eşlenecek Araç</label>
        <div className="relative">
          <RouteIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <select
            className="input pl-9"
            value={vehicleId}
            onChange={(e) => setVehicleId(e.target.value)}
          >
            <option value="">— Eşleme yok —</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.code ? `${v.code} — ${v.plate}` : v.plate}
              </option>
            ))}
          </select>
        </div>
        <p className="mt-1 text-xs text-gray-400">
          Cihazın hangi aracın konumunu yayınlayacağını seçin (sonradan değiştirilebilir).
        </p>
      </div>

      {/* Actions */}
      <div className="flex justify-end gap-2 border-t border-gray-100 pt-4">
        <button type="button" onClick={onCancel} disabled={isPending} className="btn-secondary">
          İptal
        </button>
        <button type="button" onClick={handleSubmit} disabled={isPending} className="btn-primary">
          {isPending ? 'Kaydediliyor…' : 'Kaydet'}
        </button>
      </div>
    </div>
  )
}

// ===========================================================================
// TokenRevealModal — shows the raw token exactly once
// ===========================================================================

interface TokenRevealProps {
  title: string
  token: string
  name: string
  onClose: () => void
}

function TokenRevealModal({ title, token, name, onClose }: TokenRevealProps) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(token)
      setCopied(true)
      toast.success('Token panoya kopyalandı')
    } catch {
      toast.error('Panoya kopyalanamadı — elle seçip kopyalayın')
    }
  }

  return (
    <Modal open onClose={onClose} title={title} size="md">
      <div className="space-y-4">
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <p className="font-semibold">Bu token sadece şu an gösteriliyor.</p>
          <p className="mt-1">
            Pencereyi kapattığınızda bir daha göremezsiniz. Sürücüye veya cihaza
            şimdi aktarın. Kaybolursa "Tokenı Yenile" ile yenisini üretin.
          </p>
        </div>

        <div>
          <label className="label">{name} için bearer token</label>
          <div className="flex items-stretch gap-2">
            <input
              className="input flex-1 font-mono text-xs"
              value={token}
              readOnly
              onFocus={(e) => e.target.select()}
            />
            <button
              type="button"
              onClick={handleCopy}
              className={clsx(
                'btn-secondary shrink-0 px-3',
                copied && 'text-emerald-600',
              )}
              title="Panoya kopyala"
            >
              {copied ? <CheckIcon className="h-4 w-4" /> : <CopyIcon className="h-4 w-4" />}
            </button>
          </div>
          <p className="mt-2 text-xs text-gray-400">
            Cihaz, heartbeat çağrılarında <code>Authorization: Bearer …</code>{' '}
            başlığıyla bu tokenı gönderecek.
          </p>
        </div>

        <div className="flex justify-end border-t border-gray-100 pt-4">
          <button type="button" onClick={onClose} className="btn-primary">
            Kapat
          </button>
        </div>
      </div>
    </Modal>
  )
}
