// projects.test.tsx: a person's own projects. "My projects" draws each project of the
// person signed in as a card with its pulse and what waits there, and creates a project; the project switcher shows the person's roles in
// the open project and the way to the others; opening a project keeps it, and a sign-in lands on the project the person
// opened last.
import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation, useNavigate, type NavigateFunction } from 'react-router-dom'
import { toast } from 'sonner'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Bootstrap, TicketDetail, MyInvitation, MyProjects, Role } from '../lib/types'
import { admin, boot, findToast, ticketDetail, member, refusal, settle, stubFetch, toastsMatching, tasks, type StubRoutes } from './fixtures'
import { openAt } from './openAt'
import type { TestPages } from './testRoutes'
import { TicketPage } from '../modules/tickets/pages/TicketPage'
import { ProjectsPage } from '../modules/views/pages/ProjectsPage'
import { projectApi } from '../lib/apiClient'
import { SignInPage, backTo } from '../modules/identity/pages/SignInPage'

const NOBODY = refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first')
const shop = { slug: 'shop', name: 'Shop', description: null, repo_url: null, fixer_does_not_judge: false, check_count: 0, open_ticket_count: 0 }
const NO_PULSE = { round_number: null, round_title: null, tested: 0, total: 0, open_tickets: 0, urgent_tickets: 0,
  open_blocker: 0, open_major: 0, open_minor: 0, release: null }
const mine: MyProjects = {
  projects: [
    { slug: 'demo', name: 'Demo', description: null, roles: ['owner', 'tester'], waiting: 2, away: false, last_opened_at: null,
      pulse: { round_number: 2, round_title: 'Windows 11', tested: 10, total: 25, open_tickets: 7, urgent_tickets: 1,
        open_blocker: 1, open_major: 4, open_minor: 2, release: null } },
    { slug: 'shop', name: 'Shop', description: 'the web shop', roles: ['developer'], waiting: 3, away: false, last_opened_at: null, pulse: NO_PULSE },
  ],
  last_project: 'demo',
  invitations: [],
}
const INVITATION: MyInvitation = {
  id: 5, project_slug: 'portal', project_name: 'Portal', roles: ['tester'], invited_by_name: 'Omar',
  created_at: '2026-10-18T09:00:00Z', expires_at: '2026-10-25T09:00:00Z',
}
const NEW_PROJECT = '/projects?new=1'  // the address the admin's "New project" leads to

/** Show where the router is, so a test reads the address a page led to. */
function Where() {
  const { pathname, search } = useLocation()
  return <div data-testid="where">{pathname}{search}</div>
}

/** The pages this file opens. */
const PAGES: TestPages = {
  projects: <ProjectsPage />, signIn: <SignInPage />, round: <div>the project page</div>, home: <div>home page</div>, tasks: <div>my tasks page</div>, ticket: <TicketPage />, projectSettings: <div>its settings page</div>,
}

const where = () => screen.getByTestId('where').textContent
// it reads what the call was sent with (its cookie, its headers), which `sent` does not give
const call = (fn: ReturnType<typeof stubFetch>, key: string) =>
  fn.mock.calls.find(([url, init]) => `${init?.method ?? 'GET'} ${url}` === key)!

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  toast.dismiss()  // Sonner keeps its toasts outside React: one test's toast would show in the next
})

describe('"My projects"', () => {
  it("draws each project's pulse, ordered by what waits", async () => {
    // Zed ties with Shop on what waits, so the name orders them; Demo, with 2, comes last
    const zed = { ...mine.projects[1], slug: 'zed', name: 'Zed', roles: ['tester'] as Role[] }
    openAt('/projects', PAGES, { 'GET /api/me/projects': { ...mine, projects: [mine.projects[0], zed, mine.projects[1]] } }, <Where />)
    // the file's first render, cold: under a full parallel run it can pass 1s
    const demo = await screen.findByRole('link', { name: 'Demo' }, { timeout: 5000 })
    expect([...document.querySelectorAll('.project-pulse-name')].map((a) => a.textContent)).toEqual(['Shop', 'Zed', 'Demo'])
    expect(demo.getAttribute('href')).toBe('/p/demo')
    const card = demo.closest('.project-pulse') as HTMLElement
    expect([...card.querySelectorAll('.role-circle')].map((c) => c.getAttribute('aria-label'))).toEqual(['Owner', 'Tester'])
    expect(within(card).getByText('Round 2 · Windows 11')).toBeTruthy()
    expect(within(card).getByText('10 of 25 checked')).toBeTruthy()
    expect((card.querySelector('.project-pulse-bar span') as HTMLElement).style.width).toBe('40%')
    expect(within(card).getByText('Open tickets 7')).toBeTruthy()
    expect(within(card).getByText('1 urgent')).toBeTruthy()
    expect(within(card).getByRole('link', { name: '2 in My tasks' }).getAttribute('href')).toBe('/p/demo/tasks')
    // a project with no running round says so, and no urgent ticket is named
    const shop = screen.getByRole('link', { name: 'Shop' }).closest('.project-pulse') as HTMLElement
    expect(within(shop).getByText('No running round')).toBeTruthy()
    expect(within(shop).getByText('Open tickets 0')).toBeTruthy()
    expect(within(shop).queryByText(/urgent/)).toBeNull()
    expect(within(shop).getByRole('link', { name: '3 in My tasks' })).toBeTruthy()
  })

  it('lists the projects in one frame, its head counting them, each line with its description and when it was opened', async () => {
    const demo = { ...mine.projects[0], description: 'The demo shop', last_opened_at: '2026-10-20T08:00:00Z' }
    const zed = { ...mine.projects[1], slug: 'zed', name: 'Zed', roles: ['tester'] as Role[] }
    openAt('/projects', PAGES, { 'GET /api/me/projects': { ...mine, projects: [demo, zed, { ...mine.projects[1], description: null }] } }, <Where />)
    const frame = await screen.findByRole('region', { name: '3 projects' }, { timeout: 5000 })
    expect(frame.querySelectorAll('.project-pulse')).toHaveLength(3)
    expect(document.querySelectorAll('.project-pulse')).toHaveLength(3)
    const demoLine = within(frame).getByRole('link', { name: 'Demo' }).closest('.project-pulse') as HTMLElement
    expect(within(demoLine).getByText('The demo shop')).toBeTruthy()
    expect(within(demoLine).getByText('Opened 20 Oct')).toBeTruthy()
    const shopLine = within(frame).getByRole('link', { name: 'Shop' }).closest('.project-pulse') as HTMLElement
    expect(shopLine.querySelector('.project-pulse-desc')).toBeNull()
    expect(within(shopLine).queryByText(/^Opened/)).toBeNull()
    expect(document.querySelector('.grid.k3')).toBeNull()
  })

  it('names nothing in place of the My tasks link when nothing waits', async () => {
    openAt('/projects', PAGES, { 'GET /api/me/projects': { ...mine, projects: [{ ...mine.projects[0], waiting: 0 }] } }, <Where />)
    const card = (await screen.findByRole('link', { name: 'Demo' })).closest('.project-pulse') as HTMLElement
    expect(within(card).getByText('Nothing waits for you')).toBeTruthy()
    expect(within(card).queryByRole('link', { name: /in My tasks/ })).toBeNull()
  })

  it("puts an invitation first and opens the project's My tasks on accepting", async () => {
    const user = userEvent.setup()
    const opened = openAt('/projects', PAGES, {
      'GET /api/me/projects': { ...mine, invitations: [INVITATION] },
      'POST /api/me/invitations/{invitation_id}/accept': { ...INVITATION, project_slug: 'portal' }, }, <Where />)
    const invitation = (await screen.findByText('Invitation waits')).closest('.project-pulse') as HTMLElement
    expect(document.querySelector('.project-pulse')).toBe(invitation)  // the first card, before every project
    expect(within(invitation).getByText('Portal')).toBeTruthy()
    expect(within(invitation).getByText('Omar invited you · Tester')).toBeTruthy()
    expect(within(invitation).getAllByRole('button').map((b) => b.textContent)).toEqual(['Decline', 'Accept'])
    await user.click(within(invitation).getByRole('button', { name: 'Accept' }))
    expect(call(opened.fetch, 'POST /api/me/invitations/5/accept')).toBeTruthy()
    await waitFor(() => expect(where()).toBe('/p/portal/tasks'))
  })

  it('declines an invitation from its card', async () => {
    const user = userEvent.setup()
    const opened = openAt('/projects', PAGES, {
      'GET /api/me/projects': { ...mine, invitations: [INVITATION] },
      'POST /api/me/invitations/{invitation_id}/decline': undefined,
    }, <Where />)
    await user.click(await screen.findByRole('button', { name: 'Decline' }))
    expect(call(opened.fetch, 'POST /api/me/invitations/5/decline')).toBeTruthy()
    expect(where()).toBe('/projects')
  })

  it('searches past 5 projects', async () => {
    const user = userEvent.setup()
    const names = ['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot']
    const six = names.map((name, i) => ({ ...mine.projects[1], slug: `p${i}`, name, waiting: 0 }))
    openAt('/projects', PAGES, { 'GET /api/me/projects': { ...mine, projects: six, invitations: [INVITATION] } }, <Where />)
    const search = await screen.findByRole('searchbox', { name: 'Search 6 projects' })
    expect(document.querySelectorAll('.project-pulse-name')).toHaveLength(6)
    await user.type(search, 'ECH')
    expect([...document.querySelectorAll('.project-pulse-name')].map((a) => a.textContent)).toEqual(['Echo'])
    expect(screen.getByText('Invitation waits')).toBeTruthy()  // an invitation is not a project the search filters
  })

  it('offers the search and the order with 2 projects, and no pager', async () => {
    openAt('/projects', PAGES, { 'GET /api/me/projects': mine }, <Where />)
    await screen.findByRole('link', { name: 'Demo' })
    expect(screen.getByRole('searchbox', { name: 'Search 2 projects' })).toBeTruthy()
    expect(screen.getByRole('button', { name: /What waits for you/ })).toBeTruthy()
    expect(screen.queryByRole('navigation', { name: 'Pages' })).toBeNull()
  })

  it('orders the projects by name on choosing it', async () => {
    const user = userEvent.setup()
    openAt('/projects', PAGES, { 'GET /api/me/projects': mine }, <Where />)
    await screen.findByRole('link', { name: 'Demo' })
    expect([...document.querySelectorAll('.project-pulse-name')].map((a) => a.textContent)).toEqual(['Shop', 'Demo'])
    await user.click(screen.getByRole('button', { name: /What waits for you/ }))
    await user.click(await screen.findByRole('option', { name: 'Alphabetical' }))
    expect([...document.querySelectorAll('.project-pulse-name')].map((a) => a.textContent)).toEqual(['Demo', 'Shop'])
  })

  // the twin: past 5 projects the bar shows, and its choice offers 5, 10 and 25
  it('draws the pager from the sixth project, choosing 5, 10 or 25 lines', async () => {
    const user = userEvent.setup()
    const six = Array.from({ length: 6 }, (_, i) => ({ ...mine.projects[1], slug: `p${i}`, name: `P${i}`, waiting: 0 }))
    openAt('/projects', PAGES, { 'GET /api/me/projects': { ...mine, projects: six } }, <Where />)
    await screen.findByRole('link', { name: 'P0' })
    expect(screen.getByText('1–6 of 6')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: /Lines/ }))
    expect((await screen.findAllByRole('option')).map((o) => o.textContent)).toEqual(['5', '10', '25'])
  })

  it('pages the projects, 10 a page, and counts them', async () => {
    const user = userEvent.setup()
    const twelve = Array.from({ length: 12 }, (_, i) => ({ ...mine.projects[1], slug: `p${i}`, name: `P${String(i).padStart(2, '0')}`, waiting: 0 }))
    openAt('/projects', PAGES, { 'GET /api/me/projects': { ...mine, projects: twelve } }, <Where />)
    await screen.findByRole('link', { name: 'P00' })
    expect(document.querySelectorAll('.project-pulse')).toHaveLength(10)
    expect(screen.getByText('1–10 of 12')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Next page' }))
    expect([...document.querySelectorAll('.project-pulse-name')].map((a) => a.textContent)).toEqual(['P10', 'P11'])
    expect(screen.getByText('11–12 of 12')).toBeTruthy()
  })

  it('says why the page is empty with no project and no invitation, and does not tell them to create one', async () => {
    openAt('/projects', PAGES, { 'GET /api/me/projects': { projects: [], last_project: null, invitations: [] } }, <Where />)
    expect(await screen.findByText('You are not a member of any project yet')).toBeTruthy()
    expect(screen.getByText(/owner invites you, the project shows here/)).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/create the first|database file/i)
    expect(screen.getByRole('button', { name: 'New project' })).toBeTruthy()  // it stays a choice
  })

  it('sends a visitor who is not signed in to the sign-in', async () => {
    openAt('/projects', PAGES, { 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false } }, <Where />)
    expect(await screen.findByLabelText('Email')).toBeTruthy()
    expect(where()).toBe('/sign-in')
  })

  it('creates a project as the person signed in, with its repo link, and opens its settings page', async () => {
    const user = userEvent.setup()
    const opened = openAt(NEW_PROJECT, PAGES, {
      'GET /api/me/projects': { projects: [], last_project: null, invitations: [] },
      'POST /api/projects': { ...shop, slug: 'portal', name: 'Portal' }, }, <Where />)
    const dialog = await screen.findByRole('dialog', { name: 'New project' })
    expect(within(dialog).getByText(/You become its first owner, with the three roles/)).toBeTruthy()
    await user.type(within(dialog).getByLabelText('Project name'), 'Portal')
    await user.type(within(dialog).getByLabelText('Its code in the address'), 'Portal')
    await user.type(within(dialog).getByLabelText('Code repo link (optional)'), 'https://example.com/acme/portal')
    await user.click(within(dialog).getByRole('button', { name: 'Create' }))
    expect(await findToast(/^Portal was created/)).toContain('You are its first owner.')
    const [, init] = call(opened.fetch, 'POST /api/projects')
    expect(JSON.parse(init!.body as string)).toEqual({ name: 'Portal', slug: 'portal', repo_url: 'https://example.com/acme/portal' })
    // the project is theirs: the call carries their session's cookie, and names no person
    expect(init!.credentials).toBe('same-origin')
    expect(Object.keys(init!.headers as Record<string, string>)).toEqual(['Accept-Language', 'Content-Type', 'Repeat-Key'])
    // the settings page opens first, with its welcome (projectSettings.test.tsx draws it)
    await waitFor(() => expect(where()).toBe('/p/portal/settings?created=1'))
  })

  it("keeps the dialog open with the server's refusal", async () => {
    const user = userEvent.setup()
    openAt(NEW_PROJECT, PAGES, {
      'GET /api/me/projects': { projects: [], last_project: null, invitations: [] },
      'POST /api/projects': refusal(409, 'PROJECT_EXISTS', 'A project with the ID "demo" already exists'),
    }, <Where />)
    const dialog = await screen.findByRole('dialog', { name: 'New project' })
    await user.type(within(dialog).getByLabelText('Project name'), 'Demo')
    await user.type(within(dialog).getByLabelText('Its code in the address'), 'demo')
    await user.click(within(dialog).getByRole('button', { name: 'Create' }))
    expect(await within(dialog).findByText('A project with the ID "demo" already exists')).toBeTruthy()
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})

describe('the project button', () => {
  const frame: Bootstrap = {
    ...boot, project: { ...boot.project, name: 'Demo' }, my_roles: ['owner', 'tester'], my_projects: mine.projects,
  }

  it("shows the person's roles in the open project as letter circles, and a dot when another project waits", async () => {
    openAt('/p/demo', PAGES, { 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame }, <Where />)
    const button = await screen.findByRole('button', { name: 'Project: Demo' })
    expect([...button.querySelectorAll('.role-circle')].map((c) => [c.textContent, c.getAttribute('aria-label')]))
      .toEqual([['O', 'Owner'], ['T', 'Tester']])
    expect(within(button).getByRole('img', { name: 'Something waits for you in another project' })).toBeTruthy()
  })

  // the positive twin's other half: nothing waits elsewhere, so no dot
  it('draws no dot while nothing waits in another project', async () => {
    const framed: Bootstrap = { ...frame, my_projects: [mine.projects[0], { ...mine.projects[1], waiting: 0 }] }
    openAt('/p/demo', PAGES, { 'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed }, <Where />)
    const button = await screen.findByRole('button', { name: 'Project: Demo' })
    expect(within(button).queryByRole('img')).toBeNull()
  })

  it("opens the project's menu: its pages, the person's projects with what waits, then \"All my projects\"", async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo', PAGES, { 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame }, <Where />)
    await user.click(await screen.findByRole('button', { name: 'Project: Demo' }))
    const entries = within(screen.getByRole('menu', { name: 'Project' })).getAllByRole('menuitem')
    expect(entries.map((entry) => [entry.textContent, entry.getAttribute('href')])).toEqual([
      ['Members and agents', '/p/demo/members'], ['Project settings', '/p/demo/settings'],
      ['DDemoOwner, Tester · Available2', '/p/demo'], ['SShopDeveloper · Available3', '/p/shop'],
      ['All my projects', '/p/demo/projects'],
    ])
    // the menu is the frame's: it asks the server for nothing
    expect(opened.calls()).not.toContain('GET /api/me/projects')
  })

  it("puts the person's state on the project's name's line", async () => {
    const user = userEvent.setup()
    openAt('/p/demo', PAGES, { 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame }, <Where />)
    await user.click(await screen.findByRole('button', { name: 'Project: Demo' }))
    const head = screen.getByRole('menu', { name: 'Project' }).querySelector('.w-head') as HTMLElement
    expect(within(head).getByText('Demo')).toBeTruthy()
    expect(within(head).getByRole('switch', { name: 'Available' })).toBeTruthy()
    expect(screen.queryByText('Your state here')).toBeNull()
  })
})

describe('the ticket page follows what the server says this person may do', () => {
  it.each<[Role[], TicketDetail['allowed_actions'], boolean]>([
    [['owner', 'tester'], ['comment', 'close'], true],
    [['developer'], ['comment'], false],
    [[], ['comment'], false],
  ])('with the roles %j and the actions %j: close offered %s', async (roles, actions, mayClose) => {
    const ticket: TicketDetail = { ...ticketDetail, allowed_actions: actions }
    const framed: Bootstrap = { ...boot, my_roles: roles }
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/me': NOBODY, 'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed, 'GET /api/p/{slug}/tickets/{code}': ticket }, <Where />)
    await screen.findByRole('heading', { name: /Details/ })
    expect(screen.queryByRole('button', { name: /^Close$/ }) !== null).toBe(mayClose)
  })
})

describe('after sign-in', () => {
  /** Type the email and the password, and press "Sign in". */
  async function signIn(routes: StubRoutes) {
    const user = userEvent.setup()
    openAt('/sign-in', PAGES, { 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false }, 'POST /api/sign-in': member,
      ...routes }, <Where />)
    await user.type(await screen.findByLabelText('Email'), 'sara@example.com')
    await user.type(screen.getByLabelText('Password'), 'correct horse')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
  }

  it('the person lands on Home inside the project they opened last, with one toast for what waits in the others', async () => {
    await signIn({ 'POST /api/sign-in': { ...member, last_project: 'demo' }, 'GET /api/me/projects': mine })
    expect(await screen.findByText('home page')).toBeTruthy()
    expect(where()).toBe('/p/demo/home')
    // the 2 of the last project are on its own pages: the toast counts the other projects alone
    expect(await findToast(/^3 tickets wait for you in your other projects/)).toContain('Shop: 3')
    expect(toastsMatching(/wait for you/)).toHaveLength(1)
  })

  it("the admin lands on the projects overview even with a last project: their home is the admin's page", async () => {
    await signIn({ 'POST /api/sign-in': admin, 'GET /api/me/projects': mine })
    await waitFor(() => expect(where()).toBe('/admin/projects'))
  })

  it('a person with no project lands on Home outside every project, with no toast', async () => {
    await signIn({ 'GET /api/me/projects': { projects: [], last_project: null, invitations: [] } })
    expect(await screen.findByText('home page')).toBeTruthy()
    expect(where()).toBe('/home')
    expect(toastsMatching(/wait for you/)).toHaveLength(0)
  })
})

describe('opening a project', () => {
  const KEEP = 'PUT /api/me/last-project'

  // Mutation: in ProjectContext, `me.last_project === opened` turned to `!==`; the first two go red.
  it('keeps a project other than the last one, once, by its own write', async () => {
    const page = openAt('/p/demo', PAGES, { 'GET /api/me': { ...member, last_project: 'shop' }, [KEEP]: undefined })
    expect(await screen.findByText('the project page')).toBeTruthy()
    await settle()
    expect(page.sent(KEEP).map((c) => c.body)).toEqual([{ slug: 'demo' }])
  })

  // Mutation: in ProjectContext, the answer's `tookLastProject(opened)` left out; the way back to demo sends nothing.
  it('keeps the project left again on coming back to it', async () => {
    let go: NavigateFunction = () => {}
    /** Hand the test the router's move. */
    function Mover() {
      go = useNavigate()
      return null
    }
    const page = openAt('/p/demo', PAGES, { 'GET /api/me': { ...member, last_project: 'shop' }, [KEEP]: undefined }, <Mover />)
    expect(await screen.findByText('the project page')).toBeTruthy()
    await settle()
    act(() => { void go('/p/shop') })
    await settle()
    act(() => { void go('/p/demo') })
    await settle()
    expect(page.sent(KEEP).map((c) => c.body)).toEqual([{ slug: 'demo' }, { slug: 'shop' }, { slug: 'demo' }])
  })

  // Mutation: in ProjectContext, the write sent at once in place of after `queue.current`; shop's goes while demo's waits.
  it("sends the next project's write only once the one before answered", async () => {
    let go: NavigateFunction = () => {}
    /** Hand the test the router's move. */
    function Mover() {
      go = useNavigate()
      return null
    }
    const page = openAt('/p/demo', PAGES, { 'GET /api/me': { ...member, last_project: 'other' }, [KEEP]: undefined }, <Mover />)
    const answer = page.fetch.getMockImplementation()!
    let release: () => void = () => {}
    const held = new Promise<void>((resolve) => { release = resolve })
    page.fetch.mockImplementation(async (url, init) => {
      if (url.endsWith('/last-project') && JSON.parse(init!.body as string).slug === 'demo') await held
      return answer(url, init)
    })
    expect(await screen.findByText('the project page')).toBeTruthy()
    await settle()
    act(() => { void go('/p/shop') })
    await settle()
    expect(page.sent(KEEP).map((c) => c.body)).toEqual([{ slug: 'demo' }])
    await act(async () => release())
    await settle()
    expect(page.sent(KEEP).map((c) => c.body)).toEqual([{ slug: 'demo' }, { slug: 'shop' }])
  })

  it('sends nothing on opening the last project again', async () => {
    const page = openAt('/p/demo', PAGES, { 'GET /api/me': { ...member, last_project: 'demo' }, [KEEP]: undefined })
    expect(await screen.findByText('the project page')).toBeTruthy()
    await settle()
    expect(page.sent(KEEP)).toEqual([])
  })

  it('sends nothing for a project that does not exist', async () => {
    const page = openAt('/p/demo', PAGES, { 'GET /api/me': { ...member, last_project: 'shop' }, [KEEP]: undefined,
      'GET /api/p/{slug}/bootstrap': refusal(404, 'PROJECT_NOT_FOUND', 'No such project') })
    await settle()
    expect(page.sent('GET /api/p/{slug}/bootstrap')).toHaveLength(1)
    expect(page.sent(KEEP)).toEqual([])
  })
})

describe('who a call is made as', () => {
  it("every call carries the session's cookie and names no person", async () => {
    const opened = openAt('/p/demo', PAGES, { 'GET /api/me/projects': mine }, <Where />)
    await screen.findByRole('button', { name: /^Project: / })
    for (const key of ['GET /api/me', 'GET /api/p/demo/bootstrap']) {
      const [, init] = call(opened.fetch, key)
      expect(init!.credentials).toBe('same-origin')
      expect(Object.keys(init!.headers as Record<string, string>)).toEqual(['Accept-Language'])
    }
  })

  it('a call refused for want of a session sends the person to sign in, and back to where they were', async () => {
    openAt('/p/demo/tickets/BUG-001?tab=events', PAGES, {
      'GET /api/me': NOBODY, 'GET /api/p/{slug}/bootstrap': NOBODY, 'GET /api/p/{slug}/counts': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'POST /api/sign-in': member, 'GET /api/me/projects': mine,
    }, <Where />)
    expect(await screen.findByLabelText('Email')).toBeTruthy()
    expect(where()).toBe('/sign-in?next=%2Fp%2Fdemo%2Ftickets%2FBUG-001%3Ftab%3Devents')
    // signed in, the person goes back to the page they asked for, not to their last project
    stubFetch({
      'POST /api/sign-in': member, 'GET /api/me/projects': mine, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'GET /api/p/{slug}/bootstrap': boot, 'GET /api/p/{slug}/counts': boot, 'GET /api/p/{slug}/tickets/{code}': ticketDetail,
    })
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'sara@example.com')
    await user.type(screen.getByLabelText('Password'), 'correct horse')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    await waitFor(() => expect(where()).toBe('/p/demo/tickets/BUG-001?tab=events'))
  })

  it('a refusal on the sign-in page itself sends nobody anywhere', async () => {
    openAt('/sign-in?next=%2Fp%2Fdemo', PAGES, { 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false } }, <Where />)
    expect(await screen.findByLabelText('Email')).toBeTruthy()
    expect(where()).toBe('/sign-in?next=%2Fp%2Fdemo')
  })
})

describe('the way back after the sign-in', () => {
  it("is a page of the tool's own, never another site", () => {
    expect(backTo('/p/demo/tickets')).toBe('/p/demo/tickets')
    expect(backTo(null)).toBeNull()
    for (const away of ['https://another.example/x', '//another.example/x', '/\\another.example/x', 'p/demo']) {
      expect(backTo(away)).toBeNull()
    }
  })
})

describe("the person's state", () => {
  const frame: Bootstrap = { ...boot, project: { ...boot.project, name: 'Demo' }, my_roles: ['owner', 'tester'] }
  const ROUTES: StubRoutes = {
    'GET /api/me/projects': mine, 'GET /api/me/tasks': tasks,
    'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, 'PUT /api/p/{slug}/state': undefined,
  }
  const state = (opened: ReturnType<typeof openAt>) => opened.sent('PUT /api/p/{slug}/state').map(({ body }) => body)

  it('asks before going away, with the queue counted, and comes back at once', async () => {
    const user = userEvent.setup()
    let away = false
    const opened = openAt('/p/demo', PAGES, {
      ...ROUTES,
      'GET /api/p/{slug}/bootstrap': () => ({ ...frame, away, away_since: away ? '2026-10-15T08:00:00Z' : null }), 'GET /api/p/{slug}/counts': () => ({ ...frame, away, away_since: away ? '2026-10-15T08:00:00Z' : null }),
      'PUT /api/p/{slug}/state': ({ body }) => { away = (body as { away: boolean }).away; return undefined as never },
    }, <Where />)
    // the state is the project's: it stands in the project's menu
    await user.click(await screen.findByRole('button', { name: 'Project: Demo' }))
    await user.click(screen.getByRole('switch', { name: 'Available' }))
    // the dialog counts what the person's queue holds in this project, from "My tasks", read when it opens
    const dialog = await screen.findByRole('dialog', { name: 'Go away in Demo' })
    expect(within(dialog).getByText('7 checks · 1 ticket · 1 retest')).toBeTruthy()
    expect(state(opened)).toEqual([])  // nothing is sent before the person says so
    await user.click(within(dialog).getByRole('button', { name: 'Set me away' }))
    expect(state(opened)).toEqual([{ away: true }])
    // coming back asks nothing: one press
    await user.click(await screen.findByRole('switch', { name: 'Away' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(state(opened)).toEqual([{ away: true }, { away: false }])
    expect(await findToast(/^You are available in Demo again/)).not.toContain('You acted on your work')
  })

  it('says so when an act of work made the person available', async () => {
    const user = userEvent.setup()
    let away = true
    // a page that acts on a ticket: the server makes the person available by itself, and the frame learns it
    function Acts() {
      return <button type="button" onClick={() => void projectApi('demo').ticketAction('BUG-001', { action: 'comment', body: 'x' })}>act</button>
    }
    openAt('/p/demo', { round: <Acts /> }, {
      ...ROUTES,
      'GET /api/p/{slug}/bootstrap': () => ({ ...frame, away, away_since: away ? '2026-10-15T08:00:00Z' : null }), 'GET /api/p/{slug}/counts': () => ({ ...frame, away, away_since: away ? '2026-10-15T08:00:00Z' : null }),
      'POST /api/p/{slug}/tickets/{code}/actions': () => { away = false; return ticketDetail },
    })
    const project = await screen.findByRole('button', { name: 'Project: Demo' })
    await user.click(project)
    expect(screen.getByRole('switch', { name: 'Away' })).toBeTruthy()
    expect(screen.getByText('since 15 Oct')).toBeTruthy()
    expect(screen.getByText('since 15 Oct').closest('.w-head')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'act' }))
    expect(await findToast(/^You are available in Demo again/)).toContain('You acted on your work.')
    await user.click(project)
    expect(await screen.findByRole('switch', { name: 'Available' })).toBeTruthy()
  })

  it('dims an away project and asks before going away', async () => {
    const user = userEvent.setup()
    const opened = openAt('/projects', PAGES, { ...ROUTES, 'GET /api/me/projects': { ...mine, projects: [mine.projects[0], { ...mine.projects[1], away: true }] } }, <Where />)
    const demo = (await screen.findByRole('link', { name: 'Demo' })).closest('.project-pulse') as HTMLElement
    const shop = screen.getByRole('link', { name: 'Shop' }).closest('.project-pulse') as HTMLElement
    expect(demo.className).not.toContain('away')
    expect(shop.className).toContain('away')
    expect(within(demo).getByRole('switch', { name: 'Available' })).toBeTruthy()
    expect(within(shop).getByRole('switch', { name: 'Away' })).toBeTruthy()
    // going away asks first, and counts the queue; nothing is sent before the person says so
    await user.click(within(demo).getByRole('switch', { name: 'Available' }))
    const dialog = await screen.findByRole('dialog', { name: 'Go away in Demo' })
    expect(within(dialog).getByText('7 checks · 1 ticket · 1 retest')).toBeTruthy()
    expect(state(opened)).toEqual([])
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    // coming back asks nothing, and does not open the project
    await user.click(within(shop).getByRole('switch', { name: 'Away' }))
    expect(where()).toBe('/projects')
    expect(state(opened)).toEqual([{ away: false }])
    expect(await findToast(/^You are available in Shop again/)).toBeTruthy()
  })
})
