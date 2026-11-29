/**
 * The tool's tooltip, drawn with the tokens.
 *
 * The browser's own (`title=`) looks out of place and is not used (styleGuard.test.ts). It shows after a short pause on
 * hover, above what it explains (below when there is no room). With `ifCut`, it shows only when the text inside is
 * actually cut (a clamped table cell), so a short text that fits never pops a copy of itself. It is a help on top:
 * whatever it says is also reachable another way (the label of an icon button, the page the row opens).
 */
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

/** The pause before the tooltip shows, in milliseconds. */
const DELAY_MS = 350
const HALF_WIDTH = 180  // half the tooltip's widest size, to keep it inside the window

/** Return whether a text box hides part of its text. */
function isCut(el: HTMLElement): boolean {
  const box = el.querySelector<HTMLElement>('.clamp') ?? el
  return box.scrollHeight > box.clientHeight + 1 || box.scrollWidth > box.clientWidth + 1
}

/**
 * Wrap an element with the tooltip that explains it.
 *
 * @param text - the tooltip text, or a node when a word of it is drawn apart (a check type's name in its colour); with
 *   nothing there is no tooltip.
 * @param ifCut - show only when the wrapped text is cut.
 * @param block - make the wrapper a block.
 */
export function Hint({ text, children, ifCut, block }: { text: ReactNode; children: ReactNode; ifCut?: boolean; block?: boolean }) {
  const anchor = useRef<HTMLSpanElement>(null)
  const timer = useRef<number | undefined>(undefined)
  const [at, setAt] = useState<{ x: number; y: number; below: boolean } | null>(null)
  useEffect(() => () => window.clearTimeout(timer.current), [])

  /** Place the tooltip by the wrapped element, after the pause. */
  const show = () => {
    if (!text) return
    timer.current = window.setTimeout(() => {
      const el = anchor.current
      if (!el || (ifCut && !isCut(el))) return
      const r = el.getBoundingClientRect()
      const below = r.top < 90
      const x = Math.min(Math.max(r.left + r.width / 2, HALF_WIDTH), window.innerWidth - HALF_WIDTH)
      setAt({ x, y: below ? r.bottom + 8 : r.top - 8, below })
    }, DELAY_MS)
  }
  const hide = () => {
    window.clearTimeout(timer.current)
    setAt(null)
  }

  return (
    <>
      <span ref={anchor} className={`hint-anchor ${block ? 'block' : ''}`} onMouseEnter={show} onMouseLeave={hide} onMouseDown={hide}>
        {children}
      </span>
      {at && createPortal(
        <div className={`tooltip ${at.below ? 'below' : ''}`} role="tooltip" aria-hidden
          style={{ '--x': `${at.x}px`, '--y': `${at.y}px` } as CSSProperties}>{text}</div>,
        document.body,
      )}
    </>
  )
}
