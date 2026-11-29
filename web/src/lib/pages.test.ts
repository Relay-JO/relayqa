// @vitest-environment node
// pages.test.ts: the address of every page is built from the table, and the table has no two pages at one address.
import { BAR_TABS, PAGES, homeOf, isOpen, numberOf, pageAt, pathOf, patternsOf, redirectOf, tabOf, type PageId, type PageRow } from './pages'

describe('pathOf', () => {
  it('builds a project page from its slug and its values', () => {
    expect(pathOf('round', { slug: 'demo' })).toBe('/p/demo')
    expect(pathOf('node', { slug: 'demo', id: 7 })).toBe('/p/demo/nodes/7')
    expect(pathOf('ticket', { slug: 'demo', code: 'BUG-001' })).toBe('/p/demo/tickets/BUG-001')
    expect(pathOf('checkEdit', { slug: 'demo', code: 'USR-001' })).toBe('/p/demo/checks/USR-001/edit')
  })

  it('writes the query after the address, and leaves out a key with no value', () => {
    expect(pathOf('tickets', { slug: 'demo' }, { kind: 'bug' })).toBe('/p/demo/tickets?kind=bug')
    expect(pathOf('checkNew', { slug: 'demo' }, { node: 7 })).toBe('/p/demo/checks/new?node=7')
    expect(pathOf('tickets', { slug: 'demo' }, { kind: undefined })).toBe('/p/demo/tickets')
  })

  it('builds a page outside every project, and a page at both addresses either way', () => {
    expect(pathOf('projects')).toBe('/projects')
    expect(pathOf('projects', { slug: 'demo' })).toBe('/p/demo/projects')
    expect(pathOf('signIn')).toBe('/sign-in')
    expect(pathOf('inviteByLink', { token: 'abc' })).toBe('/invite/abc')
    expect(pathOf('account')).toBe('/account')
    expect(pathOf('account', { slug: undefined })).toBe('/account')
    expect(pathOf('account', { slug: 'demo' })).toBe('/p/demo/account')
    expect(pathOf('adminSecurityLog')).toBe('/admin/security-log')
    expect(pathOf('adminSecurityLog', { slug: 'demo' })).toBe('/p/demo/admin/security-log')
  })

  it('writes a value as encodeURIComponent writes it, as the sign-in page does for `next`', () => {
    const here = '/p/demo/tickets?kind=bug'
    expect(pathOf('signIn', undefined, { next: here })).toBe(`/sign-in?next=${encodeURIComponent(here)}`)
  })

  it('refuses at compile time what a page needs and was not given', () => {
    // each line below fails `npm run typecheck` when its directive is removed
    // @ts-expect-error a project's page needs its slug
    pathOf('round')
    // @ts-expect-error a ticket page needs its code
    pathOf('ticket', { slug: 'demo' })
    // @ts-expect-error a value the page has no part for
    pathOf('rounds', { slug: 'demo', code: 'X' })
    // @ts-expect-error a page outside every project takes no slug
    pathOf('signIn', { slug: 'demo' })
  })
})

describe('the table', () => {
  /** Return the addresses a page answers at, written with `:name` parts. */
  const patterns = (id: PageId): string[] => {
    const { outside, project } = patternsOf(id)
    return [...(outside ? [outside] : []), ...(project !== null ? [`/p/:slug${project && `/${project}`}`] : [])]
  }
  /** Return an example of each address of a page: its values are `1`, and its slug is `demo`. */
  const examples = (id: PageId): string[] => {
    const fill = (pattern: string) => pattern.replace(/:\w+/g, (name) => (name === ':slug' ? 'demo' : '1'))
    return patterns(id).map(fill)
  }

  it('lists the pages (an empty table would pass for the wrong reason)', () => {
    expect(Object.keys(PAGES).length).toBeGreaterThan(25)
  })

  it('has no two pages at one address', () => {
    const all = (Object.keys(PAGES) as PageId[]).flatMap(patterns)
    expect(all.filter((p, i) => all.indexOf(p) !== i)).toEqual([])
  })

  it('finds each page by each of its own addresses (a static page stands before the dynamic one it would match)', () => {
    const wrong = (Object.keys(PAGES) as PageId[]).flatMap((id) =>
      examples(id).filter((address) => pageAt(address) !== id).map((address) => `${address} is not ${id}`))
    expect(wrong).toEqual([])
    expect(pageAt('/p/demo/checks/new')).toBe('checkNew')
    expect(pageAt('/p/demo/checks/USR-001')).toBe('check')
    expect(pageAt('/p/demo/tickets?kind=bug')).toBe('tickets')
    expect(pageAt('/no/such/page')).toBeNull()
  })

  it('has a row for every name a row gives (`redirect`)', () => {
    const rows = Object.entries(PAGES) as [PageId, PageRow][]
    const names = new Set(Object.keys(PAGES))
    expect(rows.flatMap(([id, row]) => (row.redirect && !names.has(row.redirect) ? [`${id} redirects to ${row.redirect}`] : []))).toEqual([])
  })

  it('names the one read of every page it draws', () => {
    // .claude/rules/architecture.md § Performance: the guard of one request per page (oneRequest.test.tsx) reads it
    const drawn = (Object.entries(PAGES) as [PageId, PageRow][]).filter(([, row]) => !row.redirect)
    expect(drawn.length).toBeGreaterThan(30)
    expect(drawn.filter(([, row]) => !('read' in row)).map(([id]) => id)).toEqual([])
  })
})

describe('what the router, the session and the shell read from the table', () => {
  it('opens exactly the pages a person with no session reaches', () => {
    const open = (Object.keys(PAGES) as PageId[]).filter((id) => (PAGES[id] as PageRow).open).sort()
    expect(open).toEqual(['confirmEmail', 'confirmEmailRead', 'emailOff', 'emailOffRead', 'firstRun', 'forgotPassword', 'reset', 'resetByLink', 'signIn', 'signUp', 'signUpByLink'])
    expect(isOpen('/sign-in')).toBe(true)
    expect(isOpen('/reset/abc')).toBe(true)
    expect(isOpen('/confirm-email/abc')).toBe(true)
    expect(isOpen('/sign-up/abc')).toBe(true)
    expect(isOpen('/invite/abc')).toBe(false)
    expect(isOpen('/p/demo')).toBe(false)
    expect(isOpen('/')).toBe(false)
  })

  it('moves four old addresses to their pages', () => {
    expect(redirectOf('root')).toBe('/home')
    expect(redirectOf('reset')).toBe('/sign-in')
    expect(redirectOf('admin')).toBe('/admin/projects')
    expect(redirectOf('invite')).toBe('/account/invitations')
    expect(redirectOf('signIn')).toBeNull()
  })

  it('lights one tab per page under the bar', () => {
    expect(tabOf('/p/demo/tickets/BUG-001')).toBe('tickets')
    expect(tabOf('/p/demo/checks/SAL-001')).toBe('round')
    expect(tabOf('/p/demo')).toBe('round')
    expect(tabOf('/p/demo/rounds/3/report')).toBe('releases')
    expect(tabOf('/p/demo/tasks')).toBe('tasks')
    expect(tabOf('/projects')).toBe('projects')
    expect(tabOf('/p/demo/home')).toBe('home')
    expect(tabOf('/p/demo/members')).toBeNull()
    expect(tabOf('/no/such/page')).toBeNull()
  })

  it('opens each tab on a page of the table', () => {
    expect(BAR_TABS.map((row) => row.tab)).toEqual(['home', 'tasks', 'projects', 'round', 'tickets', 'library', 'releases', 'reports'])
    expect(BAR_TABS.filter((row) => (PAGES[row.page] as PageRow).tab !== row.tab).map((row) => row.tab)).toEqual([])
  })

  it('sends the admin to the projects overview and anyone else to Home', () => {
    const person = { id: 1, key: 'human-1', name: 'x', email: 'x@example.com', lang: 'en' as const, last_project: null, stall_days: 7, time_zone: 'Asia/Amman', time_zone_picked: false, projects: 0, agents: 0, email_on: false, tool_address: null, email_waiting: null, notify_every: 15 }
    expect(homeOf({ ...person, is_admin: true })).toBe('/admin/projects')
    expect(homeOf({ ...person, is_admin: false })).toBe('/home')
  })
})

describe('numberOf', () => {
  // Mutation: return `Number(value)` for any value; an address edited by hand ("?release=abc") sends NaN and the read is refused
  it('reads an id from the address, and anything else as "All"', () => {
    expect([numberOf('12'), numberOf(null), numberOf(''), numberOf('abc'), numberOf('0'), numberOf('1.5')])
      .toEqual([12, undefined, undefined, undefined, undefined, undefined])
  })
})
