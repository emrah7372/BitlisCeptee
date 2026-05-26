import { api } from '@/lib/api'

export type NotificationType = 'system' | 'alert' | 'promo' | 'announcement'
export type NotificationChannel = 'inapp' | 'email'

export interface AdminNotificationItem {
  id: string
  user_id: string
  user_email: string | null
  user_full_name: string | null
  title: string
  body: string
  type: string
  channel: string
  is_read: boolean
  read_at: string | null
  created_at: string
  source_type: string | null
  source_id: string | null
}

export interface AdminNotificationListResponse {
  items: AdminNotificationItem[]
  total: number
  skip: number
  limit: number
}

export interface AdminNotificationListParams {
  type?: NotificationType
  channel?: NotificationChannel
  is_read?: boolean
  user_search?: string
  skip?: number
  limit?: number
}

export interface AdminNotificationSend {
  title: string
  body: string
  type?: NotificationType
  channels?: NotificationChannel[]
  target_user_ids?: string[]
  target_line_ids?: string[]
  only_active_users?: boolean
  respect_user_settings?: boolean
  source_type?: string
  source_id?: string
}

export interface AdminNotificationSendResult {
  delivered: number
  recipients: number
  email_sent: number
  email_failed: number
}

export interface UserSearchResult {
  id: string
  email: string
  full_name: string | null
}

export const notificationsService = {
  list: (params?: AdminNotificationListParams) =>
    api
      .get<AdminNotificationListResponse>('/admin/notifications', { params })
      .then((r) => r.data),

  send: (data: AdminNotificationSend) =>
    api
      .post<AdminNotificationSendResult>('/admin/notifications', data)
      .then((r) => r.data),

  searchUsers: (q: string, limit = 20) =>
    api
      .get<UserSearchResult[]>('/admin/users/search', { params: { q, limit } })
      .then((r) => r.data),

  adminDelete: (id: string) =>
    api.delete(`/admin/notifications/${id}`),
}
