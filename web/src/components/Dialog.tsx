/**
 * The dialog of docs/design-system.md § 5.1: one decision over a dimmed page.
 *
 * A title, the body, then the actions at the end, with "Cancel" a ghost button. A click on the dimmed page closes it.
 */
import type { FormEvent, ReactNode } from 'react'

import { useLanguage } from '../i18n/language'
import { Icon } from './Icon'

/** A dialog over the dimmed page: its heading with a close button, its body, then its actions. */
export function Dialog({ heading, onClose, onSubmit, children }: {
  heading: string
  onClose: () => void
  onSubmit?: (e: FormEvent) => void
  children: ReactNode
}) {
  const { t } = useLanguage()
  return (
    <div className="modal-back open" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal" role="dialog" aria-label={heading} onSubmit={onSubmit ?? ((e) => e.preventDefault())}>
        <div className="modal-head">
          <h3>{heading}</h3>
          <button type="button" className="icon-btn" aria-label={t('common.close')} onClick={onClose}><Icon name="ti-x" /></button>
        </div>
        {children}
      </form>
    </div>
  )
}
