// tickets.test.tsx: the tickets page with its tabs, the "new ticket" form and the lineage — a tab switch is one call and
// no more, the form sends the kind, section, priority and parent the owner chose, and the ticket page draws its chain and
// what came from it.
import { act, cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { TICKET_EVENTS } from '../lib/ticketEvents'
import { readSaved } from '../lib/storage'
import { markStale } from '../lib/stale'
import type { Bootstrap, Board, BoardCard, Lane, TicketDetail, TicketEventType, TicketRow, TimelineEvent } from '../lib/types'
import { boot, brief, findToast, member, nodeDetail, nodeRoutes, ticketDetail, pick, selectButton, type stubFetch } from './fixtures'
import { openAt } from './openAt'
import type { TestPages } from './testRoutes'
import { NodePage } from '../modules/checks/pages/NodePage'
import { TicketPage } from '../modules/tickets/pages/TicketPage'
import { TicketsClosedPage } from '../modules/tickets/pages/TicketsClosedPage'
import { TicketsPage } from '../modules/tickets/pages/TicketsPage'

/** The address's query, for a test to read what the page wrote into it. */
function Where() {
  return <output data-testid="where">{useLocation().search}</output>
}

/** The pages this file opens. */
const PAGES: TestPages = { tickets: <TicketsPage />, ticketsClosed: <TicketsClosedPage />, ticket: <TicketPage /> }

const row = (over: Partial<TicketRow>): TicketRow => ({
  id: 1, code: 'BUG-001', kind: 'bug', title: 'خلل', parent_code: null, parent_kind: null, depth: 0, check_code: null,
  crumbs: [{ id: 1, title: 'المستخدمون' }], priority: 'urgent', severity: null, status: 'new', close_reason: null,
  resolution: null, reopen_count: 0, stale_days: null, created_at: '2026-10-06T10:00:00+00:00', created_by: 'ليث', held_by: null, ...over,
})
/** A card of the board: a new bug in the "Users" section, opened by Laith, held by no one. */
const card = (over: Partial<BoardCard>): BoardCard => ({
  code: 'BUG-001', kind: 'bug', title: 'خلل', status: 'new', priority: null, severity: null, close_reason: null,
  crumbs: [{ id: 1, title: 'المستخدمون' }], check_code: null, parent_code: null, reopen_count: 0, held_by: null,
  created_by: 'ليث', created_at: '2026-10-06T10:00:00+00:00', closed_at: null, paused_at: null, mine: false, pool: false, ...over,
})
const NO_MONITOR = { open: 0, urgent: 0, stale: 0, stale_oldest: null, reopened: 0, reopened_top: null, fix_days: null, closed: {} }
/** The board's answer for these cards: the counts follow the open ones. */
const board = (cards: BoardCard[], monitor: Board['monitor'] = { bug: NO_MONITOR, enhancement: NO_MONITOR, feature: NO_MONITOR }): Board => {
  const open = cards.filter((c) => c.status !== 'closed' && c.status !== 'deferred')
  const count = (kind: string) => ({ open: open.filter((c) => c.kind === kind).length, urgent: open.filter((c) => c.kind === kind && c.priority === 'urgent').length })
  return {
    cards, monitor, kind_counts: { bug: count('bug'), enhancement: count('enhancement'), feature: count('feature') },
    scope_counts: { all: open.length, mine: open.filter((c) => c.mine).length, pool: open.filter((c) => c.pool).length },
  }
}
// the frame's reads included, in order: a write sends itself, then the frame's counts alone (stale.ts)
const calls = (fn: ReturnType<typeof stubFetch>) => fn.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${url}`)
/** The names of the board's tabs, left to right, each without its count. */
const tabs = () => screen.getAllByRole('tab').map((tab) => tab.firstChild!.textContent)
/** The tab that is named so. */
const tabOf = (name: string) => screen.getByRole('tab', { name: new RegExp(`^${name}`) })
/** The cards of the board's grid (the first; the deferred's is the second). */
const grid = (at = 0) => within(document.querySelectorAll<HTMLElement>('.board-grid')[at])

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('the tickets board', () => {
  const STATUS_NAMES = ['New', 'Needs your info', 'In progress', 'Awaiting retest', 'Closed']

  it('draws a tab per status, a reopened tab only with one, the deferred under the closed', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([
        card({ code: 'BUG-001' }), card({ code: 'BUG-002', status: 'needs_info' }),
        card({ code: 'BUG-003', status: 'closed', close_reason: 'fixed' }), card({ code: 'ENH-001', kind: 'enhancement', status: 'deferred' }),
      ]),
    }, <Where />)
    await screen.findByText('BUG-001')
    expect(tabs()).toEqual(STATUS_NAMES)
    expect(tabOf('New').getAttribute('aria-selected')).toBe('true')
    expect(tabOf('New').classList.contains('on')).toBe(true)
    expect(grid().getByText('BUG-001')).toBeTruthy()
    await user.click(tabOf('Needs your info'))
    expect(grid().getByText('BUG-002')).toBeTruthy()
    await user.click(tabOf('In progress'))
    expect(screen.getByText('None here')).toBeTruthy()  // a tab with no card keeps its place
    // the deferred stand under the closed, with a heading of their own
    await user.click(tabOf('Closed'))
    expect(grid().getByText('BUG-003')).toBeTruthy()
    expect(screen.getByRole('heading', { name: /Deferred/ })).toBeTruthy()
    expect(grid(1).getByText('ENH-001')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'All closed' }).getAttribute('href')).toBe('/p/demo/tickets/closed')

    // the twin: a reopened ticket makes its tab, between "In progress" and "Awaiting retest"
    cleanup()
    openAt('/p/demo/tickets', PAGES, { 'GET /api/p/{slug}/board': board([card({ code: 'BUG-009', status: 'reopened', reopen_count: 1 })]) }, <Where />)
    await screen.findByRole('tab', { name: /^New/ })
    expect(tabs()).toEqual(['New', 'Needs your info', 'In progress', 'Reopened', 'Awaiting retest', 'Closed'])
    await user.click(tabOf('Reopened'))
    expect(screen.getByText('reopened ×1')).toBeTruthy()
  })

  it('says why a ticket closed, and Closed alone for one closed before reasons existed', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([
        card({ code: 'BUG-001', status: 'closed', close_reason: 'by_design' }), card({ code: 'BUG-002', status: 'closed', close_reason: null }),
      ]),
    }, <Where />)
    await user.click(await screen.findByRole('tab', { name: /^Closed/ }))
    expect(within(screen.getByText('BUG-001').closest('a')!).getByText('By design')).toBeTruthy()
    expect(within(screen.getByText('BUG-002').closest('a')!).getByText('Closed')).toBeTruthy()
  })

  it('pages a tab by 12', async () => {
    const fourteen = Array.from({ length: 14 }, (_, i) => card({ code: `BUG-${String(i + 1).padStart(3, '0')}` }))
    const user = userEvent.setup()
    openAt('/p/demo/tickets', PAGES, { 'GET /api/p/{slug}/board': board(fourteen) }, <Where />)
    await screen.findByText('BUG-001')
    expect(document.querySelectorAll('.board-grid .ticket-card')).toHaveLength(12)
    expect(screen.getByText('1–12 of 14')).toBeTruthy()
    expect(selectButton(screen, 'Cards')).toBeTruthy()  // the pager's word is Cards
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    expect([...document.querySelectorAll('.board-grid .ticket-card .code')].map((c) => c.textContent)).toEqual(['BUG-013', 'BUG-014'])
  })

  it('draws a card with its place, its check, its parent, who holds it and its severity', async () => {
    openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([
        card({ code: 'BUG-001', parent_code: 'BUG-002', check_code: 'USR-001', priority: 'urgent', severity: 'major',
          held_by: { name: 'سارة النجار', you: true, away: false, pool_of: null } }),
        card({ code: 'BUG-003', held_by: { name: 'عمر الخطيب', you: false, away: true, pool_of: null } }),
        card({ code: 'BUG-004', held_by: { name: null, you: false, away: false, pool_of: 'سارة النجار' } }),
      ]),
    }, <Where />)
    await screen.findByText('BUG-001')
    const first = screen.getByText('BUG-001').closest('a')!
    expect(first.textContent).toContain('↳ BUG-002 · المستخدمون · USR-001')
    expect(within(first).getByText('Urgent')).toBeTruthy()
    expect(within(first).getByText('You')).toBeTruthy()
    expect(within(first).getByText('Major')).toBeTruthy()
    expect(screen.getByText('BUG-003').closest('a')!.textContent).toContain('manual')  // written by hand: no check
    expect(screen.getByText('BUG-003').closest('a')!.textContent).toContain('عمر الخطيب Away')
    expect(screen.getByText('BUG-004').closest('a')!.textContent).toContain("سارة النجار's pool")
  })

  it('marks a paused ticket on its card, and none that is not', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([
        card({ code: 'BUG-001', status: 'in_progress', paused_at: '2026-10-20T08:00:00Z', severity: 'major' }),
        card({ code: 'BUG-002', status: 'in_progress', severity: 'major' }),
      ]),
    }, <Where />)
    await user.click(await screen.findByRole('tab', { name: /^In progress/ }))
    expect(within(screen.getByText('BUG-001').closest('a')!).getByText('Paused').className).toContain('t-warning')
    expect(within(screen.getByText('BUG-002').closest('a')!).queryByText('Paused')).toBeNull()
  })


  it('narrows by scope, kind and the four filters with no request', async () => {
    // the bell asks every 30 s by its own clock, and a busy machine runs this test past 30 s: the clock stands still
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([
        card({ code: 'BUG-001', mine: true, priority: 'urgent', severity: null }),
        card({ code: 'BUG-002', pool: true, priority: 'soon', severity: 'major', created_by: 'سارة النجار' }),
        card({ code: 'ENH-001', kind: 'enhancement', pool: true, priority: 'later', crumbs: [{ id: 2, title: 'المبيعات' }] }),
      ]),
    }, <Where />)
    await screen.findByText('BUG-001')
    // every request, the frame's reads included: narrowing sends none at all
    const asked = opened.fetch.mock.calls.length
    const shown = () => ['BUG-001', 'BUG-002', 'ENH-001'].filter((code) => screen.queryByText(code))
    // the scope shows its own cards alone, and the counts follow
    const count = (name: string) => screen.getByRole('radio', { name: new RegExp(`^${name}[0-9]`) }).textContent
    expect(['All', 'Mine', 'Pool'].map(count)).toEqual(['All3', 'Mine1', 'Pool2'])
    await user.click(screen.getByRole('radio', { name: /^Pool\d/ }))
    expect(shown()).toEqual(['BUG-002', 'ENH-001'])
    expect(document.querySelector('.ticket-card.off')).toBeNull()
    await user.click(screen.getByRole('radio', { name: /^All\d/ }))
    // the kind and the filters remove the cards that fail them
    await pick(user, screen, 'Kind', 'Bugs · 2 · 1 urgent')
    expect(shown()).toEqual(['BUG-001', 'BUG-002'])
    await pick(user, screen, 'Priority', 'Urgent')
    expect(shown()).toEqual(['BUG-001'])
    expect(screen.getByText('shown 1 of 3')).toBeTruthy()
    // corrections 03: the count ends the tabs' line, so the full filters' row never grows out of its frame
    expect(screen.getByText('shown 1 of 3').closest('.board-tabs-line')).toBeTruthy()
    expect(screen.getByText('shown 1 of 3').closest('.board-filters')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Clear' }))
    expect(shown()).toEqual(['BUG-001', 'BUG-002', 'ENH-001'])
    await pick(user, screen, 'Severity', 'Major')
    expect(shown()).toEqual(['BUG-002'])
    await pick(user, screen, 'Severity', 'All severities')
    await pick(user, screen, 'Section', 'المبيعات')
    expect(shown()).toEqual(['ENH-001'])
    await pick(user, screen, 'Section', 'All sections')
    await pick(user, screen, 'Opened by', 'سارة النجار')
    expect(shown()).toEqual(['BUG-002'])
    expect(opened.fetch.mock.calls).toHaveLength(asked)
  })

  it('shows the closed tickets the person worked on under Mine, and Pool no closed tab', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([
        card({ code: 'BUG-001', mine: true }), card({ code: 'BUG-002', pool: true }),
        card({ code: 'BUG-003', status: 'closed', close_reason: 'fixed', mine: true }), card({ code: 'BUG-004', status: 'closed', close_reason: 'fixed' }),
      ]),
    }, <Where />)
    await screen.findByText('BUG-001')
    await user.click(screen.getByRole('radio', { name: /^Mine\d/ }))
    expect(grid().queryByText('BUG-002')).toBeNull()
    expect(grid().getByText('BUG-001')).toBeTruthy()
    await user.click(tabOf('Closed'))
    expect(grid().getByText('BUG-003')).toBeTruthy()
    expect(screen.queryByText('BUG-004')).toBeNull()
    await user.click(screen.getByRole('radio', { name: /^Pool\d/ }))
    expect(tabs()).toEqual(['New', 'In progress', 'Reopened'])
    expect(tabOf('Reopened').textContent).toBe('Reopened0')
  })

  it('keeps the tab in the address and opens on it on the way back', async () => {
    const fourteen = Array.from({ length: 14 }, (_, i) => card({ code: `BUG-${String(i + 1).padStart(3, '0')}` }))
    const user = userEvent.setup()
    openAt('/p/demo/tickets?status=closed', PAGES, {
      'GET /api/p/{slug}/board': board([...fourteen, card({ code: 'BUG-020', status: 'closed', close_reason: 'fixed' })]),
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, code: 'BUG-013' },
    }, <Where />)
    await screen.findByText('BUG-020')
    expect(tabOf('Closed').getAttribute('aria-selected')).toBe('true')
    await user.click(tabOf('New'))
    expect(screen.getByTestId('where').textContent).toBe('')
    // back from a card on the second page, the board opens on that page with the card ringed
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    await user.click(screen.getByText('BUG-013').closest('a')!)
    await user.click(await screen.findByRole('button', { name: 'Back to Tickets' }))
    expect(await screen.findByText('13–14 of 14')).toBeTruthy()
    expect(screen.getByText('BUG-013').closest('a')!.className).toContain('was')
  })

  it('folds the monitor into one line and opens a kind from a number', async () => {
    const monitor = {
      bug: { ...NO_MONITOR, open: 4, urgent: 1, stale: 1, stale_oldest: { code: 'QA-001', n: 9 }, reopened: 1, reopened_top: { code: 'BUG-001', n: 2 }, fix_days: 2.4, closed: { fixed: 5, unclassified: 2 } },
      enhancement: { ...NO_MONITOR, open: 2, closed: { wont_do: 1 } },
      feature: NO_MONITOR,
    }
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets', PAGES, { 'GET /api/p/{slug}/board': board([card({ code: 'BUG-001' })], monitor) }, <Where />)
    const head = await screen.findByRole('button', { name: /Ticket monitor/ })
    expect(head.textContent).toContain('Open 6 · urgent 1 · still 7 days 1 · reopened 1 · closed in 30 days 8')
    expect(screen.queryByText('2.4 days')).toBeNull()
    await user.click(head)
    expect(screen.getByText(/oldest QA-001 · 9 days/)).toBeTruthy()
    expect(screen.getByText(/BUG-001 ×2/)).toBeTruthy()
    expect(screen.getByText('2.4 days')).toBeTruthy()
    expect(screen.getByText('5 Fixed · 2 Unclassified')).toBeTruthy()
    expect(screen.getByText("1 Won't do")).toBeTruthy()
    // the fold is kept in the browser
    expect(readSaved('monitor.demo')).toBe('1')
    // a number sets the board's kind
    await user.click(screen.getByText('Enhancements', { selector: 'button.board-kind-link' }))
    expect(selectButton(screen, 'Kind').textContent).toContain('Enhancements')
    expect(screen.getByTestId('where').textContent).toBe('?kind=enhancement')
    expect(opened.calls().filter((c) => c.includes('/board'))).toHaveLength(1)
  })

  it('opens a ticket with the way back to the board as it was', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets?kind=bug&priority=urgent', PAGES, {
      'GET /api/p/{slug}/board': board([card({ code: 'BUG-001', priority: 'urgent' }), card({ code: 'BUG-002', priority: 'soon' })]),
      'GET /api/p/{slug}/tickets/{code}': ticketDetail,
    }, <Where />)
    await user.click((await screen.findByText('BUG-001')).closest('a')!)
    await user.click(await screen.findByRole('button', { name: 'Back to Tickets' }))
    // the board returns with its filters, and rings the card it came from
    expect(await screen.findByText('BUG-001')).toBeTruthy()
    expect(screen.getByTestId('where').textContent).toBe('?kind=bug&priority=urgent')
    expect(screen.queryByText('BUG-002')).toBeNull()
    expect(screen.getByText('BUG-001').closest('a')!.className).toContain('was')
  })

  it('starts a new ticket on the chosen kind', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets?kind=enhancement', PAGES, { 'GET /api/p/{slug}/board': board([card({})]) }, <Where />)
    await user.click(await screen.findByRole('button', { name: /Add ticket/ }))
    const modal = within(screen.getByRole('dialog', { name: 'New ticket' }))
    expect(modal.getByRole('button', { name: /Enhancement/, pressed: true })).toBeTruthy()
  })

  it('pages the closed tickets with More', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets/closed', PAGES, {
      'GET /api/p/{slug}/tickets/closed': ({ url }) => (url.searchParams.get('before_id') === '7'
        ? { cards: [card({ code: 'BUG-001', status: 'closed', close_reason: 'fixed' })], next_before_id: null }
        : { cards: [card({ code: 'BUG-002', status: 'closed', close_reason: 'duplicate' })], next_before_id: 7 }),
    }, <Where />)
    expect(await screen.findByText('BUG-002')).toBeTruthy()
    expect(screen.queryByText('BUG-001')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'More' }))
    expect(await screen.findByText('BUG-001')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'More' })).toBeNull()
    expect(opened.calls().filter((c) => c.includes('/closed'))).toEqual(['GET /api/p/demo/tickets/closed', 'GET /api/p/demo/tickets/closed?before_id=7'])
  })

  it('draws the closed tickets as a list, or as cards, and goes back to the board with its filters', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets/closed?kind=bug', PAGES, {
      'GET /api/p/{slug}/tickets/closed': { cards: [card({ code: 'BUG-002', status: 'closed', close_reason: 'fixed', closed_at: '2026-10-07T10:00:00+00:00' })], next_before_id: null },
    }, <Where />)
    await screen.findByText('BUG-002')
    expect(screen.getByRole('columnheader', { name: 'Close reason' })).toBeTruthy()  // a list, the table's own way
    expect(screen.getByRole('radio', { name: /List/ }).getAttribute('aria-checked')).toBe('true')
    await user.click(screen.getByRole('radio', { name: /Cards/ }))
    expect(screen.queryByRole('columnheader', { name: 'Close reason' })).toBeNull()
    expect(screen.getByText('BUG-002').closest('a')!.className).toContain('ticket-card')
    expect(readSaved('closedView')).toBe('cards')
    expect(screen.getByRole('link', { name: 'Board' }).getAttribute('href')).toBe('/p/demo/tickets?kind=bug')
  })
})

describe('the new ticket form', () => {
  it('creates a ticket with the chosen kind, section, severity and origin', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([]),
      'POST /api/p/{slug}/tickets': { ...ticketDetail, code: 'FEA-001', kind: 'feature' },
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, code: 'FEA-001', kind: 'feature' },
    }, <Where />)
    await screen.findByRole('tab', { name: /^New/ })
    await user.click(screen.getByRole('button', { name: /Add ticket/ }))
    const modal = within(screen.getByRole('dialog', { name: 'New ticket' }))
    expect(modal.getByRole('group', { name: 'Severity' })).toBeTruthy()
    await user.click(modal.getByRole('button', { name: /Feature/ }))
    expect(modal.getByRole('group', { name: 'Severity' })).toBeTruthy()  // every kind carries a severity
    expect(modal.queryByRole('group', { name: 'Priority' })).toBeNull()  // the priority is born from the severity
    expect((modal.getByRole('button', { name: /Save/ }) as HTMLButtonElement).disabled).toBe(true)
    await user.type(modal.getByRole('textbox', { name: 'Title' }), 'ترقيم القوائم')
    await pick(user, modal, 'Section', 'المستخدمون')
    await user.type(modal.getByRole('textbox', { name: 'Comes from' }), 'bug-001')
    await user.click(modal.getByRole('button', { name: 'Major' }))
    await user.click(modal.getByRole('button', { name: /Save/ }))
    await screen.findByText('FEA-001', { selector: 'h2 .code' })
    const post = opened.sent('POST /api/p/{slug}/tickets')[0]
    const sent = post.body as Record<string, unknown>
    expect(sent).toMatchObject({ kind: 'feature', title: 'ترقيم القوائم', node_id: 1, parent_code: 'BUG-001', severity: 'major' })
    expect(sent).not.toHaveProperty('priority')
    expect(sent.steps_to_reproduce).toBeNull()  // only a bug asks for the steps
  })

  it('asks a bug for its steps to reproduce, refuses to save without them, and sends them', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([]),
      'POST /api/p/{slug}/tickets': { ...ticketDetail, code: 'BUG-001' },
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, code: 'BUG-001' },
    }, <Where />)
    await screen.findByRole('tab', { name: /^New/ })
    await user.click(screen.getByRole('button', { name: /Add ticket/ }))
    const modal = within(screen.getByRole('dialog', { name: 'New ticket' }))
    await user.click(modal.getByRole('button', { name: /Feature/ }))
    expect(modal.queryByRole('textbox', { name: 'Steps to reproduce' })).toBeNull()
    await user.click(modal.getByRole('button', { name: /Bug/ }))
    await user.type(modal.getByRole('textbox', { name: 'Title' }), 'الحفظ يفشل')
    await pick(user, modal, 'Section', 'المستخدمون')
    await user.click(modal.getByRole('button', { name: 'Major' }))
    const save = modal.getByRole('button', { name: /Save/ }) as HTMLButtonElement
    expect(save.disabled).toBe(true)  // everything else is filled: only the steps are missing
    await user.type(modal.getByRole('textbox', { name: 'Steps to reproduce' }), '1. افتح الشاشة')
    expect(save.disabled).toBe(false)
    await user.click(save)
    await screen.findByText('BUG-001', { selector: 'h2 .code' })
    const post = opened.sent('POST /api/p/{slug}/tickets')[0]
    expect(post.body).toMatchObject({ kind: 'bug', steps_to_reproduce: '1. افتح الشاشة' })
  })

  it('a bug offers the release it was found in', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([]),
      'GET /api/p/{slug}/releases/names': [{ id: 7, name: '2.4' }, { id: 3, name: '2.3' }],
      'POST /api/p/{slug}/tickets': { ...ticketDetail, code: 'BUG-001' },
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, code: 'BUG-001' },
    }, <Where />)
    await screen.findByRole('tab', { name: /^New/ })
    await user.click(screen.getByRole('button', { name: /Add ticket/ }))
    const modal = within(screen.getByRole('dialog', { name: 'New ticket' }))
    await user.click(modal.getByRole('button', { name: /Bug/ }))
    expect(selectButton(modal, 'Found in release').textContent).toContain('No release')
    await user.type(modal.getByRole('textbox', { name: 'Title' }), 'الحفظ يفشل')
    await user.type(modal.getByRole('textbox', { name: 'Steps to reproduce' }), '1. افتح الشاشة')
    await pick(user, modal, 'Found in release', '2.4')
    await user.click(modal.getByRole('button', { name: 'Major' }))
    await user.click(modal.getByRole('button', { name: /Save/ }))
    await screen.findByText('BUG-001', { selector: 'h2 .code' })
    const post = opened.sent('POST /api/p/{slug}/tickets')[0]
    expect(post.body).toMatchObject({ kind: 'bug', found_in_release_id: 7 })
  })

  it('a feature offers no release', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([]),
      'GET /api/p/{slug}/releases/names': [{ id: 7, name: '2.4' }],
    }, <Where />)
    await screen.findByRole('tab', { name: /^New/ })
    await user.click(screen.getByRole('button', { name: /Add ticket/ }))
    const modal = within(screen.getByRole('dialog', { name: 'New ticket' }))
    await user.click(modal.getByRole('button', { name: /Feature/ }))
    expect(modal.queryByText('Found in release')).toBeNull()
    // the twin: the bug draws it
    await user.click(modal.getByRole('button', { name: /Bug/ }))
    expect(modal.getByText('Found in release', { selector: '.field-label' })).toBeTruthy()
  })

  it('opens on "No section", saves without one, and sends node_id null', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets', PAGES, {
      'GET /api/p/{slug}/board': board([]),
      'POST /api/p/{slug}/tickets': { ...ticketDetail, code: 'FEA-001', kind: 'feature', crumbs: [] },
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, code: 'FEA-001', kind: 'feature', crumbs: [] },
    }, <Where />)
    await screen.findByRole('tab', { name: /^New/ })
    await user.click(screen.getByRole('button', { name: /Add ticket/ }))
    const modal = within(screen.getByRole('dialog', { name: 'New ticket' }))
    expect(selectButton(modal, 'Section').textContent).toContain('No section')
    await user.click(modal.getByRole('button', { name: /Feature/ }))
    await user.type(modal.getByRole('textbox', { name: 'Title' }), 'ترقيم عام')
    await user.click(modal.getByRole('button', { name: 'Major' }))
    const save = modal.getByRole('button', { name: /Save/ }) as HTMLButtonElement
    expect(save.disabled).toBe(false)
    await user.click(save)
    await screen.findByText('FEA-001', { selector: 'h2 .code' })
    const post = opened.sent('POST /api/p/{slug}/tickets')[0]
    expect(post.body).toMatchObject({ kind: 'feature', node_id: null })
  })

  it('draws the path of a ticket with no section as "Tickets › Bug", with no trailing dot', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, crumbs: [] } }, <Where />)
    await screen.findByText('Tickets › Bug', { selector: '.ticket-path' })
  })
})

describe("a bug's steps to reproduce", () => {
  it('shows them in a card of their own, and no card when the ticket has none', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, steps_to_reproduce: '1. افتح\n   Expected: x' },
    }, <Where />)
    const card = (await screen.findByRole('heading', { name: 'Steps to reproduce' })).closest('.card') as HTMLElement
    expect(card.textContent).toContain('1. افتح')
    expect(card.textContent).toContain('Expected: x')
    cleanup()
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': ticketDetail }, <Where />)
    await screen.findByRole('heading', { name: 'Timeline' })
    expect(screen.queryByRole('heading', { name: 'Steps to reproduce' })).toBeNull()
  })
})

describe("the other tickets of a ticket's check", () => {
  it('shows them in a row of the details with their code as a link and their round, and no row when there are none', async () => {
    const other = { ...brief({ code: 'BUG-002', title: 'زر معطّل', step_no: 4 }), round_number: 3 }
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, check_tickets: [other] },
    }, <Where />)
    const card = (await screen.findByRole('heading', { name: /Details/ })).closest('.card') as HTMLElement
    expect(card.textContent).toContain('from the same check 1')
    await userEvent.click(within(card).getByRole('button', { name: /Details/ }))
    expect(within(card).getByText('From the same check')).toBeTruthy()
    expect(within(card).getByRole('link', { name: /BUG-002/ })).toBeTruthy()
    expect(card.textContent).toContain('step 4')
    expect(card.textContent).toContain('Round 3')
    cleanup()
    localStorage.clear()
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': ticketDetail }, <Where />)
    await screen.findByRole('heading', { name: 'Timeline' })
    await userEvent.click(screen.getByRole('button', { name: /Details/ }))
    expect(screen.queryByText('From the same check')).toBeNull()
  })
})

describe('TicketPage lineage', () => {
  const chg: TicketDetail = {
    ...ticketDetail, code: 'ENH-001', kind: 'enhancement', status: 'new', priority: 'urgent',
    // two ancestors, root first: one ancestor cannot tell a reversed chain from a right one
    ancestors: [
      brief({ code: 'FEA-001', kind: 'feature', title: 'ترقيم القوائم', status: 'in_progress', priority: 'urgent' }),
      brief({ code: 'ENH-007', kind: 'enhancement', title: 'حفظ العدد', status: 'closed', priority: 'soon', parent_code: 'FEA-001' }),
    ],
    children: [brief({ code: 'BUG-002', title: 'العدد يعود إلى ٢٠', parent_code: 'ENH-001' })],
    allowed_actions: ['comment', 'close', 'defer', 'set_priority'],
  }

  it('draws the chain from the root, what grew from it, and defer only when the server allows it', async () => {
    openAt('/p/demo/tickets/ENH-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': chg }, <Where />)
    const chain = await screen.findByRole('navigation', { name: 'Lineage' })
    const text = chain.textContent!
    expect(text.indexOf('FEA-001')).toBeGreaterThan(-1)
    expect(text.indexOf('FEA-001')).toBeLessThan(text.indexOf('ENH-007'))
    expect(text.indexOf('ENH-007')).toBeLessThan(text.indexOf('ENH-001'))
    // what grew from it is a row of the details, which open
    await userEvent.click(screen.getByRole('button', { name: /Details/ }))
    expect(screen.getByRole('link', { name: /BUG-002/ })).toBeTruthy()
    expect(screen.getByRole('button', { name: /Defer/ })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Severity$/ })).toBeNull()
  })

  it('opens a child ticket with this one as its origin', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets/ENH-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...chg, allowed_actions: ['comment'] } }, <Where />)
    await user.click(await screen.findByRole('button', { name: 'More' }))
    await user.click(screen.getByRole('menuitem', { name: /Open a child ticket/ }))
    // checked after the page has loaded: before it, «no defer button» is true for the wrong reason
    expect(screen.queryByRole('button', { name: /Defer/ })).toBeNull()
    const modal = within(screen.getByRole('dialog', { name: 'Child ticket of ENH-001' }))
    expect((modal.getByRole('textbox', { name: 'Comes from' }) as HTMLInputElement).value).toBe('ENH-001')
    expect(selectButton(modal, 'Section').textContent).toContain('المستخدمون')
  })

  it("the ticket's bell follows and unfollows it, and shows only to whom its lines do not reach anyway", async () => {
    const sent: string[] = []
    let following = true
    const answer = ({ url }: { url: URL }) => { sent.push(url.pathname); following = !following; return { ...chg, following } }
    const user = userEvent.setup()
    openAt('/p/demo/tickets/ENH-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...chg, following: true },
      'POST /api/p/{slug}/tickets/{code}/unfollow': answer, 'POST /api/p/{slug}/tickets/{code}/follow': answer }, <Where />)
    await user.click(await screen.findByRole('button', { name: 'Unfollow' }))
    expect(await findToast(/Unfollowed ENH-001/)).toContain('Unfollowed ENH-001')
    await user.click(await screen.findByRole('button', { name: 'Follow' }))
    expect(await findToast(/Following ENH-001/)).toContain('Following ENH-001')
    expect(sent).toEqual(['/api/p/demo/tickets/ENH-001/unfollow', '/api/p/demo/tickets/ENH-001/follow'])
  })

  it('draws no bell for the opener or the holder', async () => {
    openAt('/p/demo/tickets/ENH-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...chg, following: null } }, <Where />)
    await screen.findByRole('button', { name: 'More' })  // the page has loaded: its "⋯" is drawn
    expect(screen.queryByRole('button', { name: /^(Follow|Unfollow)$/ })).toBeNull()
  })
})

describe("the ticket's timeline", () => {
  const event = (over: Partial<TimelineEvent>): TimelineEvent => ({
    id: 1, event_type: 'comment', done_by_name: 'سارة النجار', done_by_key: 'human-7', done_by_kind: 'human', from_status: null,
    to_status: null, body: 'تعليق', round_number: null, build: null, created_at: '2026-10-06T10:00:00+00:00', attachments: [], ...over,
  })

  it('marks the "@Name" of a human in a comment, never of an agent', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, events: [event({ body: '@المطوّر @ليث انظر' })] },
    }, <Where />)
    const body = (await screen.findByText(/انظر/, { selector: '.ev .body' }))
    expect([...body.querySelectorAll('.mention')].map((m) => m.textContent)).toEqual(['@ليث'])
  })

  it("colours an event by the kind of who acted, and marks an agent's name", async () => {
    // The dot is coloured by the kind of who acted, not by the key "owner": a human with any other key drew as an agent.
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, events: [
        event({}), event({ id: 2, done_by_name: "Claude (Sara's agent)", done_by_key: 'agent-1', done_by_kind: 'agent', body: 'on it' }),
      ] },
    }, <Where />)
    const human = (await screen.findByText('سارة النجار')).closest('.ev')!
    const agent = screen.getByText("Claude (Sara's agent)").closest('.ev')!
    expect([human.querySelector('.dot')!.className, human.querySelector('.agent-mark')]).toEqual(['dot t-danger', null])
    expect(agent.querySelector('.dot')!.className).toBe('dot t-info')
    expect(agent.querySelector('.who .agent-mark')).toBeTruthy()
  })
})

describe('an action on a ticket', () => {
  it('sends the write and the frame, and reads the ticket no second time', async () => {
    const open: TicketDetail = { ...ticketDetail, allowed_actions: ['comment'] }
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': open,
      'POST /api/p/{slug}/tickets/{code}/actions': open,
    }, <Where />)
    await user.type(await screen.findByPlaceholderText(/Write your reply/), 'تم')
    const before = calls(opened.fetch).length
    await user.click(screen.getByRole('button', { name: /Send reply/ }))
    await findToast(/^Reply sent on BUG-001/)
    expect(calls(opened.fetch).slice(before)).toEqual(['POST /api/p/demo/tickets/BUG-001/actions', 'GET /api/p/demo/counts'])
  })
})

describe('a mention in the reply', () => {
  it('"@" lists the human members, and the picked one goes in the request', async () => {
    const hala = { id: 9, key: 'human-9', name: 'هالة منصور', kind: 'human' as const, roles: ['tester' as const], away: false, assignable_to: ['test' as const] }
    const open: TicketDetail = { ...ticketDetail, allowed_actions: ['comment'] }
    const framed: Bootstrap = { ...boot, people: [...boot.people, hala] }
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed,
      'GET /api/p/{slug}/tickets/{code}': open,
      'POST /api/p/{slug}/tickets/{code}/actions': open,
    }, <Where />)
    await user.type(await screen.findByPlaceholderText(/Write your reply/), 'انظري @هال')
    const list = screen.getByRole('listbox', { name: 'Members to mention' })
    expect(within(list).getAllByRole('option').map((o) => o.textContent)).toEqual(['ههالة منصور'])  // no agent
    await user.keyboard('{ArrowDown}{Enter}')
    expect((screen.getByPlaceholderText(/Write your reply/) as HTMLTextAreaElement).value).toBe('انظري @هالة منصور ')
    await user.click(screen.getByRole('button', { name: /Send reply/ }))
    await findToast(/^Reply sent on BUG-001/)
    const post = opened.sent('POST /api/p/{slug}/tickets/{code}/actions')[0]
    expect(post.body).toMatchObject({ action: 'comment', body: 'انظري @هالة منصور ', mention_ids: [9] })
  })

  // Before the review's fix, the reply kept its chosen after a send, and a name written by hand in the next was sent.
  it('a reply sent keeps none of its chosen for the next', async () => {
    const hala = { id: 9, key: 'human-9', name: 'هالة منصور', kind: 'human' as const, roles: ['tester' as const], away: false, assignable_to: ['test' as const] }
    const open: TicketDetail = { ...ticketDetail, allowed_actions: ['comment'] }
    const framed: Bootstrap = { ...boot, people: [...boot.people, hala] }
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed,
      'GET /api/p/{slug}/tickets/{code}': open,
      'POST /api/p/{slug}/tickets/{code}/actions': open,
    }, <Where />)
    const field = await screen.findByPlaceholderText(/Write your reply/)
    await user.type(field, '@هال{Enter}')
    await user.click(screen.getByRole('button', { name: /Send reply/ }))
    await findToast(/^Reply sent on BUG-001/)
    await user.type(field, 'ثم @هالة منصور')
    await user.click(screen.getByRole('button', { name: /Send reply/ }))
    await vi.waitFor(() => expect(opened.sent('POST /api/p/{slug}/tickets/{code}/actions')).toHaveLength(2))
    const posts = opened.sent('POST /api/p/{slug}/tickets/{code}/actions').map(({ body }) => body)
    expect(posts[0]).toMatchObject({ mention_ids: [9] })  // the twin: the one picked is sent
    expect(posts[1]).not.toHaveProperty('mention_ids')
  })

  // Before the review's fix, the page's own Esc ran first and took the caret out of the field.
  it('Esc closes the list alone, the caret kept in the field', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, allowed_actions: ['comment'] } }, <Where />)
    const field = await screen.findByPlaceholderText(/Write your reply/)
    await user.type(field, '@لي')
    expect(screen.getByRole('listbox', { name: 'Members to mention' })).toBeTruthy()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('listbox', { name: 'Members to mention' })).toBeNull()
    expect(document.activeElement).toBe(field)
    expect(screen.getByRole('button', { name: /Send reply/ })).toBeTruthy()  // still on the ticket
  })
})

describe('TicketPage timeline', () => {
  it('draws every event type with its badge, and no raw code', async () => {
    const types = Object.keys(TICKET_EVENTS) as TicketEventType[]
    const events: TimelineEvent[] = types.map((event_type, i) => ({
      id: i + 1, event_type, done_by_name: 'ليث', done_by_key: 'owner', done_by_kind: 'human', from_status: null, to_status: null,
      body: null, round_number: null, build: null, created_at: '2026-10-06T10:00:00+00:00', attachments: [],
    }))
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, events } }, <Where />)
    await screen.findByText('Ticket opened')
    const badges = [...document.querySelectorAll('.timeline .badge')].map((b) => b.textContent)
    expect(badges.length).toBe(types.length)
    expect(badges.filter((text) => (types as string[]).includes(text ?? ''))).toEqual([])
  })
})

describe('the round line of a ticket', () => {
  const opened = { id: 1, number: 2, title: 'Round 2', build: '563605aa', environment: 'staging' }

  it('the ticket page names the language the ticket was found in', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, opened_round: opened, product_language: { id: 1, name: 'العربية' } },
    }, <Where />)
    const line = (await screen.findByText(/opened by ليث in round 2/)).closest('.meta-line, .sub, p, div') as HTMLElement
    expect(line.textContent).toContain('staging · product language: العربية')
  })

  // the twin: a ticket found in no language ends its line at the environment
  it('a ticket found in no language says none', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, opened_round: opened } }, <Where />)
    const line = (await screen.findByText(/opened by ليث in round 2/)).closest('.meta-line, .sub, p, div') as HTMLElement
    expect(line.textContent).toContain('staging')
    expect(line.textContent).not.toMatch(/staging ·/)
    expect(line.textContent).not.toContain('product language')
  })
})

describe('TicketPage the retest verdict', () => {
  it('gives the verdict of its kind under the details, with the build filled in, and the negative only with what was seen', async () => {
    const waiting: TicketDetail = { ...ticketDetail, status: 'awaiting_retest', retest_build: '2.4.1',
      allowed_actions: ['comment', 'fixed', 'not_fixed'] }
    const opened = openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': waiting,
      'POST /api/p/{slug}/tickets/{code}/actions': { ...waiting, status: 'closed', allowed_actions: [] } }, <Where />)
    expect(await screen.findByRole('heading', { name: /Details/ })).toBeTruthy()
    expect(screen.getByDisplayValue('2.4.1')).toBeTruthy()
    const notFixed = () => screen.getByRole('button', { name: /Not fixed/ }) as HTMLButtonElement
    expect(notFixed().disabled).toBe(true)
    expect(screen.queryByRole('button', { name: /^Done/ })).toBeNull()
    await userEvent.type(screen.getByLabelText(/What you saw/), 'still twice')
    expect(notFixed().disabled).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: /^Fixed/ }))
    const post = opened.sent('POST /api/p/{slug}/tickets/{code}/actions')[0]
    expect(post.body).toMatchObject({ action: 'fixed', build: '2.4.1', body: 'still twice' })
  })

  it('draws the details without a verdict for a person who may give none', async () => {
    const waiting: TicketDetail = { ...ticketDetail, status: 'awaiting_retest', retest_build: '2.4.1', allowed_actions: ['comment'] }
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': waiting }, <Where />)
    await screen.findByRole('heading', { name: /Details/ })
    expect(screen.queryByRole('button', { name: /^Fixed/ })).toBeNull()
    expect(screen.queryByLabelText(/The build you checked on/)).toBeNull()
  })
})

describe('the person who fixed does not judge', () => {
  const frame = { ...boot, people: [...boot.people, { id: 7, key: 'omar', name: 'عمر', kind: 'human' as const, roles: ['tester' as const], away: false, assignable_to: ['test' as const] }] }

  it('leaves who fixed it out of the list to assign the retest from', async () => {
    const waiting: TicketDetail = { ...ticketDetail, status: 'awaiting_retest', barred_from_judging: 7, allowed_actions: ['comment', 'assign'] }
    // the person signed in is not Omar (7): Omar is left out for being barred alone
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/me': { ...member, id: 70, key: 'human-70' },
      'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, 'GET /api/p/{slug}/tickets/{code}': waiting,
    }, <Where />)
    await userEvent.click(await screen.findByRole('button', { name: /^Assign/ }))
    const people = await screen.findByRole('group', { name: 'Assign' })
    expect(within(people).getAllByRole('checkbox').length).toBeGreaterThan(0)  // the list was drawn
    expect(within(people).queryByText('عمر')).toBeNull()
    expect(screen.queryByText('No other tester. Give a member the tester role.')).toBeNull()  // the twin of the next test
  })

  it('says what to do when who fixed it was the only tester', async () => {
    const waiting: TicketDetail = { ...ticketDetail, status: 'awaiting_retest', barred_from_judging: 1, allowed_actions: ['comment', 'assign'] }
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': waiting }, <Where />)
    await userEvent.click(await screen.findByRole('button', { name: /^Assign/ }))
    expect(await screen.findByText('No other tester. Give a member the tester role.')).toBeTruthy()
  })

  it('offers the same list with a person left in when no one is barred', async () => {
    const waiting: TicketDetail = { ...ticketDetail, status: 'awaiting_retest', allowed_actions: ['comment', 'assign'] }
    // the person signed in is not Omar (7), whom the list would name as "you"
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/me': { ...member, id: 70, key: 'human-70' },
      'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, 'GET /api/p/{slug}/tickets/{code}': waiting,
    }, <Where />)
    await userEvent.click(await screen.findByRole('button', { name: /^Assign/ }))
    expect(within(await screen.findByRole('group', { name: 'Assign' })).getByText('عمر')).toBeTruthy()
  })

  it('leaves the refused reasons out of the close form and opens on the first left', async () => {
    const waiting: TicketDetail = { ...ticketDetail, status: 'awaiting_retest', close_reasons_refused: ['fixed', 'done'], allowed_actions: ['comment', 'close'] }
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': waiting }, <Where />)
    await userEvent.click(await screen.findByRole('button', { name: /^Close$/ }))
    const reasons = within(await screen.findByRole('group', { name: 'Close reason' }))
    expect(reasons.queryByRole('button', { name: /^Fixed/ })).toBeNull()
    expect(reasons.getByRole('button', { name: /^By design/ }).getAttribute('aria-pressed')).toBe('true')
  })
})

describe("the section page's tickets", () => {
  it("the section page's tickets have no Held by column", async () => {
    const counts = { total: 0, tested: 0, passed: 0, failed: 0, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 0, open_tickets: 1, last_tested_at: null }
    const user = userEvent.setup()
    openAt('/p/demo/nodes/1', { node: <NodePage /> }, {
      ...nodeRoutes({
        id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR', is_active: true,
        crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false }, updated: null, counts,
        children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-001', checks: [], tickets: [row({})],
        ticket_counts: { bug: { open: 1, urgent: 1 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
      }),
    })
    await user.click(await screen.findByRole('tab', { name: /Bugs/ }))
    expect(await screen.findByText('BUG-001')).toBeTruthy()
    expect(screen.queryByRole('columnheader', { name: 'Held by' })).toBeNull()
  })

  /** Open the section's page on its Bugs tab, its tickets as the server holds them; return the opened page. */
  async function openBugs(tickets: TicketRow[]) {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/nodes/1', { node: <NodePage /> }, nodeRoutes(nodeDetail({ tickets })))
    await user.click(await screen.findByRole('tab', { name: /Bugs/ }))
    return { opened, user }
  }
  /** Return the count a status chip shows, by the chip's own words. */
  const chipCount = (label: string) =>
    [...document.querySelectorAll('.chips .chip')].find((c) => c.firstChild?.textContent === label)?.querySelector('b')?.textContent
  /** Return the query of each read of the closed tickets the page sent, in order. */
  const closedReads = (opened: ReturnType<typeof openAt>) => opened.sent('GET /api/p/{slug}/nodes/{node_id}/tickets/closed')
    .map(({ url }) => url.search)
  const twoClosed = [
    row({ id: 1, code: 'BUG-001' }),
    row({ id: 3, code: 'BUG-003', status: 'closed', close_reason: 'fixed' }),
    row({ id: 2, code: 'BUG-002', status: 'closed', close_reason: 'fixed', priority: null }),
  ]

  it('counts the closed tickets it did not read, and reads them when "Closed" is picked', async () => {
    const { opened, user } = await openBugs(twoClosed)
    expect(await screen.findByText('BUG-001')).toBeTruthy()
    expect([chipCount('Closed'), chipCount('All')]).toEqual(['2', '3'])
    expect(closedReads(opened)).toEqual([])
    await user.click(screen.getByRole('button', { name: /^Closed/ }))
    expect(await screen.findByText('BUG-003')).toBeTruthy()
    expect(screen.getByText('BUG-002')).toBeTruthy()
    expect(screen.queryByText('BUG-001')).toBeNull()
    expect(closedReads(opened)).toEqual(['?kind=bug'])
  })

  it('names the closed parent of an open child without loading the parent', async () => {
    const { opened } = await openBugs([
      row({ id: 2, code: 'BUG-002', parent_code: 'BUG-001', parent_kind: 'bug', depth: 0 }),
      row({ id: 1, code: 'BUG-001', status: 'closed', close_reason: 'fixed' }),
    ])
    const child = (await screen.findByText('BUG-002')).closest('a')!
    expect(within(child).getByText(/arose from BUG-001/)).toBeTruthy()
    expect(closedReads(opened)).toEqual([])
  })

  it('a priority narrows the closed count and reads the closed tickets with it', async () => {
    // mutation: `priority` left out of the closed read's query in PlaceTickets; the last assert fails
    const { opened, user } = await openBugs(twoClosed)
    await user.click(await screen.findByRole('button', { name: /^Closed/ }))
    await screen.findByText('BUG-002')
    await pick(user, screen, 'Priority', 'Urgent')
    expect(chipCount('Closed')).toBe('1')
    await waitFor(() => expect(screen.queryByText('BUG-002')).toBeNull())
    expect(screen.getByText('BUG-003')).toBeTruthy()
    expect(closedReads(opened)).toEqual(['?kind=bug', '?kind=bug&priority=urgent'])
  })

  it('"More" reads the closed tickets after the last one shown', async () => {
    const closed = Array.from({ length: 101 }, (_, i) => row({ id: 200 - i, code: `BUG-${200 - i}`, status: 'closed', close_reason: 'fixed' }))
    const { opened, user } = await openBugs(closed)
    await user.click(await screen.findByRole('button', { name: /^Closed/ }))
    await screen.findByText('BUG-200')
    expect(screen.queryByText('BUG-100')).toBeNull()
    await user.click(within(document.querySelector<HTMLElement>('.place-tlist')!).getByRole('button', { name: 'More' }))
    expect(await screen.findByText('BUG-100')).toBeTruthy()
    expect(closedReads(opened)).toEqual(['?kind=bug', '?kind=bug&before_id=101'])
  })

  it('a write that makes the page stale reads the closed tickets again', async () => {
    // mutation: the `useReload` line deleted from ClosedLines; the last assert fails
    const { opened, user } = await openBugs(twoClosed)
    await user.click(await screen.findByRole('button', { name: /^Closed/ }))
    await screen.findByText('BUG-002')
    await act(async () => { await markStale('POST /api/p/{slug}/tickets/{code}/actions') })
    expect(closedReads(opened)).toEqual(['?kind=bug', '?kind=bug'])
  })
})

describe('exporting a ticket', () => {
  it('exports the ticket and says so', async () => {
    const created = vi.fn(() => 'blob:ticket')
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: created, revokeObjectURL: vi.fn() }))
    const downloads: string[] = []
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) { downloads.push(this.download) })
    const user = userEvent.setup()
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': ticketDetail }, <Where />)
    await user.click(await screen.findByRole('button', { name: 'More' }))
    await user.click(screen.getByRole('menuitem', { name: /Export/ }))
    expect(downloads).toEqual(['BUG-001.md'])
    expect(created).toHaveBeenCalledTimes(1)
    await findToast(/^The ticket is downloaded/)
    clicked.mockRestore()
  })
})

describe('the open ticket in its shell', () => {
  const lanes: Lane[] = [
    { status: 'new', tickets: [{ code: 'BUG-001', title: 'مشكلة', mine: true }, { code: 'BUG-002', title: 'ثانية', mine: false }, { code: 'BUG-004', title: 'رابعة', mine: false }] },
    { status: 'in_progress', tickets: [{ code: 'BUG-003', title: 'الطابعة', mine: true }] },
    { status: 'awaiting_retest', tickets: [] },
  ]
  /** Answer each ticket's page with the lanes, the ticket in its own status. */
  const pages = ({ url }: { url: URL }) => {
    const code = url.pathname.split('/').at(-1)!
    return { ...ticketDetail, code, status: code === 'BUG-003' ? 'in_progress' as const : 'new' as const, lanes }
  }
  /** Return the codes the strip's line holds. */
  const chips = () => [...document.querySelectorAll('.ticket-strip-chips .ticket-chip')].map((x) => x.textContent)
  /** Return the words of the strip's status button. */
  const status = () => document.querySelector('.ticket-status')?.textContent ?? null
  /** Open the status button's menu and return its statuses as their words. */
  const menu = async (user: ReturnType<typeof userEvent.setup>) => {
    await user.click(document.querySelector<HTMLElement>('.ticket-status')!)
    return screen.getAllByRole('menuitem').map((x) => x.textContent)
  }
  /** Return where the head's move of this name leads, or null when it is off. */
  const moveTo = (name: 'Previous' | 'Next') => screen.queryAllByRole('link', { name }).at(-1)?.getAttribute('href') ?? null
  /** Return the strip's search field. */
  const searchField = () => screen.getByRole('searchbox', { name: 'Search the tickets' }) as HTMLInputElement
  /** Open a ticket with the lanes. */
  async function openTicket(code: string) {
    openAt(`/p/demo/tickets/${code}`, PAGES, { 'GET /api/p/{slug}/tickets/{code}': pages }, <Where />)
    await screen.findByRole('link', { name: code, current: 'page' })
  }

  it("draws the open ticket's status with its tickets alone, and lists the statuses in view in its menu", async () => {
    await openTicket('BUG-001')
    expect(status()).toBe('New3')
    expect(chips()).toEqual(['BUG-001', 'BUG-002', 'BUG-004'])
    // a status with nothing in view is not listed
    expect(await menu(userEvent.setup())).toEqual(['New3', 'In progress1'])
    expect(screen.getByRole('link', { name: 'BUG-001', current: 'page' }).className).toContain('here')
    expect(screen.queryByRole('radio', { name: /^Pool/ })).toBeNull()
  })

  it("narrows the strip by the project's Mine, and keeps the choice for the board and the map", async () => {
    await openTicket('BUG-001')
    const user = userEvent.setup()
    await user.click(screen.getByRole('radio', { name: /^Mine/ }))
    expect(chips()).toEqual(['BUG-001'])
    expect(status()).toBe('New1')
    expect(readSaved('scope.demo')).toBe('mine')
  })

  it('narrows the strip by the search, the counts following it', async () => {
    // Mutation: make the shown tickets ignore what was typed; this goes red.
    await openTicket('BUG-001')
    const user = userEvent.setup()
    await user.type(searchField(), 'الطابعة')
    // the open ticket's status has none left: the button names the statuses, its menu the one left
    expect(status()).toBe('Statuses1')
    expect(screen.getByText('Nothing of this status in this view')).toBeTruthy()
    expect(await menu(user)).toEqual(['In progress1'])
    await user.keyboard('{Escape}')
    expect(screen.getByRole('radio', { name: 'All 1' })).toBeTruthy()
    await user.clear(searchField())
    await user.type(searchField(), 'nothing holds this')
    expect(screen.getByText('No ticket matches')).toBeTruthy()
  })

  it("opens a status's first ticket from the menu, and keeps the way back", async () => {
    await openTicket('BUG-001')
    const user = userEvent.setup()
    await menu(user)
    await user.click(screen.getByRole('menuitem', { name: /In progress/ }))
    expect(await screen.findByRole('link', { name: 'BUG-003', current: 'page' })).toBeTruthy()
    expect(status()).toBe('In progress1')
    expect(screen.getByRole('button', { name: 'Back to Tickets' })).toBeTruthy()
  })

  it('walks the tickets in view across statuses, and skips those Mine leaves out', async () => {
    // Mutation: make the moves walk the whole board, not what the strip shows; this goes red.
    await openTicket('BUG-004')
    expect(moveTo('Next')).toBe('/p/demo/tickets/BUG-003')
    expect(moveTo('Previous')).toBe('/p/demo/tickets/BUG-002')
    cleanup()
    await openTicket('BUG-001')
    expect(moveTo('Previous')).toBeNull()
    await userEvent.click(screen.getByRole('radio', { name: /^Mine/ }))
    expect(moveTo('Next')).toBe('/p/demo/tickets/BUG-003')
  })

  /** Return the strip's move of this name: a link, or a button turned off. */
  const stripMove = (name: string) => {
    const strip = within(document.querySelector('.ticket-strip') as HTMLElement)
    return strip.queryByRole('link', { name }) ?? strip.getByRole('button', { name })
  }
  /** Hover an element and return the tool's tooltip over it, then leave it. */
  async function hintOf(user: ReturnType<typeof userEvent.setup>, el: HTMLElement): Promise<string> {
    const anchor = el.closest('.hint-anchor') as HTMLElement
    await user.hover(anchor)
    const text = (await screen.findByRole('tooltip', { hidden: true })).textContent ?? ''
    await user.unhover(anchor)
    return text
  }

  it('the head and the pinned bar keep no previous or next', async () => {
    // Mutation 7: make `TicketActs` keep previous and next; this goes red.
    await openTicket('BUG-002')
    for (const box of ['.ticket-head', '.open-pin-bar']) {
      const place = within(document.querySelector(box) as HTMLElement)
      for (const name of ['Previous', 'Next']) {
        expect(place.queryByRole('link', { name })).toBeNull()
        expect(place.queryByRole('button', { name })).toBeNull()
      }
    }
    expect(stripMove('Previous')).toBeTruthy()
    expect(stripMove('Next')).toBeTruthy()
  })

  it("the ticket pair says the open ticket's place and where each move leads", async () => {
    // Mutation 8: make the ticket's hint drop its status; this goes red.
    await openTicket('BUG-002')
    const user = userEvent.setup()
    expect(document.querySelector('.ticket-strip .strip-pair > span:not(.hint-anchor)')?.textContent).toBe('2 of 3')
    expect(await hintOf(user, stripMove('Previous'))).toBe('Previous: BUG-001 · مشكلة')
    expect(await hintOf(user, stripMove('Next'))).toBe('Next: BUG-004 · رابعة')
    cleanup()
    await openTicket('BUG-004')
    expect(await hintOf(user, stripMove('Next'))).toBe('Next: BUG-003 · الطابعة, in In progress')
    cleanup()
    await openTicket('BUG-003')
    expect((stripMove('Next') as HTMLButtonElement).disabled).toBe(true)
    expect(await hintOf(user, stripMove('Next'))).toBe('No ticket after this one')
  })

  it('the search takes its width while focused or holding text', async () => {
    // Mutation: drop the class that widens it; this goes red.
    await openTicket('BUG-001')
    const user = userEvent.setup()
    const find = () => searchField().closest('.strip-find')!
    expect(find().className).not.toContain('on')
    await user.type(searchField(), 'BUG')
    await user.click(document.body)
    expect(find().className).toContain('on')
  })

  it('the switch shows its icon and count', async () => {
    await openTicket('BUG-001')
    expect(screen.getByRole('radio', { name: 'Mine 2' }).textContent).not.toContain('Mine')
  })

  it('with the open ticket out of view the pair draws its arrows alone', async () => {
    await openTicket('BUG-002')
    await userEvent.click(screen.getByRole('radio', { name: /^Mine/ }))
    // BUG-002 is not mine: the line leaves it out
    expect(document.querySelector('.ticket-strip .strip-pair')?.textContent).not.toContain('of')
    expect(moveTo('Next')).toBe('/p/demo/tickets/BUG-003')
  })

  it('keeps the search while the person moves, and drops it once the ticket closes', async () => {
    await openTicket('BUG-001')
    const user = userEvent.setup()
    await user.type(searchField(), 'BUG')
    await user.click(screen.getAllByRole('link', { name: 'Next' }).at(-1)!)
    expect(await screen.findByRole('link', { name: 'BUG-002', current: 'page' })).toBeTruthy()
    expect(searchField().value).toBe('BUG')
    cleanup()
    await openTicket('BUG-001')
    expect(searchField().value).toBe('')
  })

  // found in review: the foot is not part of the body that slides, so a draft written on one ticket stayed in the field of the next
  it('leaves no reply draft behind when it moves to the next ticket', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': pages,
    }, <Where />)
    await user.type(await screen.findByPlaceholderText(/Write your reply/), 'a draft for BUG-001')
    await user.click(screen.getAllByRole('link', { name: 'Next' })[0])
    await screen.findByRole('link', { name: 'BUG-002', current: 'page' })
    expect((screen.getByPlaceholderText(/Write your reply/) as HTMLTextAreaElement).value).toBe('')
  })

  it('goes back to the check it was opened from', async () => {
    const opened = { to: '/p/demo/checks/USR-001', label: 'USR-001', icon: 'ti-checkbox', scroll: 0 }
    openAt({ pathname: '/p/demo/tickets/BUG-001', state: { from: [opened] } }, { ticket: <TicketPage />, check: <div>the check page</div> },
      { 'GET /api/p/{slug}/tickets/{code}': ticketDetail }, <Where />)
    const back = await screen.findByRole('button', { name: 'Back to USR-001' })
    await userEvent.click(back)
    expect(await screen.findByText('the check page')).toBeTruthy()
    expect(screen.getByTestId('where').textContent).toBe('')
  })

  it('names the ticket on the way back from the check it links to', async () => {
    openAt('/p/demo/tickets/BUG-001', { ticket: <TicketPage />, check: <CheckBack /> }, { 'GET /api/p/{slug}/tickets/{code}': ticketDetail })
    await userEvent.click(await screen.findByRole('link', { name: 'USR-001' }))
    expect(await screen.findByTestId('back')).toBeTruthy()
    expect(screen.getByTestId('back').textContent).toBe('BUG-001')
  })

  it("grows the reply's field up to 160px", async () => {
    const heights = { value: 40 }
    const scroll = vi.spyOn(HTMLTextAreaElement.prototype, 'scrollHeight', 'get').mockImplementation(() => heights.value)
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, status: 'in_progress' } }, <Where />)
    const field = (await screen.findByPlaceholderText(/Write your reply/)) as HTMLTextAreaElement
    heights.value = 50
    fireEvent.change(field, { target: { value: 'a line' } })
    expect(field.style.height).toBe('52px')
    heights.value = 400
    fireEvent.change(field, { target: { value: 'a long reply' } })
    expect(field.style.height).toBe('160px')
    expect(field.style.overflowY).toBe('auto')
    scroll.mockRestore()
  })

  // The reply foot follows the ticket's `allowed_actions` alone: the server takes a comment on a closed ticket.
  // Mutation: put `ticket.status !== 'closed' &&` back before `canReply` in TicketPage.tsx; the first read fails.
  it('draws the reply foot of a closed ticket when its actions hold a comment, and none when they do not', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, status: 'closed', close_reason: 'fixed', allowed_actions: ['comment'] } }, <Where />)
    expect(await screen.findByRole('button', { name: 'Send reply' })).toBeTruthy()
    cleanup()
    // the twin: the same closed ticket whose actions hold no comment has none
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, status: 'closed', close_reason: 'fixed', allowed_actions: [] } }, <Where />)
    await screen.findByRole('heading', { name: 'Timeline' })
    expect(screen.queryByRole('button', { name: 'Send reply' })).toBeNull()
  })
})

/** The page a ticket's check link leads to: it prints what its way back is called, if it has one. */
function CheckBack() {
  const stack = (useLocation().state as { from?: { label: string }[] } | null)?.from ?? []
  return <span data-testid="back">{stack.at(-1)?.label}</span>
}
