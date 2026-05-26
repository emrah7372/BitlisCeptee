import axios from 'axios'

// Health/status endpoints live at the backend root, not under /api/v1.
// In dev, Vite proxies /status → http://localhost:8000/status.
// In production, configure the reverse proxy accordingly.
const ROOT_URL = ''

export interface SystemStatus {
  status: 'ok' | 'degraded'
  version: string
  environment: string
  dependencies: {
    postgres: { status: 'ok' | 'error'; detail?: string }
    redis: { status: 'ok' | 'error'; detail?: string }
  }
  counts: {
    active_lines: number
    active_stops: number
    active_vehicles: number
    active_announcements: number
  }
}

export const healthService = {
  getStatus: () =>
    axios
      .get<SystemStatus>(`${ROOT_URL}/status`, { timeout: 5_000 })
      .then((r) => r.data),
}
