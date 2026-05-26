import { Component, type ReactNode } from 'react'

interface Props {
  children: ReactNode
}

interface State {
  error: Error | null
  info: string | null
}

/**
 * App-level safety net. Without this, any render-time exception produced
 * a fully blank page because React 18 unmounts the whole tree on an
 * unhandled error. Here we show a friendly recovery card with the error
 * message and a reload button — good enough for admin and much easier to
 * diagnose than a white screen.
 */
export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null, info: null }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { error }
  }

  componentDidCatch(error: Error, info: { componentStack?: string | null }) {
    // Keep console.error — we want the full stack in the devtools.
    // eslint-disable-next-line no-console
    console.error('Admin ErrorBoundary caught:', error, info)
    this.setState({ info: info.componentStack ?? null })
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-[#F5EDE0] p-6">
          <div className="w-full max-w-md rounded-2xl border border-[#E5DCCB] bg-white p-8 shadow-[0_10px_40px_-12px_rgba(26,35,50,0.18)]">
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-[#F5D9D9] text-[#B84A4A]">
              <svg
                viewBox="0 0 24 24"
                className="h-6 w-6"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M12 9v4" />
                <path d="M12 17h.01" />
                <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
              </svg>
            </div>
            <h1 className="mb-1 text-lg font-bold text-[#1A2332]">
              Bir şeyler ters gitti
            </h1>
            <p className="mb-4 text-sm leading-relaxed text-[#5E6A7A]">
              Panel yüklenirken beklenmeyen bir hata oluştu. Sayfayı
              yenileyebilir ya da çıkış yapıp tekrar giriş yapabilirsin.
            </p>
            <details
              open
              className="mb-5 max-h-60 overflow-auto rounded-lg bg-[#F5EDE0] px-3 py-2 text-xs text-[#5E6A7A]"
            >
              <summary className="cursor-pointer font-semibold">
                Hata ayrıntısı
              </summary>
              <pre className="mt-2 whitespace-pre-wrap break-words font-mono text-[11px] text-[#B84A4A]">
                {this.state.error.name}: {this.state.error.message}
                {this.state.error.stack ? `\n\n${this.state.error.stack}` : ''}
                {this.state.info ? `\n\nComponent stack:${this.state.info}` : ''}
              </pre>
            </details>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => window.location.reload()}
                className="flex-1 rounded-lg bg-[#1F6F73] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-[#0F4E52]"
              >
                Sayfayı Yenile
              </button>
              <button
                type="button"
                onClick={() => {
                  localStorage.removeItem('access_token')
                  localStorage.removeItem('refresh_token')
                  window.location.href = '/login'
                }}
                className="flex-1 rounded-lg border border-[#E5DCCB] bg-white px-4 py-2.5 text-sm font-semibold text-[#1A2332] transition-colors hover:bg-[#F5EDE0]"
              >
                Çıkış Yap
              </button>
            </div>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
