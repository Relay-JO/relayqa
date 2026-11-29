/**
 * A list in the library's frame (docs/design-system.md § 5.2): a frame with no fill, its head one 44px group line with
 * the list's name, what it holds and the list's own act at its end; the list under it is the tool's table with no head
 * row, or the list's empty state.
 */
import type { ReactNode } from 'react'

/** Draw a list's frame and its head. */
export function ListFrame({ heading, holds, act, children }: {
  heading: string
  holds?: string
  act?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="list-frame" aria-label={heading}>
      <div className="list-frame-head"><b>{heading}</b><span className="grow">{holds}</span>{act}</div>
      {children}
    </section>
  )
}
