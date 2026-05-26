import type { LucideIcon } from 'lucide-react'
import { clsx } from 'clsx'

interface Props {
  title: string
  icon?: LucideIcon
  children: React.ReactNode
  actions?: React.ReactNode
  className?: string
}

/**
 * Shared section card used across Settings, and other structured pages.
 * Renders a white card with a title/icon header and optional action slot.
 */
export default function SectionCard({
  title,
  icon: Icon,
  children,
  actions,
  className,
}: Props) {
  return (
    <div className={clsx('card p-6', className)}>
      <div className="mb-5 flex items-center justify-between border-b border-gray-100 pb-4">
        <div className="flex items-center gap-2">
          {Icon && <Icon className="h-4 w-4 text-gray-400" />}
          <h2 className="text-sm font-semibold text-gray-700">{title}</h2>
        </div>
        {actions && <div className="flex items-center gap-2">{actions}</div>}
      </div>
      {children}
    </div>
  )
}
