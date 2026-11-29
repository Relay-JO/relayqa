// myTasks.test.tsx: "My tasks", as docs/design-system.md § 9.1 draws it: a work list in three
// tabs, a line a task, the filters on one row, the pages of a long list, To assign by project and its assignment in
// place, the away chip, and the line the way back returns to. A page at two addresses.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { WorkRedirect } from '../../../components/WorkRedirect'
import type { Bootstrap, Members, MyTasks, TaskRetest, TaskTicket } from '../../../lib/types'
import shellCss from '../../../styles/shell.css?raw'
import tasksCss from '../../../styles/tasks.css?raw'
import { assignableTo, boot, findToast, pick, refusal, tasks, ticketDetail, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { TasksPage } from './TasksPage'

const frame: Bootstrap = {
  ...boot, project: { ...boot.project, name: 'Demo' }, my_roles: ['owner', 'tester'],
  // what waits in each of the person's projects, as the frame counts it: the bar's My tasks tab adds them up
  my_projects: [{ ...boot.my_projects[0], name: 'Demo', waiting: 3 }, { ...boot.my_projects[0], slug: 'shop', name: 'Shop', waiting: 1 }],
}

/** Show where the router is and what state the move carried, so a test reads the address a page led to. */
function Where() {
  const { pathname, search, state } = useLocation()
  return <div data-testid="where" data-state={JSON.stringify(state)}>{pathname}{search}</div>
}
const where = () => screen.getByTestId('where').textContent
const stateOf = () => JSON.parse(screen.getByTestId('where').dataset.state ?? 'null') as { from?: { to: string; label: string }[] } | null

/** Open the page at an address, with the stand-in answering the routes given. */
function renderAt(path: string | { pathname: string; state: unknown }, routes: StubRoutes = {}) {
  return openAt(path, {
    tasks: <TasksPage />, check: <div>the check page</div>, projects: <div>my projects</div>, ticket: <div>the ticket page</div>,
    node: <div>the section page</div>, workOld: <WorkRedirect />,
  }, {
    'GET /api/me/tasks': tasks,
    'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, 'GET /api/me/projects': { projects: [], last_project: null, invitations: [] }, 'GET /api/me/invitations': [],
    'POST /api/p/{slug}/rounds/{round_id}/enter': boot.round_in_view!,
    ...routes,
  }, <Where />)
}


/** Return the task lines drawn (not a project's line), each by its code or section's name. */
const lines = () => [...document.querySelectorAll('.task-line:not(.task-group) .task-open')].map((link) => link.textContent)
/** Return a tab by its words. */
const tab = (name: string) => screen.getByRole('tab', { name: new RegExp(`^${name}`) })
/** Return the tabs drawn, each as its words and its count. */
const tabs = () => screen.getAllByRole('tab').map((t) => t.textContent)

/** A ticket row of the answer's first project, with these fields over a plain one. */
const ticket = (over: Partial<TaskTicket>): TaskTicket => ({
  row: 'ticket', code: 'BUG-010', kind: 'bug', title: 'A ticket', status: 'needs_info', priority: null, severity: null, question: 'Which card?', given_back: null,
  given_back_by: null, why: 'queue', how: null, lane: 'answer', since: '2026-10-17T08:00:00Z', started: false, waits_on: 0, taken_by: null, taken_by_acted_at: null, paused_at: null, pause_reason: null, last_act_at: null, ...over,
})

/** The answer with the first project holding these rows only (its section and retest gone) and the second project gone. */
const holding = (rows: { tickets?: TaskTicket[]; retests?: TaskRetest[]; checks?: MyTasks['projects'][number]['checks'] }): MyTasks => ({
  projects: [{ ...tasks.projects[0], checks: rows.checks ?? [], tickets: rows.tickets ?? [], retests: rows.retests ?? [] }],
})

/** Return `n` questions, BUG-101 first, the oldest first so `byOrder` keeps them in that order. */
const questions = (n: number, over: Partial<TaskTicket> = {}) => Array.from({ length: n }, (_, i) =>
  ticket({ code: `BUG-${101 + i}`, since: new Date(Date.parse('2026-10-01T08:00:00Z') + i * 3_600_000).toISOString(), ...over }))

/** The section of the fixtures, started, with the code "Continue" opens. */
const startedSection = { ...tasks.projects[0].checks[0], started: true, continue_code: 'SAL-003', last_act_at: '2026-10-27T08:00:00Z' } as MyTasks['projects'][number]['checks'][number]

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('"My tasks"', () => {
  it('opens on In progress, the last worked on first, no line lit', async () => {
    renderAt('/tasks', { 'GET /api/me/tasks': holding({ tickets: [
      ticket({ code: 'BUG-010', lane: 'fix', started: true, question: null, last_act_at: '2026-10-20T08:00:00Z' }),
      ticket({ code: 'BUG-011', lane: 'fix', started: true, question: null, last_act_at: '2026-10-28T08:00:00Z' }),
    ] }) })
    // the file's first render, cold: under a full parallel run it can pass 1s (as projects.test.tsx's first one)
    await screen.findByRole('link', { name: 'BUG-011' }, { timeout: 5000 })
    expect(tab('In progress').getAttribute('aria-selected')).toBe('true')
    expect(lines()).toEqual(['BUG-011', 'BUG-010'])
    // a lit line read as one to click: the first line looks as the others
    expect(document.querySelectorAll('.task-line.first')).toHaveLength(0)
    expect(tasksCss).not.toMatch(/\.task-line\.first/)
    expect(screen.getByText('the last you worked on first')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'My tasks' }).nextElementSibling?.textContent).toBe('2')
  })

  it('puts each task in its tab', async () => {
    const user = userEvent.setup()
    const one = holding({ checks: [startedSection], tickets: [
      ticket({ code: 'BUG-010', lane: 'fix', started: true, question: null, last_act_at: '2026-10-20T08:00:00Z', paused_at: '2026-10-21T08:00:00Z' }),
      ticket({ code: 'BUG-011', lane: 'assign', why: 'assign', question: null }),
      ticket({ code: 'BUG-012' }),
    ] })
    renderAt('/tasks', { 'GET /api/me/tasks': one })
    await screen.findByRole('link', { name: 'BUG-010' })
    expect(tabs()).toEqual(['In progress2', 'Next1', 'To assign1'])
    // To assign alone stands past a rule: a decision for others, not the person's own work
    expect(screen.getAllByRole('tab').map((t) => t.classList.contains('task-tab-decide'))).toEqual([false, false, true])
    expect(tasksCss).toMatch(/\.task-tab-decide::before \{[^}]*width: 1px/)
    expect(lines()).toEqual(['Sales', 'BUG-010'])
    // a paused ticket says so where an act would stand
    expect(screen.getByText('Paused')).toBeTruthy()
    await user.click(tab('Next'))
    expect(lines()).toEqual(['BUG-012'])
    await user.click(tab('To assign'))
    await user.click(screen.getByRole('button', { name: /Demo/, expanded: false }))
    expect(lines()).toEqual(['BUG-011'])
  })

  it("a project's name on a line is a link to the project", async () => {
    renderAt('/tasks', { 'GET /api/me/tasks': holding({ checks: [startedSection] }) })
    await screen.findByRole('link', { name: 'Sales' })
    expect(document.querySelector('.task-project a.project-link')?.getAttribute('href')).toBe('/p/demo')
    // the pointer on the line, not only on the name, lights it: else no one tries the name
    // mutation: drop the `.task-line:hover .project-link` rule from tasks.css; this goes red
    expect(tasksCss).toMatch(/\.task-line:hover \.project-link \{[^}]*text-decoration: underline/)
  })

  it('shares the list across the first three columns, gives a line 56px and the progress bar 120px', () => {
    // mutation: put the first column back to 116px, the line to 44px, or the bar to 72px; this goes red
    expect(tasksCss).toMatch(/\.task-list \{[^}]*grid-template-columns: minmax\(150px, 1fr\) minmax\(220px, 1\.6fr\) minmax\(0, 2fr\) 104px 88px 128px;/)
    expect(tasksCss).toMatch(/\.task-line \{[^}]*min-height: 56px;/)
    expect(tasksCss).toMatch(/\.task-bar \{[^}]*width: 120px;/)
  })

  it("a section's line enters its round and opens the section's page", async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/tasks', { 'GET /api/me/tasks': holding({ checks: [tasks.projects[0].checks[0]] }) })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    await user.click(screen.getByRole('link', { name: 'Sales' }))
    expect(await screen.findByText('the section page')).toBeTruthy()
    expect(where()).toBe('/p/demo/nodes/1')
    expect(opened.calls()).toContain('POST /api/p/demo/rounds/11/enter')
  })

  it('Continue opens the check after the last recorded, in the round, carrying the way back', async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/tasks', { 'GET /api/me/tasks': holding({ checks: [startedSection] }) })
    await user.click(await screen.findByRole('link', { name: /^Continue/ }))
    expect(await screen.findByText('the check page')).toBeTruthy()
    expect(where()).toBe('/p/demo/checks/SAL-003')
    expect(opened.calls()).toContain('POST /api/p/demo/rounds/11/enter')
    expect(stateOf()?.from?.at(-1)).toMatchObject({ to: '/p/demo/tasks', label: 'My tasks' })
  })

  it('draws the act expected as a guide and the priority as a word', async () => {
    const user = userEvent.setup()
    renderAt('/tasks')
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    // the fixtures' question (soon), retest (urgent) and section (none), in the order of Next
    expect(lines()).toEqual(['BUG-003', 'BUG-001', 'Sales'])
    expect(screen.queryByRole('button', { name: 'Reply' })).toBeNull()
    const words = [...document.querySelectorAll('.task-line')].map((line) => [line.querySelector('.task-act')?.textContent, line.querySelector('.task-prio')?.textContent])
    expect(words).toEqual([['Reply', 'Soon'], ['Verdict', 'Urgent'], ['Check', '']])
    // colour for what decides, neutral for what informs: the act is a neutral tag, the priority a coloured one
    const [first] = document.querySelectorAll('.task-line')
    expect(first.querySelector('.task-act .badge')?.className).toMatch(/\bt-neutral\b/)
    expect(first.querySelector('.task-prio .badge')?.className).toMatch(/\bt-warning\b/)
    expect(screen.getByRole('link', { name: 'BUG-003' }).getAttribute('href')).toBe('/p/demo/tickets/BUG-003')
  })

  it('pages a long list by 10, and 25 shows 25', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': holding({ tickets: questions(12) }) })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    expect(lines()).toHaveLength(10)
    const pager = screen.getByRole('navigation', { name: 'Pages' })
    expect(within(pager).getByText('1–10 of 12')).toBeTruthy()
    await user.click(within(pager).getByRole('button', { name: 'Page 2' }))
    expect(lines()).toEqual(['BUG-111', 'BUG-112'])
    await pick(user, within(pager), 'Lines', '25')
    expect(lines()).toHaveLength(12)
    expect(within(pager).getByText('1–12 of 12')).toBeTruthy()
  })

  it('draws no pager for a list of 10 lines or fewer', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': holding({ tickets: questions(10) }) })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    expect(lines()).toHaveLength(10)
    expect(screen.queryByRole('navigation', { name: 'Pages' })).toBeNull()
  })

  it('To assign groups by project and opens its branches, paged by 5', async () => {
    const user = userEvent.setup()
    const seven = holding({ tickets: questions(7, { lane: 'assign', why: 'assign', question: null, priority: 'urgent' }) })
    seven.projects[0].roles = ['owner']
    renderAt('/tasks', { 'GET /api/me/tasks': seven })
    await user.click(await screen.findByRole('tab', { name: /^To assign/ }))
    const group = screen.getByRole('button', { name: /Demo/, expanded: false })
    expect(group.textContent).toContain('7 tickets')
    expect(group.textContent).toContain('7 urgent')
    // "26 urgent" ran into "oldest yesterday" in the 56px priority column; it is a red tag over the
    // act's and the priority's columns now
    expect(group.querySelector('.task-group-urgent .badge.t-danger')?.textContent).toBe('7 urgent')
    expect(tasksCss).toMatch(/\.task-group-urgent \{ grid-column: span 2; \}/)
    expect(lines()).toEqual([])
    await user.click(group)
    expect(lines()).toHaveLength(5)
    expect(screen.getByText('1–5 of 7')).toBeTruthy()
    // a branch's line carries "Assign", the button that assigns it in place
    expect(document.querySelector('.task-branches .task-act .select-trigger')?.textContent).toBe('Assign')
  })

  describe('Assign in place', () => {
    /** A member of the project with these fields over a plain human. */
    const person = (id: number, name: string, roles: Members['members'][number]['roles'], over: Partial<Members['members'][number]> = {}): Members['members'][number] => ({
      id, name, email: null, kind: 'human', owner_id: null, roles, last_active_at: null, suspended: false, away_since: null,
      holds: { tickets: [], checks: 0 }, allowed_actions: [], assignable_to: assignableTo(over.kind ?? 'human', roles, over.suspended), ...over,
    })
    /** The project's people: the person (7, an owner and a tester), a developer, a tester, and the person's agent. */
    const team: Members = {
      members: [
        person(7, 'سارة النجار', ['owner', 'tester']), person(5, 'Hala Mansour', ['developer']), person(9, 'Lina', ['tester']),
        person(10, 'Agent', ['developer'], { kind: 'agent', owner_id: 7 }),
      ],
      owner_grants: [], invitations: [],
    }
    const section = { ...tasks.projects[0].checks[0], why: 'assign', lane: 'assign' } as MyTasks['projects'][number]['checks'][number]
    const blocked = {
      row: 'blocked', round: tasks.projects[0].checks[0].round, section: { id: 2, title: 'Returns' }, count: 2, first_code: 'RET-001',
      note: 'Which tax?', why: 'assign', how: null, lane: 'assign', since: '2026-10-18T08:00:00Z', started: false, waits_on: 0,
    } as MyTasks['projects'][number]['checks'][number]
    /** To assign holding BUG-023, the section Sales and checks blocked in Returns, for an owner. */
    const waiting = () => {
      const answer = holding({ checks: [section, blocked], tickets: [ticket({ code: 'BUG-023', lane: 'assign', why: 'assign', question: null, status: 'new' })] })
      answer.projects[0].roles = ['owner', 'tester']
      return answer
    }

    /** Open To assign and Demo's branches. */
    async function openDemo(user: ReturnType<typeof userEvent.setup>) {
      await user.click(await screen.findByRole('tab', { name: /^To assign/ }))
      await user.click(screen.getByRole('button', { name: /Demo/, expanded: false }))
    }
    const assignOf = (name: string) => screen.getByRole('button', { name: new RegExp(`Assign ${name} to`) })

    it('reads the members when it opens, not before', async () => {
      const user = userEvent.setup()
      const opened = renderAt('/tasks', { 'GET /api/me/tasks': waiting(), 'GET /api/p/{slug}/members': team })
      await openDemo(user)
      expect(opened.calls()).not.toContain('GET /api/p/demo/members')
      await user.click(assignOf('BUG-023'))
      // a developer for a ticket: Hala alone, no tester and no agent
      await waitFor(() => expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['Hala Mansour · available']))
      await user.keyboard('{Escape}')
      await user.click(assignOf('Sales'))
      // a tester for a section, the person last as "You"
      expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['Lina · available', 'You · available'])
      expect(opened.calls().filter((key) => key === 'GET /api/p/demo/members')).toHaveLength(1)
    })

    it('a pick assigns a ticket and the toast says so', async () => {
      const user = userEvent.setup()
      const opened = renderAt('/tasks', {
        'GET /api/me/tasks': waiting(), 'GET /api/p/{slug}/members': team, 'POST /api/p/{slug}/tickets/{code}/actions': ticketDetail,
      })
      await openDemo(user)
      const reads = opened.calls().filter((key) => key === 'GET /api/me/tasks').length
      await user.click(assignOf('BUG-023'))
      await user.click(await screen.findByRole('option', { name: 'Hala Mansour · available' }))
      await findToast(/BUG-023 assigned to Hala Mansour/)
      expect(opened.sent('POST /api/p/{slug}/tickets/{code}/actions', '/api/p/demo/tickets/BUG-023/actions')[0].body).toEqual({ action: 'assign', assignee_id: 5 })
      // the line leaves by the tasks' own read, sent again after the write
      expect(opened.calls().filter((key) => key === 'GET /api/me/tasks').length).toBeGreaterThan(reads)
    })

    it("a pick assigns a section's part", async () => {
      const user = userEvent.setup()
      const opened = renderAt('/tasks', {
        'GET /api/me/tasks': waiting(), 'GET /api/p/{slug}/members': team, 'POST /api/p/{slug}/rounds/{round_id}/parts/assign': boot.round_in_view!,
      })
      await openDemo(user)
      await user.click(assignOf('Sales'))
      await user.click(await screen.findByRole('option', { name: 'Lina · available' }))
      await findToast(/Sales assigned to Lina/)
      expect(opened.sent('POST /api/p/{slug}/rounds/{round_id}/parts/assign', '/api/p/demo/rounds/11/parts/assign')[0].body).toEqual({ node_id: 1, person_id: 9 })
    })

    it('a pick on its way takes no second pick', async () => {
      const user = userEvent.setup()
      const opened = renderAt('/tasks', { 'GET /api/me/tasks': waiting(), 'GET /api/p/{slug}/members': team })
      await openDemo(user)
      await user.click(assignOf('Sales'))
      const option = await screen.findByRole('option', { name: 'Lina · available' })
      let answer = (_: Response) => {}
      opened.fetch.mockImplementationOnce(() => new Promise<Response>((resolve) => { answer = resolve }))
      await user.click(option)
      // a second pick of a section would move its checks again, to whoever is picked second
      await waitFor(() => expect(assignOf('Sales').hasAttribute('disabled')).toBe(true))
      answer(new Response(JSON.stringify(boot.round_in_view), { status: 200, headers: { 'Content-Type': 'application/json' } }))
      await findToast(/Sales assigned to Lina/)
    })

    it('a refused pick keeps the line and says why', async () => {
      const user = userEvent.setup()
      renderAt('/tasks', {
        'GET /api/me/tasks': waiting(), 'GET /api/p/{slug}/members': team,
        'POST /api/p/{slug}/tickets/{code}/actions': refusal(409, 'TICKET_ACTION_NOT_ALLOWED', 'BUG-023 moved meanwhile'),
      })
      await openDemo(user)
      await user.click(assignOf('BUG-023'))
      await user.click(await screen.findByRole('option', { name: 'Hala Mansour · available' }))
      await findToast(/BUG-023 moved meanwhile/)
      expect(lines()).toContain('BUG-023')
    })

    it('checks blocked by a note keep Decide, a link', async () => {
      const user = userEvent.setup()
      renderAt('/tasks', { 'GET /api/me/tasks': waiting() })
      await openDemo(user)
      const line = screen.getByRole('link', { name: 'RET-001' }).closest('.task-line') as HTMLElement
      expect(within(line).queryByRole('button', { name: /Assign/ })).toBeNull()
      expect(line.querySelector('.task-act')?.textContent).toBe('Decide')
    })
  })

  it("draws To assign for an owner with nothing in it, and not for a role that cannot assign", async () => {
    const one = holding({ tickets: [ticket({ code: 'BUG-010' })] })
    one.projects[0].roles = ['owner']
    renderAt('/tasks', { 'GET /api/me/tasks': one })
    await screen.findByRole('tab', { name: /^Next/ })
    expect(tabs()).toEqual(['In progress0', 'Next1', 'To assign0'])
    cleanup()
    one.projects[0].roles = ['tester', 'developer']
    renderAt('/tasks', { 'GET /api/me/tasks': one })
    await screen.findByRole('tab', { name: /^Next/ })
    expect(tabs()).toEqual(['In progress0', 'Next1'])
  })

  it('shows every project inside a project too, and narrows by project', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/tasks')
    await screen.findByRole('tab', { name: /^Next/ })
    await user.click(screen.getByRole('button', { name: /Project$/ }))
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['All projects · 4', 'Demo · 3', 'Shop · 1'])
    await user.click(screen.getByRole('option', { name: 'Shop · 1' }))
    expect(tabs()).toEqual(['In progress0', 'Next0', 'To assign1'])
  })

  it('the kind menu shows one kind; a priority shows alone, a second adds, All brings all back', async () => {
    const user = userEvent.setup()
    renderAt('/tasks')
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    await pick(user, screen, 'Kind', 'Section in a round · 1')
    expect(lines()).toEqual(['Sales'])
    await pick(user, screen, 'Kind', 'All kinds · 3')
    const priorities = screen.getByRole('group', { name: 'Priority' })
    // Next's counts: the "later" ticket waits in To assign, so Later is 0 here, drawn dim, still a button
    expect(within(priorities).getAllByRole('button').map((b) => b.textContent)).toEqual(['All3', 'Urgent1', 'Soon1', 'Later0', 'No priority1'])
    expect(within(priorities).getByRole('button', { name: /^Later/ }).classList.contains('zero')).toBe(true)
    await user.click(within(priorities).getByRole('button', { name: /^Urgent/ }))
    expect(lines()).toEqual(['BUG-001'])
    await user.click(within(priorities).getByRole('button', { name: /^Soon/ }))
    expect(lines()).toEqual(['BUG-003', 'BUG-001'])
    await user.click(within(priorities).getByRole('button', { name: /^All/ }))
    expect(lines()).toEqual(['BUG-003', 'BUG-001', 'Sales'])
  })

  it('counts each tab under the filters, and says when nothing is under them', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': holding({ checks: [tasks.projects[0].checks[0]], tickets: [ticket({ priority: 'soon' })] }) })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    expect(tabs()).toEqual(['In progress0', 'Next2'])
    await user.click(within(screen.getByRole('group', { name: 'Priority' })).getByRole('button', { name: /^Soon/ }))
    expect(tabs()).toEqual(['In progress0', 'Next1'])
    // the kind's count is under the priority shown: no section is "soon"
    await pick(user, screen, 'Kind', 'Section in a round · 0')
    expect(tabs()).toEqual(['In progress0', 'Next0'])
    expect(screen.getByText('Nothing under these filters.')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Show all' }))
    expect(lines()).toEqual(['BUG-010', 'Sales'])
    // a tab nothing waits in says so, not that the filters hid it
    await user.click(tab('In progress'))
    expect(screen.getByText('Nothing waits for you here.')).toBeTruthy()
    cleanup()
    renderAt('/tasks', { 'GET /api/me/tasks': { projects: [{ ...tasks.projects[0], checks: [], tickets: [], retests: [] }] } })
    expect(await screen.findByText('Nothing waits for you now.')).toBeTruthy()
    expect(screen.queryByRole('tablist')).toBeNull()
  })

  it("counts each filter in the tab open: Urgent says 0 in In progress when the urgent wait in Next", async () => {
    // Urgent said 40 in In progress, which held none; a filter's count said all the tabs
    // mutation: count the filters over the project's tasks, not the tab's; this goes red
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': holding({ tickets: [
      ticket({ code: 'BUG-010', lane: 'fix', started: true, question: null, priority: 'later' }),
      ticket({ code: 'BUG-011', priority: 'urgent' }),
      ticket({ code: 'BUG-012', priority: 'urgent' }),
    ] }) })
    const priorities = await screen.findByRole('group', { name: 'Priority' })
    await within(priorities).findByRole('button', { name: /^Urgent/ })  // the words come with the lookups
    expect(within(priorities).getAllByRole('button').map((b) => b.textContent)).toEqual(['All1', 'Urgent0', 'Soon0', 'Later1', 'No priority0'])
    await user.click(tab('Next'))
    expect(within(priorities).getAllByRole('button').map((b) => b.textContent)).toEqual(['All2', 'Urgent2', 'Soon0', 'Later0', 'No priority0'])
    await user.click(screen.getByRole('button', { name: /Kind$/ }))
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['All kinds · 2', 'Bug · 2', 'Enhancement · 0', 'Feature · 0', 'Section in a round · 0', 'Check · 0'])
  })

  it("shows an away project as a chip with a card and 'Be available', not in the projects' menu", async () => {
    const user = userEvent.setup()
    const away: MyTasks = { projects: [tasks.projects[0], { ...tasks.projects[1], away: true, away_since: '2026-10-15T08:00:00Z' }] }
    const opened = renderAt('/tasks', { 'GET /api/me/tasks': away, 'PUT /api/p/{slug}/state': undefined })
    await screen.findByRole('tab', { name: /^Next/ })
    await user.click(screen.getByRole('button', { name: /Project$/ }))
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['All projects · 4', 'Demo · 3'])
    await user.keyboard('{Escape}')
    const card = screen.getByRole('tooltip')
    expect(card.textContent).toContain('You are away in Shop since 15 Oct.')
    expect(card.textContent).toContain('What is in your queue there (1)')
    await user.click(within(card).getByRole('button', { name: 'Be available again' }))
    expect(opened.sent('PUT /api/p/{slug}/state', '/api/p/shop/state')[0].body).toEqual({ away: false })
  })

  it('opens back on the tab and page holding the task returned to, its line ringed', async () => {
    renderAt({ pathname: '/tasks', state: { was: 'BUG-112', scroll: 0 } }, { 'GET /api/me/tasks': holding({ tickets: questions(12) }) })
    await screen.findByRole('link', { name: 'BUG-112' })
    expect(tab('Next').getAttribute('aria-selected')).toBe('true')
    expect(lines()).toEqual(['BUG-111', 'BUG-112'])
    expect(document.querySelector('.task-line.was .task-open')?.textContent).toBe('BUG-112')
  })

  it("the way back to a section's check reopens its tab and rings its row", async () => {
    // a section's row carries no codes, so it is ringed by the check's project and section.
    // Mutation: in `isReturnedTo`, match a section's row by `codesOf` alone; no line is ringed and this fails.
    const at = (section: number) => ({ pathname: '/tasks', state: { was: 'SAL-004', scroll: 0, place: { slug: 'demo', section, node: 9 } } })
    renderAt(at(1), { 'GET /api/me/tasks': holding({ tickets: questions(1), checks: tasks.projects[0].checks }) })
    await screen.findByRole('link', { name: 'Sales' })
    expect(tab('Next').getAttribute('aria-selected')).toBe('true')
    expect(document.querySelector('.task-line.was .task-open')?.textContent).toBe('Sales')
    cleanup()
    // the twin: a check of another section rings no line
    renderAt(at(2), { 'GET /api/me/tasks': holding({ tickets: questions(1), checks: tasks.projects[0].checks }) })
    await screen.findByRole('tab', { name: /^Next/ })
    expect(document.querySelector('.task-line.was')).toBeNull()
  })

  it("says an agent works on a task it took, after the title, and when it last acted", async () => {
    const user = userEvent.setup()
    const threeDaysAgo = new Date(Date.now() - 3 * 86_400_000 - 3_600_000).toISOString()
    renderAt('/tasks', { 'GET /api/me/tasks': holding({
      tickets: [
        ticket({ code: 'BUG-010', lane: 'fix', status: 'in_progress', question: null, taken_by: 'Claude', taken_by_acted_at: threeDaysAgo }),
        ticket({ code: 'BUG-011', lane: 'fix', status: 'in_progress', question: null }),
      ],
    }) })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    const [taken, mine] = [...document.querySelectorAll('.task-line .task-detail')] as HTMLElement[]
    expect(taken.querySelector('.taken')?.textContent).toBe('Claude is working on it · last act 3 days ago')
    expect(taken.querySelector('.taken .ti-robot')).toBeTruthy()
    // the twin: a task no agent took draws no agent's line
    expect(mine.querySelector('.taken')).toBeNull()
  })

  it('says once that a reopened ticket came back, and that the agent worked on it, in the past', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': holding({
      tickets: [ticket({ code: 'BUG-010', lane: 'fix', status: 'reopened', question: null, taken_by: 'Claude', taken_by_acted_at: new Date().toISOString() })],
    }) })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    expect(document.querySelector('.task-detail .task-muted')?.textContent).toBe('Back with you · Claude worked on it')  // in the past: no last act
  })

  it("draws a ticket's priority from the server's lookups", async () => {
    // Outside a project no frame is at hand, so the names come from the session's lookups: a priority renamed there is
    // renamed on the page. Mutation: read the priority's name from the row's code; this goes red.
    const user = userEvent.setup()
    const lookups = {
      ...boot.lookups,
      priorities: boot.lookups.priorities.map((p) => (p.code === 'soon' ? { ...p, label_en: 'Server soon', tone: 'red' as const } : p)),
    }
    renderAt('/tasks', { 'GET /api/lookups': lookups })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    const tag = await screen.findByText('Server soon', { selector: '.badge' })
    expect(tag.className).toContain('t-danger')
  })

  it('My tasks is 1200px wide', () => {
    expect(shellCss).toMatch(/\.shell-page:has\(> \.tasks-page\) \{ max-width: 1200px; \}/)
  })

  it("draws a line's code as a text link: the accent, and no rule taking base.css's underline away", () => {
    // the codes came out white and bare, where they are links
    expect(tasksCss).toMatch(/\.task-what a\.code \{ color: var\(--accent\); \}/)
    expect(tasksCss).not.toMatch(/\.task-open \{[^}]*text-decoration: none/)
  })

  it("opens a task by its code or section's name alone, underlined; the rest of the line opens nothing", async () => {
    // mutation: stretch the code's link over the line again (::after, inset: 0); this goes red
    expect(tasksCss).not.toMatch(/::after \{[^}]*inset: 0/)
    // a section's name in the text's colour, a code in the accent: the kinds stay apart
    expect(tasksCss).toMatch(/\.task-what \.tasks-section \{[^}]*color: var\(--text-primary\);[^}]*text-decoration: underline/)
    expect(tasksCss).toMatch(/\.task-what a\.code \{ color: var\(--accent\); \}/)
    // the twin: a section's name is a link, to the section's page
    const user = userEvent.setup()
    renderAt('/p/demo/tasks', { 'GET /api/me/tasks': holding({ checks: [tasks.projects[0].checks[0]] }) })
    await user.click(await screen.findByRole('tab', { name: /^Next/ }))
    expect(screen.getByRole('link', { name: 'Sales' }).getAttribute('href')).toBe('/p/demo/nodes/1')
    // the project's name is the line's other link, to the project
    expect(document.querySelectorAll('.task-line a:not(.project-link)')).toHaveLength(1)
  })

  it('draws "Continue" as a text link in the accent, not a button', () => {
    const go = tasksCss.match(/^\.task-go \{([^}]*)\}/m)?.[1] ?? ''
    expect(go).toMatch(/color: var\(--accent\)/)
    expect(go).toMatch(/text-decoration: underline/)
    expect(go).not.toMatch(/border|background/)
    // of the text's weight, not bold
    expect(go).not.toMatch(/font-weight/)
  })
})

describe('the Drafts tab of "My tasks"', () => {
  type Batch = MyTasks['projects'][number]['drafts'][number]
  const batch = (id: number, drafts: number, writtenAt: string): Batch =>
    ({ batch_id: id, place: `Place ${id}`, node_id: id, drafts, agent_name: 'Claude', written_at: writtenAt })
  const OLDER = batch(1, 3, '2026-11-01T08:00:00Z')
  const NEWER = batch(2, 2, '2026-11-05T08:00:00Z')
  /** The answer with one ticket in Demo, and these batches in Demo and in Shop. */
  const waiting = (demo: Batch[], shop: Batch[] = [], ticketRows = [ticket({})]): MyTasks => ({ projects: [
    { ...tasks.projects[0], roles: ['owner', 'tester'], checks: [], retests: [], tickets: ticketRows, drafts: demo },
    { ...tasks.projects[1], checks: [], retests: [], tickets: [], drafts: shop },
  ] })
  /** Return each batch line's place, what it says and where its "Review" leads. */
  const batchLines = () => [...document.querySelectorAll('.task-line')].map((line) => [
    line.querySelector('.task-open')?.textContent, line.querySelector('.task-title')?.textContent, line.querySelector('a.task-go')?.getAttribute('href'),
  ])

  it('with no drafts, three tabs', async () => {
    renderAt('/tasks', { 'GET /api/me/tasks': waiting([]) })
    await screen.findByRole('tab', { name: /^In progress/ })
    expect(tabs().map((words) => words?.replace(/\d+$/, ''))).toEqual(['In progress', 'Next', 'To assign'])
  })

  it('with two batches, a fourth tab counts the drafts and its lines are newest first', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': waiting([OLDER], [NEWER]) })
    await user.click(await screen.findByRole('tab', { name: /^Drafts/ }))
    expect(tabs().at(-1)).toBe('Drafts5')
    // one ticket and five drafts
    expect(screen.getByRole('heading', { name: 'My tasks' }).nextElementSibling?.textContent).toBe('6')
    expect(screen.getByText(/^What your agents wrote and waits for you/)).toBeTruthy()
    expect(batchLines()).toEqual([
      ['Place 2', '2 drafts from Claude', '/p/shop/drafts/2'],
      ['Place 1', '3 drafts from Claude', '/p/demo/drafts/1'],
    ])
  })

  it('opens the tab for a person whose only waiting work is drafts', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': waiting([OLDER], [], []) })
    await user.click(await screen.findByRole('tab', { name: /^Drafts/ }))
    expect(batchLines()).toEqual([['Place 1', '3 drafts from Claude', '/p/demo/drafts/1']])
    expect(screen.queryByText(/Nothing waits for you now/)).toBeNull()
  })

  it('the project filter narrows the batches, and counts them', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': waiting([OLDER], [NEWER]) })
    await user.click(await screen.findByRole('tab', { name: /^Drafts/ }))
    await pick(user, screen, 'Project', 'Shop · 2')
    expect(tabs().at(-1)).toBe('Drafts2')
    expect(batchLines()).toEqual([['Place 2', '2 drafts from Claude', '/p/shop/drafts/2']])
  })

  it('keeps the project filter alone in the Drafts tab: a batch has no kind or priority', async () => {
    const user = userEvent.setup()
    renderAt('/tasks', { 'GET /api/me/tasks': waiting([OLDER]) })
    const drafts = await screen.findByRole('tab', { name: /^Drafts/ })
    expect(screen.getByRole('button', { name: 'Kind' })).toBeTruthy()
    expect(screen.getByRole('button', { name: /^All\s*\d/ })).toBeTruthy()
    await user.click(drafts)
    expect(screen.getByRole('button', { name: 'Project' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Kind' })).toBeNull()
    expect(screen.queryByRole('button', { name: /^All\s*\d/ })).toBeNull()
    await user.click(tab('Next'))
    expect(screen.getByRole('button', { name: 'Kind' })).toBeTruthy()
  })

  it('pages the batches by 10', async () => {
    const user = userEvent.setup()
    const many = Array.from({ length: 12 }, (_, i) => batch(i + 1, 1, new Date(Date.parse('2026-11-01T08:00:00Z') + i * 3_600_000).toISOString()))
    renderAt('/tasks', { 'GET /api/me/tasks': waiting(many) })
    await user.click(await screen.findByRole('tab', { name: /^Drafts/ }))
    expect(batchLines()).toHaveLength(10)
    expect(batchLines()[0][0]).toBe('Place 12')
    const pager = screen.getByRole('navigation', { name: 'Pages' })
    expect(within(pager).getByText('1–10 of 12')).toBeTruthy()
    await user.click(within(pager).getByRole('button', { name: 'Page 2' }))
    expect(batchLines().map(([place]) => place)).toEqual(['Place 2', 'Place 1'])
  })

  it("counts an away project's drafts in All projects, as the page's count does", async () => {
    const user = userEvent.setup()
    const answer = waiting([OLDER])
    answer.projects[0] = { ...answer.projects[0], away: true, away_since: '2026-11-01T08:00:00Z' }
    renderAt('/tasks', { 'GET /api/me/tasks': answer })
    await screen.findByRole('tab', { name: /^Drafts/ })
    // one ticket and three drafts
    expect(screen.getByRole('heading', { name: 'My tasks' }).nextElementSibling?.textContent).toBe('4')
    await pick(user, screen, 'Project', 'All projects · 4')
  })

  it("does not count a batch in an away project's queue", async () => {
    const answer = waiting([OLDER])
    answer.projects[0] = { ...answer.projects[0], away: true, away_since: '2026-11-01T08:00:00Z' }
    renderAt('/tasks', { 'GET /api/me/tasks': answer })
    await screen.findByRole('tab', { name: /^Drafts/ })
    // one ticket waits in the queue; the agent's drafts stay their owner's while they are away
    expect(document.querySelector('.tasks-away')?.textContent).toMatch(/queue there \(1\)/)
  })
})

describe('the old address of "My tasks"', () => {
  it.each([['/p/demo/work?tab=tickets', '/p/demo/tasks'], ['/work', '/tasks']])('moves %s to %s, keeping its project', async (old, page) => {
    renderAt(old)
    await screen.findByRole('heading', { name: 'My tasks' })
    expect(where()).toBe(page)
  })
})

describe("the line that asks to allow the browser's notifications", () => {
  /** Stand in for the browser's notifications with this permission, and return what asking for it did. */
  function stubNotification(permission: NotificationPermission) {
    const asked = vi.fn(async () => 'granted')
    vi.stubGlobal('Notification', { permission, requestPermission: asked })
    return asked
  }

  it('asks once, and "Not now" hides it for good', async () => {
    const user = userEvent.setup()
    stubNotification('default')
    renderAt('/p/demo/tasks')
    expect(await screen.findByText('Shall the browser tell you when something new reaches "My tasks"?')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Not now' }))
    expect(screen.queryByText(/Shall the browser tell you/)).toBeNull()
    cleanup()
    renderAt('/p/demo/tasks')  // a second visit
    await screen.findByRole('heading', { name: 'My tasks' })
    expect(screen.queryByText(/Shall the browser tell you/)).toBeNull()
  })

  it('"Allow" asks the browser and hides the line', async () => {
    const user = userEvent.setup()
    const asked = stubNotification('default')
    renderAt('/p/demo/tasks')
    await user.click(await screen.findByRole('button', { name: 'Allow' }))
    expect(asked).toHaveBeenCalledTimes(1)
    await waitFor(() => expect(screen.queryByText(/Shall the browser tell you/)).toBeNull())
  })

  it('is not drawn once the browser decided', async () => {
    stubNotification('granted')
    renderAt('/p/demo/tasks')
    await screen.findByRole('heading', { name: 'My tasks' })
    expect(screen.queryByText(/Shall the browser tell you/)).toBeNull()
  })
})
