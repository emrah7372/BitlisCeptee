import { api } from '@/lib/api'

export type EncryptionType = 'starttls' | 'ssl' | 'none'

export interface SmtpSettings {
  host: string
  port: number
  username: string
  has_password: boolean
  from_email: string
  from_name: string
  reply_to: string | null
  encryption: EncryptionType
  timeout: number
  is_configured: boolean
}

export interface SmtpSettingsUpdate {
  host: string
  port: number
  username: string
  password?: string | null
  from_email: string
  from_name: string
  reply_to?: string | null
  encryption: EncryptionType
  timeout: number
}

export interface SmtpTestConnectionRequest {
  host: string
  port: number
  username?: string
  password?: string | null
  encryption: EncryptionType
  timeout: number
  use_saved_password?: boolean
}

export interface SmtpTestEmailRequest {
  to_email: string
  to_name?: string
  subject?: string
}

export interface SmtpTestResult {
  success: boolean
  message: string
  latency_ms: number | null
  detail?: string | null
}

export const smtpService = {
  async getSettings(): Promise<SmtpSettings> {
    const { data } = await api.get<SmtpSettings>('/admin/smtp-settings')
    return data
  },

  async saveSettings(payload: SmtpSettingsUpdate): Promise<SmtpSettings> {
    const { data } = await api.put<SmtpSettings>('/admin/smtp-settings', payload)
    return data
  },

  async testConnection(req: SmtpTestConnectionRequest): Promise<SmtpTestResult> {
    const { data } = await api.post<SmtpTestResult>(
      '/admin/smtp-settings/test-connection',
      req,
    )
    return data
  },

  async sendTestEmail(req: SmtpTestEmailRequest): Promise<SmtpTestResult> {
    const { data } = await api.post<SmtpTestResult>(
      '/admin/smtp-settings/send-test-email',
      req,
    )
    return data
  },
}
