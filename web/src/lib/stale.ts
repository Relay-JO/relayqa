/**
 * What each write makes stale, and the reads drawn now.
 *
 * A read registers its reload under its own operation while its page is drawn (`useReload`). After a write succeeds, the
 * client reloads the drawn reads the write's row names (`markStale`), before the screen sees the answer, so a screen
 * never chooses what to reload.
 */
import { useEffect } from 'react'

import type { ReadKey, WriteKey } from './wire'

/** The reads of the open project's pages. */
const FRAME = 'GET /api/p/{slug}/bootstrap'
/** What the frame shows that a save changes. */
const COUNTS = 'GET /api/p/{slug}/counts'
const ROUND_PAGE = 'GET /api/p/{slug}/round'
const BOARD = 'GET /api/p/{slug}/board'
const NODE = 'GET /api/p/{slug}/nodes/{node_id}'
const LIBRARY = 'GET /api/p/{slug}/library'
const CHECK = 'GET /api/p/{slug}/checks/{code}'
const SECTIONS = 'GET /api/p/{slug}/rounds/{round_id}/sections'
const RELEASES = 'GET /api/p/{slug}/releases'
const RELEASE_NAMES = 'GET /api/p/{slug}/releases/names'
const MEMBERS = 'GET /api/p/{slug}/members'
const SETTINGS = 'GET /api/p/{slug}/settings'
/** The project and its quality: a closed round, a result and a ticket change it. */
const REPORT_QUALITY = 'GET /api/p/{slug}/reports/quality'
/** The tickets' flow: a ticket opened, a result that opens one, and every act on a ticket change it. */
const REPORT_FLOW = 'GET /api/p/{slug}/reports/flow'
/** The checks' stability: a closed round, a result, a fix, and a check's text or state change it. */
const REPORT_STABILITY = 'GET /api/p/{slug}/reports/stability'
/** Hot spots: a section, a check (an accepted draft too), a result, a ticket, a round's close and a fix change it. */
const REPORT_HOT_SPOTS = 'GET /api/p/{slug}/reports/hot-spots'
/** The team and My performance (TEAM_REPORTS). */
const REPORT_TEAM = 'GET /api/p/{slug}/reports/team'
const REPORT_MY_PERFORMANCE = 'GET /api/p/{slug}/reports/my-performance'
/** The reads of the person's own pages. */
const MY_PROJECTS = 'GET /api/me/projects'
const MY_TASKS = 'GET /api/me/tasks'
/** The draft batch's review page, which an answer to its drafts changes. */
const DRAFT_REVIEW = 'GET /api/p/{slug}/drafts/{batch_id}'
/** "Home" shows both of the above: every write that makes one of them stale makes it stale too. */
const MY_HOME = 'GET /api/me/home'
const MY_INVITATIONS = 'GET /api/me/invitations'
const MY_AGENTS = 'GET /api/me/agents'
const BELL = 'GET /api/me/notifications'
/** The reads of the admin's pages. */
const ACCOUNTS = 'GET /api/admin/accounts'
const ACCOUNT_MEMBERSHIPS = 'GET /api/admin/accounts/{person_id}/memberships'
const OVERVIEW = 'GET /api/admin/projects'
const OWNER_CANDIDATES = 'GET /api/admin/projects/{slug}/owner-candidates'

/** What a place, a check or a result changes in the tree: its counts in the frame, the place's page and the library. */
const TREE_PAGES = [COUNTS, NODE, LIBRARY] as const
/** Everything a round's start, close, release or entering changes: what each page shows of the round in view. */
const ROUND_SCOPED = [...TREE_PAGES, RELEASES, ROUND_PAGE, CHECK, BOARD] as const
/** The team and My performance count one person's work: a result, a ticket, an act on a ticket, and a member's roles or agents change both. */
const TEAM_REPORTS = [REPORT_TEAM, REPORT_MY_PERFORMANCE] as const
/**
 * The settings page reads the environments and the product languages, the frame carries the active ones, and its
 * counts carry their names in the round in view.
 */
const ENVIRONMENTS_AND_LANGUAGES = [SETTINGS, FRAME, COUNTS] as const

/** For each write, the reads it makes stale. An empty row: the screen puts the answer in place, or leaves the page. */
export const STALE: Record<WriteKey, readonly ReadKey[]> = {
  // the tree, its counts and the open ticket count live in the frame's counts
  'POST /api/p/{slug}/nodes': [...TREE_PAGES, ROUND_PAGE, REPORT_HOT_SPOTS],
  'PATCH /api/p/{slug}/nodes/{node_id}': [...TREE_PAGES, REPORT_HOT_SPOTS],
  'POST /api/p/{slug}/nodes/{node_id}/{state}': [...TREE_PAGES, ROUND_PAGE, REPORT_HOT_SPOTS],
  // the project's own prerequisites count in every place's mark, so the map and the open check read them too
  'POST /api/p/{slug}/prerequisites': [NODE, LIBRARY, ROUND_PAGE, CHECK],
  'POST /api/p/{slug}/nodes/{node_id}/prerequisites': [NODE, LIBRARY],
  'PATCH /api/p/{slug}/prerequisites/{prerequisite_id}': [NODE, LIBRARY],
  'POST /api/p/{slug}/prerequisites/{prerequisite_id}/{state}': [NODE, LIBRARY],
  'PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}': [NODE, CHECK],
  'POST /api/p/{slug}/checks': [FRAME, ...TREE_PAGES, ROUND_PAGE, REPORT_HOT_SPOTS],
  'POST /api/p/{slug}/drafts/accept': [...TREE_PAGES, ROUND_PAGE, SECTIONS, RELEASES, MY_PROJECTS, MY_TASKS, MY_HOME, DRAFT_REVIEW, REPORT_HOT_SPOTS],
  'POST /api/p/{slug}/drafts/{draft_id}/accept': [...TREE_PAGES, ROUND_PAGE, SECTIONS, RELEASES, MY_PROJECTS, MY_TASKS, MY_HOME, DRAFT_REVIEW, REPORT_HOT_SPOTS],
  'POST /api/p/{slug}/drafts/reject': [COUNTS, MY_PROJECTS, MY_TASKS, MY_HOME, DRAFT_REVIEW],
  'PATCH /api/p/{slug}/checks/{code}': [...TREE_PAGES, CHECK, REPORT_STABILITY, REPORT_HOT_SPOTS],
  // the check page puts the check the answer carries in place
  'POST /api/p/{slug}/checks/{code}/{state}': [FRAME, ...TREE_PAGES, REPORT_STABILITY, REPORT_HOT_SPOTS],
  // the check page is left at once for the next check or the page it came from, so it is not read again
  'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': [...TREE_PAGES, ROUND_PAGE, BOARD, RELEASES, MY_TASKS, MY_HOME, SECTIONS, REPORT_QUALITY, REPORT_FLOW, REPORT_STABILITY, REPORT_HOT_SPOTS, ...TEAM_REPORTS],
  'POST /api/p/{slug}/rounds': [...ROUND_SCOPED, MY_TASKS, MY_HOME],
  'POST /api/p/{slug}/rounds/{round_id}/close': [...ROUND_SCOPED, MY_TASKS, MY_HOME, SECTIONS, REPORT_QUALITY, REPORT_STABILITY, REPORT_HOT_SPOTS],
  // who holds a check shows on the branch table, the check page, the round's sections and the round's counts
  'POST /api/p/{slug}/rounds/{round_id}/parts/assign': [...ROUND_SCOPED, MY_TASKS, MY_HOME, SECTIONS],
  'POST /api/p/{slug}/rounds/{round_id}/parts/take': [...ROUND_SCOPED, MY_TASKS, MY_HOME, SECTIONS],
  'POST /api/p/{slug}/rounds/{round_id}/parts/give-back': [...ROUND_SCOPED, MY_TASKS, MY_HOME, SECTIONS],
  // the round in view is what every page that names a round reads
  'POST /api/p/{slug}/rounds/{round_id}/enter': ROUND_SCOPED,
  'POST /api/p/{slug}/rounds/leave': ROUND_SCOPED,
  // a round's release is in its title, which every page that names the round shows
  'PATCH /api/p/{slug}/rounds/{round_id}/release': ROUND_SCOPED,
  // its name and its build too: they are in its title and its lines
  'PATCH /api/p/{slug}/rounds/{round_id}': ROUND_SCOPED,
  // a language joins a running round: its counts, its checks' rows and its result forms change
  'POST /api/p/{slug}/rounds/{round_id}/product-languages': ROUND_SCOPED,
  'POST /api/p/{slug}/tickets': [COUNTS, BOARD, NODE, ROUND_PAGE, CHECK, MY_TASKS, MY_HOME, RELEASES, REPORT_QUALITY, REPORT_FLOW, REPORT_HOT_SPOTS, ...TEAM_REPORTS],
  // the ticket page puts the ticket the answer carries in place
  'POST /api/p/{slug}/tickets/{code}/actions': [COUNTS, BOARD, NODE, ROUND_PAGE, MY_TASKS, MY_HOME, RELEASES, REPORT_FLOW, REPORT_STABILITY, REPORT_HOT_SPOTS, ...TEAM_REPORTS],
  'POST /api/p/{slug}/tickets/{code}/follow': [],
  'POST /api/p/{slug}/tickets/{code}/unfollow': [],
  'POST /api/p/{slug}/attachments': [],
  'PATCH /api/p/{slug}': [FRAME],
  'PATCH /api/p/{slug}/fixer-does-not-judge': [FRAME, COUNTS],
  'POST /api/p/{slug}/environments': ENVIRONMENTS_AND_LANGUAGES,
  'PATCH /api/p/{slug}/environments/{environment_id}': ENVIRONMENTS_AND_LANGUAGES,
  'POST /api/p/{slug}/environments/{environment_id}/move': ENVIRONMENTS_AND_LANGUAGES,
  'POST /api/p/{slug}/environments/{environment_id}/{state}': ENVIRONMENTS_AND_LANGUAGES,
  'DELETE /api/p/{slug}/environments/{environment_id}': ENVIRONMENTS_AND_LANGUAGES,
  'POST /api/p/{slug}/product-languages': ENVIRONMENTS_AND_LANGUAGES,
  'PATCH /api/p/{slug}/product-languages/{product_language_id}': ENVIRONMENTS_AND_LANGUAGES,
  'POST /api/p/{slug}/product-languages/{product_language_id}/move': ENVIRONMENTS_AND_LANGUAGES,
  'POST /api/p/{slug}/product-languages/{product_language_id}/{state}': ENVIRONMENTS_AND_LANGUAGES,
  'DELETE /api/p/{slug}/product-languages/{product_language_id}': ENVIRONMENTS_AND_LANGUAGES,
  // the releases' page reads the releases, their rounds and the chosen release's page in one read
  'POST /api/p/{slug}/releases': [RELEASES, RELEASE_NAMES],
  'PATCH /api/p/{slug}/releases/{release_id}': [RELEASES, RELEASE_NAMES],
  'POST /api/p/{slug}/releases/{release_id}/verdict': [RELEASES],
  'POST /api/p/{slug}/releases/{release_id}/release': [RELEASES],
  // a person's own roles may change: the frame carries them
  'PUT /api/p/{slug}/members/{person_id}/roles': [MEMBERS, FRAME, COUNTS, MY_TASKS, MY_HOME, ...TEAM_REPORTS],
  'DELETE /api/p/{slug}/members/{person_id}': [MEMBERS, FRAME, COUNTS, MY_TASKS, MY_HOME, ...TEAM_REPORTS],
  'POST /api/p/{slug}/members/{person_id}/owner-grants': [MEMBERS],
  'POST /api/p/{slug}/owner-grants/{grant_id}/cancel': [MEMBERS],
  'POST /api/p/{slug}/leave': [MY_PROJECTS, MY_HOME],
  // a person's own state is in the frame; it opens or locks their queue, which the members page and the counts read
  'PUT /api/p/{slug}/state': [FRAME, COUNTS, MEMBERS, MY_PROJECTS, MY_TASKS, MY_HOME, SECTIONS],
  // another member's state, set by an owner: their queue opens as one's own does, but the frame carries one's own
  // state alone
  'POST /api/p/{slug}/members/{person_id}/away': [COUNTS, MEMBERS, MY_PROJECTS, MY_TASKS, MY_HOME, SECTIONS],
  // the members' read carries the invitations that wait
  'POST /api/p/{slug}/invitations': [MEMBERS],
  'POST /api/p/{slug}/invitations/link': [MEMBERS],
  'POST /api/p/{slug}/invitations/{invitation_id}/cancel': [MEMBERS],
  'POST /api/p/{slug}/agents': [MEMBERS, ...TEAM_REPORTS],
  'DELETE /api/p/{slug}/agents/{agent_id}': [MEMBERS, ...TEAM_REPORTS],
  'POST /api/me/invitations/{invitation_id}/accept': [MY_INVITATIONS, BELL, MY_PROJECTS, MY_HOME],
  // "My projects" lists the invitations that wait
  'POST /api/me/invitations/{invitation_id}/decline': [MY_INVITATIONS, BELL, MY_PROJECTS, MY_HOME],
  'POST /api/me/owner-grants/{grant_id}/accept': [MEMBERS, FRAME, COUNTS, BELL, MY_PROJECTS, MY_HOME],
  'POST /api/me/owner-grants/{grant_id}/decline': [MEMBERS, BELL],
  // the bell puts the bell the answer carries in place
  'POST /api/me/notifications/read': [],
  'POST /api/me/agents': [MY_AGENTS],
  'PATCH /api/me/agents/{agent_id}': [MY_AGENTS],
  'PATCH /api/me/agents/{agent_id}/drafts': [MY_AGENTS],
  'POST /api/me/agents/{agent_id}/token': [MY_AGENTS],
  'POST /api/me/agents/{agent_id}/token/revoke': [MY_AGENTS],
  'POST /api/me/agents/{agent_id}/retire': [MY_AGENTS],
  // the session keeps the person the answer carries (SessionContext)
  'PUT /api/me/profile': [],
  'PUT /api/me/browser-zone': [],
  'PUT /api/me/email': [],
  'DELETE /api/me/email-confirmation': [],
  'PUT /api/me/notify-every': [],
  'PUT /api/me/password': [],
  // the session takes the slug (ProjectContext); My projects and Home order the projects by the last opened
  'PUT /api/me/last-project': [MY_PROJECTS, MY_HOME],
  'POST /api/projects': [MY_PROJECTS, MY_HOME, 'GET /api/projects'],
  'POST /api/invitations/{link}/accept': [MY_PROJECTS, MY_HOME],
  // the identity forms sign the person in and leave the page
  'POST /api/invitations/{link}/account': [],
  'POST /api/sign-in': [],
  'POST /api/sign-out': [],
  'POST /api/sign-up': [],
  'POST /api/sign-up-links/{link}': [],
  'POST /api/first-run/admin': [],
  'POST /api/reset-links/{link}': [],
  'POST /api/email-confirmations/{link}': [],
  'POST /api/email-off/{link}': [],
  'POST /api/email-off/{link}/on': [],
  'POST /api/reset-requests': [],
  'POST /api/admin/accounts/{person_id}/suspend': [ACCOUNTS, ACCOUNT_MEMBERSHIPS],
  'POST /api/admin/accounts/{person_id}/reactivate': [ACCOUNTS, ACCOUNT_MEMBERSHIPS],
  'POST /api/admin/accounts/{person_id}/remove-from-projects': [ACCOUNTS, ACCOUNT_MEMBERSHIPS],
  'POST /api/admin/accounts/{person_id}/reset-link': [ACCOUNTS],
  // the accounts' read carries the sign-up links that wait
  'POST /api/admin/sign-up-links': [ACCOUNTS],
  'POST /api/admin/sign-up-links/{link_id}/cancel': [ACCOUNTS],
  'POST /api/admin/projects/{slug}/owner': [OVERVIEW, OWNER_CANDIDATES],
  // the settings page puts the settings the answer carries in place
  'PUT /api/admin/settings': [],
  'PUT /api/admin/settings/mail-server': [],
  'PUT /api/admin/settings/email': [],
  'POST /api/admin/settings/test-message': [],
}

/** The reloads of the reads drawn now, by the operation each reads. */
const drawn = new Map<ReadKey, Set<() => Promise<void>>>()

/** Register a drawn read's reload under its operation, for as long as the component that calls this is drawn. */
export function useReload(read: ReadKey, reload: () => Promise<void>): void {
  useEffect(() => {
    const reloads = drawn.get(read) ?? new Set()
    drawn.set(read, reloads)
    reloads.add(reload)
    return () => {
      reloads.delete(reload)
    }
  }, [read, reload])
}

/** Reload every drawn read the write's row names, and resolve when all have answered; a failed read keeps its error. */
export async function markStale(write: WriteKey): Promise<void> {
  await Promise.all(STALE[write].flatMap((read) => [...(drawn.get(read) ?? [])].map((reload) => reload())))
}
