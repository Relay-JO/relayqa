/**
 * The "⋯" menu of an open check (docs/design-system.md § 9.3): edit the check, and a foot note with who created
 * it, its version and its last edit. "Edit the check" opens it in the library, editing; disabling is the library's
 * alone (08f).
 */
import { useCallback, useRef, useState } from 'react'

import { useLanguage } from '../../../i18n/language'
import { fmtDateTime } from '../../../lib/format'
import type { CheckDetail } from '../../../lib/types'
import { useDismiss } from '../../../lib/useDismiss'
import { Icon } from '../../../components/Icon'

/**
 * Draw the menu of a check.
 *
 * @param onEdit - opens the check in the library, editing, with the way back to this page.
 */
export function CheckMenu({ check, onEdit }: { check: CheckDetail; onEdit: () => void }) {
  const { t, lang } = useLanguage()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  const v = check.current

  /** Run an item's act and close the menu. */
  const choose = (act: () => void) => () => { close(); act() }

  return (
    <span className="place-more" ref={box}>
      <button type="button" className="icon-btn" aria-label={t('open.more')} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name="ti-dots" />
      </button>
      {open && (
        <div className="place-menu" role="menu">
          <button type="button" role="menuitem" onClick={choose(onEdit)}>
            <Icon name="ti-edit" />{t('check.editCheck')}
          </button>
          <hr />
          <div className="foot-note">
            <Icon name="ti-calendar-plus" /> {t('meta.created', { at: fmtDateTime(check.created.at, lang), by: check.created.by })}<br />
            <Icon name="ti-versions" /> {t('check.version', { version: v.version })} · {check.versions.length === 1 ? t('check.neverEdited') : t('check.editedAt', { at: fmtDateTime(v.created.at, lang) })}
          </div>
        </div>
      )}
    </span>
  )
}
