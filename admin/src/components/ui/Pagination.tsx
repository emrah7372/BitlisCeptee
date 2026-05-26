import { ChevronLeftIcon, ChevronRightIcon } from 'lucide-react'

interface Props {
  skip: number
  limit: number
  total: number
  onPageChange: (newSkip: number) => void
}

export default function Pagination({ skip, limit, total, onPageChange }: Props) {
  const currentPage = Math.floor(skip / limit) + 1
  const totalPages  = Math.max(1, Math.ceil(total / limit))
  const from        = total === 0 ? 0 : skip + 1
  const to          = Math.min(skip + limit, total)

  return (
    <div className="flex items-center justify-between border-t border-gray-200 bg-white px-4 py-3 sm:px-6">
      <p className="text-sm text-gray-500">
        {total === 0 ? 'Sonuç yok' : `${from}–${to} / ${total} sonuç`}
      </p>

      <div className="flex items-center gap-1">
        <button
          onClick={() => onPageChange(Math.max(0, skip - limit))}
          disabled={currentPage === 1}
          className="btn-ghost btn-sm rounded p-1.5 disabled:opacity-40"
          aria-label="Önceki sayfa"
        >
          <ChevronLeftIcon className="h-4 w-4" />
        </button>

        <span className="px-3 text-sm text-gray-600">
          {currentPage} / {totalPages}
        </span>

        <button
          onClick={() => onPageChange(skip + limit)}
          disabled={currentPage >= totalPages}
          className="btn-ghost btn-sm rounded p-1.5 disabled:opacity-40"
          aria-label="Sonraki sayfa"
        >
          <ChevronRightIcon className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}
