/** The width an element holds, kept as it changes (a page of the map's tiles is its pane's). */
import { useLayoutEffect, useState, type RefObject } from 'react'

/**
 * Return the element's `clientWidth`, read again on each change through a `ResizeObserver`; a browser with none reads it
 * once. Null until the element is drawn and measured.
 */
export function useWidth(ref: RefObject<HTMLElement | null>): number | null {
  const [width, setWidth] = useState<number | null>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return undefined
    setWidth(el.clientWidth)
    if (typeof ResizeObserver === 'undefined') return undefined
    const watch = new ResizeObserver(() => setWidth(el.clientWidth))
    watch.observe(el)
    return () => watch.disconnect()
  }, [ref])
  return width
}
