import { useConfirmStore } from '@/store/confirmStore'
import Modal from './Modal'

/**
 * Global confirm dialog — mount once inside AdminLayout.
 * Usage from any component:
 *   const showConfirm = useConfirmStore((s) => s.show)
 *   const ok = await showConfirm({ title: '...', danger: true })
 *   if (ok) doAction()
 */
export default function ConfirmDialog() {
  const { open, options, _confirm, _cancel } = useConfirmStore()

  if (!options) return null

  return (
    <Modal
      open={open}
      onClose={_cancel}
      title={options.title}
      size="sm"
      footer={
        <>
          <button type="button" onClick={_cancel} className="btn-secondary">
            {options.cancelLabel ?? 'İptal'}
          </button>
          <button
            type="button"
            onClick={_confirm}
            className={options.danger ? 'btn-danger' : 'btn-primary'}
            autoFocus
          >
            {options.confirmLabel ?? 'Onayla'}
          </button>
        </>
      }
    >
      {options.message && (
        <p className="whitespace-pre-line text-sm text-gray-600">
          {options.message}
        </p>
      )}
    </Modal>
  )
}
