/**
 * Every page of the UI, once: where it lives and its address.
 *
 * `PAGES` is the table, and `pathOf` the only function that builds an address from it. A page that moves is one edit
 * here; nothing else in `web/src` writes an address by hand (`web/src/test/addresses.test.ts` fails when one does).
 * A row also says who reaches the page with no session, where it is only a move to, and the bar's tab it lights
 * (`BAR_TABS`).
 */
import { matchPath, useLocation } from 'react-router-dom'

import type { MessageKey } from '../i18n/en'
import type { Me } from './types'
import type { ReadKey } from './wire'

/** Where a page lives: inside one project (`/p/:slug/…`), outside every project, or both. */
export type Where = 'project' | 'outside' | 'both'

/** One page of the table. */
export interface PageRow {
  /** Where the page lives. A `both` page is the same page at two addresses: with a project open, and without. */
  where: Where
  /** The address after its prefix (`/p/:slug/` for a project's page, `/` outside): `tickets/:code`. `''` is the first page. */
  path: string
  /** A person with no session reaches the page, and a refusal there sends nobody to sign in. */
  open?: true
  /** The page is only a move to the page of this name (the name of a row), never drawn itself. */
  redirect?: string
  /** The bar's tab this page lights (docs/design-system.md § 8); none for a page under no tab. */
  tab?: BarTab
  /** The one read the page sends on opening (§ Performance); null for a page that reads nothing. */
  read?: ReadKey | null
  /** The page fills the window's width (design-system.md § 4.2): the frame drops the content column's `--page-max`. */
  full?: true
  /** The page needs a session but is drawn in the sign-in's card (`AuthShell`), with no bar. */
  bare?: true
}

/**
 * The reads the frame sends once, when the app or the project opens (the session, the lookups, the bell, the project's
 * frame and its counts); a page's own read is its row's `read` (.claude/rules/architecture.md § Performance).
 */
export const FRAME_READS: readonly ReadKey[] = [
  'GET /api/me', 'GET /api/lookups', 'GET /api/me/notifications', 'GET /api/p/{slug}/bootstrap',
  'GET /api/p/{slug}/counts',
]

/**
 * The pages, by name. `root` is the first address's move; the bar's tabs are `BAR_TABS`.
 *
 * The names are the ones the code already uses for the pages (`ticket`, `check`, `node`…); `projectSecurityLog` is the
 * project's own log and `adminSecurityLog` the tool's whole log. `olderSecurityLog` is the tool's log at the address
 * it had before the admin's pages existed, which links still name (`web/src/components/AppRoutes.tsx` keeps it).
 */
export const PAGES = {
  // the first address's move: to Home
  root: { where: 'outside', path: '', redirect: 'home' },
  // "Home", "My projects" and "My tasks": inside a project the bar keeps the project; outside it the bar is the bare one
  // Home: the page a person lands on, the sum of the other two
  home: { where: 'both', path: 'home', tab: 'home', read: 'GET /api/me/home' },
  projects: { where: 'both', path: 'projects', tab: 'projects', read: 'GET /api/me/projects' },
  // "My tasks": the project's rows inside it, every project's outside
  tasks: { where: 'both', path: 'tasks', tab: 'tasks', read: 'GET /api/me/tasks' },
  draftReview: { where: 'project', path: 'drafts/:batch', tab: 'tasks', read: 'GET /api/p/{slug}/drafts/{batch_id}' },
  round: { where: 'project', path: '', tab: 'round', read: 'GET /api/p/{slug}/round' },
  // a section's or branch's page is the round's zoom: it lights the round's tab, and the tree's column is not beside it
  node: { where: 'project', path: 'nodes/:id', tab: 'round', read: 'GET /api/p/{slug}/nodes/{node_id}' },
  // the library: the tree and the checks of the place chosen (`?place=&check=&lens=&type=`)
  library: { where: 'project', path: 'library', tab: 'library', read: 'GET /api/p/{slug}/library' },
  // the old address of the checks' first page: a link kept by a person lands on the library (`NodesRedirect`)
  nodes: { where: 'project', path: 'nodes', tab: 'library', read: 'GET /api/p/{slug}/library' },
  // a round's sections, on a page of the full width (design-system.md § 9.2); the old address, `doors`, opens the round in view's
  roundSections: { where: 'project', path: 'rounds/:id/sections', tab: 'releases', full: true, read: 'GET /api/p/{slug}/rounds/{round_id}/sections' },
  roundSectionsInView: { where: 'project', path: 'doors', tab: 'releases', read: 'GET /api/p/{slug}/rounds/{round_id}/sections' },
  // the old form's addresses move into the library (`LibraryRedirects`): a link a person kept still opens, and the library's read is the page's
  checkNew: { where: 'project', path: 'checks/new', tab: 'library', read: 'GET /api/p/{slug}/library' },
  check: { where: 'project', path: 'checks/:code', tab: 'round', read: 'GET /api/p/{slug}/checks/{code}' },
  checkEdit: { where: 'project', path: 'checks/:code/edit', tab: 'library', read: 'GET /api/p/{slug}/library' },
  // the old addresses of the rounds' page and of a release's page: a link a person kept lands on the releases' page
  // (`RoundsRedirect`, `ReleaseRedirect`), whose read it sends
  rounds: { where: 'project', path: 'rounds', tab: 'releases', read: 'GET /api/p/{slug}/releases' },
  roundCompare: { where: 'project', path: 'rounds/compare', tab: 'releases', full: true, read: 'GET /api/p/{slug}/rounds/compare' },
  roundReport: { where: 'project', path: 'rounds/:id/report', tab: 'releases', full: true, read: 'GET /api/p/{slug}/rounds/{round_id}/report' },
  releases: { where: 'project', path: 'releases', tab: 'releases', read: 'GET /api/p/{slug}/releases' },
  release: { where: 'project', path: 'releases/:id', tab: 'releases', read: 'GET /api/p/{slug}/releases' },
  // the reports (design-system.md § 9.4): each a page of its own, with its one read; "Reports" opens the first (`ReportsRedirect`), whose
  // read it sends
  reports: { where: 'project', path: 'reports', tab: 'reports', read: 'GET /api/p/{slug}/reports/quality' },
  reportQuality: { where: 'project', path: 'reports/quality', tab: 'reports', read: 'GET /api/p/{slug}/reports/quality' },
  reportFlow: { where: 'project', path: 'reports/flow', tab: 'reports', read: 'GET /api/p/{slug}/reports/flow' },
  reportStability: { where: 'project', path: 'reports/stability', tab: 'reports', read: 'GET /api/p/{slug}/reports/stability' },
  reportHotSpots: { where: 'project', path: 'reports/hot-spots', tab: 'reports', read: 'GET /api/p/{slug}/reports/hot-spots' },
  reportTeam: { where: 'project', path: 'reports/team', tab: 'reports', read: 'GET /api/p/{slug}/reports/team' },
  reportMyPerformance: { where: 'project', path: 'reports/my-performance', tab: 'reports', read: 'GET /api/p/{slug}/reports/my-performance' },
  tickets: { where: 'project', path: 'tickets', tab: 'tickets', read: 'GET /api/p/{slug}/board' },
  // before `ticket`, which would take "closed" for a ticket's code: the router matches the first
  ticketsClosed: { where: 'project', path: 'tickets/closed', tab: 'tickets', read: 'GET /api/p/{slug}/tickets/closed' },
  ticket: { where: 'project', path: 'tickets/:code', tab: 'tickets', read: 'GET /api/p/{slug}/tickets/{code}' },
  members: { where: 'project', path: 'members', read: 'GET /api/p/{slug}/members' },
  invitations: { where: 'project', path: 'invitations', read: 'GET /api/p/{slug}/members' },
  projectSecurityLog: { where: 'project', path: 'security-log', read: 'GET /api/p/{slug}/security-log' },
  projectSettings: { where: 'project', path: 'settings', read: 'GET /api/p/{slug}/settings' },
  account: { where: 'both', path: 'account', read: null },
  accountSecurity: { where: 'both', path: 'account/security', read: 'GET /api/me/security-log' },
  accountAgents: { where: 'both', path: 'account/agents', read: 'GET /api/me/agents' },
  accountInvitations: { where: 'both', path: 'account/invitations', read: 'GET /api/me/invitations' },
  // the tool's own pages, which only the admin sees (docs/design-system.md § 8)
  adminAccounts: { where: 'both', path: 'admin/accounts', read: 'GET /api/admin/accounts' },
  adminProjects: { where: 'both', path: 'admin/projects', read: 'GET /api/admin/projects' },
  adminSettings: { where: 'both', path: 'admin/settings', read: 'GET /api/admin/settings' },
  adminSecurityLog: { where: 'both', path: 'admin/security-log', read: 'GET /api/admin/security-log' },
  signIn: { where: 'outside', path: 'sign-in', open: true, read: 'GET /api/first-run' },
  firstRun: { where: 'outside', path: 'first-run', open: true, read: 'GET /api/first-run' },
  signUp: { where: 'outside', path: 'sign-up', open: true, read: 'GET /api/first-run' },
  signUpByLink: { where: 'outside', path: 'sign-up/:token', open: true, read: 'GET /api/sign-up-links/{link}' },
  forgotPassword: { where: 'outside', path: 'forgot-password', open: true, read: 'GET /api/first-run' },
  reset: { where: 'outside', path: 'reset', open: true, redirect: 'signIn' },
  resetByLink: { where: 'outside', path: 'reset/:token', open: true, read: 'GET /api/reset-links/{link}' },
  // the link that confirms a new email sends one write and no read; `confirmEmailRead` is the address it leaves
  confirmEmailRead: { where: 'outside', path: 'confirm-email', open: true, redirect: 'signIn' },
  confirmEmail: { where: 'outside', path: 'confirm-email/:token', open: true, read: null },
  // the link that turns a person's notifications email off sends one write and no read; `emailOffRead` is the
  // address it leaves
  emailOffRead: { where: 'outside', path: 'email-off', open: true, redirect: 'signIn' },
  emailOff: { where: 'outside', path: 'email-off/:token', open: true, read: null },
  olderSecurityLog: { where: 'outside', path: 'security-log', read: 'GET /api/admin/security-log' },
  admin: { where: 'outside', path: 'admin', redirect: 'adminProjects' },
  invite: { where: 'outside', path: 'invite', redirect: 'accountInvitations' },
  inviteByLink: { where: 'outside', path: 'invite/:token', bare: true, read: 'GET /api/invitations/{link}' },
  // the old address of "My tasks": a bookmark keeps working, inside its project too (`WorkRedirect`); it
  // moves to My tasks, whose read it sends
  workOld: { where: 'both', path: 'work', read: 'GET /api/me/tasks' },
} as const satisfies Record<string, PageRow>

/** The name of a page: a key of `PAGES`. */
export type PageId = keyof typeof PAGES

/** The bar's tabs: the person's own row (Home, My tasks, My projects), then the project's (design-system.md § 8). */
export type BarTab = 'home' | 'tasks' | 'projects' | 'round' | 'tickets' | 'library' | 'releases' | 'reports'

/** A tab of the bar: its row, the page it opens, its icon and its name. The round's tab names the round in view instead. */
export interface BarTabRow { tab: BarTab; row: 'person' | 'project'; page: PageId; icon: string; label: MessageKey }

/** The bar's eight tabs, in their order: the person's row, then the project's; a divider follows `tickets`. */
export const BAR_TABS: readonly BarTabRow[] = [
  { tab: 'home', row: 'person', page: 'home', icon: 'ti-home', label: 'nav.home' },
  { tab: 'tasks', row: 'person', page: 'tasks', icon: 'ti-inbox', label: 'nav.myTasks' },
  { tab: 'projects', row: 'person', page: 'projects', icon: 'ti-folders', label: 'nav.myProjects' },
  { tab: 'round', row: 'project', page: 'round', icon: 'ti-layout-grid', label: 'nav.round' },
  { tab: 'tickets', row: 'project', page: 'tickets', icon: 'ti-list-check', label: 'nav.tickets' },
  { tab: 'library', row: 'project', page: 'library', icon: 'ti-books', label: 'nav.library' },
  { tab: 'releases', row: 'project', page: 'releases', icon: 'ti-package', label: 'nav.releases' },
  { tab: 'reports', row: 'project', page: 'reportQuality', icon: 'ti-chart-bar', label: 'nav.reports' },
]

/** A value an address carries: a code, an id, a token. */
type Param = string | number

/** A query: each key with a value is written after `?`, in the order given; a key whose value is undefined is left out. */
export type Query = Record<string, Param | undefined>

/** The names of the `:name` parts of a path, as a union: `'tickets/:code'` gives `'code'`. */
type ParamNames<P extends string> =
  P extends `${string}:${infer Name}/${infer Rest}` ? Name | ParamNames<Rest>
    : P extends `${string}:${infer Name}` ? Name
      : never

/** What a page's slug asks for: required inside a project, optional for a page at both addresses, refused outside. */
type SlugOf<W extends Where> = W extends 'project' ? { slug: string } : W extends 'both' ? { slug?: string } : { slug?: never }

/** The values `pathOf` takes for a page: its `:name` parts, and its slug as `SlugOf` says. */
type ParamsOf<K extends PageId> = { [N in ParamNames<(typeof PAGES)[K]['path']>]: Param } & SlugOf<(typeof PAGES)[K]['where']>

/** The rest of `pathOf`'s arguments for a page: its values (optional when it needs none), then its query. */
type PathArgs<K extends PageId> = Record<never, never> extends ParamsOf<K>
  ? [params?: ParamsOf<K>, query?: Query]
  : [params: ParamsOf<K>, query?: Query]

/**
 * Return the address of a page.
 *
 * A `both` page is at its project address when `slug` is given, and at its address outside every project when it is
 * not. A value is written into its `:name` part with `encodeURIComponent`, and so is each value of the query.
 *
 * @param id - the page's name.
 * @param args - the page's values (its slug and its `:name` parts), then its query.
 */
export function pathOf<K extends PageId>(id: K, ...args: PathArgs<K>): string {
  const [params = {}, query] = args as unknown as [Record<string, Param | undefined>?, Query?]
  const row: PageRow = PAGES[id]
  const inside = row.where === 'project' || (row.where === 'both' && params.slug !== undefined)
  const pattern = inside ? `/p/:slug${row.path && `/${row.path}`}` : `/${row.path}`
  const address = pattern.replace(/:(\w+)/g, (_, name: string) => encodeURIComponent(String(params[name])))
  const pairs = Object.entries(query ?? {}).filter(([, value]) => value !== undefined)
  if (!pairs.length) return address
  return `${address}?${pairs.map(([key, value]) => `${key}=${encodeURIComponent(String(value))}`).join('&')}`
}

/** Return the slug of the project the address names, anywhere in the tree: the frame above the project's route reads it too. */
export function useSlug(): string | undefined {
  return matchPath({ path: '/p/:slug', end: false }, useLocation().pathname)?.params.slug
}

/**
 * Return the patterns a page answers at, for the router: `outside` is the full address outside every project, `project`
 * the address inside one, relative to `/p/:slug` (`''` is the project's first page). A pattern a page does not have is null.
 */
export function patternsOf(id: PageId): { outside: string | null; project: string | null } {
  const { where, path }: PageRow = PAGES[id]
  return { outside: where === 'project' ? null : `/${path}`, project: where === 'outside' ? null : path }
}

/** Return the name of the page an address belongs to, or null when no page has it. A query is not part of the address. */
export function pageAt(pathname: string): PageId | null {
  const here = pathname.split('?')[0]
  for (const id of Object.keys(PAGES) as PageId[]) {
    const { outside, project } = patternsOf(id)
    if (outside && matchPath({ path: outside, end: true }, here)) return id
    if (project !== null && matchPath({ path: `/p/:slug${project && `/${project}`}`, end: true }, here)) return id
  }
  return null
}

/** Return the row of the page an address belongs to, or null. */
function rowAt(pathname: string): PageRow | null {
  const id = pageAt(pathname)
  return id === null ? null : PAGES[id]
}

/** Return whether the page at this address fills the window's width (design-system.md § 4.2). */
export function isFull(pathname: string): boolean {
  return rowAt(pathname)?.full === true
}

/** Return whether a person with no session reaches the page at this address. */
export function isOpen(pathname: string): boolean {
  return rowAt(pathname)?.open === true
}

/** Return whether a page is drawn inside the one frame with the bar (`AppShell`): every page but the open and the bare ones. */
export function inShell(id: PageId): boolean {
  const row: PageRow = PAGES[id]
  return !row.open && !row.bare
}

/** Return the address a page only moves to, or null when it is drawn itself. */
export function redirectOf(id: PageId): string | null {
  const { redirect }: PageRow = PAGES[id]
  // the target is a row of the table (`pages.test.ts` proves it) and has no value to give, so it is built bare
  return redirect ? (pathOf as unknown as (page: PageId) => string)(redirect as PageId) : null
}

/** Return the bar's tab the page at this address lights, or null when none does. */
export function tabOf(pathname: string): BarTab | null {
  return rowAt(pathname)?.tab ?? null
}

/**
 * Return the page a person lands on when nothing else says where: the admin's overview, whether or not they have a
 * project of their own, or "Home".
 */
export const homeOf = (person: Me): string => pathOf(person.is_admin ? 'adminProjects' : 'home')

/** Return an id from a number in the address (a filter's pick, a round's number), or undefined for none and for anything else, such as an address edited by hand. */
export function numberOf(value: string | null): number | undefined {
  return value && /^[1-9]\d{0,8}$/.test(value) ? Number(value) : undefined
}
