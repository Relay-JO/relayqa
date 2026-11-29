/** The fade at the ends of an open item's strip (docs/design-system.md § 9.3). */
import { useLayoutEffect, type DependencyList } from 'react'

/**
 * Fade an end of a scrolling line while items lie past it: the line found by `selector` takes `more-left` and
 * `more-right` (`.edge-fade` in open.css draws them), so the fade says there are more and never dims an item at the edge.
 *
 * @param deps - what changes the line's items: the open item, the search, the switch.
 */
export function useEdgeFade(selector: string, deps: DependencyList) {
  useLayoutEffect(() => {
    const box = document.querySelector<HTMLElement>(selector)
    if (!box) return undefined
    const fade = () => {
      const edge = box.getBoundingClientRect()
      const sides = [...box.children].map((x) => x.getBoundingClientRect())
      box.classList.toggle('more-left', sides.some((x) => x.left < edge.left - 1))
      box.classList.toggle('more-right', sides.some((x) => x.right > edge.right + 1))
    }
    fade()
    box.addEventListener('scroll', fade)
    return () => box.removeEventListener('scroll', fade)
  }, [selector, ...deps])
}
