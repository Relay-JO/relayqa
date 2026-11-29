/**
 * The way back from an open check or ticket (docs/design-system.md § 5.3): the page it was opened from, which the
 * link carries in the router's state, so the way back returns there and never to a fixed page.
 */
import { useEffect, useLayoutEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import type { MessageKey } from '../i18n/en'
import { useLanguage, type Params } from '../i18n/language'

/** The words of a page's name: a message key and its values, so the name is worded again when the language changes. */
export interface Words { key: MessageKey; params?: Params }

/**
 * A page an open item was opened from: its address, its name and icon on the way-back button, and its scroll.
 *
 * `words` is the name as a message; `label` is the same name as it was worded when the link was followed, and the only
 * name of a page whose name is data (a code, a section's title).
 */
export interface Origin { to: string; label: string; icon: string; scroll: number; words?: Words }

/** What a link into an open item carries: the stack of origins, the last one first to return to. */
export interface OpenState { from: Origin[] }

/**
 * What the way back hands the page it returns to: the item last worked, to ring, and the scroll to restore.
 *
 * `place` is where an open check stands (its project, section and node): a section's row of My tasks is ringed by it,
 * since the row carries no codes.
 */
export interface ReturnState { was: string; scroll: number; place?: { slug: string; section: number; node: number } }

/** The deepest stack: a ticket opened from a check opened from a ticket… keeps four places. */
export const STACK_DEPTH = 4

/** The content area that scrolls: the frame's `main`, which `Layout` draws. */
const CONTENT = '.shell-content'

/**
 * Return the state of a link into an open item.
 *
 * @param here - the page the link stands on, as `useHere` names it.
 * @param current - the state of the page the link stands on: it has no stack when that page is not an open item.
 * @param sameKind - the link moves between items of the kind already open (check to check): the stack stays.
 */
export function openFrom(here: Origin, current: Partial<OpenState> | null, sameKind: boolean): OpenState {
  // only the stack passes on: the item to ring and the scroll belong to the page returned to, not to the next one. A move
  // between items never puts the item left on the stack, even with no stack to pass on (an address typed, a reload): the
  // way back is a page the item was opened from
  if (sameKind) return { from: current?.from ?? [] }
  return { from: [...(current?.from ?? []), here].slice(-STACK_DEPTH) }
}

/**
 * Return a getter of the page the link stands on, as an origin: its address (with its query), its name and icon, and
 * its scroll at the moment the getter is called.
 *
 * A getter and not a value, because the scroll changes without the page drawing again: read at render it would be the
 * scroll the page had when it drew. A link calls it when it is followed.
 */
export function useHere(name: string | Words, icon: string): () => Origin {
  const { pathname, search } = useLocation()
  const { t } = useLanguage()
  const label = typeof name === 'string' ? name : t(name.key, name.params)
  const words = typeof name === 'string' ? undefined : name
  return () => ({ to: pathname + search, label, icon, scroll: document.querySelector(CONTENT)?.scrollTop ?? 0, ...(words && { words }) })
}

/** Return the name of an origin in the language in force: its words when it has them, else the label it was given. */
export function useOriginName(origin: Origin): string {
  const { t } = useLanguage()
  return origin.words ? t(origin.words.key, origin.words.params) : origin.label
}

/**
 * Return the origin the way back leads to (the stack's last, or `fallback`) and `goBack`, which navigates there with
 * the rest of the stack, the item to ring and the scroll it was left at.
 *
 * `goBack` takes what else the page returned to should hear: the toast of a save that leaves the check.
 *
 * @param fallback - where a reload, or a link opened in a new tab, which carry no stack, returns to.
 * @param code - the code of the check or ticket being left, which the page returned to rings.
 */
export function useWayBack(fallback: Origin, code: string): { back: Origin; goBack: (extra?: object) => void } {
  const navigate = useNavigate()
  const stack = (useLocation().state as OpenState | null)?.from ?? []
  const back = stack.at(-1) ?? fallback
  const goBack = (extra: object = {}) => navigate(back.to, {
    state: { ...(stack.length > 1 ? { from: stack.slice(0, -1) } : {}), was: code, scroll: back.scroll, ...extra },
  })
  return { back, goBack }
}

/** What stands in the way of Esc going back: a dialog, a menu or a list open on the page. */
export const OPEN_POPUP = '[role="dialog"], [role="menu"], [role="listbox"]'

/** The fields where Esc means "leave the field" first. */
const FIELD = /^(INPUT|TEXTAREA|SELECT)$/

/**
 * Go back on Esc, except where Esc already means something: in a field it leaves the field, and with a dialog, a menu or
 * a list open it closes that.
 *
 * It listens in the capture phase, before a menu's own listener closes it, so the menu is still in the page when asked.
 */
export function useEscBack(goBack: () => void) {
  const latest = useRef(goBack)
  latest.current = goBack
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return
      const focused = document.activeElement
      if (focused instanceof HTMLElement && FIELD.test(focused.tagName)) { focused.blur(); return }
      if (document.querySelector(OPEN_POPUP)) return
      latest.current()
    }
    document.addEventListener('keydown', onKey, true)
    return () => document.removeEventListener('keydown', onKey, true)
  }, [])
}

/** Return what the way back handed this page: the item to ring and the scroll, or null when it was not a return. */
export function useReturned(): ReturnState | null {
  const state = useLocation().state as Partial<ReturnState> | null
  if (typeof state?.was !== 'string') return null
  return { was: state.was, scroll: state.scroll ?? 0, ...(state.place && { place: state.place }) }
}

/**
 * Scroll the content to where the way back left it, once the page's rows are there.
 *
 * The frame scrolls to that place when the page opens, but a list whose rows load later is still short then, and the
 * scroll would stop at its end. Pages call this with `ready` true once their data is drawn.
 */
export function useRestoredScroll(ready: boolean) {
  const returned = useReturned()
  useLayoutEffect(() => {
    if (ready && returned) document.querySelector(CONTENT)?.scrollTo?.({ top: returned.scroll })
    // only the moment the rows arrive matters: a later render must not pull the person back up
  }, [ready])
}
