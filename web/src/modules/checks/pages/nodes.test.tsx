// nodes.test.tsx: a section's or branch's page and its checks' cells. The checks' first page is the library (library.test.tsx).
import { act, cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Bootstrap, NodeDetail, TicketRow } from '../../../lib/types'
import { boot, checkRow, counts, nodeDetail, nodePage, nodeRoutes, placeRow, refusal, type NodeStub, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { NodePage } from './NodePage'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('a check in several product languages as a cell', () => {
  const counts = { total: 2, tested: 1, passed: 1, failed: 0, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 0, open_tickets: 0, last_tested_at: null }
  const section: NodeStub = {
    id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
    is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
    updated: null, counts, children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-003', tickets: [],
    ticket_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
    checks: [
      checkRow({ code: 'USR-001', result: 'pass', languages_taken: 2, languages_recorded: 1 }),
      checkRow({ id: 2, code: 'USR-002', result: 'pass', languages_taken: 2, languages_recorded: 2 }),
      checkRow({ id: 3, code: 'USR-003', result: null, languages_taken: 1, languages_recorded: 0 }),
    ],
  }

  it('a check with a language left says how many are recorded', async () => {
    openAt('/p/demo/nodes/1', { node: <NodePage /> }, nodeRoutes(section))
    expect(await screen.findByText('1 of 2 languages')).toBeTruthy()
    // the twins: every language recorded, and a check with one language, say nothing
    expect(screen.getAllByText(/of \d languages?$/)).toHaveLength(1)
  })
})

describe('a partial check as a cell', () => {
  it('a field check partial by its languages shows no steps fraction', async () => {
    const counts = { total: 2, tested: 2, passed: 2, failed: 0, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 2, open_tickets: 0, last_tested_at: null }
    const section: NodeStub = {
      id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
      is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
      updated: null, counts, children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-003', tickets: [],
      ticket_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
      checks: [
        checkRow({ code: 'USR-001', result: 'pass', partial: true, languages_taken: 2, languages_recorded: 1, steps_total: 1, steps_recorded: 0 }),
        checkRow({ id: 2, code: 'USR-002', check_kind: 'scenario', result: 'fail', partial: true, steps_total: 2, steps_recorded: 1 }),
      ],
    }
    openAt('/p/demo/nodes/1', { node: <NodePage /> }, nodeRoutes(section))
    // the twin: a scenario partial by its steps keeps its fraction
    expect(await screen.findByText('Partial · 1 of 2')).toBeTruthy()
    const cell = screen.getByText('USR-001').closest('.place-cell') as HTMLElement
    expect(within(cell).getByText('Partial')).toBeTruthy()
    expect(within(cell).queryByText(/Partial ·/)).toBeNull()
  })
})

describe("a check outside the round's languages as a cell", () => {
  it("a check outside the round's languages says so in its cell", async () => {
    const counts = { total: 1, tested: 0, passed: 0, failed: 0, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 0, open_tickets: 0, last_tested_at: null }
    const section: NodeStub = {
      id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
      is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
      updated: null, counts, children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-001', tickets: [],
      ticket_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
      checks: [
        checkRow({ code: 'USR-001' }),
        checkRow({ id: 2, code: 'USR-002', in_scope: false, languages_taken: 0 }),
        checkRow({ id: 3, code: 'USR-003', in_scope: false, languages_taken: 1 }),
      ],
    }
    openAt('/p/demo/nodes/1', { node: <NodePage /> }, nodeRoutes(section))
    expect(await screen.findByText("Not in the round's languages")).toBeTruthy()
    // the twin: a check out of the scope keeps its own words
    expect(screen.getAllByText('Not in the round')).toHaveLength(1)
  })
})

/** Draw a section's or branch's page in the frame, with a stand-in for the check's page, and return the calls the page sent. */
function renderPlace(node: NodeStub, frame: Bootstrap = boot, routes: StubRoutes = {}) {
  return openAt(`/p/demo/nodes/${node.id}`, { node: <NodePage />, check: <div>the check page</div> },
    { 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, ...nodeRoutes(node), ...routes })
}

/** A ticket of a place's list: a new bug. */
const ticketRow = (over: Partial<TicketRow>): TicketRow => ({
  id: 1, code: 'BUG-001', kind: 'bug', title: 'x', parent_code: null, parent_kind: null, depth: 0, check_code: null, crumbs: [],
  priority: null, severity: null, status: 'new', close_reason: null, resolution: null, reopen_count: 0, stale_days: null,
  created_at: '2026-10-06T10:00:00+00:00', created_by: 'ليث', held_by: null, ...over,
})

describe("a place's open tickets", () => {
  // "Open" is the status lookup's `is_open`, awaiting retest included, as the tickets' own "Open" chip counts it.
  // Mutation: put `&& r.status !== 'awaiting_retest'` back in NodePage's count; the page says 2.
  it('counts a ticket awaiting its retest, and leaves out a closed and a deferred one', async () => {
    renderPlace(nodeDetail({
      tickets: [ticketRow({ id: 1, code: 'BUG-001' }), ticketRow({ id: 2, code: 'BUG-002', status: 'awaiting_retest' }),
        ticketRow({ id: 3, code: 'BUG-003', status: 'closed', close_reason: 'fixed' }), ticketRow({ id: 4, code: 'ENH-001', kind: 'enhancement', status: 'deferred' })],
    }))
    expect(await screen.findByText('Open tickets here: 2')).toBeTruthy()
  })
})

describe("a place's ticket tabs", () => {
  /** The frame whose deferred status takes these kinds, as the status lookup says it. */
  const deferring = (kinds: NonNullable<Bootstrap['lookups']['ticket_statuses'][number]['kinds']>): Bootstrap => ({
    ...boot, lookups: { ...boot.lookups, ticket_statuses: boot.lookups.ticket_statuses.map((s) => (s.code === 'deferred' ? { ...s, kinds } : s)) },
  })
  const chips = () => [...document.querySelectorAll('.chips .chip')].map((chip) => chip.firstChild?.textContent)

  // Which kinds are deferred is the status lookup's `kinds`, not a rule of the page.
  // Mutation: put `kind !== 'bug' ||` back for the deferred status in TicketFilters; the feature-only lookup still offers it to an enhancement.
  it("offers Deferred to the kinds the status lookup names, and to no other", async () => {
    const frame = deferring(['feature'])
    const at = (tab: string) => openAt(`/p/demo/nodes/1?tab=${tab}`, { node: <NodePage /> }, { 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, ...nodeRoutes(nodeDetail()) })
    at('feature')
    await screen.findByRole('button', { name: /Add ticket/ })
    expect(chips()).toContain('Deferred')
    cleanup()
    at('enhancement')
    await screen.findByRole('button', { name: /Add ticket/ })
    expect(chips()).not.toContain('Deferred')
    cleanup()
    // the twin: a lookup that names the enhancement offers it
    const both = deferring(['enhancement', 'feature'])
    openAt('/p/demo/nodes/1?tab=enhancement', { node: <NodePage /> }, { 'GET /api/p/{slug}/bootstrap': both, 'GET /api/p/{slug}/counts': both, ...nodeRoutes(nodeDetail()) })
    await screen.findByRole('button', { name: /Add ticket/ })
    expect(chips()).toContain('Deferred')
  })
})

/** Return whether `a` comes before `b` in the page. */
const before = (a: HTMLElement, b: HTMLElement) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)

describe("a section's page", () => {
  const section = nodeDetail({
    counts: counts({ total: 3, tested: 1, failed: 1 }),
    children: [placeRow({ id: 2, title: 'Payment', counts: counts({ total: 2, tested: 1, failed: 1, last_tested_at: '2026-10-15T20:20:00+00:00' }) })],
    checks: [checkRow({ id: 1, code: 'USR-001', element: 'the section itself' }), checkRow({ id: 2, code: 'USR-002', node_id: 2, element: 'cash', result: 'fail' }),
      checkRow({ id: 3, code: 'USR-003', node_id: 2, element: 'coupon' })],
  })

  it("draws a section's branches table and each branch's cells", async () => {
    renderPlace(section)
    expect(await screen.findByText(/^Section · 1 branch · 3 checks · 0 of them in your queue/)).toBeTruthy()
    const link = screen.getByRole('link', { name: /Payment/ })
    expect(link.getAttribute('href')).toBe('/p/demo/nodes/2')
    // the branch's row: its progress, and the failure as a badge
    const row = link.closest('.place-brow') as HTMLElement
    expect(within(row).getByText('1 / 2')).toBeTruthy()
    expect(within(row).getByText('1', { selector: '.badge' })).toBeTruthy()
    // the section's own come first, under "Right under the section", open on arrival; the branch is folded
    const own = screen.getByText('the section itself')
    expect(screen.getByText('Right under the section')).toBeTruthy()
    expect(before(own, link)).toBe(true)
    expect(screen.queryByText('cash')).toBeNull()
    // its row opens it: its checks are cells under the row, and the section's own stay open
    await userEvent.setup().click(row)
    const cash = await screen.findByText('cash')
    expect(before(link, cash)).toBe(true)
    expect(screen.getByText('coupon').closest('.place-cell')!.getAttribute('href')).toBe('/p/demo/checks/USR-003')
    expect(screen.getByText('the section itself')).toBeTruthy()
  })

  it("draws a branch's cells, then its sub-branch's", async () => {
    const branch = nodeDetail({
      id: 2, parent_id: 1, title: 'Payment', crumbs: [{ id: 1, title: 'Sales' }, { id: 2, title: 'Payment' }],
      counts: counts({ total: 2 }), children: [placeRow({ id: 3, title: 'Card', depth: 2 })],
      checks: [checkRow({ id: 1, code: 'USR-001', node_id: 2, element: 'cash' }), checkRow({ id: 2, code: 'USR-002', node_id: 3, element: 'declined card' })],
    })
    renderPlace(branch)
    expect(await screen.findByText(/^Branch in .Sales. · 2 checks · prefix USR/)).toBeTruthy()
    // the path: the round, the section as a link, the branch plain
    const path = screen.getByRole('navigation', { name: 'Path' })
    expect(within(path).getByRole('link', { name: 'Sales' }).getAttribute('href')).toBe('/p/demo/nodes/1')
    expect(within(path).getByText('Payment').getAttribute('aria-current')).toBe('page')
    // the branch's own cells are drawn; the sub-branch is folded until its row opens it
    const cash = screen.getByText('cash'), sub = screen.getByRole('link', { name: /Card/ })
    expect(screen.queryByText('declined card')).toBeNull()
    await userEvent.setup().click(sub.closest('.place-brow') as HTMLElement)
    const declined = await screen.findByText('declined card')
    expect(before(cash, sub)).toBe(true)
    expect(before(sub, declined)).toBe(true)
  })

  it('dims the checks out of the round and says how many it holds', async () => {
    renderPlace(nodeDetail({
      counts: counts({ total: 2 }),
      checks: [checkRow({ id: 1, code: 'USR-001' }), checkRow({ id: 2, code: 'USR-002', in_scope: false })],
    }))
    expect(await screen.findByText('in the round 1 of 2')).toBeTruthy()
    const out = screen.getByText('USR-002').closest('.place-cell') as HTMLElement
    expect(out.className).toContain('out')
    expect(within(out).getByText('Not in the round')).toBeTruthy()
    // the twin: the check the round holds is not dimmed
    expect((screen.getByText('USR-001').closest('.place-cell') as HTMLElement).className).not.toContain('out')
  })

  it('picks a check without opening it', async () => {
    const user = userEvent.setup()
    renderPlace(nodeDetail({ counts: counts({ total: 1 }), checks: [checkRow({ id: 1, code: 'USR-001' })] }),
      { ...boot, round_in_view: { ...boot.round_in_view!, allowed_actions: ['assign_part'] } })
    await user.click(await screen.findByRole('button', { name: 'More' }))
    // 08f: disabling is the library's alone
    expect(screen.queryByRole('menuitem', { name: /Disable|Enable/ })).toBeNull()
    await user.click(screen.getByRole('menuitem', { name: 'Pick checks to assign' }))
    await user.click(screen.getByRole('checkbox', { name: 'USR-001' }))
    expect(screen.getByText('Picked 1')).toBeTruthy()
    expect(screen.queryByText('the check page')).toBeNull()
    // the twin: the cell itself opens the check
    await user.click(screen.getByText('USR-001'))
    expect(await screen.findByText('the check page')).toBeTruthy()
  })
})

describe('the prerequisites band', () => {
  const own = { id: 11, title: 'a test card', location: 'Settings', reason: 'the payment needs one', is_active: true, ticked: false }
  const inherited = { id: 10, title: 'an open shift', location: null, reason: null, is_active: true, ticked: true }
  const branch = (groups: NodeDetail['prerequisites']) => nodeDetail({
    id: 2, parent_id: 1, title: 'Payment', crumbs: [{ id: 1, title: 'Sales' }, { id: 2, title: 'Payment' }], prerequisites: groups,
  })
  const groups = [
    { place: { id: 2, title: 'Payment' }, own: true, reaches: 1, prerequisites: [own] },
    { place: { id: 1, title: 'Sales' }, own: false, reaches: 1, prerequisites: [inherited] },
  ]

  it('groups the prerequisites by where each comes from, the own first, and ticks an inherited one', async () => {
    const user = userEvent.setup()
    const fetched = renderPlace(branch(groups), boot, { 'PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}': undefined })
    expect(await screen.findByText('Prerequisites in round 1')).toBeTruthy()
    expect(screen.getByText('1 of 2 ready')).toBeTruthy()
    const itself = screen.getByText('Payment', { selector: 'bdi' }), from = screen.getByText(/Inherited from/)
    expect(before(itself, from)).toBe(true)
    expect(within(from).getByRole('link', { name: 'Sales' }).getAttribute('href')).toBe('/p/demo/nodes/1')
    expect(before(screen.getByText('a test card'), from)).toBe(true)
    // the inherited one is ticked where it was written, and is unticked here with the section's own id
    const box = screen.getByRole('checkbox', { name: 'an open shift' })
    expect(box.getAttribute('aria-checked')).toBe('true')
    await user.click(box)
    await waitFor(() => {
      const call = fetched.sent('PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}').find(({ url }) => url.pathname === '/api/p/demo/rounds/1/prerequisites/10')
      expect(call!.body).toEqual({ ticked: false })
    })
  })

  it('unticks a row the moment its text is pressed, before the save answers', async () => {
    const user = userEvent.setup()
    const fetched = renderPlace(branch(groups), boot, { 'PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}': undefined })
    await screen.findByText('1 of 2 ready')
    // the save waits until it is let go, so a tick drawn meanwhile was drawn before its answer
    const answer = fetched.fetch.getMockImplementation()!
    let letGo = () => {}
    fetched.fetch.mockImplementation((url, init) => init?.method === 'PUT' ? new Promise((done) => { letGo = () => done(answer(url, init)) }) : answer(url, init))
    await user.click(screen.getByText('an open shift'))
    expect(screen.getByRole('checkbox', { name: 'an open shift' }).getAttribute('aria-checked')).toBe('false')
    expect(screen.getByText('0 of 2 ready')).toBeTruthy()
    await waitFor(() => expect(fetched.calls().includes('PUT /api/p/demo/rounds/1/prerequisites/10')).toBe(true))
    await act(async () => letGo())
  })

  it('keeps two quick ticks drawn until the page has read both', async () => {
    const user = userEvent.setup()
    const server: Record<number, boolean> = { 11: false, 10: true }
    const read = () => branch(groups.map((g) => ({ ...g, prerequisites: g.prerequisites.map((p) => ({ ...p, ticked: server[p.id] })) })))
    const fetched = renderPlace(read(), boot, {
      'GET /api/p/{slug}/nodes/{node_id}': () => nodePage(read()),
      'PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}': ({ url, body }) => {
        server[Number(url.pathname.split('/').at(-1))] = (body as { ticked: boolean }).ticked
      },
    })
    await screen.findByText('1 of 2 ready')
    // every save and every reading again waits until it is let go, one by one in the order they were sent
    const answer = fetched.fetch.getMockImplementation()!
    const held: (() => void)[] = []
    fetched.fetch.mockImplementation((url, init) => new Promise((done) => { held.push(() => done(answer(url, init))) }))
    const letGo = async (n: number) => { await waitFor(() => expect(held.length).toBeGreaterThan(n)); held[n]() }
    const box = (name: string) => screen.getByRole('checkbox', { name }).getAttribute('aria-checked')
    await user.click(screen.getByText('an open shift'))
    await user.click(screen.getByText('a test card'))
    await letGo(0)
    await letGo(1)
    // the first save's reading again lands after the second's was sent, so it is dropped: the first tick must stay
    await letGo(2)
    await waitFor(() => expect(held.length).toBe(4))
    // a dropped tick would redraw "an open shift" as ticked: both ready, and the band would fold
    expect(screen.queryByText('2 of 2 ready')).toBeNull()
    expect([box('a test card'), box('an open shift')]).toEqual(['true', 'false'])
    await letGo(3)
    await waitFor(() => expect(screen.getByText('1 of 2 ready')).toBeTruthy())
    expect([box('a test card'), box('an open shift')]).toEqual(['true', 'false'])
  })

  it('puts a tick back when its save is refused', async () => {
    const user = userEvent.setup()
    renderPlace(branch(groups), boot, {
      'PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}': refusal(409, 'ROUND_CLOSED', 'Round 1 is closed'),
    })
    await user.click(await screen.findByRole('checkbox', { name: 'a test card' }))
    expect(await screen.findByText('Round 1 is closed')).toBeTruthy()
    expect(screen.getByRole('checkbox', { name: 'a test card' }).getAttribute('aria-checked')).toBe('false')
  })

  it("links to the place's panel in the library and writes nothing", async () => {
    const withProject = [...groups, { place: null, own: false, reaches: 4, prerequisites: [{ ...inherited, id: 9, title: 'the server runs' }] }]
    renderPlace(branch(withProject))
    const link = await screen.findByRole('link', { name: 'Written in the library' })
    expect(link.getAttribute('href')).toBe('/p/demo/library?place=2&pre=1')
    // no add button and no fields: the band only reads and ticks
    expect(screen.queryByRole('button', { name: 'Prerequisite' })).toBeNull()
    expect(screen.queryByRole('textbox')).toBeNull()
    // the project's own is named "the project", with no page to link to
    expect(screen.getByText('the project', { selector: 'bdi' }).closest('a')).toBeNull()
    expect(screen.getByRole('checkbox', { name: 'the server runs' })).toBeTruthy()
  })

  it('folds the band once every prerequisite is ticked', async () => {
    const user = userEvent.setup()
    renderPlace(branch([{ place: { id: 1, title: 'Sales' }, own: false, reaches: 1, prerequisites: [inherited] }]))
    expect(await screen.findByText('1 of 1 ready')).toBeTruthy()
    expect(screen.queryByRole('checkbox', { name: 'an open shift' })).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Show them' }))
    expect(screen.getByRole('checkbox', { name: 'an open shift' })).toBeTruthy()
    // the twin: with one still to tick, the band is open
    cleanup()
    renderPlace(branch(groups))
    expect(await screen.findByRole('checkbox', { name: 'a test card' })).toBeTruthy()
  })
})

describe('a place folded to its row, its checks read by the act', () => {
  /** A section with two branches: Payment, with `n` checks, the first failed, and Delivery, with one. */
  const section = (n: number) => nodeDetail({
    counts: counts({ total: n + 1 }),
    children: [placeRow({ id: 2, title: 'Payment' }), placeRow({ id: 3, title: 'Delivery' })],
    checks: [
      ...Array.from({ length: n }, (_, i) => checkRow({ id: i + 1, code: `USR-${String(i + 1).padStart(3, '0')}`, node_id: 2, element: `pay ${i + 1}`, result: i === 0 ? 'fail' : null })),
      checkRow({ id: 100, code: 'USR-100', node_id: 3, element: 'ship' }),
    ],
  })
  /** Return the reads of a place's window the page sent, by their query. */
  const windows = (fetched: ReturnType<typeof renderPlace>) => fetched.sent('GET /api/p/{slug}/nodes/{node_id}/checks')
    .map(({ url }) => Object.fromEntries(url.searchParams))

  it('every branch starts folded but the open one, and a row opens and folds its own alone', async () => {
    const user = userEvent.setup()
    const fetched = renderPlace(section(2))
    expect(await screen.findByText('pay 1')).toBeTruthy()
    expect(screen.queryByText('ship')).toBeNull()
    // the open one came in the page's answer: nothing more is read on arrival
    expect(windows(fetched)).toEqual([])
    const delivery = screen.getByRole('link', { name: /Delivery/ }).closest('.place-brow') as HTMLElement
    expect(delivery.getAttribute('aria-expanded')).toBe('false')
    await user.click(delivery)
    expect(await screen.findByText('ship')).toBeTruthy()
    // several places may be open: Payment stays open
    expect(screen.getByText('pay 1')).toBeTruthy()
    expect(windows(fetched)[0]).toMatchObject({ place: '3', chip: 'all', scope: 'all', offset: '0' })
    // its row again folds it, and it alone
    await user.click(delivery)
    expect(screen.queryByText('ship')).toBeNull()
    expect(screen.getByText('pay 1')).toBeTruthy()
  })

  it('an open branch shows 4 rows and the controls past them', async () => {
    // two columns: (410 + 10) / 200
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(410)
    const user = userEvent.setup()
    renderPlace(section(40))
    expect(await screen.findByText('1–8 of 40')).toBeTruthy()
    expect(document.querySelectorAll('.place-cells .place-cell')).toHaveLength(8)
    await user.click(screen.getByRole('button', { name: 'Tiles after' }))
    expect(await screen.findByText('9–16 of 40')).toBeTruthy()
    expect(screen.getByText('pay 9')).toBeTruthy()
    expect(screen.queryByText('pay 8')).toBeNull()
  })

  it("a chip reads the open branch's page with it", async () => {
    const user = userEvent.setup()
    const fetched = renderPlace(section(3))
    await screen.findByText('pay 1')
    // the chips' counts are the page's, over the section and every place under it
    const failed = screen.getByRole('button', { name: /^Fail/ })
    expect(within(failed).getByText('1')).toBeTruthy()
    await user.click(failed)
    await waitFor(() => expect(windows(fetched).at(-1)).toMatchObject({ place: '2', chip: 'fail' }))
    await waitFor(() => expect(screen.queryByText('pay 2')).toBeNull())
    expect(screen.getByText('pay 1')).toBeTruthy()
  })

  it('a pick stays picked when the page moves', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(410)
    const user = userEvent.setup()
    renderPlace(section(12), { ...boot, round_in_view: { ...boot.round_in_view!, allowed_actions: ['assign_part'] } })
    await screen.findByText('1–8 of 12')
    await user.click(screen.getByRole('button', { name: 'More' }))
    await user.click(screen.getByRole('menuitem', { name: 'Pick checks to assign' }))
    await user.click(screen.getByRole('checkbox', { name: 'USR-001' }))
    await user.click(screen.getByRole('button', { name: 'Tiles after' }))
    await user.click(await screen.findByRole('checkbox', { name: 'USR-009' }))
    expect(screen.getByText('Picked 2')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Tiles before' }))
    expect((await screen.findByRole('checkbox', { name: 'USR-001' }) as HTMLInputElement).checked).toBe(true)
  })
})
