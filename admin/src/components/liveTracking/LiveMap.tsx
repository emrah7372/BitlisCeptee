import { useEffect, useMemo, useRef } from 'react'
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { vehicleHealth, vehicleIcon } from './markerIcons'
import type { DeviceResponse } from '@/types'

// Bitlis city center — fallback when no devices have ever pinged.
const FALLBACK_CENTER: [number, number] = [38.4006, 42.108]
const FALLBACK_ZOOM = 12

// ---------------------------------------------------------------------------
// FitBounds — pans/zooms the map whenever the rendered marker set changes.
// ---------------------------------------------------------------------------

function FitBounds({ points, focusId }: { points: { id: string; lat: number; lng: number }[]; focusId: string | null }) {
  const map = useMap()
  // Track whether we've already fit-once; we want fit-on-load and fit-when-
  // the-user-clicks-a-row, but not fit-on-every-poll (it would cancel the
  // operator panning around the map).
  const lastFitKey = useRef<string>('')

  useEffect(() => {
    if (focusId) {
      const target = points.find((p) => p.id === focusId)
      if (target) {
        map.flyTo([target.lat, target.lng], 16, { duration: 0.6 })
        lastFitKey.current = `focus:${focusId}`
      }
      return
    }

    // Initial-load fit only — once we've zoomed in we leave the operator alone.
    if (lastFitKey.current.startsWith('initial')) return
    if (points.length === 0) return

    if (points.length === 1) {
      map.setView([points[0].lat, points[0].lng], 14)
    } else {
      const bounds = L.latLngBounds(points.map((p) => [p.lat, p.lng]))
      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 })
    }
    lastFitKey.current = `initial:${points.length}`
  }, [map, points, focusId])

  return null
}

// ---------------------------------------------------------------------------
// LiveMap
// ---------------------------------------------------------------------------

interface Props {
  devices: DeviceResponse[]
  focusedDeviceId: string | null
  onMarkerClick?: (deviceId: string) => void
}

export default function LiveMap({ devices, focusedDeviceId, onMarkerClick }: Props) {
  // Only devices that have actually broadcast at least once and have a
  // valid lat/lng. The rest stay in the side list as "no feed yet".
  const points = useMemo(
    () =>
      devices
        .filter((d) => d.last_latitude != null && d.last_longitude != null)
        .map((d) => ({
          id: d.id,
          lat: d.last_latitude as number,
          lng: d.last_longitude as number,
          device: d,
        })),
    [devices],
  )

  return (
    <MapContainer
      center={FALLBACK_CENTER}
      zoom={FALLBACK_ZOOM}
      scrollWheelZoom
      className="h-full w-full rounded-lg overflow-hidden"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      <FitBounds
        points={points.map((p) => ({ id: p.id, lat: p.lat, lng: p.lng }))}
        focusId={focusedDeviceId}
      />

      {points.map(({ id, lat, lng, device }) => {
        const health = vehicleHealth(device.last_seen_at)
        const label =
          device.vehicle?.code ??
          device.vehicle?.plate?.split(' ').pop() ??
          '?'
        return (
          <Marker
            key={id}
            position={[lat, lng]}
            icon={vehicleIcon(health, label)}
            eventHandlers={{
              click: () => onMarkerClick?.(id),
            }}
          >
            <Popup>
              <div className="space-y-1 text-xs">
                <p className="font-semibold text-gray-900">{device.name}</p>
                {device.vehicle ? (
                  <p className="text-gray-600">
                    Araç:{' '}
                    <span className="font-mono">
                      {device.vehicle.code ? `${device.vehicle.code} · ` : ''}
                      {device.vehicle.plate}
                    </span>
                  </p>
                ) : (
                  <p className="text-gray-400">Eşsiz</p>
                )}
                {device.last_seen_at && (
                  <p className="text-gray-500">
                    Son sinyal:{' '}
                    {new Date(device.last_seen_at).toLocaleTimeString('tr-TR')}
                  </p>
                )}
                <p className="text-gray-400">
                  {lat.toFixed(5)}, {lng.toFixed(5)}
                </p>
              </div>
            </Popup>
          </Marker>
        )
      })}
    </MapContainer>
  )
}
