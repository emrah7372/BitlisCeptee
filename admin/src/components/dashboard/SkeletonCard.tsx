import { clsx } from 'clsx'

// ── Stat card skeleton ─────────────────────────────────────────────────────

export function StatCardSkeleton({ className }: { className?: string }) {
  return (
    <div className={clsx('card p-5 animate-pulse', className)}>
      <div className="flex items-start justify-between">
        <div className="flex-1 space-y-2.5">
          <div className="h-3 w-28 rounded bg-gray-200" />
          <div className="h-7 w-14 rounded bg-gray-200" />
          <div className="h-2.5 w-20 rounded bg-gray-100" />
        </div>
        <div className="ml-4 h-11 w-11 shrink-0 rounded-xl bg-gray-100" />
      </div>
    </div>
  )
}

// ── List section skeleton (recent activity cards) ──────────────────────────

export function ListSectionSkeleton({
  rows = 4,
  className,
}: {
  rows?: number
  className?: string
}) {
  return (
    <div className={clsx('card p-5 animate-pulse space-y-4', className)}>
      <div className="h-4 w-36 rounded bg-gray-200" />
      <div className="space-y-3">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="flex items-center gap-3">
            <div className="h-7 w-7 shrink-0 rounded-full bg-gray-100" />
            <div className="flex-1 space-y-1.5">
              <div
                className="h-3 rounded bg-gray-100"
                style={{ width: `${58 + (i % 3) * 14}%` }}
              />
              <div className="h-2.5 w-1/3 rounded bg-gray-100" />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Bar chart skeleton ─────────────────────────────────────────────────────

export function ChartSkeleton({
  height = 180,
  className,
}: {
  height?: number
  className?: string
}) {
  return (
    <div className={clsx('card p-5 animate-pulse', className)}>
      <div className="mb-4 h-4 w-44 rounded bg-gray-200" />
      <div className="flex items-end gap-3" style={{ height }}>
        {[55, 80, 45, 100, 65, 90, 40].map((h, i) => (
          <div
            key={i}
            className="flex-1 rounded-t bg-gray-100"
            style={{ height: `${(h / 100) * height}px` }}
          />
        ))}
      </div>
    </div>
  )
}

// ── Table skeleton ─────────────────────────────────────────────────────────

export function TableSkeleton({
  rows = 4,
  cols = 4,
  className,
}: {
  rows?: number
  cols?: number
  className?: string
}) {
  return (
    <div className={clsx('card animate-pulse overflow-hidden', className)}>
      <div className="flex items-center justify-between border-b border-gray-100 px-5 py-4">
        <div className="h-4 w-28 rounded bg-gray-200" />
      </div>
      <div className="divide-y divide-gray-100">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="flex gap-4 px-4 py-3">
            {Array.from({ length: cols }).map((_, j) => (
              <div
                key={j}
                className="h-4 rounded bg-gray-100"
                style={{ flex: j === 0 ? '0 0 80px' : 1 }}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}
