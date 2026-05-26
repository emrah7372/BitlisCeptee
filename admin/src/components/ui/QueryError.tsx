import { AlertCircleIcon } from 'lucide-react'

interface Props {
  message?: string
  onRetry?: () => void
  className?: string
}

/**
 * Reusable inline error block for query failures.
 * Drop-in replacement for ad-hoc error divs in pages.
 */
export default function QueryError({
  message = 'Veri yüklenemedi',
  onRetry,
  className,
}: Props) {
  return (
    <div
      className={`flex items-center justify-between rounded-xl border border-red-200 bg-red-50 px-4 py-3 ${className ?? ''}`}
    >
      <div className="flex items-center gap-2 text-sm text-red-700">
        <AlertCircleIcon className="h-4 w-4 shrink-0" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="btn-secondary btn-sm ml-3 shrink-0"
        >
          Tekrar dene
        </button>
      )}
    </div>
  )
}
