/** Close a small menu the way every menu of the top bar closes: a click outside it, or Escape. */
import { useEffect, type RefObject } from 'react'

/**
 * While the menu is open, call `close` on a click outside the box or on Escape.
 *
 * @param box - the element that holds the button and its menu: a click inside it is the menu's own.
 */
export function useDismiss(box: RefObject<HTMLElement | null>, open: boolean, close: () => void) {
  useEffect(() => {
    if (!open) return
    const onClick = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) close() }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('mousedown', onClick); document.removeEventListener('keydown', onKey) }
  }, [box, open, close])
}
