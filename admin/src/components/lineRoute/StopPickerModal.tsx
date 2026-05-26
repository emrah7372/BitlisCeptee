import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { SearchIcon, MapPinIcon, CheckIcon } from 'lucide-react'
import { clsx } from 'clsx'
import { stopsService } from '@/services/stops.service'
import type { StopResponse } from '@/types'
import Modal from '@/components/ui/Modal'
import Spinner from '@/components/ui/Spinner'

interface Props {
  open: boolean
  onClose: () => void
  onSelect: (stop: StopResponse) => void
  /** stop_ids already assigned to this line — shown as disabled */
  assignedStopIds: Set<string>
  isPending: boolean
}

export default function StopPickerModal({
  open,
  onClose,
  onSelect,
  assignedStopIds,
  isPending,
}: Props) {
  const [search, setSearch] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['stops-picker', search],
    queryFn: () =>
      stopsService.list({ search: search || undefined, is_active: true, limit: 50 }),
    enabled: open,
    placeholderData: (prev) => prev,
  })

  const stops = data?.items ?? []

  return (
    <Modal open={open} onClose={onClose} title="Durağı Seç" size="md">
      <div className="space-y-3">
        {/* Search */}
        <div className="relative">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="İsim veya kod ara…"
            className="input pl-9"
            autoFocus
          />
        </div>

        {/* List */}
        <div className="max-h-80 overflow-y-auto rounded-lg border border-gray-200">
          {isLoading ? (
            <div className="flex items-center justify-center py-10">
              <Spinner size="md" />
            </div>
          ) : stops.length === 0 ? (
            <p className="py-10 text-center text-sm text-gray-400">Durak bulunamadı</p>
          ) : (
            <ul className="divide-y divide-gray-100">
              {stops.map((stop) => {
                const already = assignedStopIds.has(stop.id)
                return (
                  <li key={stop.id}>
                    <button
                      type="button"
                      disabled={already || isPending}
                      onClick={() => onSelect(stop)}
                      className={clsx(
                        'flex w-full items-center gap-3 px-4 py-3 text-left transition-colors',
                        already
                          ? 'cursor-not-allowed bg-gray-50'
                          : 'hover:bg-brand-50 active:bg-brand-100',
                      )}
                    >
                      <div
                        className={clsx(
                          'flex h-8 w-8 shrink-0 items-center justify-center rounded-full',
                          already ? 'bg-emerald-100' : 'bg-gray-100',
                        )}
                      >
                        {already ? (
                          <CheckIcon className="h-4 w-4 text-emerald-600" />
                        ) : (
                          <MapPinIcon className="h-4 w-4 text-gray-400" />
                        )}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p
                          className={clsx(
                            'truncate text-sm font-medium',
                            already ? 'text-gray-400' : 'text-gray-900',
                          )}
                        >
                          {stop.name}
                        </p>
                        <p className="text-xs text-gray-400">
                          {stop.code ? `#${stop.code}` : 'Kod yok'}
                          {stop.is_terminal && (
                            <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
                              Terminal
                            </span>
                          )}
                        </p>
                      </div>
                      {already && (
                        <span className="shrink-0 text-xs text-emerald-600">Ekli</span>
                      )}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>

        <p className="text-xs text-gray-400">
          Zaten eklenmiş duraklar seçilemez. Sıra son pozisyona otomatik atanır.
        </p>
      </div>
    </Modal>
  )
}
