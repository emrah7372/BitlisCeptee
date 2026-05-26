import { api } from '@/lib/api'
import type {
  AnnouncementCreate,
  AnnouncementResponse,
  AnnouncementUpdate,
  PaginatedResponse,
} from '@/types'

export interface AnnouncementsListParams {
  skip?: number
  limit?: number
  /** Filter by published state */
  is_published?: boolean | null
  /** true = published & not expired | false = draft or expired */
  is_active?: boolean | null
  /** Filter to announcements targeting this line (or global) */
  line_id?: string | null
}

export const announcementsService = {
  list: (params: AnnouncementsListParams = {}) =>
    api
      .get<PaginatedResponse<AnnouncementResponse>>('/admin/announcements', { params })
      .then((r) => r.data),

  getById: (id: string) =>
    api.get<AnnouncementResponse>(`/admin/announcements/${id}`).then((r) => r.data),

  create: (data: AnnouncementCreate) =>
    api.post<AnnouncementResponse>('/admin/announcements', data).then((r) => r.data),

  update: (id: string, data: AnnouncementUpdate) =>
    api.put<AnnouncementResponse>(`/admin/announcements/${id}`, data).then((r) => r.data),

  publish: (id: string) =>
    api.patch<AnnouncementResponse>(`/admin/announcements/${id}/publish`).then((r) => r.data),

  unpublish: (id: string) =>
    api.patch<AnnouncementResponse>(`/admin/announcements/${id}/unpublish`).then((r) => r.data),

  delete: (id: string) => api.delete(`/admin/announcements/${id}`),

  /**
   * Upload a cover image from the operator's device.
   *
   * Returns the server-relative URL (e.g. "/media/announcements/<rnd>.png")
   * which the caller should persist into `AnnouncementCreate.image_url` /
   * `AnnouncementUpdate.image_url`. We deliberately do NOT prepend the
   * API origin — keeping it relative means the value stays portable
   * across environments (localhost dev, staging domain, prod domain).
   */
  uploadCoverImage: async (file: File): Promise<string> => {
    const body = new FormData()
    body.append('file', file)
    const r = await api.post<{
      url: string
      filename: string
      size: number
      content_type: string
    }>('/admin/uploads/announcement-image', body, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return r.data.url
  },
}
