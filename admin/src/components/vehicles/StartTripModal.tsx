import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { PlayIcon } from 'lucide-react'
import { vehiclesService } from '@/services/vehicles.service'
import { schedulesService } from '@/services/schedules.service'
import { getApiError } from '@/lib/api'
import type { Direction, LineResponse, VehicleResponse } from '@/types'
import Modal from '@/components/ui/Modal'
import Spinner from '@/components/ui/Spinner'
import QueryError from '@/components/ui/QueryError'

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  open: boolean
  onClose: () => void
  vehicle: VehicleResponse
  lines: LineResponse[]
  onSuccess: () => void
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function StartTripModal({ open, onClose, vehicle, lines, onSuccess }: Props) {
  const [lineId,    setLineId]    = useState('')
  const [direction, setDirection] = useState<Direction>('forward')
  const [timeId,    setTimeId]    = useState('')
  const [apiError,  setApiError]  = useState<string | null>(null)

  // Fetch schedule times when a line is selected
  const { data: schedulesData } = useQuery({
    queryKey: ['schedules', { line_id: lineId, is_active: true, limit: 200 }],
    queryFn:  () => schedulesService.list({ line_id: lineId, is_active: true, limit: 200 }),
    enabled:  open && !!lineId,
    staleTime: 60_000,
  })

  // Fetch times for selected schedule direction
  const matchingSchedules = (schedulesData?.items ?? []).filter(
    (s) => s.direction === direction,
  )

  const { data: timesData } = useQuery({
    queryKey: ['schedule-times-for-start', matchingSchedules.map((s) => s.id)],
    queryFn:  async () => {
      if (matchingSchedules.length === 0) return []
      const results = await Promise.all(
        matchingSchedules.map((s) =>
          schedulesService.getById(s.id).then((r) => r.times).catch(() => []),
        ),
      )
      return results.flat()
    },
    enabled:  open && matchingSchedules.length > 0,
    staleTime: 60_000,
  })

  const times = timesData ?? []

  const startMutation = useMutation({
    mutationFn: () =>
      vehiclesService.startTrip(vehicle.id, {
        line_id:          lineId,
        direction,
        schedule_time_id: timeId || null,
      }),
    onSuccess: () => {
      onSuccess()
    },
    onError: (e) => setApiError(getApiError(e)),
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!lineId) return
    setApiError(null)
    startMutation.mutate()
  }

  const handleLineChange = (id: string) => {
    setLineId(id)
    setTimeId('')
  }

  const handleDirectionChange = (dir: Direction) => {
    setDirection(dir)
    setTimeId('')
  }

  const activeLines = lines.filter((l) => l.is_active)

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Sefer Başlat — ${vehicle.plate}`}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {/* Vehicle info */}
        <div className="rounded-lg border border-gray-200 bg-gray-50 px-4 py-3 text-sm text-gray-600">
          <span className="font-mono font-semibold text-gray-900">{vehicle.plate}</span>
          {vehicle.model && <span className="ml-2 text-gray-400">· {vehicle.model}</span>}
          {vehicle.capacity && (
            <span className="ml-2 text-gray-400">· {vehicle.capacity} kişilik</span>
          )}
        </div>

        {/* Line selector */}
        <div>
          <label className="label">Hat <span className="text-red-500">*</span></label>
          <select
            value={lineId}
            onChange={(e) => handleLineChange(e.target.value)}
            className="input"
            required
          >
            <option value="">Hat seçin…</option>
            {activeLines.map((l) => (
              <option key={l.id} value={l.id}>
                Hat {l.code} — {l.name}
              </option>
            ))}
          </select>
        </div>

        {/* Direction selector */}
        <div>
          <label className="label">Yön <span className="text-red-500">*</span></label>
          <div className="flex gap-3">
            {(['forward', 'backward'] as Direction[]).map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => handleDirectionChange(d)}
                className={`flex-1 rounded-lg border px-4 py-2.5 text-sm font-medium transition-colors ${
                  direction === d
                    ? 'border-brand-600 bg-brand-50 text-brand-700'
                    : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300'
                }`}
              >
                {d === 'forward' ? 'Gidiş' : 'Dönüş'}
              </button>
            ))}
          </div>
        </div>

        {/* Optional schedule time */}
        {lineId && (
          <div>
            <label className="label">
              Tarife Saati{' '}
              <span className="text-xs font-normal text-gray-400">(isteğe bağlı)</span>
            </label>
            <select
              value={timeId}
              onChange={(e) => setTimeId(e.target.value)}
              className="input"
              disabled={times.length === 0}
            >
              <option value="">
                {times.length === 0 ? 'Bu yön için saat bulunamadı' : 'Serbest sefer (saatsiz)'}
              </option>
              {times.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.departure_time}
                  {t.note ? ` — ${t.note}` : ''}
                </option>
              ))}
            </select>
          </div>
        )}

        {/* API error */}
        {apiError && (
          <QueryError message={apiError} />
        )}

        {/* Actions */}
        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="btn-secondary"
            disabled={startMutation.isPending}
          >
            İptal
          </button>
          <button
            type="submit"
            className="btn-primary"
            disabled={!lineId || startMutation.isPending}
          >
            {startMutation.isPending ? (
              <Spinner size="sm" className="text-white" />
            ) : (
              <PlayIcon className="h-4 w-4" />
            )}
            Seferi Başlat
          </button>
        </div>
      </form>
    </Modal>
  )
}
