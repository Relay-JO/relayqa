/**
 * One event on a timeline that folds: its dot, its head and its body.
 *
 * It opens folded, the body cut to one short muted line under the dot. A click anywhere on the row (but on a link
 * inside it) unfolds the whole body and folds it again. The head is the button, so the keyboard and screen readers
 * reach it. Used by recent activity and by the versions of a check's text.
 */
import { useState, type MouseEvent, type ReactNode } from 'react'

import { Icon } from '../../../components/Icon'

/**
 * One event that folds.
 *
 * @param tone - the dot's tone class.
 */
export function FoldEvent({ tone, head, children }: { tone: string; head: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  /** Toggle the fold on a click of the row; a link inside the body keeps its own job. */
  const toggle = (e: MouseEvent) => {
    if ((e.target as HTMLElement).closest('a')) return
    setOpen(!open)
  }
  return (
    <div className={`ev foldable ${open ? 'open' : 'folded'}`} onClick={toggle}>
      <span className={`dot ${tone}`} />
      <button type="button" className="head ev-toggle" aria-expanded={open}>
        {head}
        <Icon name={open ? 'ti-chevron-up' : 'ti-chevron-down'} className="ev-chev" />
      </button>
      <div className="body">{children}</div>
    </div>
  )
}
