/**
 * The tool's menu at the pointer (docs/design-system.md § 9.2): what can be done on a line, opened by a right
 * click, the context-menu key or Shift+F10, and by the "⋯" and "+" buttons under their own button.
 *
 * It is a shortcut beside the visible buttons, never the only way: every act does what a button of the page does. The
 * arrows walk it, Enter acts, Esc closes it alone and gives the focus back to what had it.
 */
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type MouseEvent, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

import { Icon } from './Icon'

/**
 * One act of a menu: its icon, its words and what it does. A rule between groups is the word `'rule'`.
 *
 * `tone` (a `t-…` class) colours the icon, and `count` stands at the act's end: the open ticket's statuses take both.
 * `aside` stands at the end in its place (the strip's map: a place's bar and its count), and `className` marks the act
 * (a section's line, the open place).
 */
export type MenuAct = {
  icon: string; label: string; onSelect: () => void; tone?: string; count?: number; aside?: ReactNode; className?: string
} | 'rule'

/** Where a menu opens: the pointer, and the element that gets the focus back when it closes. */
interface MenuAt { x: number; y: number; heading: string; acts: MenuAct[]; opener: HTMLElement | null }

/**
 * Draw a menu at a point of the window, kept inside it.
 *
 * @param x - the point's left edge; in a right-to-left window the menu's end edge stands there.
 * @param heading - the menu's name: the title of a right click's menu, only the accessible name of a button's.
 * @param plain - draw no title line: a button's menu is already named by its button.
 * @param opener - the element that had the focus, which gets it back when the menu closes.
 * @param className - a class the menu takes besides its own (the strip's map: wider, and scrolling past 70% of the window).
 * @param head - drawn over the acts, and given the focus as the menu opens (the strip's map: its search field).
 */
export function PopupMenu({ x, y, heading, plain, acts, opener, onClose, className, head }: {
  x: number
  y: number
  heading: string
  plain?: boolean
  acts: MenuAct[]
  opener: HTMLElement | null
  onClose: () => void
  className?: string
  head?: ReactNode
}) {
  const box = useRef<HTMLDivElement>(null)
  const [at, setAt] = useState({ left: x, top: y })

  // measured once drawn: kept inside the window, and the first act takes the focus
  useLayoutEffect(() => {
    const menu = box.current
    if (!menu) return
    const rtl = getComputedStyle(menu).direction === 'rtl'
    const { offsetWidth: w, offsetHeight: h } = menu
    const left = rtl ? x - w : x
    setAt({ left: Math.max(8, Math.min(left, window.innerWidth - w - 8)), top: Math.max(8, Math.min(y, window.innerHeight - h - 8)) })
    menu.querySelector<HTMLElement>('input, [role=menuitem]')?.focus({ preventScroll: true })
  }, [x, y])

  useEffect(() => {
    const close = () => onClose()
    /** The menu takes the keys first while it is open: Esc closes it alone, the arrows walk it. */
    const onKey = (e: globalThis.KeyboardEvent) => {
      const acts = [...(box.current?.querySelectorAll<HTMLElement>('[role=menuitem]') ?? [])]
      const index = acts.indexOf(document.activeElement as HTMLElement)
      if (e.key === 'Escape') {
        e.preventDefault()
        e.stopPropagation()
        close()
        opener?.focus?.()
      } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault()
        e.stopPropagation()
        // from outside the acts (the map's search field) ↓ takes the first, ↑ the last
        const from = index < 0 && e.key === 'ArrowUp' ? 0 : index
        acts[(from + (e.key === 'ArrowDown' ? 1 : acts.length - 1)) % acts.length]?.focus()
      } else if (e.key === 'Tab') close()
    }
    const onPointer = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) close() }
    // the page scrolled away from the menu closes it; a long menu's own scroll does not
    const onScroll = (e: Event) => { if (!box.current?.contains(e.target as Node)) close() }
    document.addEventListener('keydown', onKey, true)
    document.addEventListener('pointerdown', onPointer, true)
    window.addEventListener('scroll', onScroll, true)
    window.addEventListener('resize', close)
    return () => {
      document.removeEventListener('keydown', onKey, true)
      document.removeEventListener('pointerdown', onPointer, true)
      window.removeEventListener('scroll', onScroll, true)
      window.removeEventListener('resize', close)
    }
  }, [onClose, opener])

  return createPortal(
    <div ref={box} className={`ctx-menu ${className ?? ''}`} role="menu" aria-label={heading} style={{ '--left': `${at.left}px`, '--top': `${at.top}px` } as CSSProperties}>
      {!plain && <h3>{heading}</h3>}
      {head}
      {acts.map((act, i) => act === 'rule'
        ? <hr key={`rule-${i}`} />
        : (
          <button key={`${i}-${act.label}`} type="button" role="menuitem" className={act.className} onClick={() => { onClose(); act.onSelect() }}>
            <Icon name={act.icon} className={act.tone && `${act.tone} toned`} /><span className="ctx-label">{act.label}</span>
            {act.aside}
            {act.count !== undefined && <b className="ctx-count">{act.count}</b>}
          </button>
        ))}
    </div>,
    document.body,
  )
}

/** What a line offers: the menu's heading (the line's name) and its acts. */
export interface LineMenu { heading: string; acts: MenuAct[] }

/** The handlers that give a line its menu: the right click's and the keyboard's. */
export interface LineHandlers {
  onContextMenu: (e: MouseEvent<HTMLElement>) => void
  onKeyDown: (e: KeyboardEvent<HTMLElement>) => void
}

/**
 * Return the menu and `bind`, which gives a line the handlers that open it.
 *
 * A line asks for its acts only when the menu opens, so a page of many lines builds none until one is used. A right click
 * opens the menu at the pointer; the context-menu key and Shift+F10 open it at the line, as the pointer would be at its end.
 *
 * @returns `menu`, the element to draw once on the page, and `bind(build)`, the handlers for a line.
 */
export function useContextMenu(): {
  menu: ReactNode
  bind: (build: () => LineMenu) => LineHandlers
} {
  const [at, setAt] = useState<MenuAt | null>(null)
  const open = (next: MenuAt) => setAt(next)
  const bind = (build: () => LineMenu) => ({
    onContextMenu: (e: MouseEvent<HTMLElement>) => {
      e.preventDefault()
      const line = e.currentTarget
      const box = line.getBoundingClientRect()
      // a menu opened by the keyboard has no pointer: it opens at the line's end
      const keys = e.clientX === 0 && e.clientY === 0
      const { heading, acts } = build()
      open({ heading, acts, x: keys ? box.right : e.clientX, y: keys ? box.bottom : e.clientY, opener: line })
    },
    onKeyDown: (e: KeyboardEvent<HTMLElement>) => {
      if (e.target !== e.currentTarget || !(e.key === 'ContextMenu' || (e.shiftKey && e.key === 'F10'))) return
      e.preventDefault()
      const box = e.currentTarget.getBoundingClientRect()
      const { heading, acts } = build()
      open({ heading, acts, x: box.right, y: box.bottom, opener: e.currentTarget })
    },
  })
  const menu = at && <PopupMenu {...at} onClose={() => setAt(null)} />
  return { menu, bind }
}
