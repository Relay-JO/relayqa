/**
 * The "⋯" menu of an open ticket (docs/design-system.md § 9.3): export the ticket as a Markdown file, and open a child
 * ticket of it.
 */
import { useCallback, useRef, useState } from 'react'

import { useLanguage } from '../../../i18n/language'
import { useDismiss } from '../../../lib/useDismiss'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'

/**
 * Draw the menu.
 *
 * @param onExport - downloads the ticket.
 * @param onChild - opens the dialog of a child ticket with this ticket as its origin.
 */
export function TicketMenu({ onExport, onChild }: { onExport: () => void; onChild: () => void }) {
  const { t } = useLanguage()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)

  /** Run an item's act and close the menu. */
  const choose = (act: () => void) => () => { close(); act() }

  return (
    <span className="place-more" ref={box}>
      <button type="button" className="icon-btn" aria-label={t('open.more')} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name="ti-dots" />
      </button>
      {open && (
        <div className="place-menu" role="menu">
          <Hint block text={t('ticket.exportHint')}>
            <button type="button" role="menuitem" onClick={choose(onExport)}><Icon name="ti-file-download" />{t('ticket.export')}</button>
          </Hint>
          <button type="button" role="menuitem" onClick={choose(onChild)}><Icon name="ti-git-branch" />{t('ticket.openChild')}</button>
        </div>
      )}
    </span>
  )
}
