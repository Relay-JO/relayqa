/**
 * The line of the strip over an open check (docs/design-system.md § 9.3): the tiles of one branch in the scope,
 * read a window at a time, never the round's.
 *
 * It holds the tiles it read by their index in the branch, first the window the check's answer carries (`strip_line`),
 * centred on the open check. Only the person's own scroll reads more: a wheel, a pointer, a touch or a key on the line
 * arms it, and then an end within 300px reads the window past it. The centring as it opens, and after a read, reads
 * nothing; an end that is the branch's own reads nothing either. A move of the switch reads the open check's window in
 * the new scope; a write that reloads the check reloads the windows held.
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'

import { useLanguage } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { useProject } from '../lib/ProjectContext'
import { useReload } from '../lib/stale'
import { placesOf, type StripPlace } from '../lib/strip'
import type { MapSection, MapTile, TilePage } from '../lib/types'
import { useEdgeFade } from '../lib/useEdgeFade'
import type { Origin } from '../lib/wayBack'
import type { TreeScope } from './Layout'
import { Tile } from './Tile'
import { TileCardHost } from './TileCardHost'

/** The tiles of its branch the line reads at a time: the window the check's answer carries is as wide. */
export const STRIP_WINDOW = 100

/** How near an end of the line, in pixels, the person's scroll reads the window past it. */
const NEAR_END = 300

/**
 * What the line holds: the check whose answer seeded it, the branch shown, its tiles by their index there, how many the
 * scope holds there (null while read), the scope they were read in, a count that moves each time the line is laid
 * anew, so it centres again, and, when the scope leaves the open check out, how many of the scope's checks stand before
 * it.
 */
interface Held {
  of: string | null; node: number | null; held: Map<number, MapTile>; total: number | null; scope: TreeScope; laid: number
  before: number | null
}

/** The line's tiles and its acts, held by the check page: the moves read the same tiles. */
export interface StripLineState extends Held {
  /** The tiles held, in the branch's order, each with its index there. */
  tiles: [number, MapTile][]
  /** Read the window before or after the tiles held, to how many tiles it adds that the line draws; none past the branch's end. */
  readBeside: (end: 'before' | 'after') => Promise<number>
}

/** Return a window's tiles by their index in the branch. */
const byIndex = (page: TilePage | null | undefined) => new Map((page?.tiles ?? []).map((tile, i) => [page!.offset + i, tile] as const))

/**
 * Hold the line's tiles for the open check.
 *
 * @param code - the open check's code; a new one lays the line from `seed`.
 * @param seed - the check's answer's window of its branch, read in `seedScope`.
 */
export function useStripLine(code: string | undefined, seed: TilePage | null | undefined, seedScope: TreeScope, scope: TreeScope): StripLineState {
  const { api } = useProject()
  const [line, setLine] = useState<Held>({ of: null, node: null, held: new Map(), total: null, scope, laid: 0, before: null })
  // a read answered after another branch, another scope or a reload started is dropped
  const generation = useRef(0)
  const flying = useRef({ before: false, after: false })
  // a new check's answer lays the line from its window, as the page draws it
  if (code !== undefined && seed !== undefined && line.of !== code) {
    generation.current++
    setLine({ of: code, node: seed?.node_id ?? null, held: byIndex(seed), total: seed?.total ?? null, scope: seedScope, laid: line.laid + 1,
      before: seed?.before ?? null })
  }
  const latest = useRef(line)
  latest.current = line

  /** Read a window into the line, to how many tiles it adds that the line draws: none for a read dropped or failed. */
  const read = useCallback(async (node: number, query: { scope: TreeScope; offset: number; limit: number; at?: string }, lay: boolean) => {
    const mine = generation.current
    try {
      const answer = await api.tilePage(node, query)
      if (mine !== generation.current) return 0
      setLine((was) => {
        const held = lay ? new Map<number, MapTile>() : new Map(was.held)
        answer.tiles.forEach((tile, i) => held.set(answer.offset + i, tile))
        return { ...was, node, held, total: answer.total, scope: query.scope, laid: was.laid + (lay ? 1 : 0), before: lay ? answer.before : was.before }
      })
      return answer.tiles.filter((tile) => tile.in_round).length
    } catch {
      // the line keeps what it held; the next scroll or switch reads again
      return 0
    }
  }, [api])

  // a move of the switch reads the open check's window in the new scope, in the branch shown; the check is not read.
  // The line keeps its tiles until the answer lays the new ones: emptied first, it shrank and grew back
  const switched = useRef(scope)
  useEffect(() => {
    if (switched.current === scope) return
    switched.current = scope
    const { of, node, scope: heldIn } = latest.current
    if (of === null || node === null) return
    // a read still on its way for a scope left is dropped, a switch back to the scope held included
    generation.current++
    if (heldIn !== scope) void read(node, { scope, offset: 0, limit: STRIP_WINDOW, at: of }, true)
  }, [scope, read])

  const readBeside = useCallback(async (end: 'before' | 'after') => {
    const { node, held, total, scope: heldIn } = latest.current
    if (node === null || total === null || held.size === 0 || flying.current[end]) return 0
    const first = Math.min(...held.keys())
    const last = Math.max(...held.keys())
    if (end === 'before' ? first === 0 : last + 1 >= total) return 0
    const offset = end === 'before' ? Math.max(0, first - STRIP_WINDOW) : last + 1
    flying.current[end] = true
    try {
      return await read(node, { scope: heldIn, offset, limit: end === 'before' ? first - offset : STRIP_WINDOW }, false)
    } finally {
      flying.current[end] = false
    }
  }, [read])

  // a write that reloads the check reloads the windows the line holds, or the open check's when it holds none
  const reload = useCallback(async () => {
    const { of, node, held, scope: heldIn } = latest.current
    if (of === null || node === null) return
    generation.current++
    const mine = generation.current
    if (held.size === 0) {
      await read(node, { scope: heldIn, offset: 0, limit: STRIP_WINDOW, at: of }, true)
      return
    }
    const first = Math.min(...held.keys())
    const last = Math.max(...held.keys())
    const reads = []
    for (let offset = first; offset <= last; offset += STRIP_WINDOW) {
      reads.push(api.tilePage(node, { scope: heldIn, offset, limit: Math.min(STRIP_WINDOW, last + 1 - offset) }))
    }
    try {
      const answers = await Promise.all(reads)
      if (mine !== generation.current) return
      const fresh = new Map<number, MapTile>()
      for (const answer of answers) answer.tiles.forEach((tile, i) => fresh.set(answer.offset + i, tile))
      setLine((was) => ({ ...was, held: fresh, total: answers[0].total }))
      // the write moved the open check into or out of the scope, or moved the scope's checks before it: where it stands
      // is read again, or its moves would walk checks the scope does not keep
      if (heldIn !== 'all' && ![...fresh.values()].some((tile) => tile.code === of)) {
        await read(node, { scope: heldIn, offset: 0, limit: STRIP_WINDOW, at: of }, true)
      }
    } catch {
      // the line keeps what it held
    }
  }, [api, read])
  useReload('GET /api/p/{slug}/checks/{code}', reload)

  useEffect(() => () => { generation.current++ }, [])

  const tiles = [...line.held.entries()].sort(([a], [b]) => a - b)
  return { ...line, tiles, readBeside }
}

/** Return the words over the line's tiles: a sub-branch's after its branch's, a branch's, or a blank for a section's own. */
export function groupLabel({ row, parent }: StripPlace): string {
  if (row.own) return ' '
  return parent ? `${parent.title} › ${row.title}` : row.title
}

/**
 * Draw the line: the tiles of the branch shown under its section's and its own name; with none of the scope's there, the
 * same names over a sentence that says so, as high as the tiles.
 *
 * @param here - the code of the check open now, ringed.
 * @param next - the code of the person's next check, ringed in the accent.
 */
export function StripLine({ sections, line, here, next, origin }: {
  sections: MapSection[]; line: StripLineState; here: string; next: string | null; origin: () => Origin
}) {
  const { slug } = useProject()
  const { t } = useLanguage()
  const place = placesOf(sections).find(({ row }) => row.id === line.node)
  // the person's act on the line arms its scroll to read; the centring and a read's shift do not
  const armed = useRef(false)
  const ready = line.total !== null
  const { readBeside } = line
  // the line's first tile and where it stood as a window before it was read: the tiles in view stay where they were once
  // it lands, whatever lands after the line's end meanwhile
  const anchor = useRef<{ tile: Element; left: number } | null>(null)

  useLayoutEffect(() => {
    const box = document.querySelector<HTMLElement>('.check-strip-line')
    if (!box) return
    const tile = box.querySelector('.tile.here')
    if (tile) {
      const at = tile.getBoundingClientRect()
      const middle = box.getBoundingClientRect()
      box.scrollLeft += (at.left + at.width / 2) - (middle.left + middle.width / 2)
    } else box.scrollLeft = 0
    armed.current = false
  }, [line.laid, here, ready])

  useLayoutEffect(() => {
    const box = document.querySelector<HTMLElement>('.check-strip-line')
    const was = anchor.current
    if (!box || !was || box.querySelector('.tile') === was.tile) return
    anchor.current = null
    // the tile moved by the width drawn in front of it, in either direction of the language: the scroll moves as far
    box.scrollLeft += was.tile.getBoundingClientRect().left - was.left
    armed.current = false
  }, [line.held])

  useEdgeFade('.check-strip-line', [line.laid, line.held, here])

  useEffect(() => {
    const box = document.querySelector<HTMLElement>('.check-strip-line')
    if (!box) return undefined
    const arm = () => { armed.current = true }
    // the line hides its scrollbar so its tiles share one edge with the switch and the search: the wheel scrolls it sideways
    const onWheel = (e: WheelEvent) => {
      arm()
      if (Math.abs(e.deltaY) <= Math.abs(e.deltaX) || box.scrollWidth <= box.clientWidth) return
      e.preventDefault()
      box.scrollLeft += getComputedStyle(box).direction === 'rtl' ? -e.deltaY : e.deltaY
    }
    const onScroll = () => {
      if (!armed.current) return
      // in Arabic scrollLeft runs from 0 down, so the distances take its size
      const toStart = Math.abs(box.scrollLeft)
      const toEnd = box.scrollWidth - box.clientWidth - toStart
      if (toEnd < NEAR_END) void readBeside('after')
      const first = box.querySelector('.tile')
      if (toStart < NEAR_END && first && anchor.current === null) {
        anchor.current = { tile: first, left: first.getBoundingClientRect().left }
        void readBeside('before').then((added) => {
          // nothing drawn in front (an end of the branch, or a read on its way): nothing to shift
          if (added === 0) anchor.current = null
        })
      }
    }
    box.addEventListener('wheel', onWheel, { passive: false })
    box.addEventListener('scroll', onScroll)
    for (const kind of ['pointerdown', 'touchstart', 'keydown']) box.addEventListener(kind, arm)
    return () => {
      box.removeEventListener('wheel', onWheel)
      box.removeEventListener('scroll', onScroll)
      for (const kind of ['pointerdown', 'touchstart', 'keydown']) box.removeEventListener(kind, arm)
    }
  }, [readBeside])

  const where = place ? [place.section.title, groupLabel(place).trim()].filter(Boolean).join(' › ') : ''
  // a check the round does not hold is not drawn: the line is the checks to test
  const shown = line.tiles.map(([, tile]) => tile).filter((tile) => tile.in_round)
  const found = new Map(shown.map((tile) => [tile.code, { tile, where }] as const))
  const none = line.total === 0
  return (
    <TileCardHost className="check-strip-line edge-fade" find={(code) => found.get(code)} origin={origin} sameKind>
      {place && (none || shown.length > 0) && (
        <div className="check-strip-section on">
          <b>{place.section.title}</b>
          <div className="check-strip-group">
            <small>{groupLabel(place)}</small>
            <span className="check-strip-row">
              {none && <small className="check-strip-none">{t(line.scope === 'pool' ? 'strip.nonePool' : 'strip.noneHere')}</small>}
              {shown.map((tile) => (
                <Tile key={tile.code} size="strip" code={tile.code} checkTitle={tile.title} result={tile.result}
                  partial={tile.partial} dot={tile.dot} here={tile.code === here}
                  next={tile.code === next && tile.code !== here} to={pathOf('check', { slug, code: tile.code })} origin={origin} sameKind />
              ))}
            </span>
          </div>
        </div>
      )}
    </TileCardHost>
  )
}
