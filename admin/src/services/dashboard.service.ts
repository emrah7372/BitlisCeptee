import { api } from '@/lib/api'
import type {
  DashboardBreakdown,
  DashboardOperations,
  DashboardRecentActivity,
  DashboardSummary,
} from '@/types'

export const dashboardService = {
  getSummary: () =>
    api.get<DashboardSummary>('/admin/dashboard/summary').then((r) => r.data),

  getBreakdown: () =>
    api.get<DashboardBreakdown>('/admin/dashboard/breakdown').then((r) => r.data),

  getOperations: () =>
    api.get<DashboardOperations>('/admin/dashboard/operations').then((r) => r.data),

  getRecent: () =>
    api.get<DashboardRecentActivity>('/admin/dashboard/recent').then((r) => r.data),

  invalidateCache: () =>
    api.post('/admin/dashboard/cache/invalidate'),
}
