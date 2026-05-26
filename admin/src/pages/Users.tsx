import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  SearchIcon,
  ShieldIcon,
  ShieldOffIcon,
  PowerIcon,
  UserIcon,
  UsersIcon,
} from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'
import { tr } from 'date-fns/locale'
import toast from 'react-hot-toast'
import { usersService } from '@/services/users.service'
import { useConfirmStore } from '@/store/confirmStore'
import { getApiError } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import type { AdminUserResponse, UserRole } from '@/types'
import PageHeader from '@/components/ui/PageHeader'
import Table, { type Column } from '@/components/ui/Table'
import Pagination from '@/components/ui/Pagination'
import StatusBadge from '@/components/ui/StatusBadge'
import EmptyState from '@/components/ui/EmptyState'
import QueryError from '@/components/ui/QueryError'
import { TableSkeleton } from '@/components/dashboard/SkeletonCard'
import UserDetailModal from '@/components/users/UserDetailModal'

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const LIMIT = 25

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function RoleBadge({ role }: { role: UserRole }) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold',
        role === 'admin'
          ? 'bg-purple-100 text-purple-700'
          : 'bg-gray-100 text-gray-600',
      )}
    >
      {role === 'admin' ? (
        <ShieldIcon className="h-3 w-3" />
      ) : (
        <UserIcon className="h-3 w-3" />
      )}
      {role === 'admin' ? 'Admin' : 'Kullanıcı'}
    </span>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function UsersPage() {
  const qc = useQueryClient()
  const currentUser = useAuthStore((s) => s.user)

  // ── Filter / pagination state ─────────────────────────────────────────────
  const [skip,         setSkip]         = useState(0)
  const [search,       setSearch]       = useState('')
  const [roleFilter,   setRoleFilter]   = useState<'' | UserRole>('')
  const [activeFilter, setActiveFilter] = useState('')

  // ── Modal state ───────────────────────────────────────────────────────────
  const [detailUser, setDetailUser] = useState<AdminUserResponse | null>(null)

  // ── Queries ───────────────────────────────────────────────────────────────
  const listParams = {
    skip,
    limit:     LIMIT,
    search:    search       || undefined,
    role:      roleFilter   || undefined,
    is_active: activeFilter === '' ? undefined : activeFilter === 'true',
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['users', listParams],
    queryFn:  () => usersService.list(listParams),
    placeholderData: (prev) => prev,
  })

  // ── Mutations ─────────────────────────────────────────────────────────────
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
    },
    onError: (e) => toast.error(getApiError(e)),
  })

  // ── Role change handler (with confirmation for promotion) ─────────────────
  const handleRoleChange = async (user: AdminUserResponse) => {
    const isSelf = user.id === currentUser?.id
    if (isSelf) {
      toast.error('Kendi rolünüzü değiştiremezsiniz')
      return
    }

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

  // ── Status toggle handler ─────────────────────────────────────────────────
  const handleStatusToggle = (user: AdminUserResponse) => {
    const isSelf = user.id === currentUser?.id
    if (isSelf) {
      toast.error('Kendi hesabınızı pasif yapamazsınız')
      return
    }
    statusMutation.mutate({ id: user.id, active: !user.is_active })
  }

  const hasActiveFilters = search || roleFilter || activeFilter

  // ── Table columns ─────────────────────────────────────────────────────────
  const columns: Column<AdminUserResponse>[] = [
    {
      key: 'name',
      header: 'Kullanıcı',
      render: (r) => {
        const isSelf = r.id === currentUser?.id
        return (
          <div className="flex items-center gap-3">
            {/* Avatar */}
            <div
              className={clsx(
                'flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white',
                r.role === 'admin' ? 'bg-purple-500' : 'bg-brand-400',
              )}
            >
              {(r.full_name ?? r.email ?? '?')[0].toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <p className="truncate text-sm font-medium text-gray-900">
                  {r.full_name ?? '—'}
                </p>
                {isSelf && (
                  <span className="rounded bg-brand-100 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700">
                    Sen
                  </span>
                )}
              </div>
              <p className="truncate text-xs text-gray-400">{r.email ?? '—'}</p>
            </div>
          </div>
        )
      },
    },
    {
      key: 'role',
      header: 'Rol',
      render: (r) => <RoleBadge role={r.role} />,
    },
    {
      key: 'status',
      header: 'Durum',
      render: (r) => <StatusBadge active={r.is_active} />,
    },
    {
      key: 'created_at',
      header: 'Kayıt Tarihi',
      render: (r) => (
        <span className="text-xs text-gray-400">
          {formatDistanceToNow(new Date(r.created_at), {
            addSuffix: true,
            locale: tr,
          })}
        </span>
      ),
    },
    {
      key: 'actions',
      header: '',
      headerClassName: 'text-right',
      className: 'text-right',
      render: (r) => {
        const isSelf = r.id === currentUser?.id
        const anyMutating = roleMutation.isPending || statusMutation.isPending
        return (
          <div className="flex items-center justify-end gap-1">
            {/* Role toggle */}
            <button
              onClick={(e) => { e.stopPropagation(); handleRoleChange(r) }}
              disabled={anyMutating || isSelf}
              title={
                isSelf
                  ? 'Kendi rolünüzü değiştiremezsiniz'
                  : r.role === 'admin'
                  ? 'Admin yetkisini kaldır'
                  : 'Admin yap'
              }
              className={clsx(
                'btn-ghost btn-sm rounded p-1.5 transition-colors',
                isSelf && 'cursor-not-allowed opacity-30',
              )}
            >
              {r.role === 'admin' ? (
                <ShieldOffIcon className="h-4 w-4 text-purple-500" />
              ) : (
                <ShieldIcon className="h-4 w-4 text-gray-300 hover:text-purple-400" />
              )}
            </button>

            {/* Status toggle */}
            <button
              onClick={(e) => { e.stopPropagation(); handleStatusToggle(r) }}
              disabled={anyMutating || isSelf}
              title={
                isSelf
                  ? 'Kendi hesabınızı pasif yapamazsınız'
                  : r.is_active
                  ? 'Pasif yap'
                  : 'Aktif yap'
              }
              className={clsx(
                'btn-ghost btn-sm rounded p-1.5',
                isSelf && 'cursor-not-allowed opacity-30',
              )}
            >
              <PowerIcon
                className={`h-4 w-4 ${r.is_active ? 'text-emerald-500' : 'text-gray-300'}`}
              />
            </button>
          </div>
        )
      },
    },
  ]

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div>
      <PageHeader
        title="Kullanıcılar"
        subtitle={data ? `${data.total} kullanıcı` : 'Kayıtlı uygulama kullanıcıları'}
      />

      {/* ── Filters ─────────────────────────────────────────────────────── */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        {/* Search */}
        <div className="relative min-w-[220px] max-w-xs flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setSkip(0) }}
            placeholder="İsim veya e-posta ara…"
            className="input pl-9"
          />
        </div>

        {/* Role filter */}
        <select
          value={roleFilter}
          onChange={(e) => { setRoleFilter(e.target.value as '' | UserRole); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm roller</option>
          <option value="admin">Admin</option>
          <option value="user">Kullanıcı</option>
        </select>

        {/* Active filter */}
        <select
          value={activeFilter}
          onChange={(e) => { setActiveFilter(e.target.value); setSkip(0) }}
          className="input w-auto"
        >
          <option value="">Tüm durumlar</option>
          <option value="true">Aktif</option>
          <option value="false">Pasif</option>
        </select>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={() => { setSearch(''); setRoleFilter(''); setActiveFilter(''); setSkip(0) }}
            className="text-sm text-gray-400 underline hover:text-gray-700"
          >
            Filtreleri temizle
          </button>
        )}
      </div>

      {/* ── Info banner ──────────────────────────────────────────────────── */}
      <div className="mb-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        <ShieldIcon className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          Admin rolü yönetimini dikkatli kullanın. Admin kullanıcılar tüm yönetim paneline
          erişebilir ve kritik işlemler yapabilir.
        </span>
      </div>

      {/* ── Table ───────────────────────────────────────────────────────── */}
      {isError ? (
        <QueryError
          message="Kullanıcı listesi yüklenemedi"
          onRetry={() => refetch()}
        />
      ) : isLoading && !data ? (
        <TableSkeleton rows={8} cols={5} />
      ) : (
        <div className="card overflow-hidden">
          {data?.total === 0 ? (
            <EmptyState
              icon={UsersIcon}
              title={hasActiveFilters ? 'Filtrelere uygun kullanıcı yok' : 'Kullanıcı bulunamadı'}
              description={
                hasActiveFilters
                  ? 'Farklı filtreler deneyin.'
                  : 'Kullanıcılar uygulamayı indirip kayıt olduğunda burada görünür.'
              }
            />
          ) : (
            <>
              <Table
                columns={columns}
                data={data?.items ?? []}
                keyExtractor={(r) => r.id}
                loading={isLoading}
                onRowClick={(r) => setDetailUser(r)}
                emptyMessage="Kullanıcı bulunamadı"
                rowClassName={(r) =>
                  r.id === currentUser?.id ? 'bg-brand-50/40' : ''
                }
              />
              {data && (
                <Pagination
                  skip={skip}
                  limit={LIMIT}
                  total={data.total}
                  onPageChange={setSkip}
                />
              )}
            </>
          )}
        </div>
      )}
      {/* ── Detail modal ────────────────────────────────────────────────── */}
      {detailUser && (
        <UserDetailModal
          key={detailUser.id}
          open={!!detailUser}
          onClose={() => setDetailUser(null)}
          user={detailUser}
        />
      )}
    </div>
  )
}
