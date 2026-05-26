import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ShieldIcon,
  ShieldOffIcon,
  PowerIcon,
  UserIcon,
  MailIcon,
  CalendarIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow, format } from 'date-fns'
import { tr } from 'date-fns/locale'
import toast from 'react-hot-toast'
import { usersService } from '@/services/users.service'
import { useConfirmStore } from '@/store/confirmStore'
import { getApiError } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import type { AdminUserResponse, UserRole } from '@/types'
import Modal from '@/components/ui/Modal'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function InfoRow({
  icon: Icon,
  label,
  children,
}: {
  icon: typeof UserIcon
  label: string
  children: React.ReactNode
}) {
  return (
    <div className="flex items-start gap-3 py-2.5 text-sm border-b border-gray-100 last:border-0">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-gray-400" />
      <div className="flex min-w-0 flex-1 items-center justify-between gap-2">
        <span className="text-gray-500">{label}</span>
        <span className="font-medium text-gray-900 text-right">{children}</span>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  open: boolean
  onClose: () => void
  user: AdminUserResponse
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function UserDetailModal({ open, onClose, user }: Props) {
  const qc = useQueryClient()
  const currentUser = useAuthStore((s) => s.user)
  const isSelf = user.id === currentUser?.id

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['users'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const roleMutation = useMutation({
    mutationFn: ({ id, role }: { id: string; role: UserRole }) =>
      usersService.setRole(id, role),
    onSuccess: (updated) => {
      toast.success(
        `${updated.full_name ?? updated.email ?? 'Kullanıcı'} artık ${
          updated.role === 'admin' ? 'admin' : 'standart kullanıcı'
        }`,
      )
      invalidate()
      onClose()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      usersService.setStatus(id, active),
    onSuccess: (updated) => {
      toast.success(
        `${updated.full_name ?? updated.email ?? 'Kullanıcı'} ${
          updated.is_active ? 'aktif' : 'pasif'
        } yapıldı`,
      )
      invalidate()
      onClose()
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  const handleRoleToggle = async () => {
    if (isSelf) { toast.error('Kendi rolünüzü değiştiremezsiniz'); return }
    const newRole: UserRole = user.role === 'admin' ? 'user' : 'admin'
    const ok = await useConfirmStore.getState().show(
      newRole === 'admin'
        ? {
            title: 'Admin Yetkisi Ver',
            message: `"${user.full_name ?? user.email}" kullanıcısına admin yetkisi verilsin mi? Bu kullanıcı tüm yönetim paneline erişebilecek.`,
            confirmLabel: 'Yetki Ver',
            danger: true,
          }
        : {
            title: 'Admin Yetkisini Kaldır',
            message: `"${user.full_name ?? user.email}" kullanıcısının admin yetkisi kaldırılsın mı?`,
            confirmLabel: 'Kaldır',
            danger: true,
          },
    )
    if (ok) roleMutation.mutate({ id: user.id, role: newRole })
  }

  const handleStatusToggle = async () => {
    if (isSelf) { toast.error('Kendi hesabınızı pasif yapamazsınız'); return }
    const ok = await useConfirmStore.getState().show({
      title: user.is_active ? 'Hesabı Pasif Yap' : 'Hesabı Aktif Yap',
      message: user.is_active
        ? `"${user.full_name ?? user.email}" kullanıcısı uygulamaya giriş yapamaz hale gelecek.`
        : `"${user.full_name ?? user.email}" kullanıcısı tekrar giriş yapabilecek.`,
      confirmLabel: user.is_active ? 'Pasif Yap' : 'Aktif Yap',
      danger: user.is_active,
    })
    if (ok) statusMutation.mutate({ id: user.id, active: !user.is_active })
  }

  const anyMutating = roleMutation.isPending || statusMutation.isPending

  return (
    <Modal open={open} onClose={onClose} title="Kullanıcı Detayı" size="sm">
      <div className="space-y-5">
        {/* Avatar + header */}
        <div className="flex items-center gap-4">
          <div
            className={clsx(
              'flex h-14 w-14 shrink-0 items-center justify-center rounded-full text-xl font-bold text-white',
              user.role === 'admin' ? 'bg-purple-500' : 'bg-brand-400',
            )}
          >
            {(user.full_name ?? user.email ?? '?')[0].toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="truncate text-base font-semibold text-gray-900">
              {user.full_name ?? '—'}
              {isSelf && (
                <span className="ml-2 rounded bg-brand-100 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700">
                  Sen
                </span>
              )}
            </p>
            <p className="truncate text-sm text-gray-500">{user.email ?? '—'}</p>
            <div className="mt-1 flex items-center gap-2">
              <span
                className={clsx(
                  'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold',
                  user.role === 'admin' ? 'bg-purple-100 text-purple-700' : 'bg-gray-100 text-gray-600',
                )}
              >
                <ShieldIcon className="h-3 w-3" />
                {user.role === 'admin' ? 'Admin' : 'Kullanıcı'}
              </span>
              <span className={user.is_active ? 'badge-green' : 'badge-gray'}>
                {user.is_active ? 'Aktif' : 'Pasif'}
              </span>
            </div>
          </div>
        </div>

        {/* Info rows */}
        <div className="rounded-xl border border-gray-200 px-4">
          <InfoRow icon={MailIcon} label="E-posta">
            {user.email ?? '—'}
          </InfoRow>
          <InfoRow icon={CalendarIcon} label="Kayıt Tarihi">
            <span title={format(new Date(user.created_at), 'dd.MM.yyyy HH:mm')}>
              {formatDistanceToNow(new Date(user.created_at), { addSuffix: true, locale: tr })}
            </span>
          </InfoRow>
          <InfoRow icon={CalendarIcon} label="Son Güncelleme">
            <span title={format(new Date(user.updated_at), 'dd.MM.yyyy HH:mm')}>
              {formatDistanceToNow(new Date(user.updated_at), { addSuffix: true, locale: tr })}
            </span>
          </InfoRow>
        </div>

        {/* Actions */}
        {!isSelf && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleRoleToggle}
              disabled={anyMutating}
              className={clsx(
                'btn-secondary flex-1 gap-2',
                user.role === 'admin' && 'text-purple-600 hover:text-purple-700',
              )}
            >
              {user.role === 'admin' ? (
                <ShieldOffIcon className="h-4 w-4" />
              ) : (
                <ShieldIcon className="h-4 w-4" />
              )}
              {user.role === 'admin' ? 'Yetkiyi Kaldır' : 'Admin Yap'}
            </button>

            <button
              type="button"
              onClick={handleStatusToggle}
              disabled={anyMutating}
              className={clsx(
                'btn-secondary flex-1 gap-2',
                user.is_active ? 'text-red-500 hover:text-red-600' : 'text-emerald-600 hover:text-emerald-700',
              )}
            >
              <PowerIcon className="h-4 w-4" />
              {user.is_active ? 'Pasif Yap' : 'Aktif Yap'}
            </button>
          </div>
        )}

        {isSelf && (
          <p className="text-center text-xs text-gray-400">
            Kendi hesabınızın rol veya durumunu bu ekrandan değiştiremezsiniz.
          </p>
        )}
      </div>
    </Modal>
  )
}
