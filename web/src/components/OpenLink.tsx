/**
 * A link into an open check or ticket, carrying where it stands so the way back returns here (docs/design-system.md
 * § 5.3).
 *
 * Every link into a check or a ticket is one. The state is made when the link is followed, so the page's scroll is the
 * one it has then; a link opened in a new tab carries none, and the way back falls to the page's default origin.
 */
import type { MouseEvent } from 'react'
import { Link, useLocation, useNavigate, type LinkProps } from 'react-router-dom'

import { openFrom, type OpenState, type Origin } from '../lib/wayBack'

/** What a link into an open item takes: where it leads, and `useHere`'s getter of where it stands. */
export interface OpenLinkProps extends Omit<LinkProps, 'state'> {
  /** The getter `useHere` returns for the page the link stands on. */
  here: () => Origin
  /** The link moves between items of the kind already open (check to check): the stack stays. */
  sameKind?: boolean
  /** Runs when the link is followed, before it navigates (a round to enter first); it navigates only on `true`. */
  before?: () => Promise<boolean>
}

/** Draw a link into an open item. */
export function OpenLink({ to, here, sameKind = false, before, onClick, children, ...rest }: OpenLinkProps) {
  const navigate = useNavigate()
  const current = useLocation().state as Partial<OpenState> | null
  const follow = (e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e)
    // a click with a key held, or not the main button, is the browser's own: a new tab or window, with no state
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    const state = openFrom(here(), current, sameKind)
    if (before) void before().then((go) => go && navigate(to, { state }))
    else navigate(to, { state })
  }
  return <Link to={to} onClick={follow} {...rest}>{children}</Link>
}
