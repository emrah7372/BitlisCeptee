import { create } from 'zustand'

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface ConfirmOptions {
  title: string
  message?: string
  confirmLabel?: string
  cancelLabel?: string
  /** Renders the confirm button as btn-danger (red) */
  danger?: boolean
}

interface ConfirmState {
  open: boolean
  options: ConfirmOptions | null
  _resolve: ((confirmed: boolean) => void) | null

  /** Show the dialog and await the user's choice */
  show: (options: ConfirmOptions) => Promise<boolean>
  _confirm: () => void
  _cancel: () => void
}

// ---------------------------------------------------------------------------
// Store
// ---------------------------------------------------------------------------

export const useConfirmStore = create<ConfirmState>((set, get) => ({
  open: false,
  options: null,
  _resolve: null,

  show: (options) =>
    new Promise((resolve) => {
      set({ open: true, options, _resolve: resolve })
    }),

  _confirm: () => {
    get()._resolve?.(true)
    set({ open: false, options: null, _resolve: null })
  },

  _cancel: () => {
    get()._resolve?.(false)
    set({ open: false, options: null, _resolve: null })
  },
}))
