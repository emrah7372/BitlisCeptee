import { clsx } from 'clsx'

interface Props {
  active: boolean
  labels?: { active: string; inactive: string }
  className?: string
}

export default function StatusBadge({
  active,
  labels = { active: 'Aktif', inactive: 'Pasif' },
  className,
}: Props) {
  return (
    <span className={clsx(active ? 'badge-green' : 'badge-gray', className)}>
      {active ? labels.active : labels.inactive}
    </span>
  )
}

export function AnnouncementTypeBadge({ type }: { type: string }) {
  const map: Record<string, string> = {
    disruption: 'badge-red',
    info:        'badge-blue',
    general:     'badge-gray',
  }
  const labels: Record<string, string> = {
    disruption: 'Aksama',
    info:        'Bilgi',
    general:     'Genel',
  }
  return <span className={clsx('badge', map[type] ?? 'badge-gray')}>{labels[type] ?? type}</span>
}

export function PublishedBadge({ published }: { published: boolean }) {
  return (
    <span className={published ? 'badge-green' : 'badge-yellow'}>
      {published ? 'Yayında' : 'Taslak'}
    </span>
  )
}
