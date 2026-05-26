import { NavLink } from 'react-router-dom'
import { clsx } from 'clsx'
import {
  LayoutDashboardIcon,
  RouteIcon,
  MapPinIcon,
  CalendarDaysIcon,
  BusIcon,
  SmartphoneIcon,
  ActivityIcon,
  NavigationIcon,
  MegaphoneIcon,
  BellIcon,
  MailIcon,
  UsersIcon,
  SettingsIcon,
  ServerIcon,
  XIcon,
} from 'lucide-react'

interface NavItem {
  to: string
  icon: typeof LayoutDashboardIcon
  label: string
  group?: string
}

const NAV_ITEMS: NavItem[] = [
  { to: '/dashboard', icon: LayoutDashboardIcon, label: 'Gösterge Paneli' },
  { to: '/lines',     icon: RouteIcon,           label: 'Hatlar',        group: 'Toplu Taşıma' },
  { to: '/stops',     icon: MapPinIcon,           label: 'Duraklar',      group: 'Toplu Taşıma' },
  { to: '/schedules', icon: CalendarDaysIcon,     label: 'Tarifeler',     group: 'Toplu Taşıma' },
  { to: '/vehicles',  icon: BusIcon,              label: 'Araçlar',       group: 'Toplu Taşıma' },
  { to: '/devices',   icon: SmartphoneIcon,       label: 'Cihazlar',      group: 'Toplu Taşıma' },
  { to: '/live-tracking', icon: ActivityIcon,     label: 'Canlı Takip',   group: 'Toplu Taşıma' },
  { to: '/driver-mode',   icon: NavigationIcon,   label: 'Sürücü Modu',   group: 'Toplu Taşıma' },
  { to: '/announcements',      icon: MegaphoneIcon, label: 'Duyurular',         group: 'İçerik' },
  { to: '/notifications',      icon: MailIcon,      label: 'Bildirimler',       group: 'İçerik' },
  { to: '/push-notifications', icon: BellIcon,      label: 'Push Bildirimleri', group: 'İçerik' },
  { to: '/users',          icon: UsersIcon,    label: 'Kullanıcılar',         group: 'Yönetim' },
  { to: '/settings',       icon: SettingsIcon, label: 'Ayarlar',              group: 'Yönetim' },
  { to: '/settings/smtp',  icon: ServerIcon,   label: 'Mail Sunucu Ayarları', group: 'Yönetim' },
]

interface Props {
  open: boolean
  onClose: () => void
}

export default function Sidebar({ open, onClose }: Props) {
  // Group nav items into ordered sections. Items without a `group` land in
  // an initial "(no heading)" bucket, so the Dashboard row renders above the
  // first titled section without a label above it.
  const groups: { label: string | null; items: NavItem[] }[] = []
  for (const item of NAV_ITEMS) {
    const g = item.group ?? null
    const tail = groups[groups.length - 1]
    if (tail && tail.label === g) {
      tail.items.push(item)
    } else {
      groups.push({ label: g, items: [item] })
    }
  }

  const sidebarContent = (
    <div className="flex h-full flex-col bg-lake-gradient text-white">
      {/* Logo */}
      <div className="flex h-16 items-center gap-3 border-b border-white/10 px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/15 ring-1 ring-white/25">
          <BusIcon className="h-4 w-4 text-white" />
        </div>
        <div className="min-w-0">
          <p className="truncate font-display text-base font-bold text-white">
            BitlisCepte
          </p>
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/55">
            Yönetim Paneli
          </p>
        </div>
        {/* Mobile close */}
        <button
          onClick={onClose}
          className="ml-auto rounded-md p-1 text-white/70 hover:text-white lg:hidden"
          aria-label="Menüyü kapat"
        >
          <XIcon className="h-5 w-5" />
        </button>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto px-3 py-5 space-y-6">
        {groups.map(({ label, items }) => (
          <div key={label ?? '_root'}>
            {label && (
              <p className="mb-2 px-2 text-[10px] font-bold uppercase tracking-[0.16em] text-white/45">
                {label}
              </p>
            )}
            <ul className="space-y-1">
              {items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    onClick={onClose}
                    className={({ isActive }) =>
                      clsx(
                        'group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-all',
                        isActive
                          ? 'bg-white/15 text-white shadow-[inset_0_0_0_1px_rgba(255,255,255,0.14)]'
                          : 'text-white/75 hover:bg-white/10 hover:text-white',
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <span className="absolute left-0 top-1/2 h-6 w-1 -translate-x-1 -translate-y-1/2 rounded-r-full bg-accent-400" />
                        )}
                        <item.icon className="h-[18px] w-[18px] shrink-0" />
                        {item.label}
                      </>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>

      {/* Footer */}
      <div className="border-t border-white/10 px-5 py-4 text-[11px] text-white/55">
        <p className="font-semibold tracking-wide text-white/70">
          BitlisCepte · Admin
        </p>
        <p>© {new Date().getFullYear()} Bitlis Belediyesi</p>
      </div>
    </div>
  )

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:shadow-medium">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {open && (
        <>
          <div
            className="fixed inset-0 z-40 bg-ink/50 backdrop-blur-sm lg:hidden"
            onClick={onClose}
            aria-hidden="true"
          />
          <aside className="fixed inset-y-0 left-0 z-50 w-64 shadow-medium lg:hidden">
            {sidebarContent}
          </aside>
        </>
      )}
    </>
  )
}
