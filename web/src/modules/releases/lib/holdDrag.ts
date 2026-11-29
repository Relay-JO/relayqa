/**
 * Press, hold and drag a line onto a place that takes it (docs/design-system.md § 9.1): the releases' list lifts a
 * round after a short hold and drops it on another release.
 *
 * A press that moves before the hold is up is a click or a scroll and is left alone. Once lifted, the line follows the pointer,
 * the places that take it say so, and letting go on one of them drops it; Esc, or letting go anywhere else, puts it back. The
 * click that follows a drop is swallowed. A place is any element with `data-drop="<key>"`.
 */
import { useCallback, useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react'

/** How long a press is held before the line is lifted, in milliseconds. */
const HOLD_MS = 300
/** How far a press may drift before the hold is given up, in pixels. */
const SLOP = 6

/** The line lifted: what it is, where the pointer is, and the key of the place under it that takes it (null: none). */
export interface Lift<T> { payload: T; x: number; y: number; over: string | null }

/**
 * Return the lift in progress, `start` for a line's `onPointerDown`, and `wasDrop`, which a line's click asks first.
 *
 * @param accepts - whether the place with this key takes the payload.
 * @param onDrop - called with the payload and the key of the place it was dropped on.
 */
export function useHoldDrag<T>({ accepts, onDrop }: { accepts: (payload: T, key: string) => boolean; onDrop: (payload: T, key: string) => void }) {
  const [lift, setLift] = useState<Lift<T> | null>(null)
  const current = useRef<Lift<T> | null>(null)
  const stop = useRef<(() => void) | null>(null)
  const dropped = useRef(false)
  const take = useRef({ accepts, onDrop })
  take.current = { accepts, onDrop }

  /** Return the key of the place under the point that takes the payload, or null. */
  const placeAt = useCallback((payload: T, x: number, y: number): string | null => {
    const key = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-drop]')?.dataset.drop ?? null
    return key !== null && take.current.accepts(payload, key) ? key : null
  }, [])

  const start = useCallback((e: ReactPointerEvent, payload: T) => {
    if (e.button !== 0 || !e.isPrimary) return
    stop.current?.()
    const from = { x: e.clientX, y: e.clientY }
    let timer: number | undefined
    /** Leave: no hold, no lift, no listener. */
    const end = () => {
      window.clearTimeout(timer)
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', cancel)
      window.removeEventListener('keydown', key, true)
      window.removeEventListener('touchmove', hold, { capture: true })
      window.removeEventListener('contextmenu', hold, { capture: true })
      current.current = null
      setLift(null)
      stop.current = null
    }
    /** Keep the page still while a line is lifted: no scroll by touch, no menu by a long press. */
    function hold(ev: Event) {
      if (current.current) ev.preventDefault()
    }
    function move(ev: PointerEvent) {
      if (!current.current) {
        if (Math.hypot(ev.clientX - from.x, ev.clientY - from.y) > SLOP) end()
        return
      }
      current.current = { payload, x: ev.clientX, y: ev.clientY, over: placeAt(payload, ev.clientX, ev.clientY) }
      setLift(current.current)
    }
    function up() {
      const lifted = current.current
      if (lifted) {
        dropped.current = true
        window.setTimeout(() => { dropped.current = false }, 0)
        if (lifted.over !== null) take.current.onDrop(payload, lifted.over)
      }
      end()
    }
    function cancel() {
      end()
    }
    function key(ev: KeyboardEvent) {
      if (ev.key !== 'Escape' || !current.current) return
      ev.preventDefault()
      ev.stopPropagation()
      end()
    }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', cancel)
    window.addEventListener('keydown', key, true)
    window.addEventListener('touchmove', hold, { capture: true, passive: false })
    window.addEventListener('contextmenu', hold, { capture: true })
    stop.current = end
    timer = window.setTimeout(() => {
      current.current = { payload, x: from.x, y: from.y, over: null }
      setLift(current.current)
    }, HOLD_MS)
  }, [placeAt])

  // a page left while a line is lifted drops the listeners
  useEffect(() => () => stop.current?.(), [])

  /** Return whether a drop has just ended, once: the click that follows it is not a choice of the line. */
  const wasDrop = useCallback(() => {
    const was = dropped.current
    dropped.current = false
    return was
  }, [])

  return { lift, start, wasDrop }
}
