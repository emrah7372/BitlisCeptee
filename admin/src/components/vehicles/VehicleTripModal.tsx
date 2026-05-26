import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  RouteIcon,
  ClockIcon,
  CheckCircleIcon,
  XCircleIcon,
  ActivityIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import { vehiclesService } from '@/services/vehicles.service'
import type { LineResponse, TripStatus, VehicleResponse } from '@/types'
import Modal from '@/components/ui/Modal'
import Spinner from '@/components/ui/Spinner'

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const STATUS_CONFIG: Record<
  TripStatus,
  { label: string; className: string; icon: typeof ActivityIcon }
> = {
  active:    { label: 'Devam Ediyor', className: 'badge-green',  icon: ActivityIcon     },
  completed: { label: 'Tamamlandı',   className: 'badge-gray',   icon: CheckCircleIcon  },
  cancelled: { label: 'İptal',        className: 'badge-red',    icon: XCircleIcon      },
}

const DIR_LABEL: Record<string, string> = {
  forward:  'Gidiş',
  backward: 'Dönüş',
}

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString('tr-TR', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  })
}

function duration(started: string, ended: string | null): string {
  if (!ended) return 'Devam ediyor'
  const ms = new Date(ended).getTime() - new Date(started).getTime()
  const totalMin = Math.round(ms / 60000)
  if (totalMin < 60) return `${totalMin} dk`
  const h = Math.floor(totalMin / 60)
  const m = totalMin % 60
  return m > 0 ? `${h}s ${m}dk` : `${h} saat`
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  open: boolean
  onClose: () => void
  vehicle: VehicleResponse
  lines: LineResponse[]
}

type FilterStatus = '' | TripStatus

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function VehicleTripModal({ open, onClose, vehicle, lines }: Props) {
  const [statusFilter, setStatusFilter] = useState<FilterStatus>('')

  const params = {
    vehicle_id: vehicle.id,
    status:     statusFilter || undefined,
    skip:       0,
    limit:      50,
  }

  const { data, isLoading } = useQuery({
    queryKey: ['vehicle-trips', vehicle.id, statusFilter],
    queryFn:  () => vehiclesService.listTrips(params),
    enabled:  open,
    staleTime: 30_000,
  })

  const trips = data?.items ?? []

  const lineLabel = (lineId: string) => {
    const l = lines.find((ln) => ln.id === lineId)
    return l ? `Hat ${l.code}` : '—'
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Sefer Geçmişi — ${vehicle.plate}`}
      size="lg"
    >
      <div className="space-y-4">
        {/* Vehicle info bar */}
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
          <div className="flex items-center gap-2 text-sm text-gray-600">
            <span className="font-mono font-semibold text-gray-900">{vehicle.plate}</span>
            {vehicle.model && <span className="text-gray-400">·</span>}
            {vehicle.model && <span>{vehicle.model}</span>}
            {vehicle.capacity && (
              <>
                <span className="text-gray-400">·</span>
                <span>{vehicle.capacity} kişilik</span>
              </>
            )}
          </div>
          {vehicle.tracker_id && (
            <span className="ml-auto font-mono text-xs text-gray-400">
              Takip: {vehicle.tracker_id}
            </span>
          )}
        </div>

        {/* Status filter */}
        <div className="flex items-center gap-2">
          {(['', 'active', 'completed', 'cancelled'] as FilterStatus[]).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setStatusFilter(s)}
              className={clsx(
                'rounded-full px-3 py-1 text-xs font-medium transition-colors',
                statusFilter === s
                  ? 'bg-brand-600 text-white'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200',
              )}
            >
              {s === '' ? 'Tümü' : STATUS_CONFIG[s].label}
            </button>
          ))}
          {data && (
            <span className="ml-auto text-xs text-gray-400">{data.total} sefer</span>
          )}
        </div>

        {/* Trip list */}
        {isLoading ? (
          <div className="flex items-center justify-center py-10">
            <Spinner size="md" />
          </div>
        ) : trips.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 text-center text-sm text-gray-400">
            <RouteIcon className="mb-2 h-8 w-8 text-gray-200" />
            <p>Bu araç için sefer kaydı bulunamadı</p>
          </div>
        ) : (
          <div className="max-h-96 overflow-y-auto rounded-lg border border-gray-200">
            <ul className="divide-y divide-gray-100">
              {trips.map((trip) => {
                const cfg = STATUS_CONFIG[trip.status]
                const Icon = cfg.icon
                return (
                  <li key={trip.id} className="flex items-start gap-3 px-4 py-3">
                    {/* Status icon */}
                    <div className="mt-0.5 shrink-0">
                      <Icon
                        className={clsx(
                          'h-4 w-4',
                          trip.status === 'active'    && 'text-emerald-500',
                          trip.status === 'completed' && 'text-gray-400',
                          trip.status === 'cancelled' && 'text-red-400',
                        )}
                      />
                    </div>

                    {/* Main info */}
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium text-gray-900">
                          {lineLabel(trip.line_id)}
                        </span>
                        <span className="badge-gray text-xs">
                          {DIR_LABEL[trip.direction] ?? trip.direction}
                        </span>
                        <span className={clsx(cfg.className, 'text-xs')}>{cfg.label}</span>
                      </div>
                      <div className="mt-0.5 flex items-center gap-3 text-xs text-gray-400">
                        <span className="flex items-center gap-1">
                          <ClockIcon className="h-3 w-3" />
                          {formatTime(trip.started_at)}
                        </span>
                        <span>·</span>
                        <span>{duration(trip.started_at, trip.ended_at)}</span>
                      </div>
                    </div>
                  </li>
                )
              })}
            </ul>
          </div>
        )}
      </div>
    </Modal>
  )
}
