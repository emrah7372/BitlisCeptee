import { api } from '@/lib/api'
import type {
  PaginatedResponse,
  PushSendResult,
  PushTokenResponse,
  PushTokenStats,
  SendPushRequest,
} from '@/types'

export interface PushTokensListParams {
  skip?: number
  limit?: number
  platform?: string
}

export const pushService = {
  /** Aggregate token count by platform */
  getStats: () =>
    api.get<PushTokenStats>('/admin/push-tokens/stats').then((r) => r.data),

  /** Paginated raw token list (for device management) */
  listTokens: (params: PushTokensListParams = {}) =>
    api
      .get<PaginatedResponse<PushTokenResponse>>('/admin/push-tokens', { params })
      .then((r) => r.data),

  /** Send a push notification (broadcast or line-targeted) */
  send: (data: SendPushRequest) =>
    api.post<PushSendResult>('/admin/push/send', data).then((r) => r.data),
}
