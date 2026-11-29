/** Which way the last move between open items went, for the body's slide (docs/design-system.md § 5.3). */
import { useRef } from 'react'

/** Which way a move between open pages went: to the page's next, to its previous, or elsewhere. */
export type Direction = 'next' | 'previous' | 'none'

/** What an open page says of its neighbours: its own code, and the codes before and after it. */
interface Neighbours { code: string; prev_code?: string | null; next_code?: string | null }

/**
 * Return which way the last move between pages went: to the page's next, to its previous, or elsewhere.
 *
 * It remembers the page last drawn, so a move reads against the neighbours that page named last.
 */
export function useDirection(page: Neighbours | null): Direction {
  const last = useRef<{ page: Neighbours | null; direction: Direction }>({ page: null, direction: 'none' })
  const before = last.current.page
  if (page && before && page.code !== before.code) {
    last.current = { page, direction: page.code === before.next_code ? 'next' : page.code === before.prev_code ? 'previous' : 'none' }
  } else if (page && !before) last.current = { page, direction: 'none' }
  // the same page names a neighbour it learnt since (a move read on the click): the next move reads against it
  else if (page && before) last.current = { page, direction: last.current.direction }
  return last.current.direction
}
