import { useQuery } from '@tanstack/react-query'
import {
  UsersIcon,
  RouteIcon,
  MapPinIcon,
  BusIcon,
  CalendarDaysIcon,
  MegaphoneIcon,
  ActivityIcon,
  SmartphoneIcon,
  RefreshCwIcon,
  CheckCircle2Icon,
} from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { tr } from 'date-fns/locale'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import { dashboardService } from '@/services/dashboard.service'
import StatCard from '@/components/ui/StatCard'
import QueryError from '@/components/ui/QueryError'
import { AnnouncementTypeBadge, PublishedBadge } from '@/components/ui/StatusBadge'
import PageHeader from '@/components/ui/PageHeader'
import {
  StatCardSkeleton,
  ListSectionSkeleton,
  ChartSkeleton,
  TableSkeleton,
} from '@/components/dashboard/SkeletonCard'
import toast from 'react-hot-toast'

// ── Constants ──────────────────────────────────────────────────────────────

const DIRECTION_LABELS: Record<string, string> = {
  forward: 'Gidiş',
  backward: 'Dönüş',
}

const DAY_TYPE_LABELS: Record<string, string> = {
  weekday: 'Hafta İçi',
  saturday: 'Cumartesi',
  sunday: 'Pazar',
  all: 'Her Gün',
}

const TRIP_STATUS_LABELS: Record<string, string> = {
  active: 'Aktif',
  completed: 'Tamamlandı',
  cancelled: 'İptal',
}

const TRIP_STATUS_BADGE: Record<string, string> = {
  active: 'badge-green',
  completed: 'badge-gray',
  cancelled: 'badge-red',
}

const BAR_COLORS = ['#2563eb', '#7c3aed', '#0891b2', '#16a34a', '#dc2626', '#ea580c']

// ── Shared chart tooltip style ─────────────────────────────────────────────

const TOOLTIP_STYLE = {
  fontSize: 12,
  borderRadius: 8,
  border: '1px solid #e5e7eb',
  boxShadow: '0 1px 4px rgba(0,0,0,.06)',
}

// ── Horizontal mini-stat bar (vehicles / users breakdown) ─────────────────

function MiniStatBar({
  label,
  value,
  total,
  color,
}: {
  label: string
  value: number
  total: number
  color: string
}) {
  const pct = total > 0 ? Math.round((value / total) * 100) : 0
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-gray-600">{label}</span>
        <span className="font-medium text-gray-800">
          {value.toLocaleString('tr-TR')}
          <span className="ml-1 text-gray-400">({pct}%)</span>
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-gray-100">
        <div
          className="h-full rounded-full transition-all"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
    </div>
  )
}

// ── Page ───────────────────────────────────────────────────────────────────

export default function DashboardPage() {
  const summary = useQuery({
    queryKey: ['dashboard', 'summary'],
    queryFn: dashboardService.getSummary,
    refetchInterval: 60_000,
  })

  const breakdown = useQuery({
    queryKey: ['dashboard', 'breakdown'],
    queryFn: dashboardService.getBreakdown,
    refetchInterval: 120_000,
  })

  const operations = useQuery({
    queryKey: ['dashboard', 'operations'],
    queryFn: dashboardService.getOperations,
    refetchInterval: 30_000,
  })

  const recent = useQuery({
    queryKey: ['dashboard', 'recent'],
    queryFn: dashboardService.getRecent,
    refetchInterval: 60_000,
  })

  const handleRefresh = async () => {
    try {
      await dashboardService.invalidateCache()
      await Promise.all([
        summary.refetch(),
        breakdown.refetch(),
        operations.refetch(),
        recent.refetch(),
      ])
      toast.success('Önbellek temizlendi ve veriler yenilendi')
    } catch {
      toast.error('Yenileme başarısız')
    }
  }

  const s  = summary.data
  const bd = breakdown.data
  const op = operations.data
  const rc = recent.data

  // Pre-process chart data with Turkish day labels
  const scheduleChartData = bd?.schedules_by_day_type.map((d) => ({
    ...d,
    label: DAY_TYPE_LABELS[d.day_type] ?? d.day_type,
  }))

  // Vehicles breakdown totals for mini-bars
  const vehicleTotal = bd?.vehicles_by_status.reduce((acc, v) => acc + v.count, 0) ?? 0
  const VEHICLE_COLORS: Record<string, string> = {
    Aktif: '#10b981',
    Pasif: '#9ca3af',
  }

  // Users by role totals for mini-bars
  const userTotal = bd?.users_by_role.reduce((acc, u) => acc + u.count, 0) ?? 0
  const USER_COLORS: Record<string, string> = {
    admin: '#8b5cf6',
    user: '#3b82f6',
    Admin: '#8b5cf6',
    Kullanıcı: '#3b82f6',
  }

  // Total ops alert count for badge
  const opsAlertCount =
    (op?.lines_with_no_active_vehicle.length ?? 0) +
    (op?.inactive_vehicles.length ?? 0) +
    (op?.draft_announcements.length ?? 0) +
    (op?.expired_announcements.length ?? 0)

  const isRefreshing =
    summary.isFetching ||
    breakdown.isFetching ||
    operations.isFetching ||
    recent.isFetching

  return (
    <div className="space-y-6">

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <PageHeader
        title="Gösterge Paneli"
        subtitle="Sistem genel durumu ve operasyonel özet"
        actions={
          <button
            onClick={handleRefresh}
            disabled={isRefreshing}
            className="btn-secondary btn-sm gap-1.5"
          >
            <RefreshCwIcon
              className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin' : ''}`}
            />
            Yenile
          </button>
        }
      />

      {/* ── KPI strip ──────────────────────────────────────────────────── */}
      {summary.isLoading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : summary.isError ? (
        <QueryError
          message="Özet veriler yüklenemedi"
          onRetry={() => summary.refetch()}
        />
      ) : s ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
          <StatCard
            title="Toplam Kullanıcı"
            value={s.total_users}
            sub={`${s.active_users} aktif`}
            icon={UsersIcon}
            iconBg="bg-blue-50"
            iconColor="text-blue-600"
          />
          <StatCard
            title="Aktif Hatlar"
            value={s.active_lines}
            sub={`${s.total_lines} toplam`}
            icon={RouteIcon}
            iconBg="bg-violet-50"
            iconColor="text-violet-600"
          />
          <StatCard
            title="Aktif Duraklar"
            value={s.active_stops}
            sub={`${s.total_stops} toplam`}
            icon={MapPinIcon}
            iconBg="bg-cyan-50"
            iconColor="text-cyan-600"
          />
          <StatCard
            title="Aktif Araçlar"
            value={s.active_vehicles}
            sub={`${s.total_vehicles} toplam`}
            icon={BusIcon}
            iconBg="bg-emerald-50"
            iconColor="text-emerald-600"
          />
          <StatCard
            title="Aktif Tarifeler"
            value={s.active_schedules}
            sub={`${s.total_schedules} toplam`}
            icon={CalendarDaysIcon}
            iconBg="bg-amber-50"
            iconColor="text-amber-600"
          />
          <StatCard
            title="Aktif Duyurular"
            value={s.active_announcements}
            sub={`${s.published_announcements} yayında`}
            icon={MegaphoneIcon}
            iconBg="bg-rose-50"
            iconColor="text-rose-600"
          />
          <StatCard
            title="Aktif Seferler"
            value={s.active_trips}
            sub="şu an devam ediyor"
            icon={ActivityIcon}
            iconBg="bg-orange-50"
            iconColor="text-orange-600"
          />
          <StatCard
            title="Push Token"
            value={s.total_push_tokens}
            sub="kayıtlı cihaz"
            icon={SmartphoneIcon}
            iconBg="bg-gray-100"
            iconColor="text-gray-600"
          />
        </div>
      ) : null}

      {/* ── Main grid ──────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">

        {/* Left column — charts + active trips table */}
        <div className="space-y-6 xl:col-span-2">

          {/* Charts */}
          {breakdown.isLoading ? (
            <>
              <ChartSkeleton />
              <ChartSkeleton height={160} />
            </>
          ) : breakdown.isError ? (
            <QueryError
              message="Grafik verileri yüklenemedi"
              onRetry={() => breakdown.refetch()}
            />
          ) : bd ? (
            <>
              {/* Lines by type */}
              <div className="card p-5">
                <h2 className="mb-4 text-sm font-semibold text-gray-700">
                  Hat Tiplerine Göre Dağılım
                </h2>
                <ResponsiveContainer width="100%" height={180}>
                  <BarChart
                    data={bd.lines_by_type}
                    barSize={32}
                    margin={{ top: 0, right: 8, left: -20, bottom: 0 }}
                  >
                    <XAxis dataKey="label" tick={{ fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 12 }} axisLine={false} tickLine={false} allowDecimals={false} />
                    <Tooltip
                      contentStyle={TOOLTIP_STYLE}
                      formatter={(value, name) => [value, name === 'total' ? 'Toplam' : 'Aktif']}
                    />
                    <Bar dataKey="total" name="Toplam" radius={[4, 4, 0, 0]} fill="#2563eb" opacity={0.25} />
                    <Bar dataKey="active" name="Aktif" radius={[4, 4, 0, 0]} fill="#2563eb" />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Schedules by day type */}
              {scheduleChartData && scheduleChartData.length > 0 && (
                <div className="card p-5">
                  <h2 className="mb-4 text-sm font-semibold text-gray-700">
                    Gün Türlerine Göre Tarifeler
                  </h2>
                  <ResponsiveContainer width="100%" height={180}>
                    <BarChart
                      data={scheduleChartData}
                      barSize={32}
                      margin={{ top: 0, right: 8, left: -20, bottom: 0 }}
                    >
                      <XAxis dataKey="label" tick={{ fontSize: 12 }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 12 }} axisLine={false} tickLine={false} allowDecimals={false} />
                      <Tooltip
                        contentStyle={TOOLTIP_STYLE}
                        formatter={(value, name) => [value, name === 'total' ? 'Toplam' : 'Aktif']}
                      />
                      <Bar dataKey="total" name="Toplam" radius={[4, 4, 0, 0]} fill="#7c3aed" opacity={0.25} />
                      <Bar dataKey="active" name="Aktif" radius={[4, 4, 0, 0]} fill="#7c3aed" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}

              {/* Announcements by type */}
              {bd.announcements_by_type.length > 0 && (
                <div className="card p-5">
                  <h2 className="mb-4 text-sm font-semibold text-gray-700">
                    Duyuru Türleri
                  </h2>
                  <ResponsiveContainer width="100%" height={160}>
                    <BarChart
                      data={bd.announcements_by_type}
                      barSize={28}
                      margin={{ top: 0, right: 8, left: -20, bottom: 0 }}
                    >
                      <XAxis dataKey="label" tick={{ fontSize: 12 }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 12 }} axisLine={false} tickLine={false} allowDecimals={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                        {bd.announcements_by_type.map((_, i) => (
                          <Cell key={i} fill={BAR_COLORS[i % BAR_COLORS.length]} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}

              {/* Vehicles & Users mini breakdowns */}
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
                {/* Vehicles by status */}
                {bd.vehicles_by_status.length > 0 && (
                  <div className="card p-5">
                    <h2 className="mb-4 text-sm font-semibold text-gray-700">
                      Araç Durum Dağılımı
                    </h2>
                    <div className="space-y-3">
                      {bd.vehicles_by_status.map((v) => (
                        <MiniStatBar
                          key={v.label}
                          label={v.label}
                          value={v.count}
                          total={vehicleTotal}
                          color={VEHICLE_COLORS[v.label] ?? '#6b7280'}
                        />
                      ))}
                    </div>
                    <p className="mt-3 text-right text-xs text-gray-400">
                      Toplam {vehicleTotal} araç
                    </p>
                  </div>
                )}

                {/* Users by role */}
                {bd.users_by_role.length > 0 && (
                  <div className="card p-5">
                    <h2 className="mb-4 text-sm font-semibold text-gray-700">
                      Kullanıcı Rol Dağılımı
                    </h2>
                    <div className="space-y-3">
                      {bd.users_by_role.map((u) => (
                        <MiniStatBar
                          key={u.label}
                          label={u.label === 'admin' ? 'Yönetici' : u.label === 'user' ? 'Standart' : u.label}
                          value={u.count}
                          total={userTotal}
                          color={USER_COLORS[u.label] ?? '#6b7280'}
                        />
                      ))}
                    </div>
                    <p className="mt-3 text-right text-xs text-gray-400">
                      Toplam {userTotal} kullanıcı
                    </p>
                  </div>
                )}

                {/* Announcement status breakdown */}
                {bd.announcements_by_status && (
                  <div className="card p-5">
                    <h2 className="mb-4 text-sm font-semibold text-gray-700">
                      Duyuru Durumu
                    </h2>
                    <div className="flex flex-wrap gap-2">
                      <span className="badge-green">
                        {bd.announcements_by_status.published} yayında
                      </span>
                      <span className="badge-yellow">
                        {bd.announcements_by_status.draft} taslak
                      </span>
                      <span className="badge-gray">
                        {bd.announcements_by_status.expired} süresi dolmuş
                      </span>
                    </div>
                  </div>
                )}
              </div>
            </>
          ) : null}

          {/* Active trips table */}
          {operations.isLoading ? (
            <TableSkeleton rows={4} cols={4} />
          ) : operations.isError ? (
            <QueryError
              message="Operasyonel veriler yüklenemedi"
              onRetry={() => operations.refetch()}
            />
          ) : op ? (
            <div className="card">
              <div className="flex items-center justify-between border-b border-gray-100 px-5 py-4">
                <h2 className="text-sm font-semibold text-gray-700">
                  Aktif Seferler
                  {op.active_trips.length > 0 && (
                    <span className="ml-2 rounded-full bg-brand-100 px-2 py-0.5 text-xs font-medium text-brand-700">
                      {op.active_trips.length}
                    </span>
                  )}
                </h2>
              </div>
              {op.active_trips.length === 0 ? (
                <p className="py-8 text-center text-sm text-gray-400">
                  Şu an aktif sefer bulunmuyor
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-gray-50">
                      <tr>
                        {['Araç', 'Hat', 'Yön', 'Başlangıç'].map((h) => (
                          <th
                            key={h}
                            className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-gray-500"
                          >
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                      {op.active_trips.map((trip) => (
                        <tr key={trip.trip_id} className="hover:bg-gray-50">
                          <td className="px-4 py-3 font-mono font-medium text-gray-900">
                            {trip.vehicle_plate}
                          </td>
                          <td className="px-4 py-3 text-gray-600">
                            <span className="font-medium text-gray-800">{trip.line_code}</span>
                            {trip.line_name && (
                              <span className="ml-1.5 text-gray-400">{trip.line_name}</span>
                            )}
                          </td>
                          <td className="px-4 py-3 text-gray-500">
                            {DIRECTION_LABELS[trip.direction] ?? trip.direction}
                          </td>
                          <td className="px-4 py-3 text-gray-400">
                            {formatDistanceToNow(new Date(trip.started_at), {
                              addSuffix: true,
                              locale: tr,
                            })}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : null}
        </div>

        {/* Right column — alerts + recent activity */}
        <div className="space-y-6">

          {/* Operational alerts */}
          {operations.isLoading ? (
            <ListSectionSkeleton rows={3} />
          ) : operations.isError ? null : op ? (
            opsAlertCount === 0 ? (
              /* All clear */
              <div className="card flex items-center gap-3 border-emerald-200 bg-emerald-50 p-5">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-100">
                  <CheckCircle2Icon className="h-5 w-5 text-emerald-600" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-emerald-800">Sistem Normal</p>
                  <p className="text-xs text-emerald-600">
                    Tüm hatlar, araçlar ve duyurular normal durumda
                  </p>
                </div>
              </div>
            ) : (
              <div className="card p-5">
                <h2 className="mb-3 text-sm font-semibold text-gray-700">
                  Operasyonel Uyarılar
                  <span className="ml-2 rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700">
                    {opsAlertCount}
                  </span>
                </h2>
                <div className="space-y-2">
                  {op.lines_with_no_active_vehicle.map((line) => (
                    <div
                      key={line.id}
                      className="flex items-start gap-2 rounded-lg bg-yellow-50 p-2.5 text-xs text-yellow-800"
                    >
                      <span className="mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full bg-yellow-500" />
                      <span>
                        Hat <strong>{line.code}</strong> — aktif araç yok
                      </span>
                    </div>
                  ))}
                  {op.inactive_vehicles.slice(0, 5).map((v) => (
                    <div
                      key={v.id}
                      className="flex items-start gap-2 rounded-lg bg-orange-50 p-2.5 text-xs text-orange-800"
                    >
                      <span className="mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full bg-orange-400" />
                      <span>
                        <strong>{v.plate}</strong> pasif
                        {v.model ? ` (${v.model})` : ''}
                      </span>
                    </div>
                  ))}
                  {op.draft_announcements.map((a) => (
                    <div
                      key={a.id}
                      className="flex items-start gap-2 rounded-lg bg-blue-50 p-2.5 text-xs text-blue-800"
                    >
                      <span className="mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-400" />
                      <span className="truncate">Taslak: {a.title}</span>
                    </div>
                  ))}
                  {op.expired_announcements.slice(0, 5).map((a) => (
                    <div
                      key={a.id}
                      className="flex items-start gap-2 rounded-lg bg-gray-50 p-2.5 text-xs text-gray-600"
                    >
                      <span className="mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full bg-gray-400" />
                      <span className="truncate">Süresi doldu: {a.title}</span>
                    </div>
                  ))}
                </div>
              </div>
            )
          ) : null}

          {/* Recent activity — all in one loading gate */}
          {recent.isLoading ? (
            <>
              <ListSectionSkeleton rows={4} />
              <ListSectionSkeleton rows={4} />
            </>
          ) : recent.isError ? (
            <QueryError
              message="Son aktivite yüklenemedi"
              onRetry={() => recent.refetch()}
            />
          ) : rc ? (
            <>
              {/* Recent trips */}
              {rc.trips.length > 0 && (
                <div className="card p-5">
                  <h2 className="mb-3 text-sm font-semibold text-gray-700">Son Seferler</h2>
                  <ul className="space-y-2.5">
                    {rc.trips.slice(0, 5).map((t) => (
                      <li key={t.trip_id} className="flex items-center justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm text-gray-800">
                            <span className="font-mono font-medium">{t.vehicle_plate}</span>
                            <span className="mx-1 text-gray-300">·</span>
                            <span className="text-gray-500">Hat {t.line_code}</span>
                          </p>
                          <p className="text-xs text-gray-400">
                            {DIRECTION_LABELS[t.direction] ?? t.direction}
                            {' · '}
                            {formatDistanceToNow(new Date(t.started_at), {
                              addSuffix: true,
                              locale: tr,
                            })}
                          </p>
                        </div>
                        <span className={TRIP_STATUS_BADGE[t.status] ?? 'badge-gray'}>
                          {TRIP_STATUS_LABELS[t.status] ?? t.status}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Recent lines */}
              {rc.lines.length > 0 && (
                <div className="card p-5">
                  <h2 className="mb-3 text-sm font-semibold text-gray-700">
                    Son Güncellenen Hatlar
                  </h2>
                  <ul className="space-y-2">
                    {rc.lines.slice(0, 6).map((line) => (
                      <li key={line.id} className="flex items-center justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm text-gray-800">Hat {line.code}</p>
                          <p className="truncate text-xs text-gray-400">{line.name}</p>
                        </div>
                        <span className={line.is_active ? 'badge-green' : 'badge-gray'}>
                          {line.is_active ? 'Aktif' : 'Pasif'}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Recent announcements */}
              {rc.announcements.length > 0 && (
                <div className="card p-5">
                  <h2 className="mb-3 text-sm font-semibold text-gray-700">Son Duyurular</h2>
                  <ul className="space-y-3">
                    {rc.announcements.slice(0, 5).map((a) => (
                      <li key={a.id} className="flex items-start gap-2">
                        <AnnouncementTypeBadge type={a.type} />
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-xs font-medium text-gray-800">{a.title}</p>
                          <p className="text-xs text-gray-400">
                            {formatDistanceToNow(new Date(a.created_at), {
                              addSuffix: true,
                              locale: tr,
                            })}
                          </p>
                        </div>
                        <PublishedBadge published={a.is_published} />
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Recent users */}
              {rc.users.length > 0 && (
                <div className="card p-5">
                  <h2 className="mb-3 text-sm font-semibold text-gray-700">
                    Son Kayıt Olan Kullanıcılar
                  </h2>
                  <ul className="space-y-2">
                    {rc.users.slice(0, 5).map((u) => (
                      <li key={u.id} className="flex items-center gap-2">
                        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gray-100 text-xs font-medium text-gray-600">
                          {(u.full_name ?? 'U')[0].toUpperCase()}
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm text-gray-800">
                            {u.full_name ?? '—'}
                          </p>
                          <p className="text-xs text-gray-400">
                            {formatDistanceToNow(new Date(u.created_at), {
                              addSuffix: true,
                              locale: tr,
                            })}
                          </p>
                        </div>
                        <span className={u.role === 'admin' ? 'badge-purple' : 'badge-gray'}>
                          {u.role === 'admin' ? 'Yönetici' : 'Kullanıcı'}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Empty right column fallback */}
              {rc.trips.length === 0 &&
                rc.lines.length === 0 &&
                rc.announcements.length === 0 &&
                rc.users.length === 0 && (
                  <div className="card p-6 text-center text-sm text-gray-400">
                    Henüz son aktivite yok
                  </div>
                )}
            </>
          ) : null}
        </div>
      </div>
    </div>
  )
}
