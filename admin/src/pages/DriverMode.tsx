import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { NavigationIcon, SquareIcon, WifiIcon, WifiOffIcon, MapPinIcon, GaugeIcon, SendIcon } from 'lucide-react'
import { clsx } from 'clsx'
import { api } from '@/lib/api'
import { vehiclesService } from '@/services/vehicles.service'
import type { VehicleResponse } from '@/types'
import PageHeader from '@/components/ui/PageHeader'

interface GpsState {
  lat: number
  lng: number
  speed: number | null
  heading: number | null
  accuracy: number
}

interface SendLog {
  time: string
  ok: boolean
  msg: string
}

export default function DriverModePage() {
  const [selectedId, setSelectedId] = useState<string>('')
  const [tracking, setTracking] = useState(false)
  const [gps, setGps] = useState<GpsState | null>(null)
  const [gpsError, setGpsError] = useState<string | null>(null)
  const [sendCount, setSendCount] = useState(0)
  const [lastLog, setLastLog] = useState<SendLog | null>(null)
  const [permDenied, setPermDenied] = useState(false)

  const watchIdRef = useRef<number | null>(null)
  const workerRef = useRef<Worker | null>(null)
  const selectedIdRef = useRef(selectedId)
  selectedIdRef.current = selectedId

  const { data: vehiclesData, isLoading } = useQuery({
    queryKey: ['vehicles-driver'],
    queryFn: () => vehiclesService.list({ limit: 100 }),
  })
  const vehicles: VehicleResponse[] = vehiclesData?.items ?? []

  async function sendLocation(pos: GeolocationPosition) {
    const id = selectedIdRef.current
    if (!id) return
    const { latitude, longitude, speed, heading } = pos.coords
    const body: Record<string, unknown> = { latitude, longitude }
    if (speed != null && speed >= 0) body.speed_kmh = Math.round(speed * 3.6)
    if (heading != null && heading >= 0) body.heading = Math.round(heading) % 360
    const now = new Date().toLocaleTimeString('tr-TR')
    try {
      await api.post(`/vehicles/${id}/location`, body)
      setSendCount((c) => c + 1)
      setLastLog({ time: now, ok: true, msg: `${latitude.toFixed(5)}, ${longitude.toFixed(5)}` })
    } catch {
      setLastLog({ time: now, ok: false, msg: 'Gönderim başarısız' })
    }
  }

  function sendCurrent() {
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude, speed, heading, accuracy } = pos.coords
        setGps({ lat: latitude, lng: longitude, speed, heading, accuracy })
        setGpsError(null)
        sendLocation(pos)
      },
      (err) => setGpsError(err.message),
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 1000 },
    )
  }

  function startWorker() {
    // Web Worker: arka sekmeye geçince browser'ın throttle etmesini engeller
    const code = `
      let t = null;
      self.onmessage = (e) => {
        if (e.data === 'start') { t = setInterval(() => self.postMessage('tick'), 3000); }
        if (e.data === 'stop')  { clearInterval(t); self.close(); }
      };
    `
    const blob = new Blob([code], { type: 'application/javascript' })
    const worker = new Worker(URL.createObjectURL(blob))
    worker.onmessage = () => sendCurrent()
    worker.postMessage('start')
    workerRef.current = worker
  }

  function startTracking() {
    if (!selectedId) return
    setPermDenied(false)
    setGpsError(null)
    setTracking(true)
    setSendCount(0)
    setLastLog(null)

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude, speed, heading, accuracy } = pos.coords
        setGps({ lat: latitude, lng: longitude, speed, heading, accuracy })
        sendLocation(pos)
        startWorker()
      },
      (err) => {
        if (err.code === 1) { setPermDenied(true) }
        else setGpsError(err.message)
        setTracking(false)
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    )
  }

  function stopTracking() {
    workerRef.current?.postMessage('stop')
    workerRef.current = null
    if (watchIdRef.current != null) navigator.geolocation.clearWatch(watchIdRef.current)
    watchIdRef.current = null
    setTracking(false)
  }

  useEffect(() => () => {
    workerRef.current?.postMessage('stop')
    if (watchIdRef.current != null) navigator.geolocation.clearWatch(watchIdRef.current)
  }, [])

  const selectedVehicle = vehicles.find((v) => v.id === selectedId)

  return (
    <div className="mx-auto max-w-lg space-y-6 py-2">
      <PageHeader
        title="Sürücü Modu"
        subtitle="Tarayıcı GPS'i kullanarak araç konumunu canlı gönder"
      />

      {/* Araç seç */}
      <div className="card p-5 space-y-3">
        <label className="block text-xs font-semibold uppercase tracking-wide text-gray-500">
          Araç Seç
        </label>
        {isLoading ? (
          <p className="text-sm text-gray-400">Araçlar yükleniyor…</p>
        ) : (
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            disabled={tracking}
            className="w-full rounded-lg border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-800 shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20 disabled:opacity-50"
          >
            <option value="">— Araç seçin —</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.code} · {v.plate} {v.is_active ? '' : '(pasif)'}
              </option>
            ))}
          </select>
        )}
        {selectedVehicle && (
          <p className="text-xs text-gray-500">
            Seçilen: <span className="font-mono font-medium text-gray-700">{selectedVehicle.code} — {selectedVehicle.plate}</span>
          </p>
        )}
      </div>

      {/* İzin uyarısı */}
      {permDenied && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-4 text-sm text-red-700 space-y-2">
          <p className="font-semibold">Konum izni verilmedi</p>
          <p>Chrome adres çubuğundaki 🔒 kilit ikonuna bas → <strong>Site ayarları</strong> → <strong>Konum → İzin ver</strong></p>
          <p className="text-xs opacity-75">Başka uygulamaların üste çıkan baloncukları varsa önce onları kapat, sonra tekrar dene.</p>
        </div>
      )}

      {/* Başlat / Durdur */}
      <button
        type="button"
        onClick={tracking ? stopTracking : startTracking}
        disabled={!selectedId && !tracking}
        className={clsx(
          'w-full flex items-center justify-center gap-2 rounded-xl px-4 py-4 text-base font-semibold shadow-sm transition-all',
          tracking
            ? 'bg-red-600 hover:bg-red-700 text-white'
            : 'bg-brand-600 hover:bg-brand-700 text-white disabled:opacity-40',
        )}
      >
        {tracking ? (
          <><SquareIcon className="h-5 w-5" /> Takibi Durdur</>
        ) : (
          <><NavigationIcon className="h-5 w-5" /> Takibi Başlat</>
        )}
      </button>

      {/* Canlı durum */}
      {tracking && (
        <div className="card p-5 space-y-4">
          {/* Bağlantı durumu */}
          <div className="flex items-center gap-2">
            <span className="relative flex h-2.5 w-2.5">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-500" />
            </span>
            <span className="text-sm font-medium text-emerald-700">Canlı — başka sekmeye geçsen de gönderiliyor</span>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <StatCard
              icon={MapPinIcon}
              label="Konum"
              value={gps ? `${gps.lat.toFixed(5)}, ${gps.lng.toFixed(5)}` : 'Alınıyor…'}
              sub={gps ? `±${gps.accuracy.toFixed(0)}m` : undefined}
            />
            <StatCard
              icon={GaugeIcon}
              label="Hız"
              value={gps?.speed != null ? `${(gps.speed * 3.6).toFixed(0)} km/s` : '—'}
            />
            <StatCard
              icon={SendIcon}
              label="Gönderilen"
              value={`${sendCount} konum`}
            />
            <StatCard
              icon={lastLog?.ok ? WifiIcon : WifiOffIcon}
              label="Son gönderim"
              value={lastLog?.time ?? '—'}
              ok={lastLog?.ok}
            />
          </div>

          {gpsError && (
            <p className="text-xs text-red-600 bg-red-50 rounded-md px-3 py-2">{gpsError}</p>
          )}
          {lastLog && !lastLog.ok && (
            <p className="text-xs text-amber-700 bg-amber-50 rounded-md px-3 py-2">{lastLog.msg}</p>
          )}
        </div>
      )}

      {/* Bilgi notu */}
      {!tracking && (
        <div className="rounded-lg bg-blue-50 border border-blue-200 p-4 text-sm text-blue-700 space-y-1">
          <p className="font-semibold">Nasıl çalışır?</p>
          <ul className="list-disc list-inside text-xs space-y-0.5">
            <li>Araç seç → Takibi Başlat → konum izni ver</li>
            <li>GPS her hareket ettiğinde anında backend'e gönderilir (~1-2 sn)</li>
            <li>Yolcular hat detay ekranında canlı konumu haritada görür</li>
            <li>Bu sekme açık olduğu sürece gönderim devam eder</li>
          </ul>
        </div>
      )}
    </div>
  )
}

function StatCard({
  icon: Icon,
  label,
  value,
  sub,
  ok,
}: {
  icon: typeof MapPinIcon
  label: string
  value: string
  sub?: string
  ok?: boolean
}) {
  return (
    <div className="rounded-lg border border-gray-100 bg-gray-50 px-3 py-2.5">
      <div className="flex items-center gap-1.5 text-gray-400 mb-1">
        <Icon className={clsx('h-3.5 w-3.5', ok === false ? 'text-red-400' : ok === true ? 'text-emerald-500' : '')} />
        <span className="text-[10px] font-semibold uppercase tracking-wide">{label}</span>
      </div>
      <p className="text-sm font-semibold text-gray-800 leading-tight">{value}</p>
      {sub && <p className="text-[10px] text-gray-400">{sub}</p>}
    </div>
  )
}
