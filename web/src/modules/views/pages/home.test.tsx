// home.test.tsx: "Home" (docs/design-system.md § 9.1): the greeting and the day's sum; an
// invitation that waits, as a card; Stuck, three cards and "+N more"; then What's New, the bell's lines of the last 7
// days by day, with its filters. A page at two addresses, which sends one read.
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { Home, MyProject, Notification, Notifications, StuckRow, TaskProject, TaskTicket } from '../../../lib/types'
import type { OperationKey } from '../../../lib/wire'
import homeCss from '../../../styles/home.css?raw'
import { findToast, member, refusal, tasks, type StubRoutes } from '../../../test/fixtures'
import { openAt, type OpenedPage } from '../../../test/openAt'
import { HomePage } from './HomePage'

/** The moment every test reads as now: Tuesday 20 October 2026, in the morning in Amman. */
const NOW = new Date('2026-10-20T09:00:00Z')
const daysAgo = (n: number) => new Date(NOW.getTime() - n * 86_400_000).toISOString()
const hoursAgo = (n: number) => new Date(NOW.getTime() - n * 3_600_000).toISOString()

/** A project of the person, opened `opened` days ago (never, for null). */
const project = (name: string, opened: number | null, over: Partial<MyProject> = {}): MyProject => ({
  slug: `p-${name}`, name, description: null, roles: ['tester'], waiting: 0, away: false,
  last_opened_at: opened === null ? null : daysAgo(opened), pulse: null, ...over,
})

/** A ticket waiting for the person in a lane. */
const ticket = (code: string, lane: TaskTicket['lane'], over: Partial<TaskTicket> = {}): TaskTicket => ({
  row: 'ticket', code, kind: 'bug', title: `Title of ${code}`, status: 'new', priority: null, severity: null, question: null, given_back: null,
  given_back_by: null, why: 'queue', how: null, lane, since: daysAgo(1), started: false, waits_on: 0, taken_by: null, taken_by_acted_at: null, paused_at: null, pause_reason: null, last_act_at: null, ...over,
})

/** A project's part of the tasks. */
const holding = (slug: string, name: string, roles: TaskProject['roles'], tickets: TaskTicket[]): TaskProject => ({
  slug, name, away: false, away_since: null, roles, checks: [], tickets, drafts: [], retests: [],
})

const DEMO = project('Demo', 0, { slug: 'demo', roles: ['owner', 'tester'], waiting: 2 })
const SHOP = project('Shop', 3, { slug: 'shop', waiting: 3 })
const home: Home = { projects: [DEMO, SHOP], tasks, stuck: [] }

/** Show where the router is and what state the move carried. */
function Where() {
  const { pathname, state } = useLocation()
  return <div data-testid="where" data-state={JSON.stringify(state)}>{pathname}</div>
}
const where = () => screen.getByTestId('where').textContent

/** Open the page at an address, with the stand-in answering the routes given. */
function renderAt(path: string, answer: Home = home, routes: StubRoutes = {}) {
  return openAt(path, {
    home: <HomePage />, tasks: <div>my tasks page</div>, check: <div>the check page</div>, ticket: <div>the ticket page</div>,
    round: <div>the round page</div>, projects: <div>my projects page</div>, members: <div>the members page</div>,
  }, { 'GET /api/me': { ...member, name: 'Sara Najjar' }, 'GET /api/me/home': answer, ...routes }, <Where />)
}

/** Return the body of the first call sent to an operation. */
const bodyOf = (opened: OpenedPage, key: OperationKey) => opened.sent(key)[0].body

/** A ticket stuck for the person: by default their agent's stall in Shop, since two days. */
const stuckRow = (code: string, over: Partial<StuckRow> = {}): StuckRow => ({
  slug: 'shop', code, kind: 'bug', title: `Title of ${code}`, why: 'agent', agent: 'Claude', since: daysAgo(2),
  release: null, return_date: null, pause_reason: null, ...over,
})

/** A line of the bell: by default Omar's comment on Demo's BUG-1, an hour ago, unread. */
const bellLine = (id: number, kind: Notification['kind'], over: Partial<Notification> = {}, facts: Partial<NonNullable<Notification['facts']>> = {}): Notification => ({
  id, kind, project_slug: 'demo', project_name: 'Demo', done_by_name: 'Omar Khatib', done_by_kind: 'human', subject_id: null, subject_name: null,
  needs_answer: false, roles: [], transfer: false, ticket_title: 'Title of the ticket', urgent: false, waits_for_reply: false, important: false,
  created_at: hoursAgo(1), read_at: null, ...over,
  facts: { checks: null, place: null, round: null, round_id: null, node_id: null, batch_id: null, code: 'BUG-1', what: null, why: null, reason: null, tickets: null, since: null, excerpt: null, attachments: null, ...facts },
})
const bellOf = (lines: Notification[]): Notifications => ({ notifications: lines, unread: lines.filter((l) => !l.read_at).length, invitations_waiting: 0 })
/** Draw Home at /home with the bell answering these lines. */
const withBell = (lines: Notification[], routes: StubRoutes = {}) => renderAt('/home', home, { 'GET /api/me/notifications': bellOf(lines), ...routes })
const days = () => [...document.querySelectorAll('.wn-day')].map((d) => d.textContent)
const wnRows = () => [...document.querySelectorAll('.wn-line')]
const codes = () => wnRows().map((r) => r.querySelector('.wn-code')?.textContent)
const segments = () => [...document.querySelectorAll('.wn-filters .tasks-filters button')].map((b) => b.textContent)

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(NOW)
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('Home', () => {
  it('greets the person and sums the day up', async () => {
    const many = Array.from({ length: 11 }, (_, i) => ticket(`BUG-${100 + i}`, 'fix'))
    const day: Home = { projects: [DEMO, SHOP], tasks: { projects: [
      holding('demo', 'Demo', ['developer'], many),
      holding('shop', 'Shop', ['developer'], [ticket('BUG-200', 'fix', { priority: 'urgent' })]),
    ] }, stuck: [] }
    renderAt('/home', day)
    expect(await screen.findByRole('heading', { name: 'Hello Sara, what do we have today?' })).toBeTruthy()
    expect(document.querySelector('.home-page .page-head .sub')?.textContent)
      .toBe('Tuesday 20 October · 12 tasks wait for you in 2 projects · 1 urgent')
  })

  it('lists the five projects opened last, newest first, then "All my projects"', async () => {
    const seven = [project('A', 3), project('B', 0, { waiting: 4 }), project('C', null), project('D', 1), project('E', 6), project('F', 2), project('G', 5)]
    renderAt('/home', { ...home, projects: seven })
    await screen.findByRole('navigation', { name: 'Your projects' })
    const chips = [...document.querySelectorAll('.home-project')]
    expect(chips.map((c) => c.querySelector('bdi')?.textContent)).toEqual(['B', 'D', 'F', 'A', 'G'])
    expect(chips[0].querySelector('.n')?.textContent).toBe('4')
    expect(chips.slice(1).some((c) => c.querySelector('.n'))).toBe(false)
    expect(chips[0].getAttribute('href')).toBe('/p/p-B')
    const links = within(screen.getByRole('navigation', { name: 'Your projects' })).getAllByRole('link')
    expect(links[links.length - 1].textContent).toBe('All my projects')
    expect(links[links.length - 1].getAttribute('href')).toBe('/projects')
  })

  it("a project's name in a What's New line opens the project, not the line's event", async () => {
    const user = userEvent.setup()
    const opened = withBell([bellLine(1, 'mentioned')])
    await screen.findByRole('heading', { name: /What's New/ })
    await user.click(document.querySelector('.wn-proj .project-link') as HTMLElement)
    expect(await screen.findByText('the round page')).toBeTruthy()
    // the line stays unread: the click did not reach the line
    expect(where()).toBe('/p/demo')
    expect(opened.calls()).not.toContain('POST /api/me/notifications/read')
    // the pointer on the line, not only on the name, lights it: else no one tries the name
    // mutation: drop the `.wn-line:hover .project-link` rule from home.css; this goes red
    expect(homeCss).toMatch(/\.wn-line:hover \.project-link \{[^}]*text-decoration: underline/)
  })

  it('draws no projects line with a single project', async () => {
    renderAt('/home', { ...home, projects: [DEMO] })
    await screen.findByRole('heading', { name: 'Hello Sara, what do we have today?' })
    expect(screen.queryByRole('navigation', { name: 'Your projects' })).toBeNull()
  })

  it('draws three stuck cards and "+1 more", every card once opened, and folds them back', async () => {
    const user = userEvent.setup()
    const four = ['BUG-001', 'BUG-002', 'BUG-003', 'BUG-004'].map((code) => stuckRow(code))
    renderAt('/home', { ...home, stuck: four })
    const head = await screen.findByRole('heading', { name: /Stuck/ })
    expect(head.textContent).toBe('Stuckin all your projects4')
    expect(document.querySelectorAll('.hn-card')).toHaveLength(3)
    const more = document.querySelector('.hn-more-card') as HTMLElement
    expect([more.querySelector('.hn-d')?.textContent, more.querySelector('.hn-m')?.textContent, more.querySelector('small')?.textContent])
      .toEqual(['+1', '+2', 'more'])
    await user.click(more)
    expect(document.querySelectorAll('.hn-card')).toHaveLength(4)
    expect(document.querySelector('.hn-more-card')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Less' }))
    expect(document.querySelectorAll('.hn-card')).toHaveLength(3)
  })

  it("says on a stuck card that its holder paused it, and why", async () => {
    const user = userEvent.setup()
    renderAt('/home', { ...home, stuck: [stuckRow('BUG-001', { why: 'agent', agent: 'Claude', since: daysAgo(3), pause_reason: 'Waiting for the owner' }), stuckRow('BUG-002')] })
    await screen.findByRole('heading', { name: /Stuck/ })
    await user.click(document.querySelector('.hn-more-card') as HTMLElement)
    const [paused, plain] = [...document.querySelectorAll<HTMLElement>('.hn-card')]
    expect(paused.querySelector('.pause-mark')?.textContent).toBe('Paused · Waiting for the owner')
    expect(plain.querySelector('.pause-mark')).toBeNull()
  })

  it('words each stuck card by why it is stuck, and opens its ticket', async () => {
    const user = userEvent.setup()
    const rows = [
      stuckRow('BUG-001', { why: 'agent', agent: 'Claude', since: daysAgo(3) }),
      stuckRow('BUG-002', { why: 'own', agent: null, since: daysAgo(1) }),
      stuckRow('BUG-003', { why: 'release', agent: null, release: '2.5' }),
      stuckRow('BUG-004', { why: 'date', agent: null, return_date: '2026-10-18' }),
    ]
    renderAt('/home', { ...home, stuck: rows })
    await screen.findByRole('heading', { name: /Stuck/ })
    await user.click(document.querySelector('.hn-more-card') as HTMLElement)
    const cards = [...document.querySelectorAll<HTMLElement>('.hn-card')]
    // a name is isolated, so in Arabic the robot stays at the line's start; the test reads the words without the marks
    const plain = (text?: string | null) => text?.replace(/[⁨⁩]/g, '')
    expect(cards.map((c) => [plain(c.querySelector('.t')?.textContent), c.querySelector('small')?.textContent])).toEqual([
      ['Claude has not acted on it for 3 days', 'Take it back, give it back, or wait'],
      ['You have not acted on it for 1 day', 'Work on it, or give it back'],
      ['Deferred until 2.5, which is released', 'Reopen or close it'],
      ['Deferred until 18 Oct', 'Reopen or close it'],
    ])
    expect(cards[0].querySelector('.agent-mark')).toBeTruthy()
    expect(cards[1].querySelector('.agent-mark')).toBeNull()
    expect(cards[0].getAttribute('href')).toBe('/p/shop/tickets/BUG-001')
    expect(cards.map((c) => c.style.getPropertyValue('--tone'))).toEqual(['var(--warning)', 'var(--warning)', 'var(--info)', 'var(--info)'])
  })

  it('draws no Stuck with nothing stuck', async () => {
    // Mutation: draw the part with no row; this goes red.
    renderAt('/home')
    await screen.findByRole('heading', { name: "What's New" })
    expect(screen.queryByRole('heading', { name: /Stuck/ })).toBeNull()
  })

  it("shows What's New: the rows of 7 days, the unread count, and the days with rows only", async () => {
    // Mutation: read every line of the bell, not 7 days'; this goes red with the line of 9 days.
    withBell([
      bellLine(1, 'ticket_comment', {}, { excerpt: 'It fails on save', attachments: 1 }),
      bellLine(2, 'mentioned', { created_at: hoursAgo(2) }, { code: 'BUG-2', excerpt: '@Sara look at this' }),
      bellLine(3, 'ticket_closed', { created_at: daysAgo(3), read_at: daysAgo(3) }, { code: 'BUG-3' }),
      bellLine(4, 'ticket_comment', { created_at: daysAgo(9) }, { code: 'BUG-9' }),
    ])
    const head = await screen.findByRole('heading', { name: /What's New/ })
    expect(head.querySelector('.n')?.textContent).toBe('2')
    expect(days()).toEqual(['Today2', 'Earlier this week1all read'])
    expect(codes()).toEqual(['BUG-1', 'BUG-2'])
    // a line alone carries no attachments' tag: only a joined row sums them (design-system.md § 5.2)
    expect(wnRows()[0].querySelector('.wn-tags')).toBeNull()
    expect(wnRows()[1].querySelector('.wn-quote')?.textContent).toBe('@Sara look at this')
    expect(wnRows()[1].querySelector('.wn-at')?.textContent).toBe('@Sara')
  })

  it("draws a line a server's clock ahead dated tomorrow under Today", async () => {
    // Mutation: drop the floor of 0 in `daysAgo`; the line falls in no day, though the head counts it.
    withBell([bellLine(1, 'ticket_comment', { created_at: hoursAgo(-16) })])
    await screen.findByRole('heading', { name: /What's New/ })
    expect(days()).toEqual(['Today1'])
    expect(codes()).toEqual(['BUG-1'])
  })

  it('folds a day all read at first, and a folded day sums its unread and important rows', async () => {
    const user = userEvent.setup()
    const yesterday = { created_at: daysAgo(1) }
    withBell([
      ...[11, 12, 13, 14].map((id) => bellLine(id, 'ticket_comment', yesterday, { code: `BUG-${id}` })),
      bellLine(15, 'mentioned', { ...yesterday, important: true }, { code: 'BUG-15' }),
      bellLine(16, 'asked_you', { ...yesterday, waits_for_reply: true, important: true }, { code: 'BUG-16' }),
      bellLine(17, 'ticket_closed', { created_at: daysAgo(4), read_at: daysAgo(4) }, { code: 'BUG-17' }),
    ])
    const yesterdayDay = await screen.findByRole('button', { name: /^Yesterday/ })
    expect(yesterdayDay.getAttribute('aria-expanded')).toBe('true')
    const week = screen.getByRole('button', { name: /^Earlier this week/ })
    expect(week.getAttribute('aria-expanded')).toBe('false')
    expect(week.querySelector('.wn-sum')?.textContent).toBe('all read')
    // the arrow is drawn for right-to-left, and base.css turns it in English
    expect(week.querySelector('.ti-chevron-left')).toBeTruthy()
    await user.click(yesterdayDay)
    expect(yesterdayDay.querySelector('.wn-sum')?.textContent).toBe('6 unread2 important')
    expect(wnRows()).toHaveLength(0)
  })

  it("keeps the important rows, and a project's rows, through the projects' menu and [All | Important]", async () => {
    const user = userEvent.setup()
    const shop = { project_slug: 'shop', project_name: 'Shop' }
    withBell([
      bellLine(1, 'ticket_comment'),
      bellLine(2, 'mentioned', { important: true }, { code: 'BUG-2' }),
      bellLine(3, 'asked_you', { ...shop, waits_for_reply: true, important: true }, { code: 'BUG-3' }),
      bellLine(4, 'ticket_comment', shop, { code: 'BUG-4' }),
      bellLine(5, 'mentioned', { read_at: hoursAgo(0), important: true }, { code: 'BUG-5' }),
    ])
    await screen.findByRole('heading', { name: /What's New/ })
    // Important counts the unread important rows: the mention read is in the filter, not in its count
    expect(segments()).toEqual(['All', 'Important2'])
    await user.click(screen.getByRole('button', { name: /^Important/ }))
    expect(codes()).toEqual(['BUG-2', 'BUG-3', 'BUG-5'])
    await user.click(screen.getByRole('button', { name: /Project$/ }))
    // the menu counts every line, and names the projects in the order of their newest line
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['All projects · 5', 'Demo · 3', 'Shop · 2'])
    await user.click(screen.getByRole('option', { name: 'Shop · 2' }))
    expect(codes()).toEqual(['BUG-3'])
    await user.click(screen.getByRole('button', { name: 'All' }))
    expect(codes()).toEqual(['BUG-3', 'BUG-4'])
  })

  it('a project with no line is not in the menu', async () => {
    const user = userEvent.setup()
    withBell([bellLine(1, 'ticket_comment')])
    await screen.findByRole('heading', { name: /What's New/ })
    await user.click(screen.getByRole('button', { name: /Project$/ }))
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['All projects · 1', 'Demo · 1'])
  })

  it('the days are lines of one list', async () => {
    withBell([bellLine(1, 'ticket_comment'), bellLine(2, 'mentioned', { created_at: hoursAgo(24) }, { code: 'BUG-2' }),
      bellLine(3, 'mentioned', { created_at: hoursAgo(72) }, { code: 'BUG-3' })])
    await screen.findByRole('heading', { name: /What's New/ })
    expect(document.querySelectorAll('.wn-list')).toHaveLength(1)
    expect(document.querySelectorAll('.wn-list > .wn-day')).toHaveLength(3)
  })

  it("a section's line underlines its place, a ticket's line its code", async () => {
    withBell([
      bellLine(2, 'parts_assigned', { ticket_title: null }, { code: null, checks: 3, place: 'Payment', round: 2, round_id: 20, node_id: 5 }),
      bellLine(1, 'mentioned'),
    ])
    await screen.findByRole('heading', { name: /What's New/ })
    const [section, ticket] = wnRows()
    expect(section.querySelector('.wn-link')?.textContent).toBe('Payment')
    expect(section.querySelector('.wn-code')).toBeNull()
    expect(ticket.querySelector('.wn-code')?.textContent).toBe('BUG-1')
    expect(ticket.querySelector('.wn-link')).toBeNull()
  })

  it("opens a joined row's ticket, reads its lines, and the bell's count drops", async () => {
    const user = userEvent.setup()
    const lines = [
      bellLine(3, 'ticket_comment', {}, { excerpt: 'third', attachments: 2 }),
      bellLine(2, 'ticket_comment', { done_by_name: 'Hala Mansour' }, { excerpt: 'second', attachments: 1 }),
      bellLine(1, 'mentioned', {}, { code: 'BUG-2' }),
    ]
    const after = bellOf([{ ...lines[0], read_at: hoursAgo(0) }, { ...lines[1], read_at: hoursAgo(0) }, lines[2]])
    // the ticket's page opens in the project's shell, whose bell asks again: the server answers the lines as read
    let read = false
    const opened = renderAt('/home', home, {
      'GET /api/me/notifications': () => (read ? after : bellOf(lines)),
      'POST /api/me/notifications/read': () => { read = true; return after },
    })
    await screen.findByRole('heading', { name: /What's New/ })
    await waitFor(() => expect(document.querySelector('.bell-count')?.textContent).toBe('2'))
    const joined = wnRows()[0]
    expect(joined.querySelector('.line-count')?.textContent).toBe('2')
    expect(joined.querySelector('.wn-tags .line-tag')?.textContent).toBe('3 attachments')
    expect(joined.querySelectorAll('.wn-people .wn-av')).toHaveLength(2)
    await user.click(joined)
    expect(await screen.findByText('the ticket page')).toBeTruthy()
    expect(where()).toBe('/p/demo/tickets/BUG-1')
    expect(bodyOf(opened, 'POST /api/me/notifications/read')).toEqual({ ids: [3, 2] })
    await waitFor(() => expect(document.querySelector('.bell-count')?.textContent).toBe('1'))
  })

  it("a roles' line opens the project's members, and is read", async () => {
    const user = userEvent.setup()
    const opened = withBell([bellLine(1, 'roles_changed', { roles: ['tester'] }, { code: null })],
      { 'POST /api/me/notifications/read': bellOf([]) })
    await screen.findByRole('heading', { name: /What's New/ })
    await user.click(wnRows()[0])
    expect(await screen.findByText('the members page')).toBeTruthy()
    expect(where()).toBe('/p/demo/members')
    expect(bodyOf(opened, 'POST /api/me/notifications/read')).toEqual({ ids: [1] })
  })

  it('says why in a toast when the read of a row is refused, and opens nothing', async () => {
    // Mutation: drop the toast in `useOpenRow`; this goes red, the click saying nothing.
    const user = userEvent.setup()
    withBell([bellLine(1, 'ticket_comment')], { 'POST /api/me/notifications/read': refusal(403, 'AGENT_NOT_ALLOWED', 'Not for an agent') })
    await screen.findByRole('heading', { name: /What's New/ })
    await user.click(wnRows()[0])
    expect(await findToast(/Not for an agent/)).toBeTruthy()
    expect(where()).toBe('/home')
  })

  it('marks every line read from its head', async () => {
    const user = userEvent.setup()
    const opened = withBell([bellLine(1, 'ticket_comment')], { 'POST /api/me/notifications/read': bellOf([]) })
    await user.click(await screen.findByRole('button', { name: 'Mark all read' }))
    expect(bodyOf(opened, 'POST /api/me/notifications/read')).toEqual({ ids: null })
  })

  it('draws an invitation that waits as a card, and "Accept" accepts it', async () => {
    const user = userEvent.setup()
    const invite = bellLine(9, 'invitation', {
      needs_answer: true, subject_id: 5, roles: ['tester'], done_by_name: 'Hala Mansour', project_slug: 'shop', project_name: 'Shop', ticket_title: null,
    }, { code: null })
    const opened = withBell([invite], { 'POST /api/me/invitations/{invitation_id}/accept': { project_slug: 'shop' } })
    const card = (await screen.findByText('invites you to the project', { exact: false })).closest('.home-invite') as HTMLElement
    expect(card.textContent).toContain('Hala Mansour')
    expect(card.textContent).toContain('Shop')
    expect(wnRows()).toHaveLength(0)
    await user.click(within(card).getByRole('button', { name: 'Accept' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/me/invitations/5/accept'))
    expect(await screen.findByText('the round page')).toBeTruthy()
  })

  it('says "Nothing new here." with no line', async () => {
    withBell([])
    expect(await screen.findByText('Nothing new here.')).toBeTruthy()
    expect(document.querySelector('.wn-filters')).toBeNull()
  })

  it('sends one read', async () => {
    const opened = renderAt('/home')
    await screen.findByRole('heading', { name: /Hello/ })
    await waitFor(() => expect(opened.sent('GET /api/me/notifications').length).toBeGreaterThan(0))
    expect(opened.calls()).toEqual(['GET /api/me/home'])
  })
})
