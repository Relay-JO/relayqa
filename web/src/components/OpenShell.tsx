/**
 * The open check's and ticket's page (docs/design-system.md § 9.3): the strip with the way back, the bar that
 * pins once the head scrolls away, one column in the middle, and the foot at the window's bottom.
 *
 * The page draws what is in each place; the shell owns where they stand and how they move. Esc goes back, the pinned bar
 * takes no room until the head has left the view, and the foot stands at the bottom however short the page.
 */
import { useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react'

import { useLanguage } from '../i18n/language'
import { useEscBack, useOriginName, type Origin } from '../lib/wayBack'
import { Hint } from './Hint'
import { Icon } from './Icon'

/** What `useWayBack` returns: where the way back leads, and the act of going there. */
interface WayBack { back: Origin; goBack: (extra?: object) => void }

/**
 * Return whether the head has scrolled away under the strip.
 *
 * It watches a sentinel placed after the head, in the content's own scroll, with the strip's height cut off the top: the
 * sentinel is out of view and above it exactly when the head's bottom has passed under the strip. The strip's height is
 * read again when the person moves to another item, since the strip's content changes then.
 */
function useHeadGone(sentinel: RefObject<HTMLElement | null>, strip: RefObject<HTMLElement | null>, moveKey: string): boolean {
  const [gone, setGone] = useState(false)
  useLayoutEffect(() => {
    const mark = sentinel.current
    if (!mark || typeof IntersectionObserver === 'undefined') return undefined
    const root = mark.closest('.shell-content')
    const cut = Math.round(strip.current?.getBoundingClientRect().height ?? 0)
    const watch = new IntersectionObserver(([entry]) => {
      setGone(!entry.isIntersecting && entry.boundingClientRect.top < (entry.rootBounds?.top ?? 0))
    }, { root, rootMargin: `-${cut}px 0px 0px 0px` })
    watch.observe(mark)
    return () => watch.disconnect()
  }, [sentinel, strip, moveKey])
  return gone
}

/** The way-back button: the strip's full height, the arrow and under it the place's name. */
function BackButton({ back, goBack }: WayBack) {
  const { t } = useLanguage()
  const place = useOriginName(back)
  const words = t('open.backTo', { place })
  return (
    <Hint text={`${words} (Esc)`}>
      <button type="button" className="open-back" aria-label={words} onClick={() => goBack()}>
        <Icon name="ti-arrow-right" />
        <span>{place}</span>
      </button>
    </Hint>
  )
}

/** Which classes the body takes for the slide of a move. */
const SLIDE = { next: 'move-next', previous: 'move-previous', none: '' } as const

/** Draw an open item's page: the strip, the pinned bar, the head, the body and the foot. */
export function OpenShell({ back, strip, pin, head, children, foot, moveKey, direction }: {
  /** Where the way back leads, from `useWayBack`. */
  back: WayBack
  /** The strip after the way back: the round's sections, or the board's lanes. */
  strip: ReactNode
  /** The pinned bar's content: the code, the title, the language or the status, the moves. */
  pin: ReactNode
  /** The head: the path, the title, its buttons, its facts. */
  head: ReactNode
  children: ReactNode
  /** The save bar or the reply; none for a page that takes none. */
  foot?: ReactNode
  /** Changes when the person moves to another item: the content slides instead of opening again. */
  moveKey: string
  /** Which way the last move went, for the slide. */
  direction: 'next' | 'previous' | 'none'
}) {
  const stripBox = useRef<HTMLDivElement>(null)
  const sentinel = useRef<HTMLSpanElement>(null)
  const pinned = useHeadGone(sentinel, stripBox, moveKey)
  useEscBack(back.goBack)
  return (
    <div className="open-shell">
      <div className="open-top">
        <div className="open-strip" ref={stripBox}>
          <BackButton {...back} />
          {strip}
        </div>
        <div className={`open-pin ${pinned ? 'show' : ''}`}>
          <div className="open-pin-bar" inert={!pinned}>{pin}</div>
        </div>
      </div>
      <div className="open-focus enter">
        {head}
        <span className="open-sentinel" ref={sentinel} />
        <div className={`open-body ${SLIDE[direction]}`} key={moveKey}>{children}</div>
        {foot && <div className="open-foot">{foot}</div>}
      </div>
    </div>
  )
}
