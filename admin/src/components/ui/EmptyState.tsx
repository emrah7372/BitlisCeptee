import type { LucideIcon } from 'lucide-react'
import { InboxIcon } from 'lucide-react'

interface Props {
  title?: string
  description?: string
  icon?: LucideIcon
  action?: React.ReactNode
}

export default function EmptyState({
  title = 'Veri bulunamadı',
  description,
  icon: Icon = InboxIcon,
  action,
}: Props) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-gray-100">
        <Icon className="h-6 w-6 text-gray-400" />
      </div>
      <p className="text-sm font-medium text-gray-900">{title}</p>
      {description && <p className="mt-1 text-sm text-gray-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
