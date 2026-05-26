import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  ActivityIcon,
  RadioIcon,
  RouteIcon,
  SmartphoneIcon,
  AlertTriangleIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import { devicesService } from '@/services/devices.service'
import type { DeviceResponse } from '@/types'
import PageHeader from '@/components/ui/PageHeader'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import LiveMap from '@/components/liveTracking/LiveMap'
import { vehicleHealth } from '@/components/liveTracking/markerIcons'

// ---------------------------------------------------------------------------
// Polling cadence — 5s is fast enough that operators see a moving pin
// without overwhelming the backend. Each poll is a single SELECT and a
// small JSON payload, so even with 200 devices this is comfortable.
const POLL_MS = 5_000
const PAGE_LIMIT = 200

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatAge(iso: string | null): string {
  if (!iso) return 'Hiç'
  const sec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000))
  if (sec < 60)        return `${sec}s önce`
  if (sec < 3600)      return `${Math.floor(sec / 60)} dk önce`
  if (sec < 24 * 3600) return `${Math.floor(sec / 3600)} sa önce`
  return `${Math.floor(sec / 86400)} gün önce`
}

function healthBadge(d: DeviceResponse) {
  const h = vehicleHealth(d.last_seen_at)
  const cfg = {
    fresh: { label: 'Canlı',    cls: 'bg-emerald-100 text-emerald-700 ring-emerald-600/15' },
    stale: { label: 'Yavaşlamış', cls: 'bg-amber-100   text-amber-800   ring-amber-600/15' },
    dead:  { label: 'Sessiz',   cls: 'bg-red-100     text-red-700     ring-red-600/15' },
  }[h]
  return (
    <span className={clsx(
      'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ring-inset',
      cfg.cls,
    )}>
      {cfg.label}
    </span>
  )
}

// ===========================================================================
// Page
// ===========================================================================

export default function LiveTrackingPage() {
  const [focusedId, setFocusedId] = useState<string | null>(null)

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['live-devices'],
    queryFn: () => devicesService.list({ is_active: true, limit: PAGE_LIMIT }),
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: false,
    staleTime: 0,
  })

  const devices = data?.items ?? []

  const stats = useMemo(() => {
    const now = Date.now()
    let fresh = 0, stale = 0, dead = 0
    for (const d of devices) {
      if (!d.last_seen_at) { dead++; continue }
      const ageMin = (now - new Date(d.last_seen_at).getTime()) / 60000
      if (ageMin < 2)       fresh++
      else if (ageMin < 15) stale++
      else                  dead++
    }
    return { fresh, stale, dead, total: devices.length }
  }, [devices])

  // Sort: fresh > stale > dead, then by name
  const sorted = useMemo(() => {
    const order = { fresh: 0, stale: 1, dead: 2 } as const
    return [...devices].sort((a, b) => {
      const av = order[vehicleHealth(a.last_seen_at)]
      const bv = order[vehicleHealth(b.last_seen_at)]
      if (av !== bv) return av - bv
      return a.name.localeCompare(b.name, 'tr')
    })
  }, [devices])

  return (
    <div className="flex h-[calc(100vh-7rem)] flex-col">
      <PageHeader
        title="Canlı Takip"
        subtitle={
          data
            ? `${stats.total} aktif cihaz · ${stats.fresh} canlı, ${stats.stale} yavaşlamış, ${stats.dead} sessiz`
            : 'Tüm aktif araçların gerçek zamanlı konumu'
        }
        actions={
          <div className="flex items-center gap-2 text-xs text-gray-500">
            <span
              className={clsx(
                'inline-flex h-2 w-2 rounded-full',
                isFetching ? 'bg-emerald-500 animate-pulse' : 'bg-gray-300',
              )}
            />
            5 saniyede bir güncellenir
          </div>
        }
      />

      {isError ? (
        <QueryError message="Canlı takip verisi alınamadı" onRetry={() => refetch()} />
      ) : isLoading && !data ? (
        <div className="flex flex-1 items-center justify-center text-sm text-gray-400">
          Yükleniyor…
        </div>
      ) : devices.length === 0 ? (
        <EmptyState
          icon={SmartphoneIcon}
          title="Henüz aktif cihaz yok"
          description="Cihazlar sayfasından bir cihaz oluşturup araca eşleyin, ardından sürücü uygulaması heartbeat göndermeye başlayınca burada görünür."
        />
      ) : (
        <div className="flex flex-1 min-h-0 gap-4">
          {/* ── Stat strip + device list ───────────────────────────────── */}
          <aside className="flex w-[340px] shrink-0 flex-col gap-3">
            {/* Stat tiles */}
            <div className="grid grid-cols-3 gap-2">
              <StatTile
                label="Canlı"
                value={stats.fresh}
                tone="emerald"
                icon={RadioIcon}
                hint="< 2 dk"
              />
              <StatTile
                label="Yavaşlamış"
                value={stats.stale}
                tone="amber"
                icon={ActivityIcon}
                hint="2-15 dk"
              />
              <StatTile
                label="Sessiz"
                value={stats.dead}
                tone="red"
                icon={AlertTriangleIcon}
                hint="> 15 dk"
              />
            </div>

            {/* Device list */}
            <div className="card flex-1 overflow-hidden">
              <div className="border-b border-gray-100 px-4 py-2.5">
                <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">
                  Cihazlar
                </p>
              </div>
              <ul className="divide-y divide-gray-100 overflow-y-auto" style={{ maxHeight: 'calc(100% - 41px)' }}>
                {sorted.map((d) => {
                  const isSelected = d.id === focusedId
                  const hasPosition = d.last_latitude != null && d.last_longitude != null
                  return (
                    <li key={d.id}>
                      <button
                        type="button"
                        onClick={() => setFocusedId(hasPosition ? d.id : null)}
                        className={clsx(
                          'flex w-full items-start gap-3 px-4 py-3 text-left transition',
                          isSelected ? 'bg-brand-50' : 'hover:bg-gray-50',
                          !hasPosition && 'opacity-60 cursor-not-allowed',
                        )}
                        disabled={!hasPosition}
                        title={hasPosition ? '' : 'Bu cihaz henüz konum yayınlamadı'}
                      >
                        <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-slate-100">
                          <SmartphoneIcon className="h-3.5 w-3.5 text-slate-500" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate text-sm font-medium text-gray-900">
                              {d.name}
                            </span>
                            {healthBadge(d)}
                          </div>
                          {d.vehicle ? (
                            <div className="mt-0.5 flex items-center gap-1 text-xs text-gray-500">
                              <RouteIcon className="h-3 w-3" />
                              <span className="font-mono">
                                {d.vehicle.code ?? d.vehicle.plate}
                              </span>
                            </div>
                          ) : (
                            <span className="text-[11px] text-gray-400">Eşsiz</span>
                          )}
                          <span className="mt-0.5 block text-[11px] text-gray-400">
                            {formatAge(d.last_seen_at)}
                          </span>
                        </div>
                      </button>
                    </li>
                  )
                })}
              </ul>
            </div>
          </aside>

          {/* ── Map ─────────────────────────────────────────────────────── */}
          <div className="flex-1 min-w-0 rounded-lg border border-gray-200 bg-white shadow-soft overflow-hidden">
            <LiveMap
              devices={devices}
              focusedDeviceId={focusedId}
              onMarkerClick={(id) => setFocusedId(id)}
            />
          </div>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// StatTile — small at-a-glance card on top of the side list
// ---------------------------------------------------------------------------

interface StatTileProps {
  label: string
  value: number
  hint: string
  tone: 'emerald' | 'amber' | 'red'
  icon: typeof RadioIcon
}

function StatTile({ label, value, hint, tone, icon: Icon }: StatTileProps) {
  const cls = {
    emerald: 'bg-emerald-50 ring-emerald-200 text-emerald-700',
    amber:   'bg-amber-50   ring-amber-200   text-amber-800',
    red:     'bg-red-50     ring-red-200     text-red-700',
  }[tone]
  return (
    <div className={clsx('rounded-lg ring-1 ring-inset px-3 py-2.5', cls)}>
      <div className="flex items-center justify-between">
        <Icon className="h-3.5 w-3.5 opacity-80" />
        <span className="text-[10px] font-medium uppercase tracking-wide opacity-70">
          {hint}
        </span>
      </div>
      <p className="mt-1 text-xl font-bold leading-none">{value}</p>
      <p className="mt-0.5 text-[11px] font-medium opacity-80">{label}</p>
    </div>
  )
}
