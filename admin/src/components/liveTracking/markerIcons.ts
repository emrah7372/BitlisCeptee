import L from 'leaflet'

// Leaflet's default icon URLs are relative to the bundled CSS, which webpack
// rewrites at build but Vite leaves alone. Without this shim every marker
// renders as a broken-image placeholder. We point them at the default
// raster sprites shipped inside the leaflet package.
import iconRetinaUrl from 'leaflet/dist/images/marker-icon-2x.png'
import iconUrl       from 'leaflet/dist/images/marker-icon.png'
import shadowUrl     from 'leaflet/dist/images/marker-shadow.png'

L.Icon.Default.mergeOptions({
  iconRetinaUrl,
  iconUrl,
  shadowUrl,
})

// ---------------------------------------------------------------------------
// Vehicle pin — color-coded by feed staleness
// ---------------------------------------------------------------------------
//
// We avoid PNGs here so the colour can flip live without re-hitting the
// network. Each pin is a small inline SVG inside a divIcon, which Leaflet
// will treat as a regular marker for click/popup purposes.

export type VehicleFeedHealth = 'fresh' | 'stale' | 'dead'

const COLORS: Record<VehicleFeedHealth, { fill: string; ring: string }> = {
  fresh: { fill: '#10b981', ring: '#065f46' }, // emerald
  stale: { fill: '#f59e0b', ring: '#92400e' }, // amber
  dead:  { fill: '#ef4444', ring: '#7f1d1d' }, // red
}

export function vehicleHealth(lastSeenIso: string | null): VehicleFeedHealth {
  if (!lastSeenIso) return 'dead'
  const ageMin = (Date.now() - new Date(lastSeenIso).getTime()) / 60000
  if (ageMin < 2)  return 'fresh'
  if (ageMin < 15) return 'stale'
  return 'dead'
}

export function vehicleIcon(health: VehicleFeedHealth, label: string): L.DivIcon {
  const { fill, ring } = COLORS[health]
  // SVG is small and inlined — caching is by Leaflet across markers with
  // the same options object, but we don't try to memo aggressively here
  // because re-keying on health is exactly the visual we want.
  const html = `
    <div class="vt-pin" data-health="${health}">
      <svg width="34" height="44" viewBox="0 0 34 44" xmlns="http://www.w3.org/2000/svg">
        <path d="M17 43 C 17 33, 33 26, 33 16 A 16 16 0 1 0 1 16 C 1 26, 17 33, 17 43 Z"
              fill="${fill}" stroke="${ring}" stroke-width="1.5"/>
        <circle cx="17" cy="16" r="9" fill="white"/>
      </svg>
      <span class="vt-pin__label">${label}</span>
    </div>
  `
  return L.divIcon({
    html,
    className: 'vt-pin-wrap',
    iconSize:    [34, 44],
    iconAnchor:  [17, 43],
    popupAnchor: [0, -38],
  })
}
