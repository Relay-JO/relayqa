// Layout.test.tsx: the frame, which draws no tree column. The bar in two rows (docs/design-system.md § 8): each row's parts in their order, the round tab's states, the tab lit by the page, the
// "where" menu's projects and rounds, the counts read from the frame, the one search on Ctrl K, the admin's shield, the
// person's menu, and the person's row alone outside a project. The shell- classes belong to the frame alone.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { FLAGS } from '../i18n/language'
import product from '../lib/product.json'
import type { Bootstrap, Me, MyProject, RoundMenuRow } from '../lib/types'
import { admin, boot, brief, counts, member, refusal, type StubRoutes } from '../test/fixtures'
import { openAt } from '../test/openAt'

// product.json as a copy a test may change: a fork's file is a file with other values
vi.mock('../lib/product.json', async (original) => ({ default: { ...(await original<{ default: object }>()).default } }))
const PRODUCT = { first: product.first, second: product.second, sourceCode: product.sourceCode, docs: product.docs }

/** Open the frame at `path`, every page of the project drawn as "page". */
function renderAt(path: string, frame: Bootstrap = boot) {
  return openAt(path, {
    round: <div>page</div>, node: <div>page</div>, library: <div>page</div>, checkNew: <div>page</div>, check: <div>page</div>,
    checkEdit: <div>page</div>, tickets: <div>page</div>, ticket: <div>page</div>, rounds: <div>page</div>, releases: <div>page</div>,
    members: <div>page</div>, invitations: <div>page</div>, projectSecurityLog: <div>page</div>, roundSections: <div>page</div>,
  }, { 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame })
}

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  Object.assign(product, PRODUCT)
})

describe('the frame has no tree column', () => {
  // the library draws its own tree, and the old check form's addresses move into it: no page has a column
  // of sections beside it
  it.each(['', '/rounds', '/tickets', '/tickets/BUG-001', '/nodes/1', '/library', '/checks/USR-001'])('draws none on "%s"', async (path) => {
    renderAt(`/p/demo${path}`)
    await screen.findByText('page')
    expect(screen.queryByRole('complementary', { name: 'Sections' })).toBeNull()
  })
})

/** Open the frame for a person signed in, or for nobody (the server answers 401). */
function renderSignedIn(me: Me | null, path = '/p/demo', frame: Bootstrap = boot, routes: StubRoutes = {}) {
  return openAt(path, {
    round: <div>page</div>, account: <div>the account page</div>, signIn: <div>the sign-in page</div>,
    members: <div>the members page</div>, adminSecurityLog: <div>the security log page</div>,
    tickets: <div>page</div>, ticket: <div>page</div>,
    tasks: <div>page</div>,
  }, {
    'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame,
    'GET /api/me': me ?? refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first'),
    'POST /api/sign-out': undefined,
    ...routes,
  })
}

/** One of the person's projects, as the frame lists it. */
const project = (slug: string, over: Partial<MyProject> = {}): MyProject => ({
  slug, name: slug, description: null, roles: ['tester'], waiting: 0, away: false, last_opened_at: null, pulse: null, ...over,
})

/** One running round of the rounds' menu. */
const running = (id: number, environment: string | null): RoundMenuRow => ({
  id, number: id, title: `Round ${id}`, environment, build: `${id}.0`, release: null, status: 'running', counts: counts({ total: 4, tested: 1 }),
  started_by: 'ليث',
})

/** One row's parts in their order, each named by what it is. */
function partsOf(bar: Element): string[] {
  return [...bar.querySelectorAll('.shell-logo, .shell-where, .shell-rtab, .shell-tabs a, .shell-sep, .shell-find, .shell-tools .icon-btn, .shell-tools .lang-current, .bell-btn, .admin-shield-btn, .person-btn')]
    .filter((el) => !el.closest('.shell-rtab') || el.classList.contains('shell-rtab'))
    .map((el) => (el.classList.contains('shell-logo') ? 'logo' : el.classList.contains('shell-where') ? 'project'
      : el.classList.contains('shell-rtab') ? 'round' : el.classList.contains('shell-sep') ? '|'
        : el.classList.contains('shell-find') ? 'search' : el.closest('.shell-tools') ? (el.classList.contains('lang-current') ? 'language' : 'theme')
          : el.classList.contains('bell-btn') ? 'bell' : el.classList.contains('admin-shield-btn') ? 'shield'
            : el.classList.contains('person-btn') ? 'person' : el.querySelector('.tl')?.textContent ?? ''))
}

/** The person's row's parts in their order. */
const parts = () => partsOf(screen.getByRole('banner'))

/** The project's row's parts in their order. */
const projectParts = () => partsOf(document.querySelector('.shell-bar2')!)

describe('the bar', () => {
  it('draws the two rows in their order', async () => {
    renderSignedIn(member)
    await screen.findByRole('button', { name: 'سارة النجار' })
    // the narrow search is in the DOM, hidden by bar.css above 760px (jsdom has no container query)
    expect(parts()).toEqual(['logo', 'Home', 'My tasks', 'My projects', 'search', 'theme', 'language', 'bell', 'person'])
    expect(projectParts()).toEqual(['project', 'round', 'Tickets', '|', 'Library', 'Releases', '|', 'Reports', 'search'])
    // the logo is the product's name alone; Home's tab leads to Home
    expect(document.querySelector('.shell-logo')?.closest('a')).toBeNull()
    expect(document.querySelector('.shell-logo')?.textContent).toBe('RelayQA')
    // inside a project the person's tabs keep it, so its row stays. Mutation: drop `slug` from `PersonTabs`; this goes red
    const mine = () => [...screen.getByRole('navigation', { name: 'Yours across your projects' }).querySelectorAll('a')].map((a) => a.getAttribute('href'))
    expect(mine()).toEqual(['/p/demo/home', '/p/demo/tasks', '/p/demo/projects'])
    // Home has its name now: no tab is its icon alone
    expect(within(screen.getByRole('banner')).getByRole('link', { name: 'Home' }).textContent).toBe('Home')
    expect(document.querySelector('.shell-tabs a.icon-only')).toBeNull()
    // the rows are over the whole width, and the content under them: there is no side menu
    expect(document.querySelector('.shell > .shell-bar + .shell-bar2')).toBeTruthy()
    expect(document.querySelector('.shell-sidebar')).toBeNull()
  })

  it('names the round in view on the round tab, and the states with none', async () => {
    const tab = () => document.querySelector('.shell-rtab .rt-l')?.textContent
    const second = { ...boot.round_in_view!, id: 2, number: 2, environment: { id: 3, name: 'Windows 11' } }
    renderSignedIn(member, '/p/demo', { ...boot, round_in_view: second })
    await screen.findByText('page')
    expect(tab()).toBe('Round 2 · Windows 11')
    cleanup()

    renderSignedIn(member, '/p/demo', { ...boot, round_in_view: null, round_menu: { running: [running(1, null), running(2, null)], last_closed: null } })
    await screen.findByText('page')
    expect(tab()).toBe('Choose a round · 2 running')
    expect(document.querySelector('.shell-rtab')?.classList.contains('choose')).toBe(true)
    cleanup()

    renderSignedIn(member, '/p/demo', { ...boot, round_in_view: null, round_menu: { running: [], last_closed: null } })
    await screen.findByText('page')
    expect(tab()).toBe('No running round · start one')  // an owner may start rounds (the frame's allowed_commands)
  })

  it('lights the tab of the page in view', async () => {
    renderSignedIn(member, '/p/demo/tickets/BUG-001')
    await screen.findByText('page')
    const lit = [...document.querySelectorAll('.shell-bar [aria-current="page"], .shell-bar2 [aria-current="page"]')].map((el) => el.textContent)
    expect(lit).toEqual(['Tickets0'])
  })

  it("lists the person's projects, the 4 last opened past 5, and searches them", async () => {
    const user = userEvent.setup()
    // seven projects: the one in view, then the others by when they were last opened, newest first
    const seven = [
      project('demo', { name: 'تجربة', roles: ['owner', 'tester'] }),
      ...['alpha', 'beta', 'gamma', 'delta', 'omega', 'sigma'].map((slug, i) => project(slug, { last_opened_at: `2026-10-1${i}T08:00:00Z` })),
    ]
    renderSignedIn(member, '/p/demo', { ...boot, my_projects: seven })
    await user.click(await screen.findByRole('button', { name: 'Project: تجربة' }))
    const menu = screen.getByRole('menu', { name: 'Project' })
    const rows = () => within(menu).getAllByRole('menuitem').map((a) => a.getAttribute('href')).filter((href) => /^\/p\/[a-z]+$/.test(href ?? ''))
    expect(rows()).toEqual(['/p/demo', '/p/sigma', '/p/omega', '/p/delta', '/p/gamma'])
    expect(within(menu).getByText('last opened')).toBeTruthy()
    expect(within(menu).getByRole('menuitem', { name: 'All my projects (7)' }).getAttribute('href')).toBe('/p/demo/projects')
    await user.type(within(menu).getByRole('searchbox', { name: 'Search 7 projects' }), 'bet')
    expect(rows()).toEqual(['/p/beta'])
    await user.type(within(menu).getByRole('searchbox', { name: 'Search 7 projects' }), 'x')
    expect(within(menu).getByText('No project\'s name holds "betx"')).toBeTruthy()
  })

  it('opens the rounds of the release in view and enters one', async () => {
    const user = userEvent.setup()
    const frame = { ...boot, round_menu: { running: [running(1, 'Chrome'), running(2, 'Firefox')], last_closed: null } }
    const opened = renderSignedIn(member, '/p/demo', frame, { 'POST /api/p/{slug}/rounds/{round_id}/enter': boot.round_in_view! })
    await user.click(await screen.findByRole('button', { name: 'Your rounds: switch or start one' }))
    const menu = screen.getByRole('menu', { name: 'Your rounds: switch or start one' })
    expect(within(menu).getByText('No release')).toBeTruthy()
    await user.click(within(menu).getByRole('menuitem', { name: /Firefox/ }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/rounds/2/enter'))
    expect(screen.queryByRole('menu')).toBeNull()  // a choice closes the menu
  })

  it('counts My tasks across projects and marks waiting elsewhere', async () => {
    renderSignedIn(member, '/p/demo', { ...boot, my_projects: [project('demo', { waiting: 2 }), project('shop', { waiting: 3 })] })
    const button = await screen.findByRole('button', { name: /^Project: / })
    expect(within(screen.getByRole('navigation', { name: 'Yours across your projects' })).getByRole('link', { name: /My tasks/ }).textContent).toBe('My tasks5')
    expect(within(button).getByRole('img', { name: 'Something waits for you in another project' })).toBeTruthy()
    cleanup()
    // the twin: what waits is in the project in view alone, so no dot
    renderSignedIn(member, '/p/demo', { ...boot, my_projects: [project('demo', { waiting: 2 }), project('shop')] })
    expect(within(await screen.findByRole('button', { name: /^Project: / })).queryByRole('img')).toBeNull()
  })

  it('opens the search on Ctrl K and lists checks and tickets', async () => {
    const user = userEvent.setup()
    const found = {
      checks: [{ code: 'USR-001', element: 'Card number', first_action: 'Type', crumbs: [{ id: 1, title: 'Payment' }] }],
      tickets: [brief({ code: 'BUG-004', title: 'Card refused' })],
    }
    const opened = renderSignedIn(member, '/p/demo', boot, { 'GET /api/p/{slug}/search': found })
    await screen.findByText('page')
    await user.keyboard('{Control>}k{/Control}')
    const panel = screen.getByRole('dialog', { name: 'Search or go to' })
    await user.type(within(panel).getByRole('textbox', { name: 'Search or go to' }), 'card')
    expect(await within(panel).findByRole('heading', { name: 'Tickets' })).toBeTruthy()
    expect(within(panel).getByRole('heading', { name: 'Checks' })).toBeTruthy()
    expect(within(panel).getByRole('link', { name: /USR-001/ }).getAttribute('href')).toBe('/p/demo/checks/USR-001')
    expect(within(panel).getByRole('link', { name: /BUG-004/ }).getAttribute('href')).toBe('/p/demo/tickets/BUG-004')
    // one read after the quiet, not one per key
    expect(opened.sent('GET /api/p/{slug}/search').map(({ url }) => url.pathname + url.search)).toEqual(['/api/p/demo/search?q=card'])
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('draws one search panel for its two triggers and Ctrl K', async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    await screen.findByText('page')
    // two triggers, one in each row, and a single listener: Ctrl K opens one panel
    await user.keyboard('{Control>}k{/Control}')
    expect(screen.getAllByRole('dialog')).toHaveLength(1)
    await user.keyboard('{Escape}')
    const triggers = screen.getAllByRole('button', { name: 'Search or go to' })
    expect(triggers).toHaveLength(2)
    for (const trigger of triggers) {
      await user.click(trigger)
      expect(screen.getAllByRole('dialog')).toHaveLength(1)
      await user.keyboard('{Escape}')
      expect(screen.queryByRole('dialog')).toBeNull()
    }
  })

  // mutation: put `<span className="person-icons"><ThemeSwitch /><LanguageSwitch /></span>` back in the menu's head; this goes red
  it("holds the theme's and the language's buttons in the person's row, before the bell; the flag opens the languages' menu", async () => {
    const user = userEvent.setup()
    renderSignedIn(admin)
    const bar = within(await screen.findByRole('banner'))
    await screen.findByRole('button', { name: 'عمر الخطيب · Admin' })
    expect(document.documentElement.dataset.theme).not.toBe('light')
    await user.click(bar.getByRole('button', { name: 'Theme: Dark' }))
    await user.click(screen.getByRole('menuitemradio', { name: 'Light' }))
    expect(document.documentElement.dataset.theme).toBe('light')
    // the flag is the language in use: the UK's in English, Saudi Arabia's in Arabic; a press opens the languages' menu
    // (compared with `FLAGS`, since Vite inlines a small file as a data URI)
    const language = bar.getByRole('button', { name: 'Language: English' })
    expect(language.querySelector('img')?.getAttribute('src')).toBe(FLAGS.en)
    expect(FLAGS.ar).not.toBe(FLAGS.en)
    await user.click(language)
    const languages = screen.getByRole('menu', { name: 'Language' })
    expect(within(languages).getAllByRole('menuitemradio').map((choice) => choice.textContent)).toEqual(['English', 'العربية'])
    expect(within(languages).getByRole('menuitemradio', { name: 'English' }).getAttribute('aria-checked')).toBe('true')
    expect(within(languages).getByRole('menuitemradio', { name: 'English' }).querySelector('.lang-check')).not.toBeNull()
    await user.click(within(languages).getByRole('menuitemradio', { name: 'العربية' }))
    expect(document.documentElement.dir).toBe('rtl')
    expect(screen.queryByRole('menu', { name: /Language|اللغة/ })).toBeNull()
    const arabic = bar.getByRole('button', { name: 'اللغة: العربية' })
    expect(arabic.querySelector('img')?.getAttribute('src')).toBe(FLAGS.ar)
    await user.click(arabic)
    expect(within(screen.getByRole('menu', { name: 'اللغة' })).getByRole('menuitemradio', { name: 'العربية' }).getAttribute('aria-checked')).toBe('true')
    // back to English, so the menu's words are today's
    await user.click(within(screen.getByRole('menu', { name: 'اللغة' })).getByRole('menuitemradio', { name: 'English' }))
    await user.click(bar.getByRole('button', { name: 'عمر الخطيب · Admin' }))
    const menu = screen.getByRole('menu', { name: 'عمر الخطيب · Admin' })
    expect(within(menu).getAllByRole('menuitem').map((entry) => [entry.textContent, entry.getAttribute('href')])).toEqual([
      ['My account', '/p/demo/account'], ['My invitations', '/p/demo/account/invitations'], ['Docs', product.docs],
      ['Source code', product.sourceCode],
      ['Sign out', null],
    ])
    expect(within(menu).queryByRole('button', { name: /Switch to|Language|اللغة/ })).toBeNull()
  })

  it("opens the admin's pages from the shield in the person's row", async () => {
    const user = userEvent.setup()
    renderSignedIn(admin)
    await screen.findByRole('button', { name: 'عمر الخطيب · Admin' })
    expect(parts()).toEqual(['logo', 'Home', 'My tasks', 'My projects', 'search', 'theme', 'language', 'bell', 'shield', 'person'])
    await user.click(within(screen.getByRole('banner')).getByRole('button', { name: 'Admin panel' }))
    const menu = screen.getByRole('menu', { name: 'Admin panel' })
    // the head names the menu, so it is told from the person's
    expect(menu.querySelector('.admin-shield-head')?.textContent).toBe('Admin panel')
    expect(within(menu).getAllByRole('menuitem').map((entry) => [entry.textContent, entry.getAttribute('href')])).toEqual([
      ['Accounts', '/p/demo/admin/accounts'], ['Projects', '/p/demo/admin/projects'], ['Tool settings', '/p/demo/admin/settings'],
      ['Security log', '/p/demo/admin/security-log'],
    ])
    await user.click(within(menu).getByRole('menuitem', { name: 'Security log' }))
    expect(await screen.findByText('the security log page')).toBeTruthy()
  })

  it('draws no shield for a member', async () => {
    // mutation: draw `AdminShield` for every person; this goes red
    renderSignedIn(member)
    await screen.findByRole('button', { name: 'سارة النجار' })
    expect(screen.queryByRole('button', { name: 'Admin panel' })).toBeNull()
    expect(parts()).not.toContain('shield')
  })

  it("draws the person's row alone outside a project", async () => {
    renderSignedIn(member, '/tasks')
    await screen.findByText('page')
    expect(parts()).toEqual(['logo', 'Home', 'My tasks', 'My projects', 'theme', 'language', 'bell', 'person'])
    expect(document.querySelector('.shell-bar2')).toBeNull()
    expect(document.querySelector('.shell-logo')?.closest('a')).toBeNull()
    expect([...screen.getByRole('banner').querySelectorAll('.shell-tabs a')].map((a) => a.getAttribute('href'))).toEqual(['/home', '/tasks', '/projects'])
    expect(screen.queryByRole('button', { name: /^Project:/ })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Search or go to' })).toBeNull()
    expect(screen.getByRole('link', { name: 'My tasks' }).getAttribute('aria-current')).toBe('page')
  })

  // mutation: pass `search="past5"` in `ProjectsMenu`; this goes red
  it("opens the projects' list from My projects' chevron, its search always shown, from the frame", async () => {
    const user = userEvent.setup()
    const opened = renderSignedIn(member, '/p/demo', { ...boot, my_projects: [project('demo', { name: 'Demo' }), project('other', { name: 'Zulu' })] })
    await screen.findByRole('button', { name: 'سارة النجار' })
    await user.click(within(screen.getByRole('banner')).getByRole('button', { name: 'Your projects: switch to one' }))
    const menu = screen.getByRole('menu', { name: 'My projects' })
    const search = within(menu).getByRole('searchbox')
    expect(within(menu).getAllByRole('menuitem').map((choice) => choice.textContent?.split('·')[0])).toEqual([
      expect.stringMatching(/^DDemo/), expect.stringMatching(/^ZZulu/), 'All my projects',
    ])
    await user.type(search, 'z')
    expect(within(menu).queryByRole('menuitem', { name: /^Demo/ })).toBeNull()
    expect(within(menu).getByRole('menuitem', { name: /^Zulu/ })).toBeTruthy()
    expect(opened.calls()).not.toContain('GET /api/me/projects')
  })

  // mutation: draw the `scroll` class never (or always) in `ProjectList`; this goes red
  it("lists 5 of 20 projects and scrolls the rows a search keeps past 5", async () => {
    const user = userEvent.setup()
    const twenty = Array.from({ length: 20 }, (_, i) => project(`p${i + 1}`, { name: `Shop ${String(i + 1).padStart(2, '0')}` }))
    renderSignedIn(member, '/p/demo', { ...boot, my_projects: twenty })
    await screen.findByRole('button', { name: 'سارة النجار' })
    await user.click(within(screen.getByRole('banner')).getByRole('button', { name: 'Your projects: switch to one' }))
    const menu = screen.getByRole('menu', { name: 'My projects' })
    const list = () => menu.querySelector('.w-projects')!
    expect(list().children).toHaveLength(5)
    expect(list().classList.contains('scroll')).toBe(false)
    expect(within(menu).getByRole('menuitem', { name: 'All my projects (20)' })).toBeTruthy()
    await user.type(within(menu).getByRole('searchbox'), 'shop')
    expect(list().children).toHaveLength(20)
    expect(list().classList.contains('scroll')).toBe(true)
  })

  it("reads the person's projects when My projects' chevron opens outside a project", async () => {
    const user = userEvent.setup()
    const mine = vi.fn(() => ({ projects: [project('demo', { name: 'Demo' }), project('other', { name: 'Zulu' })], last_project: null, invitations: [] }))
    const opened = renderSignedIn(member, '/tasks', boot, { 'GET /api/me/projects': mine })
    await screen.findByText('page')
    const asked = () => opened.sent('GET /api/me/projects').length
    expect(asked()).toBe(0)
    await user.click(within(screen.getByRole('banner')).getByRole('button', { name: 'Your projects: switch to one' }))
    const menu = screen.getByRole('menu', { name: 'My projects' })
    expect(await within(menu).findByRole('menuitem', { name: /^Zulu/ })).toBeTruthy()
    expect(within(menu).getByRole('menuitem', { name: /^Demo/ })).toBeTruthy()
    expect(asked()).toBe(1)
    expect(within(menu).getByRole('menuitem', { name: /^Zulu/ }).getAttribute('href')).toBe('/p/other')
  })
})

// docs/design-system.md § 4.4: jsdom has no container queries, so these tests assert the DOM the
// drawer draws when it is open, never the styles that show it only at 760px and under.
describe('the drawer', () => {
  it('opens the drawer from the burger and closes it on a choice, the scrim and Esc', async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    await screen.findByText('page')
    const burger = screen.getByRole('button', { name: 'Menu' })
    expect(burger.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByRole('navigation', { name: 'Menu' })).toBeNull()

    await user.click(burger)
    const drawer = screen.getByRole('navigation', { name: 'Menu' })
    expect(burger.getAttribute('aria-expanded')).toBe('true')
    expect(burger.getAttribute('aria-controls')).toBe(drawer.id)
    expect(within(drawer).getByRole('button', { name: /^Project: / })).toBeTruthy()
    expect(drawer.querySelectorAll('.shell-rtab')).toHaveLength(1)
    expect([...drawer.querySelectorAll('.shell-tabs a')].map((a) => a.querySelector('.tl, .rt-l')?.textContent?.replace(/ · .*/, '')))
      .toEqual(['Round 1', 'Tickets', 'Library', 'Releases', 'Reports', 'Home', 'My tasks', 'My projects'])
    expect(drawer.querySelectorAll('.shell-sep')).toHaveLength(3)

    // a click on a page's link goes there and closes the drawer
    await user.click(within(drawer).getByRole('link', { name: /Tickets/ }))
    expect(screen.queryByRole('navigation', { name: 'Menu' })).toBeNull()
    expect(document.querySelector('.shell-bar2 [aria-current="page"]')?.textContent).toBe('Tickets0')

    await user.click(burger)
    expect(screen.getByRole('navigation', { name: 'Menu' })).toBeTruthy()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('navigation', { name: 'Menu' })).toBeNull()

    await user.click(burger)
    await user.click(document.querySelector('.shell-scrim')!)
    expect(screen.queryByRole('navigation', { name: 'Menu' })).toBeNull()
    expect(document.querySelector('.shell-scrim')).toBeNull()
  })

  it('opens the rounds inside the drawer under the round tab', async () => {
    const user = userEvent.setup()
    const frame = { ...boot, round_menu: { running: [running(1, 'Chrome'), running(2, 'Firefox')], last_closed: null } }
    renderSignedIn(member, '/p/demo', frame)
    await screen.findByText('page')
    await user.click(screen.getByRole('button', { name: 'Menu' }))
    const drawer = screen.getByRole('navigation', { name: 'Menu' })
    await user.click(within(drawer).getByRole('button', { name: 'Your rounds: switch or start one' }))
    const menu = screen.getByRole('menu', { name: 'Your rounds: switch or start one' })
    expect(drawer.contains(menu)).toBe(true)
    expect(menu.closest('.shell-rtab')).toBeTruthy()  // under the round tab, not beside the bar
  })

  it('holds Home, My tasks and My projects alone in the drawer outside a project', async () => {
    const user = userEvent.setup()
    renderSignedIn(member, '/tasks')
    await screen.findByText('page')
    await user.click(screen.getByRole('button', { name: 'Menu' }))
    const drawer = screen.getByRole('navigation', { name: 'Menu' })
    expect([...drawer.querySelectorAll('a')].map((a) => a.querySelector('.tl')?.textContent)).toEqual(['Home', 'My tasks', 'My projects'])
    expect(within(drawer).queryByRole('button', { name: /^Project: / })).toBeNull()
  })
})

describe('the person', () => {

  it("the person's circle opens a menu with the name, the email, \"My account\" and \"Sign out\"", async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    const circle = await screen.findByRole('button', { name: 'سارة النجار' })
    expect(circle.textContent).toBe('س')  // a circle alone: the first letter, no name beside it
    expect(screen.queryByRole('menu')).toBeNull()
    await user.click(circle)
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText('سارة النجار')).toBeTruthy()
    expect(within(menu).getByText('sara@example.com')).toBeTruthy()
    // mutation: move the "Source code" link to sit after the line (between the separator and "Sign out"); this goes red
    const items = [...menu.querySelectorAll(':scope > [role=menuitem], :scope > hr')]
    expect(items.map((entry) => (entry.tagName === 'HR' ? '---' : entry.textContent))).toEqual(['My account', 'My invitations', 'Docs', 'Source code', '---', 'Sign out'])
    await user.click(within(menu).getByRole('menuitem', { name: 'My account' }))
    expect(await screen.findByText('the account page')).toBeTruthy()
  })

  // mutation: drop `target="_blank"` from the link; this goes red
  it('"Source code" opens the source in a new tab and sends no referrer', async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    await user.click(await screen.findByRole('button', { name: 'سارة النجار' }))
    const link = within(screen.getByRole('menu')).getByRole('menuitem', { name: 'Source code' })
    expect(link.getAttribute('href')).toBe(product.sourceCode)
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')?.split(' ')).toContain('noreferrer')
    expect(link.querySelector('.ti-brand-github')).not.toBeNull()
    await user.click(link)
    expect(screen.queryByRole('menu')).toBeNull()  // the click closes the menu
  })

  // mutation: the link reads `sourceCode` in place of `docs`, or drops `target="_blank"`; this goes red
  it('"Docs" opens the docs site in a new tab and sends no referrer', async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    await user.click(await screen.findByRole('button', { name: 'سارة النجار' }))
    const link = within(screen.getByRole('menu')).getByRole('menuitem', { name: 'Docs' })
    expect(link.getAttribute('href')).toBe(product.docs)
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')?.split(' ')).toContain('noreferrer')
    expect(link.querySelector('.ti-book')).not.toBeNull()
    await user.click(link)
    expect(screen.queryByRole('menu')).toBeNull()  // the click closes the menu
  })

  /** Open the person's menu and return its foot line. */
  async function openFoot(user: ReturnType<typeof userEvent.setup>) {
    await user.click(await screen.findByRole('button', { name: 'سارة النجار' }))
    const foot = screen.getByRole('menu').querySelector<HTMLElement>('.person-built-with')
    expect(foot).not.toBeNull()
    return foot as HTMLElement
  }

  it('the foot line reads "Built with RelayQA", links the upstream, and is no menu item', async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    const foot = await openFoot(user)
    const link = within(foot).getByRole('link', { name: 'RelayQA' })
    expect(foot.textContent).toBe('Built with RelayQA')
    expect(link.getAttribute('href')).toBe(product.upstream.url)
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')?.split(' ')).toContain('noreferrer')
    expect(within(screen.getByRole('menu')).getAllByRole('menuitem')).toHaveLength(5)
    expect(screen.getByRole('menu').lastElementChild).toBe(foot)  // below "Sign out"
  })

  it('the foot line reads the same in Arabic: the name is not translated', async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    await user.click(await screen.findByRole('button', { name: 'Language: English' }))
    await user.click(screen.getByRole('menuitemradio', { name: 'العربية' }))
    const foot = await openFoot(user)
    expect(foot.textContent).toBe('بُني بـ RelayQA')
    expect(within(foot).getByRole('link', { name: 'RelayQA' }).getAttribute('href')).toBe(product.upstream.url)
  })

  // mutation: read the product's name in place of the upstream's in the foot line, or `sourceCode` in place of the
  // upstream's address (or the reverse in the item), or write the site's address in place of `docs`; this goes red
  it("a fork's own source and name change the item and not the foot line", async () => {
    const user = userEvent.setup()
    Object.assign(product, {
      first: 'Acme', second: 'QA', sourceCode: 'https://example.com/acme/acmeqa', docs: 'https://docs.example.com/',
    })
    renderSignedIn(member)
    const foot = await openFoot(user)
    expect(foot.textContent).toBe('Built with RelayQA')
    expect(within(foot).getByRole('link').getAttribute('href')).toBe(product.upstream.url)
    expect(within(screen.getByRole('menu')).getByRole('menuitem', { name: 'Source code' }).getAttribute('href')).toBe('https://example.com/acme/acmeqa')
    expect(within(screen.getByRole('menu')).getByRole('menuitem', { name: 'Docs' }).getAttribute('href')).toBe('https://docs.example.com/')
  })

  it('"Sign out" ends the session and shows the sign-in', async () => {
    const user = userEvent.setup()
    const opened = renderSignedIn(member)
    await user.click(await screen.findByRole('button', { name: 'سارة النجار' }))
    await user.click(screen.getByRole('menuitem', { name: 'Sign out' }))
    expect(await screen.findByText('the sign-in page')).toBeTruthy()
    expect(opened.calls()).toContain('POST /api/sign-out')
  })

  it("the circle has the admin's ring, and the menu the admin mark, only for an admin", async () => {
    const user = userEvent.setup()
    renderSignedIn(admin)
    const circle = await screen.findByRole('button', { name: 'عمر الخطيب · Admin' })
    expect(circle.classList.contains('is-admin')).toBe(true)
    await user.click(circle)
    expect(within(screen.getByRole('menu')).getAllByText('Tool admin')).toHaveLength(1)  // the mark; the admin's pages are under the shield
  })

  it('a member has no ring and no mark', async () => {
    const user = userEvent.setup()
    renderSignedIn(member)
    const circle = await screen.findByRole('button', { name: 'سارة النجار' })
    expect(circle.classList.contains('is-admin')).toBe(false)
    await user.click(circle)
    expect(within(screen.getByRole('menu')).queryByText('Tool admin')).toBeNull()
  })

  it('with nobody signed in the bar offers the sign-in, and the project page still draws', async () => {
    renderSignedIn(null)
    expect(await screen.findByText('page')).toBeTruthy()
    expect((await screen.findByRole('link', { name: 'Sign in' })).getAttribute('href')).toBe('/sign-in')
    expect(screen.queryByRole('button', { name: /سارة/ })).toBeNull()
  })
})

describe('the shell- classes', () => {
  const sources = import.meta.glob(['/src/**/*.tsx', '!/src/**/*.test.tsx'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>
  const FRAME = ['/src/components/Bar.tsx', '/src/components/Layout.tsx', '/src/components/ProjectButton.tsx', '/src/components/RoundTab.tsx',
    '/src/components/SearchPanel.tsx', '/src/components/WhereMenu.tsx']

  it('are used by the frame alone', () => {
    const users = Object.entries(sources).filter(([path, text]) => !FRAME.includes(path) && /["'`\s]shell-/.test(text)).map(([path]) => path)
    expect(Object.keys(sources)).toContain('/src/components/Layout.tsx')
    expect(users).toEqual([])
  })
})
