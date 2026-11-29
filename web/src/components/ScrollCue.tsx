/** The line under a list that scrolls inside: how many lines are still below, or the way back to the first. */
import { useEffect, useState, type RefObject } from 'react'

import { useLanguage } from '../i18n/language'
import { Icon } from './Icon'

/** The pixels a line may stand past the list's bottom edge and still count as shown. */
const EDGE = 4

/** Return how many lines stand below what shows, each counted by its middle. */
export function below(heights: number[], scrollTop: number, clientHeight: number): number {
  const bottom = scrollTop + clientHeight - EDGE
  let top = 0
  let count = 0
  for (const height of heights) {
    if (top + height / 2 > bottom) count++
    top += height
  }
  return count
}

/** Return how many boxes of a grid stand below what shows, each counted by its own middle. */
export function belowBoxes(boxes: { top: number; height: number }[], scrollTop: number, clientHeight: number): number {
  const bottom = scrollTop + clientHeight - EDGE
  return boxes.filter((box) => box.top + box.height / 2 > bottom).length
}

/** What the cue takes: the list, and for a grid its boxes and its own words. */
export interface ScrollCueProps {
  /** The list that scrolls; it keeps its own place across a redraw. */
  list: RefObject<HTMLElement | null>
  /** The list is a grid: its lines are `line`, each counted by its own place, since a row's boxes stand side by side. */
  grid?: { line: string }
  /** The words of the cue, in place of the drafts'. */
  words?: { more: (n: number) => string; back: string }
}

/** Return each line's height with whatever stands above it, so a heading between lines is no line of its own. */
function lineHeights(list: HTMLElement): number[] {
  let end = 0
  return [...list.querySelectorAll<HTMLElement>('.lc-line')].map((line) => {
    const lineEnd = line.offsetTop + line.offsetHeight
    const height = lineEnd - end
    end = lineEnd
    return height
  })
}

/**
 * Draw the cue, follow the list's scroll, and mark the list `more-below` while lines are below it (its edge fades).
 */
export function ScrollCue({ list, grid, words }: ScrollCueProps) {
  const { t } = useLanguage()
  const [state, setState] = useState({ more: 0, moved: false })
  useEffect(() => {
    const box = list.current
    if (!box) return undefined
    const update = () => {
      const more = grid
        ? belowBoxes([...box.querySelectorAll<HTMLElement>(grid.line)].map((e) => ({ top: e.offsetTop, height: e.offsetHeight })),
          box.scrollTop, box.clientHeight)
        : below(lineHeights(box), box.scrollTop, box.clientHeight)
      const moved = box.scrollTop > 0
      box.classList.toggle('more-below', more > 0)
      setState((now) => (now.more === more && now.moved === moved ? now : { more, moved }))
    }
    update()
    box.addEventListener('scroll', update)
    return () => box.removeEventListener('scroll', update)
  })
  if (state.more === 0 && !state.moved) return null
  const go = () => {
    const box = list.current
    if (state.more > 0) box?.scrollBy({ top: box.clientHeight - 48, behavior: 'smooth' })
    else box?.scrollTo({ top: 0, behavior: 'smooth' })
  }
  return (
    <button type="button" className="dr-more" onClick={go}>
      <Icon name={state.more > 0 ? 'ti-chevron-down' : 'ti-chevron-up'} />
      {state.more > 0
        ? (words ? words.more(state.more) : t('drafts.more', { n: state.more }))
        : (words?.back ?? t('drafts.backToFirst'))}
    </button>
  )
}
