// roundPage.test.tsx: the round's page (docs/design-system.md § 9.2): the head with "Continue", the ribbon with the
// pass rate worded by its base, the map of sections and their places as rows folded to a line, an open row's tiles 4 rows
// at a time, the scope that stars and fades, the folds a project keeps, what a round over part of the tree leaves out, the gate
// with no round in view, the hover card, "Needs attention" and the recent activity. The page sends one read beside the
// frame's (web/src/test/oneRequest.test.tsx).
import { act, cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { Tile } from '../../../components/Tile'
import { markStale } from '../../../lib/stale'
import { readSaved } from '../../../lib/storage'
import tiles from '../../../styles/tiles.css?raw'
import type { Bootstrap, MapBranch, MapSection, MapTile, RoundPage as RoundPageData, TileCardFacts, TilePage } from '../../../lib/types'
import { boot, counts, member, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { RoundPage } from './RoundPage'

/** A tile of the map: unchecked, the viewer's, in the round, with these fields over it. */
const tile = (code: string, over: Partial<MapTile> = {}): MapTile => ({
  code, title: `Title of ${code}`, result: null, partial: false, in_round: true, mine: false, pool: false, dot: null, ...over,
})

/** A tile's card facts, as its read answers them: held by Sara, untested, with these fields over them. */
const facts = (code: string, over: Partial<TileCardFacts> = {}): TileCardFacts => ({
  code, check_type: 'boundary', holder: 'Sara', tested: null, note: null, tickets: [], allowed_actions: [], ...over,
})

/**
 * A row of the map with these tiles. The stand-in serves the round's answer without them, and answers a row's read
 * of tiles from them.
 */
/** A row as the tests build it: the map's row with the tiles the stand-in answers its reads from. */
type TestRow = MapBranch & { tiles: MapTile[] }

/** Return the tiles a row of the tests holds. */
const tilesOf = (r: MapBranch) => (r as TestRow).tiles

const row = (id: number, title: string, tiles: MapTile[], over: Partial<MapBranch> = {}): TestRow => ({
  id, title, depth: 1, own: false, is_active: true, counts: counts({ total: tiles.length }), in_round: tiles.filter((t) => t.in_round).length,
  in_scope: tiles.filter((t) => t.in_round).length, mine: tiles.filter((t) => t.mine && t.in_round).length,
  pool: tiles.filter((t) => t.pool).length, total: tiles.length, prerequisites: null, tiles, ...over,
})

/** A window of a row's tiles, as the round's answer carries the row open on arrival. */
const windowOf = (place: MapBranch, offset = 0, limit = 400): TilePage => ({
  node_id: place.id, total: tilesOf(place).length, offset, before: null, tiles: tilesOf(place).slice(offset, offset + limit),
})

/** A branch of `n` checks, BIG-001 on. */
const big = (n: number) => row(8, 'Big', Array.from({ length: n }, (_, i) => tile(`BIG-${String(i + 1).padStart(3, '0')}`)))

/** The sales section: its own check, a branch with a failed check that opened a bug, and a sub-branch out of the round. */
const sales: MapSection = {
  id: 1, title: 'Sales', is_active: true, counts: counts({ total: 3, tested: 2, passed: 1, failed: 1 }), branch_count: 1, open_bugs: 1, in_round: 3, in_scope: 3, mine: 0, pool: 0, total: 4,
  prerequisites: { ticked: 1, total: 2 },
  rows: [
    row(1, 'Sales', [tile('SAL-001', { result: 'pass', mine: true })], { own: true }),
    row(2, 'Payment', [
      tile('SAL-002', { result: 'fail', mine: true, dot: 'open' }),
      tile('SAL-003', { pool: true }),
    ]),
    row(3, 'Card', [tile('SAL-004', { in_round: false })], { depth: 2 }),
  ],
}
/** A section the round leaves out, whose only branch is disabled. */
const stock: MapSection = {
  id: 4, title: 'Stock', is_active: true, counts: counts(), branch_count: 1, open_bugs: 0, in_round: 0, in_scope: 0, mine: 0, pool: 0, total: 1,
  prerequisites: null, rows: [row(5, 'Count', [tile('STK-001', { in_round: false })], { is_active: false })],
}


/** The hover cards' facts by the tile's code: SAL-002 failed with a note and opened BUG-001. */
const cards: Record<string, TileCardFacts> = {
  'SAL-001': facts('SAL-001', { tested: { at: '2026-10-15T20:20:00Z', by: 'Sara', agent: false } }),
  'SAL-002': facts('SAL-002', {
    note: 'The card was refused', tickets: [{ code: 'BUG-001', kind: 'bug', status: 'new', title: 'Refused card', parent_code: null }],
  }),
  'SAL-003': facts('SAL-003', { holder: null }),
}

/** The round's answer with one section of these rows, the row of `seed` open on arrival with its first tiles. */
const withRows = (rows: MapBranch[], seed: TilePage | null = null): RoundPageData => ({ ...page, sections: [{ ...sales, rows }], open: seed })

const page: RoundPageData = {
  round: { ...boot.round_in_view!, title: 'Round 2 · Windows 11', build: '2.4.0-rc2', release: { id: 1, name: '2.4' }, started_by: 'Sara Najjar' },
  started_by_id: 99,
  counts: counts({ total: 3, tested: 2, passed: 1, failed: 1 }), pass_rate: 50, open_by_severity: { major: 2, none: 1 }, mine: 2, pool: 1,
  next_code: 'SAL-003', next_node_id: 2, sections: [sales, stock], open: windowOf(sales.rows[1]),
  attention: [
    { kind: 'urgent', code: 'BUG-004', title: 'Shift close is off by 5.00', result: null, severity: 'major', priority: 'urgent', reason: 'Omar', pooled: true },
    { kind: 'blocked', code: 'SAL-010', title: 'Pay with a gift voucher', result: 'blocked', severity: null, priority: null, reason: 'No vouchers in the test data', pooled: false },
  ],
  activity: [1, 2, 3].map((n) => ({
    kind: 'result' as const, at: `2026-10-15T20:2${n}:00Z`, done_by_name: `Person ${n}`, done_by_key: `p${n}`, done_by_kind: 'human' as const,
    check_code: `SAL-00${n}`, ticket_code: null, result: 'pass' as const, event_type: null, body: null,
  })),
}

// the Tile is counted, to prove that a card showing does not draw the map again
vi.mock('../../../components/Tile', async (original) => {
  const module = await original<typeof import('../../../components/Tile')>()
  return { ...module, Tile: vi.fn(module.Tile) }
})

/** Show where the router is and the state the move carried. */
function Where() {
  const { pathname, search, state } = useLocation()
  return <div data-testid="where" data-state={JSON.stringify(state)}>{pathname}{search}</div>
}

/** Answer a row's read of tiles from the rows of the answer: the scope's, from the offset, or the page holding `at`. */
function tilesRead(answer: RoundPageData) {
  return ({ url }: { url: URL }): TilePage => {
    const id = Number(url.pathname.split('/').at(-2))
    const place = answer.sections.flatMap((section) => section.rows).find((r) => r.id === id)!
    const scope = url.searchParams.get('scope')
    const kept = tilesOf(place).filter((t) => (scope === 'mine' ? t.mine : scope === 'pool' ? t.pool : true))
    const limit = Number(url.searchParams.get('limit'))
    const at = kept.findIndex((t) => t.code === url.searchParams.get('at'))
    const offset = at >= 0 ? Math.floor(at / limit) * limit : Number(url.searchParams.get('offset') ?? 0)
    return { node_id: id, total: kept.length, offset, before: null, tiles: kept.slice(offset, offset + limit) }
  }
}

/** Open the page, with the stand-in answering the routes given over the round's page; `returned` is the way back's state. */
function renderPage(answer: RoundPageData = page, frame: Bootstrap = boot, routes: StubRoutes = {}, returned?: object) {
  const served = { ...answer, sections: answer.sections.map((section) => ({ ...section, rows: section.rows.map((r) => ({ ...r, tiles: [] })) })) }
  return openAt({ pathname: '/p/demo', state: returned }, {
    round: <RoundPage />, check: <div>the check page</div>, ticket: <div>the ticket page</div>, node: <div>the node page</div>,
    rounds: <div>the rounds page</div>,
  }, {
    'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame,
    // a reload after a write leaves the open row's tiles out, as the server does (`with_window`)
    'GET /api/p/{slug}/round': ({ url }) => (url.searchParams.get('with_window') === 'false' ? { ...served, open: null } : served),
    'GET /api/p/{slug}/tiles/{code}': ({ url }) => { const code = url.pathname.split('/').pop()!; return cards[code] ?? facts(code) },
    'GET /api/p/{slug}/nodes/{node_id}/tiles': tilesRead(answer),
    ...routes,
  }, <Where />)
}

// a page of tiles is its row's width: 772px, less its 6px edges, holds 13 columns, a page of 4 rows 52
beforeEach(() => {
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(772)
})

afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

/** Return a tile by its code. */
const tileOf = (code: string) => screen.getByLabelText(new RegExp(`^${code} · `))

/** Where a row's name is drawn. */
const ROW = { selector: '.round-branch .lbl > span' }

/** Return the row of a place by its name. */
const rowOf = (name: string) => screen.getByText(name, ROW).closest<HTMLElement>('.round-branch')!

/** Return the reads of a row's page the stand-in received, as their queries. */
const tileReads = (opened: ReturnType<typeof renderPage>) => opened.sent('GET /api/p/{slug}/nodes/{node_id}/tiles')
  .map(({ url }) => Object.fromEntries(url.searchParams))

/** Open or fold a row with the arrow of its line. */
const flip = (user: ReturnType<typeof userEvent.setup>, verb: 'Open' | 'Fold', name: string) =>
  user.click(screen.getByRole('button', { name: `${verb} ${name}` }))

/** Return how many times the round's page was read. */
const roundReads = (opened: ReturnType<typeof renderPage>) => opened.sent('GET /api/p/{slug}/round').length

describe("the round's page", () => {
  it('draws the head, the ribbon with the pass rate, and Continue', async () => {
    renderPage()
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe('Round 2 · Windows 11')
    expect(screen.getByText(/build 2\.4\.0-rc2 · 2\.4 · started by Sara Najjar/)).toBeTruthy()
    expect(screen.getByText(/2 of them in your queue/)).toBeTruthy()
    expect(screen.getByText('50%').closest('.ribbon-rate')!.textContent).toBe('passed 50% of what is decided')
    expect(screen.getByRole('link', { name: /Continue · SAL-003/ }).getAttribute('href')).toBe('/p/demo/checks/SAL-003')
    expect(screen.getByText('Open tickets').closest('p')!.textContent).toContain('Major2')
  })

  it("draws a section's places as rows folded to their line, the arrival's row open with the round's one answer", async () => {
    // Mutation: in RowTiles, read the page shown on arrival though the
    // round's window holds it; this test fails.
    const opened = renderPage()
    await screen.findByText('Payment', ROW)
    expect(screen.getByRole('img', { name: 'Right under the section' })).toBeTruthy()
    // the own row is folded to its line: its bar, its count and the arrow that opens it
    const own = screen.getByRole('button', { name: 'Open Right under the section' })
    expect(own.getAttribute('aria-expanded')).toBe('false')
    expect(own.querySelector('.result-bar')).toBeTruthy()
    expect(own.querySelector('.ti-chevron-down')).toBeTruthy()
    expect(screen.queryByLabelText(/^SAL-001 · /)).toBeNull()
    // the row open on arrival keeps its line, the arrow up, and its tiles under it
    expect(screen.getByRole('button', { name: 'Fold Payment' }).querySelector('.ti-chevron-up')).toBeTruthy()
    expect(tileOf('SAL-002').className).toContain('t-danger')
    expect(tileOf('SAL-002').querySelector('.tk.open')).toBeTruthy()
    expect(tileOf('SAL-003').className).toContain('none')
    expect(tileOf('SAL-003').className).toContain('next')
    expect(screen.getByText(/1 branch · 2 of 3 checked/)).toBeTruthy()
    expect(screen.getByText('1/2').closest('.prebadge')).toBeTruthy()
    expect(rowOf('Payment').querySelector('.elbow.l1.end')).toBeTruthy()
    // the sub-branch the round leaves out is not drawn
    expect(document.querySelectorAll('.round-branch.sub')).toHaveLength(0)
    expect(tileReads(opened)).toEqual([])
  })

  it("draws a row's prerequisites only when it needs more than its section's head shows", async () => {
    // the section's mark was drawn again on every row. Mutation: in BranchRow, draw the mark on every
    // row again; this test fails.
    renderPage(withRows([
      row(2, 'Payment', [tile('SAL-002')], { prerequisites: { ticked: 1, total: 2 } }),
      row(6, 'Refunds', [tile('SAL-005')], { prerequisites: { ticked: 1, total: 3 } }),
    ]))
    await screen.findByText('Refunds', ROW)
    expect(rowOf('Payment').querySelector('.prebadge')).toBeNull()
    expect(rowOf('Refunds').querySelector('.prebadge')?.textContent).toBe('1/3')
  })

  it('opens a row with one read of its page, keeps another open, and folds it with its arrow', async () => {
    const user = userEvent.setup()
    const opened = renderPage()
    await screen.findByText('Payment', ROW)
    await flip(user, 'Open', 'Right under the section')
    expect(await screen.findByLabelText(/^SAL-001 · /)).toBeTruthy()
    expect(tileOf('SAL-002')).toBeTruthy() // several rows may be open
    expect(tileReads(opened)).toEqual([{ scope: 'all', offset: '0', limit: '52' }])
    await flip(user, 'Fold', 'Right under the section')
    expect(screen.queryByLabelText(/^SAL-001 · /)).toBeNull()
    expect(screen.queryByText(/^Fold$/)).toBeNull() // the arrow alone folds it
  })

  it('moves a page of 4 rows with its controls', async () => {
    // Mutation: let the forward control move past the last page; this test fails. The controls stand on the range's line.
    const user = userEvent.setup()
    const place = big(150)
    const opened = renderPage(withRows([place], windowOf(place, 0, 150)))
    await screen.findByText('1–52 of 150')
    // the range and its two controls share one line under the tiles
    expect(screen.getByText('1–52 of 150').closest('.tiles-foot')!.querySelectorAll('.tiles-go')).toHaveLength(2)
    const back = () => document.querySelector<HTMLButtonElement>('.tiles-go.back')!
    const forward = () => document.querySelector<HTMLButtonElement>('.tiles-go.fwd')!
    expect([back().disabled, forward().disabled]).toEqual([true, false])
    await user.click(forward())
    expect(screen.getByText('53–104 of 150')).toBeTruthy()
    expect([back().disabled, forward().disabled]).toEqual([false, false])
    await user.click(forward())
    expect(screen.getByText('105–150 of 150')).toBeTruthy()
    expect([back().disabled, forward().disabled]).toEqual([false, true])
    expect(tileReads(opened)).toEqual([])
  })

  it('draws a place with fewer tiles in the rows it fills, with no controls', async () => {
    const place = big(20)
    renderPage(withRows([place], windowOf(place)))
    await screen.findByText('Big', ROW)
    expect((document.querySelector('.tiles-track') as HTMLElement).style.getPropertyValue('--rows')).toBe('2')
    expect(document.querySelectorAll('.tiles-go')).toHaveLength(0)
    expect(screen.queryByText(/ of 20$/)).toBeNull()
  })

  it("keeps a tile's dot and star in view at a page's edge", async () => {
    // the dot of a tile in the first row or at the row's end was cut. Mutation: in tiles.css, drop the
    // view's `margin: -6px` or the page's `padding: 6px`; this test fails.
    renderPage()
    await screen.findByText('Payment', ROW)
    expect(tiles).toMatch(/^\.tiles-view \{[^}]*margin: -6px/m)
    expect(tiles).toMatch(/^\s*gap: 6px; box-sizing: border-box; height: [^;]+; padding: 6px;/m)
  })

  it('reads a page it does not hold, and the page after it', async () => {
    const user = userEvent.setup()
    const place = big(200)
    const opened = renderPage(withRows([place], windowOf(place, 0, 52)))
    await screen.findByText('1–52 of 200')
    expect(tileReads(opened)).toEqual([])
    await user.click(screen.getByRole('button', { name: 'Tiles after' }))
    expect(await screen.findByLabelText(/^BIG-100 · /)).toBeTruthy()
    await waitFor(() => expect(tileReads(opened)).toEqual([
      { scope: 'all', offset: '52', limit: '52' }, { scope: 'all', offset: '104', limit: '52' }]))
  })

  it("opens deep in a place with the round's one read", async () => {
    // Mutation: in RowTiles, arm the read of the page after on arrival too; this test fails.
    const user = userEvent.setup()
    const place = big(1000)
    const opened = renderPage(withRows([place], windowOf(place, 480, 100)), boot, {}, { was: 'BIG-521', scroll: 0 })
    await screen.findByText('521–572 of 1000')
    expect(tileOf('BIG-521').className).toContain('was')
    expect(tileReads(opened)).toEqual([])
    await user.click(screen.getByRole('button', { name: 'Tiles after' }))
    await waitFor(() => expect(tileReads(opened)[0]).toEqual({ scope: 'all', offset: '572', limit: '52' }))
  })

  it('makes the pages beside the one shown inert, so Tab does not slide the view', async () => {
    // a tile of the next page reached with Tab scrolled the hidden view by half a page.
    // Mutation: drop `inert` from the pages; this test fails.
    const place = big(150)
    renderPage(withRows([place], windowOf(place, 0, 150)))
    await screen.findByText('1–52 of 150')
    const pages = [...document.querySelectorAll('.tiles-track > .round-tiles')]
    expect(pages.map((p) => p.hasAttribute('inert'))).toEqual([false, true, true])
  })

  it("reads a row's tiles again once the round was read again, not the arrival's", async () => {
    // after a write, a row folded and opened again drew the tiles of the arrival. Mutation: in
    // RoundMap, keep the seed when its row folds; this test fails.
    const user = userEvent.setup()
    const opened = renderPage()
    await screen.findByText('Payment', ROW)
    await act(() => markStale('POST /api/p/{slug}/rounds/{round_id}/close'))
    const before = tileReads(opened).length
    await flip(user, 'Fold', 'Payment')
    await flip(user, 'Open', 'Payment')
    await waitFor(() => expect(tileReads(opened).length).toBe(before + 1))
  })

  it('re-reads the page shown when the round goes stale', async () => {
    const opened = renderPage()
    await screen.findByText('Payment', ROW)
    expect(tileReads(opened)).toEqual([])
    await act(() => markStale('PUT /api/p/{slug}/rounds/{round_id}/results/{code}'))
    expect(tileReads(opened)).toEqual([{ scope: 'all', offset: '0', limit: '52' }])
    // the round read again leaves the open row's tiles out: the row read its own. Mutation: in
    // RoundPage, send `with_window: true` on every load; this test fails.
    const rounds = opened.sent('GET /api/p/{slug}/round').map(({ url }) => url.searchParams.get('with_window'))
    expect(rounds).toEqual(['true', 'false'])
    expect(tileOf('SAL-002')).toBeTruthy()
  })

  it('says so when a read of tiles fails, and reads them again', async () => {
    // Mutation: in RowTiles, drop `TilesFailed`; this test fails.
    const user = userEvent.setup()
    let fail = true
    const read = tilesRead(page)
    renderPage({ ...page, open: null }, boot, {
      'GET /api/p/{slug}/nodes/{node_id}/tiles': (request) => (fail
        ? new Response(JSON.stringify({ code: 'INTERNAL', message: 'boom', params: {} }), { status: 500 }) : read(request)),
    })
    await screen.findByText('Payment', ROW)
    await flip(user, 'Open', 'Payment')
    expect((await screen.findByRole('alert')).textContent).toContain("Couldn't load the tiles")
    fail = false
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByLabelText(/^SAL-002 · /)).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('moves the switch without reading the round', async () => {
    // Mutation: give useLoad's keys the scope; this test fails.
    const user = userEvent.setup()
    const opened = renderPage()
    await screen.findByText('Payment', ROW)
    expect(roundReads(opened)).toBe(1)
    await user.click(screen.getByRole('radio', { name: /Mine/ }))
    await waitFor(() => expect(screen.queryByLabelText(/^SAL-003 · /)).toBeNull())
    expect(roundReads(opened)).toBe(1)
    expect(tileReads(opened)).toEqual([{ scope: 'mine', offset: '0', limit: '52', at: 'SAL-002' }])
  })

  it("draws Mine's rows alone", async () => {
    const user = userEvent.setup()
    renderPage(withRows([row(2, 'Payment', [tile('SAL-002')]), row(6, 'Returns', [tile('SAL-006', { mine: true }), tile('SAL-007', { mine: true }), tile('SAL-008', { mine: true })])]))
    await screen.findByText('Payment', ROW)
    await user.click(screen.getByRole('radio', { name: /Mine/ }))
    expect(document.querySelectorAll('.round-branch')).toHaveLength(1)
    expect(rowOf('Returns').textContent).toContain('3 yours')
  })

  it("stars the viewer's tiles under All, and draws only theirs under Mine and only the pool's under Pool", async () => {
    // a scope draws its own checks alone. Mutation: in RoundMap, `drawn` from `laid` in place of `scoped`;
    // this test fails on SAL-003.
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Payment', ROW)
    expect(tileOf('SAL-002').querySelector('.mine-star')).toBeTruthy()
    expect(tileOf('SAL-003').querySelector('.mine-star')).toBeNull()
    await user.click(screen.getByRole('radio', { name: /Mine/ }))
    await waitFor(() => expect(screen.queryByLabelText(/^SAL-003 · /)).toBeNull())
    expect(tileOf('SAL-002').querySelector('.mine-star')).toBeNull()
    expect(screen.getByRole('img', { name: 'Right under the section' })).toBeTruthy()
    expect(screen.queryByText('Card', ROW)).toBeNull()
    expect(screen.queryByText('Stock')).toBeNull()
    expect(screen.getByText('2 of 3 are yours')).toBeTruthy()
    await user.click(screen.getByRole('radio', { name: /Pool/ }))
    expect(await screen.findByLabelText(/^SAL-003 · /)).toBeTruthy()
    expect(screen.queryByLabelText(/^SAL-002 · /)).toBeNull()
    expect(screen.queryByRole('img', { name: 'Right under the section' })).toBeNull() // the own row holds none of the pool's
    expect(screen.getByText('1 of 3 in the pool')).toBeTruthy()
  })

  it("says none is yours under Mine when the round holds none of the viewer's", async () => {
    const user = userEvent.setup()
    const rows = sales.rows.map((r) => ({ ...r, mine: 0, tiles: tilesOf(r).map((x) => ({ ...x, mine: false })) }))
    renderPage({ ...page, mine: 0, sections: [{ ...sales, rows }, stock] })
    await screen.findByText('Payment', ROW)
    await user.click(screen.getByRole('radio', { name: /Mine/ }))
    expect(screen.getByText("None of the round's checks are yours")).toBeTruthy()
    expect(document.querySelectorAll('.round-section')).toHaveLength(0)
  })

  it('fades what the show switch leaves out', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Payment', ROW)
    await user.click(screen.getByRole('radio', { name: 'Not checked' }))
    expect(tileOf('SAL-003').className).not.toContain('off')
    expect(tileOf('SAL-002').className).toContain('off')
    await user.click(screen.getByRole('radio', { name: 'With a problem' }))
    expect(tileOf('SAL-002').className).not.toContain('off')
    expect(tileOf('SAL-003').className).toContain('off')
  })

  it('keeps a passed check with an open ticket under "With a problem"', async () => {
    const user = userEvent.setup()
    const retest = row(1, 'Sales', [tile('SAL-001', { result: 'pass', dot: 'retest' }), tile('SAL-002', { result: 'pass' })], { own: true })
    renderPage(withRows([retest], windowOf(retest)))
    await screen.findByLabelText(/^SAL-001 · /)
    await user.click(screen.getByRole('radio', { name: 'With a problem' }))
    expect(tileOf('SAL-001').className).not.toContain('off')
    expect(tileOf('SAL-002').className).toContain('off')
  })

  it('opens a folded section again', async () => {
    const user = userEvent.setup()
    renderPage()
    await user.click(await screen.findByRole('button', { name: 'Fold Sales' }))
    await user.click(screen.getByRole('button', { name: 'Open Sales' }))
    expect(screen.getByText('Payment', ROW)).toBeTruthy()
    expect(readSaved('mapFolds.demo')).toBe('')
  })

  it('folds only the sections it draws with "Fold all"', async () => {
    const user = userEvent.setup()
    renderPage()
    await user.click(await screen.findByRole('button', { name: 'Fold all' }))
    expect(readSaved('mapFolds.demo')).toBe('1')
    expect(screen.getByRole('button', { name: 'Open all' })).toBeTruthy()
  })

  it('folds a section and keeps the fold', async () => {
    const user = userEvent.setup()
    renderPage()
    await user.click(await screen.findByRole('button', { name: 'Fold Sales' }))
    expect(screen.queryByText('Payment', ROW)).toBeNull()
    expect(screen.getByRole('button', { name: 'Open Sales' }).getAttribute('aria-expanded')).toBe('false')
    expect(readSaved('mapFolds.demo')).toBe('1')
    cleanup()
    renderPage()
    expect(await screen.findByRole('button', { name: 'Open Sales' })).toBeTruthy()
    expect(screen.queryByText('Payment', ROW)).toBeNull()
  })

  it('dots what the round leaves out of a held section and shows a disabled branch', async () => {
    const user = userEvent.setup()
    const disabled = row(7, 'Refunds', [tile('SAL-007', { in_round: false })], { is_active: false, in_scope: 1 })
    renderPage(withRows([...sales.rows, disabled]))
    await screen.findByText('Payment', ROW)
    expect(screen.getByText(/in the round 3 of 4/)).toBeTruthy()
    const refunds = rowOf('Refunds')
    expect(refunds.className).toContain('dis')
    expect(within(refunds).getByText('Disabled')).toBeTruthy()
    expect(within(refunds).getByText('—')).toBeTruthy()
    await flip(user, 'Open', 'Refunds')
    expect((await screen.findByLabelText(/^SAL-007 · /)).className).toContain('out')
  })

  it('draws no section the round leaves out', async () => {
    renderPage()
    await screen.findByText('Payment', ROW)
    expect(screen.queryByText('Stock')).toBeNull()
    expect(screen.queryByText('Count', ROW)).toBeNull()
  })

  it('draws no branch the round leaves out of a held section', async () => {
    renderPage(withRows([...sales.rows, row(6, 'Refunds', [tile('SAL-006', { in_round: false })])]))
    await screen.findByText('Payment', ROW)
    expect(screen.queryByText('Refunds', ROW)).toBeNull()
    expect(screen.queryByLabelText(/^SAL-006 · /)).toBeNull()
  })

  it('keeps a branch the round holds partly, with its out tile striped', async () => {
    const partly = row(6, 'Returns', [tile('SAL-006'), tile('SAL-007', { in_round: false })])
    renderPage(withRows([...sales.rows, partly], windowOf(partly)))
    await screen.findByText('Returns', ROW)
    expect(within(rowOf('Returns')).getByText('in the round 1 of 2')).toBeTruthy()
    expect(tileOf('SAL-006').className).not.toContain('out')
    expect(tileOf('SAL-007').className).toContain('out')
  })

  it('stripes a tile out of the round, apart from an unchecked one, and names it in the legend', async () => {
    renderPage()
    expect(await screen.findByText('out of the round')).toBeTruthy()
    expect(document.querySelector('.round-key .tile.key.out')).toBeTruthy()
    expect(tiles).toMatch(/^\.tile\.out \{[^}]*repeating-linear-gradient/m)
    expect(tiles).not.toMatch(/^\.tile\.out \{[^}]*dotted/m)
  })

  it('counts the sections the round holds in the map\'s head', async () => {
    renderPage()
    await screen.findByText('Payment', ROW)
    expect(screen.getByText(/3 checks in 1 of 2 sections/)).toBeTruthy()
  })

  // 08c's review. Mutation: in RoundMap, count `drawn` in the head in place of `holding`; this test fails under Mine.
  it("keeps the head's count under Mine, where a section with none of the viewer's is not drawn", async () => {
    const user = userEvent.setup()
    const other: MapSection = { ...sales, id: 9, title: 'Other', rows: [row(9, 'Lane', [tile('OTH-001')])] }
    renderPage({ ...page, sections: [sales, other] })
    await screen.findByText('Payment', ROW)
    const head = () => document.querySelector('.map-head .muted')!.textContent
    expect(head()).toBe('4 checks')
    await user.click(screen.getByRole('radio', { name: /Mine/ }))
    expect(screen.queryByText('Other')).toBeNull()
    expect(head()).toBe('4 checks')
  })

  // a disabled section is out of the round, and is still drawn under All, faded, with
  // no count; the round chose it. Mutation: in RoundMap's `drawn`, read `leftOut` for `outOfScope`; this test fails
  // on "Gone".
  // 08e: a round that did not choose a disabled section or branch does not draw it; enabled, it
  // would vanish, as it is not in the round. Mutations: in RoundMap, draw `!section.is_active ||` again, or a row
  // `disabled ||` again; this test fails on each.
  it('draws no disabled section or branch outside what the round chose', async () => {
    const away: MapSection = {
      ...sales, id: 9, title: 'Away', is_active: false, in_round: 0, in_scope: 0, mine: 0, pool: 0, total: 1, open_bugs: 0, prerequisites: null,
      rows: [row(9, 'Away', [tile('AWY-001', { in_round: false })], { own: true, in_round: 0, in_scope: 0 })],
    }
    const aside = row(8, 'Aside', [tile('SAL-008', { in_round: false })], { is_active: false, in_scope: 0 })
    renderPage({ ...page, sections: [{ ...sales, rows: [...sales.rows, aside] }, away] })
    await screen.findByText('Payment', ROW)
    expect(screen.queryByText('Away', { selector: 'b' })).toBeNull()
    expect(screen.queryByText('Aside', ROW)).toBeNull()
  })

  it('draws a disabled section faded under All, with no count, and not under Mine or Pool', async () => {
    const user = userEvent.setup()
    const gone: MapSection = {
      ...sales, id: 9, title: 'Gone', is_active: false, in_round: 0, in_scope: 1, mine: 0, pool: 0, total: 1, open_bugs: 0, prerequisites: null,
      rows: [row(9, 'Gone', [tile('GON-001', { in_round: false, result: 'pass' })], { own: true, in_round: 0, in_scope: 1 })],
    }
    renderPage({ ...page, sections: [sales, gone] })
    const block = (await screen.findByText('Gone', { selector: 'b' })).closest('.round-section') as HTMLElement
    expect(block.className).toContain('dis')
    expect(within(block).getAllByText('Disabled').length).toBeGreaterThan(0)
    // its head is dimmed but for its amber tag: the title was white and read as active. Mutation: in
    // tiles.css, drop the selector `.round-section.dis .round-section-h > :not(.badge)`; this test fails here.
    expect(tiles).toMatch(/\.round-section\.dis \.round-section-h > :not\(\.badge\)[,{ ]/)
    expect(within(block).queryByText(/in the round/)).toBeNull()
    expect(within(block).queryByText(/checked/)).toBeNull()
    await user.click(within(block).getByRole('button', { name: 'Open Right under the section' }))
    expect((await screen.findByLabelText(/^GON-001 · /)).className).toContain('out')
    expect(screen.getByText(/3 checks in 1 of 2 sections/)).toBeTruthy()
    await user.click(screen.getByRole('radio', { name: /Mine/ }))
    expect(screen.queryByText('Gone', { selector: 'b' })).toBeNull()
    await user.click(screen.getByRole('radio', { name: /Pool/ }))
    expect(screen.queryByText('Gone', { selector: 'b' })).toBeNull()
  })

  it('draws every section with no round in view', async () => {
    const frame: Bootstrap = { ...boot, round_in_view: null }
    renderPage({ ...page, round: null, next_code: null, mine: 0, pool: 0, attention: [], activity: [] }, frame)
    await screen.findByText('Payment', ROW)
    expect(screen.getByText('Stock')).toBeTruthy()
    expect(screen.queryByText(/ in \d+ of \d+ sections/)).toBeNull()
  })

  it('asks for a round with none in view, and enters one', async () => {
    const user = userEvent.setup()
    const running = [1, 2].map((id) => ({ ...boot.round_menu.running[0], id, number: id, title: `Round ${id}` }))
    const frame: Bootstrap = { ...boot, round_in_view: null, round_menu: { running, last_closed: null } }
    const opened = renderPage({ ...page, round: null, next_code: null, mine: 0, pool: 0, attention: [], activity: [] }, frame, {
      'POST /api/p/{slug}/rounds/{round_id}/enter': boot.round_in_view!,
    })
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe('Choose a round')
    expect(screen.queryByRole('link', { name: /Continue/ })).toBeNull()
    expect(screen.queryByText(/of them in your queue/)).toBeNull()
    await user.click(screen.getAllByRole('button', { name: 'Enter' })[1])
    await waitFor(() => expect(opened.calls().includes('POST /api/p/demo/rounds/2/enter')).toBe(true))
  })

  it('says none runs, and offers to start one', async () => {
    const frame: Bootstrap = { ...boot, round_in_view: null, round_menu: { running: [], last_closed: null }, allowed_commands: [...boot.allowed_commands, 'start_rounds'] }
    renderPage({ ...page, round: null, next_code: null, attention: [], activity: [] }, frame)
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe('No running round')
    expect(screen.getByRole('link', { name: /Start rounds/ }).getAttribute('href')).toBe('/p/demo/releases?form=start')
  })

  it('floats the hover card with the tickets it opened', async () => {
    const user = userEvent.setup()
    renderPage()
    await screen.findByText('Payment', ROW)
    expect(screen.queryByRole('tooltip')).toBeNull()
    fireEvent.mouseOver(tileOf('SAL-002'))
    const card = within(await screen.findByRole('tooltip'))
    expect(card.getByText('Title of SAL-002')).toBeTruthy()
    expect(await card.findByText(/Sales › Payment · .* · In your queue/)).toBeTruthy()
    expect(await card.findByText('The card was refused')).toBeTruthy()
    expect(card.getByText('Came out of it')).toBeTruthy()
    expect(card.getByText('BUG-001').closest('a')!.getAttribute('href')).toBe('/p/demo/tickets/BUG-001')
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('tooltip')).toBeNull()
    // the tile reached with Tab shows its card at once
    fireEvent.focus(tileOf('SAL-003'))
    expect(await screen.findByRole('tooltip')).toBeTruthy()
  })

  it("a tile's card reads its facts when it opens, and the page's read carries none", async () => {
    // mutation — in TileCardHost.tsx, delete the call of useFacts' read; this test fails.
    const read = vi.fn(() => facts('SAL-002', { note: 'it broke' }))
    const opened = renderPage(page, boot, { 'GET /api/p/{slug}/tiles/{code}': read })
    await screen.findByText('Payment', ROW)
    expect(read).not.toHaveBeenCalled()
    fireEvent.mouseOver(tileOf('SAL-002'))
    const card = within(await screen.findByRole('tooltip'))
    expect(card.getByText('Title of SAL-002')).toBeTruthy()
    expect(await card.findByText('it broke')).toBeTruthy()
    const asked = opened.sent('GET /api/p/{slug}/tiles/{code}').map(({ url }) => url.pathname)
    expect(asked).toEqual(['/api/p/demo/tiles/SAL-002'])
  })

  it('places the card above its tile again when its facts make it taller', async () => {
    // placed while it held its title alone, the card grew down over its tile when the facts came
    const tall = (el: HTMLElement) => (el.classList.contains('tile-card') ? (el.querySelector('.tc-note') ? 240 : 100) : 0)
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) { return tall(this) })
    const rect = Element.prototype.getBoundingClientRect
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      return this.matches('[data-code]') ? new DOMRect(100, 500, 40, 40) : rect.call(this)
    })
    renderPage()
    await screen.findByText('Payment', ROW)
    fireEvent.mouseOver(tileOf('SAL-002'))
    const card = await screen.findByRole('tooltip')
    await within(card).findByText('The card was refused')
    // above the tile, its bottom 10px over the tile's top: 500 − 240 − 10
    await waitFor(() => expect(card.style.getPropertyValue('--top')).toBe('250px'))
  })

  it('shows the hover card without drawing the tiles again', async () => {
    renderPage()
    await screen.findByText('Payment', ROW)
    const drawn = vi.mocked(Tile).mock.calls.length
    fireEvent.mouseOver(tileOf('SAL-002'))
    await screen.findByRole('tooltip')
    expect(vi.mocked(Tile).mock.calls.length).toBe(drawn)
  })

  it('lists what needs attention and opens it with the way back', async () => {
    const user = userEvent.setup()
    renderPage()
    expect((await screen.findByRole('tab', { name: /Attention/ })).getAttribute('aria-selected')).toBe('true')
    const side = within(await screen.findByRole('tabpanel'))
    expect(side.getByText("In Omar's pool, no developer took it")).toBeTruthy()
    expect(side.getByText('No vouchers in the test data')).toBeTruthy()
    await user.click(side.getByText('Pay with a gift voucher'))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/checks/SAL-010')
    expect(JSON.parse(screen.getByTestId('where').dataset.state!).from[0].to).toBe('/p/demo')
  })

  it("shows the round's recent activity in its tab", async () => {
    const user = userEvent.setup()
    renderPage()
    await user.click(await screen.findByRole('tab', { name: 'Recent activity' }))
    const side = within(screen.getByRole('tabpanel'))
    expect(side.getAllByText(/^Person \d$/)).toHaveLength(3)
    expect(side.queryByText('Pay with a gift voucher')).toBeNull() // the other tab's cards are not drawn
  })

  it('counts what needs attention on its tab', async () => {
    renderPage()
    const tab = await screen.findByRole('tab', { name: /Attention/ })
    expect(tab.textContent).toMatch(new RegExp(`${page.attention.length}$`))
  })
})

describe("the map's acts", () => {
  /** The frame of a tester who may take a part. */
  const frame: Bootstrap = { ...boot, allowed_commands: [...boot.allowed_commands, 'take_part'] }
  /** The page of a running round the owner may assign in, started by someone else (99). */
  const running: RoundPageData = { ...page, round: { ...page.round!, status: 'running', allowed_actions: ['assign_part'] }, started_by_id: 99 }

  /** Return the page with the named row's `pool` and `mine` patched. */
  const withRow = (name: string, patch: Partial<MapBranch>, over: RoundPageData = running): RoundPageData => ({
    ...over,
    sections: over.sections.map((section) => ({ ...section, rows: section.rows.map((r) => (r.title === name && !r.own ? { ...r, ...patch } : r)) })),
  })

  const routes: StubRoutes = {
    'GET /api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks': [{ code: 'SAL-002', branch: 'Payment' }],
    'POST /api/p/{slug}/rounds/{round_id}/parts/take': boot.round_in_view!,
  }

  /** Return the labels of the open menu named so. */
  const labels = async (name: string) => within(await screen.findByRole('menu', { name })).getAllByRole('menuitem').map((act) => act.textContent)

  it('a right click on a branch offers what the round allows and the person holds', async () => {
    renderPage(withRow('Payment', { pool: 3, mine: 0 }), frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(rowOf('Payment'))
    expect(await labels('Payment')).toEqual(['Take them', 'Assign', 'Edit in the library'])
  })

  it("a branch the person holds offers its give back, but not to the round's starter", async () => {
    renderPage(withRow('Payment', { pool: 0, mine: 2 }), frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(rowOf('Payment'))
    expect(await labels('Payment')).toContain('Give back')
    cleanup()
    renderPage(withRow('Payment', { pool: 0, mine: 2 }, { ...running, started_by_id: member.id }), frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(rowOf('Payment'))
    expect(await labels('Payment')).not.toContain('Give back')
  })

  it('the ⋯ opens the same acts', async () => {
    const user = userEvent.setup()
    renderPage(withRow('Payment', { pool: 3, mine: 0 }), frame, routes)
    await user.click(await screen.findByRole('button', { name: 'Acts of Payment' }))
    expect(await labels('Acts of Payment')).toEqual(['Take them', 'Assign', 'Edit in the library'])
  })

  it("a section's head has its menu, and a section's own checks and a disabled branch none", async () => {
    const off = row(6, 'Refunds', [tile('SAL-030')], { is_active: false })
    renderPage({ ...running, sections: [{ ...sales, rows: [...sales.rows, off] }] }, frame, routes)
    await screen.findByText('Refunds', ROW)
    expect(screen.getByRole('button', { name: 'Acts of Sales' })).toBeTruthy()
    fireEvent.contextMenu(screen.getByRole('link', { name: 'Sales' }))
    expect(await screen.findByRole('menu', { name: 'Sales' })).toBeTruthy()
    const own = document.querySelector<HTMLElement>('.round-branch.own')!
    expect(within(own).queryByRole('button', { name: /^Acts of / })).toBeNull()
    expect(within(rowOf('Refunds')).queryByRole('button', { name: /^Acts of / })).toBeNull()
  })

  it('a closed round offers the edit alone', async () => {
    renderPage(withRow('Payment', { pool: 3, mine: 2 }, { ...running, round: { ...running.round!, status: 'closed' } }), frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(rowOf('Payment'))
    expect(await labels('Payment')).toEqual(['Edit in the library'])
  })

  it("Assign opens today's form under the branch's line", async () => {
    const user = userEvent.setup()
    renderPage(withRow('Payment', { pool: 3, mine: 0 }), frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(rowOf('Payment'))
    await user.click(within(await screen.findByRole('menu', { name: 'Payment' })).getByRole('menuitem', { name: 'Assign' }))
    const form = await within(rowOf('Payment')).findByRole('group', { name: /Assign the branch “Payment” · round/ })
    const tiles = rowOf('Payment').querySelector('.row-tiles')!
    expect(form.compareDocumentPosition(tiles) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(document.querySelectorAll('.place-act')).toHaveLength(1)
  })

  it("Take them reads the pool's checks and opens the take form", async () => {
    const user = userEvent.setup()
    const opened = renderPage(withRow('Payment', { pool: 3, mine: 0 }), frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(rowOf('Payment'))
    await user.click(within(await screen.findByRole('menu', { name: 'Payment' })).getByRole('menuitem', { name: 'Take them' }))
    const form = await screen.findByRole('group', { name: /Take from the branch “Payment”/ })
    expect(within(form).getByText('SAL-002')).toBeTruthy()
    const read = opened.sent('GET /api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks')[0].url
    expect(read.searchParams.get('held')).toBe('pool')
  })

  it('a right click on a tile reads its card and offers what the server allows', async () => {
    const read = vi.fn(() => facts('SAL-002', { allowed_actions: ['take_part'] }))
    const opened = renderPage(running, frame, { ...routes, 'GET /api/p/{slug}/tiles/{code}': read })
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(tileOf('SAL-002'))
    expect(await labels('SAL-002')).toEqual(['Open', 'Take it', 'Edit in the library'])
    const asked = opened.sent('GET /api/p/{slug}/tiles/{code}').map(({ url }) => url.pathname)
    expect(asked).toEqual(['/api/p/demo/tiles/SAL-002'])
  })

  it('Take it takes the check at once', async () => {
    const user = userEvent.setup()
    const opened = renderPage(running, frame, { ...routes, 'GET /api/p/{slug}/tiles/{code}': facts('SAL-002', { allowed_actions: ['take_part'] }) })
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(tileOf('SAL-002'))
    await user.click(within(await screen.findByRole('menu', { name: 'SAL-002' })).getByRole('menuitem', { name: 'Take it' }))
    await waitFor(() => {
      const takes = opened.sent('POST /api/p/{slug}/rounds/{round_id}/parts/take')
      expect(takes.map(({ body }) => body)).toEqual([{ check_code: 'SAL-002' }])
    })
  })

  it('Edit in the library opens the check in edit with the way back', async () => {
    const user = userEvent.setup()
    renderPage(running, frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.contextMenu(tileOf('SAL-002'))
    await user.click(within(await screen.findByRole('menu', { name: 'SAL-002' })).getByRole('menuitem', { name: 'Edit in the library' }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/library?place=2&check=SAL-002&edit=1')
    expect(JSON.parse(screen.getByTestId('where').dataset.state!).from.at(-1).to).toBe('/p/demo')
  })

  it('a menu that opens and closes draws no tile again', async () => {
    // the review of 07: the map's context changed with each menu and form, and drew every open row's tiles again.
    // Mutation: give the provider a new acts object each render; this fails.
    renderPage(withRow('Payment', { pool: 3, mine: 0 }), frame, routes)
    await screen.findByText('Payment', ROW)
    const drawn = vi.mocked(Tile).mock.calls.length
    fireEvent.contextMenu(rowOf('Payment'))
    await screen.findByRole('menu', { name: 'Payment' })
    fireEvent.keyDown(document, { key: 'Escape' })
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
    expect(vi.mocked(Tile).mock.calls.length).toBe(drawn)
  })

  it("the map's card names its right click", async () => {
    renderPage(running, frame, routes)
    await screen.findByText('Payment', ROW)
    fireEvent.mouseOver(tileOf('SAL-003'))
    const card = within(await screen.findByRole('tooltip'))
    expect(card.getByText('Click the tile to open it, or right click for its acts')).toBeTruthy()
  })
})
