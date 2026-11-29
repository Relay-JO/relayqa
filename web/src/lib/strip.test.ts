// @vitest-environment node
// strip.test.ts: what the strip over an open check decides: the
// round's branches the scope keeps, in tree order with their places, the branches beside one, and the moves from a check
// the view leaves out.
import { counts } from '../test/fixtures'
import { around, placesAround, stripPlaces } from './strip'
import type { MapBranch, MapSection, MapTile } from './types'

const tile = (code: string): MapTile => ({
  code, title: `the element of ${code}`, result: null, partial: false, in_round: true, mine: false, pool: false, dot: null,
})

const row = (id: number, title: string, depth: number, over: Partial<MapBranch> = {}): MapBranch => ({
  id, title, depth, own: false, is_active: true, counts: counts(), in_round: 1, in_scope: 1, mine: 0, pool: 0, total: 1,
  prerequisites: null, ...over,
})

const section = (id: number, title: string, rows: MapBranch[]): MapSection => ({
  id, title, is_active: true, counts: counts(), branch_count: rows.length, open_bugs: 0, in_round: 0, in_scope: 0, mine: 0, pool: 0,
  total: 0, prerequisites: null, rows,
})

/**
 * Users: its own checks, the branch Station (one of mine), its sub-branch Printer, and Archive, out of the round; then
 * Invoices with its branch Paid (one of mine).
 */
const SECTIONS: MapSection[] = [
  section(1, 'Users', [
    row(1, 'Users', 1, { own: true }),
    row(2, 'Station', 1, { mine: 1 }),
    row(3, 'Printer', 2),
    row(4, 'Archive', 1, { in_round: 0, in_scope: 0 }),
  ]),
  section(5, 'Invoices', [row(6, 'Paid', 1, { mine: 1 })]),
]

describe("the open check's strip", () => {
  it('steps through the branches the round holds under All, a sub-branch with its branch above it', () => {
    const places = stripPlaces(SECTIONS, 'all')
    expect(places.map(({ row: r }) => r.title)).toEqual(['Users', 'Station', 'Printer', 'Paid'])
    expect(places.map(({ parent }) => parent?.title ?? null)).toEqual([null, null, 'Station', null])
    expect(places[3].section.title).toBe('Invoices')
  })

  it("steps through the branches with the person's checks under Mine", () => {
    expect(stripPlaces(SECTIONS, 'mine').map(({ row: r }) => r.title)).toEqual(['Station', 'Paid'])
  })

  it('gives the branches beside one in the scope, across sections, from a branch the scope leaves out too', () => {
    const titles = (id: number, scope: 'all' | 'mine') => {
      const { prev, next } = placesAround(SECTIONS, scope, id)
      return [prev?.row.title ?? null, next?.row.title ?? null]
    }
    expect(titles(3, 'all')).toEqual(['Station', 'Paid'])
    expect(titles(1, 'mine')).toEqual([null, 'Station'])
    expect(titles(4, 'mine')).toEqual(['Station', 'Paid'])
    expect(titles(99, 'all')).toEqual([null, null])
  })

  it('moves from a check the view leaves out to its nearest shown neighbours, and to none at the edges', () => {
    const all = ['USR-001', 'USR-002', 'USR-004', 'USR-005'].map(tile)
    const shown = all.filter((t) => t.code !== 'USR-002' && t.code !== 'USR-004')
    expect(around(all, shown, 'USR-002')).toEqual({ prev: 'USR-001', next: 'USR-005' })
    expect(around(all, all, 'USR-001')).toEqual({ prev: null, next: 'USR-002' })
    expect(around(all, all, 'USR-005')).toEqual({ prev: 'USR-004', next: null })
    expect(around(all, shown, 'NOT-001')).toEqual({ prev: null, next: null })
  })
})
