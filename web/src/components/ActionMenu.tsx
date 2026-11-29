/**
 * A button that opens the tool's menu under it: the "⋯" of a place or a check and the "+" of the library's tree.
 *
 * The same menu as the right click's (`PopupMenu.tsx`), drawn over the window so a card's edge never cuts it.
 */
import { useRef, useState } from 'react'

import { Icon } from './Icon'
import { PopupMenu, type MenuAct } from './PopupMenu'

/**
 * Draw the button and, when it is pressed, its menu.
 *
 * @param icon - the button's icon.
 * @param label - the button's accessible name, and the menu's title.
 * @param acts - what the menu offers.
 * @param className - the button's class: `btn sm` by default; the map's `map-more`.
 */
export function ActionMenu({ icon, label, acts, className = 'btn sm' }: { icon: string; label: string; acts: MenuAct[]; className?: string }) {
  const button = useRef<HTMLButtonElement>(null)
  const [at, setAt] = useState<{ x: number; y: number } | null>(null)

  /** Open the menu under the button, its end edge on the button's end edge. */
  const open = () => {
    const box = button.current!.getBoundingClientRect()
    const rtl = getComputedStyle(button.current!).direction === 'rtl'
    setAt({ x: rtl ? box.right : box.left, y: box.bottom + 4 })
  }

  return (
    <>
      <button ref={button} type="button" className={className} aria-label={label} aria-haspopup="menu" aria-expanded={at !== null} onClick={open}>
        <Icon name={icon} />
      </button>
      {at && <PopupMenu {...at} heading={label} plain acts={acts} opener={button.current} onClose={() => setAt(null)} />}
    </>
  )
}
