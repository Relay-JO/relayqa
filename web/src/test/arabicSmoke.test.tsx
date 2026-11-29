// arabicSmoke.test.tsx: every page also renders in Arabic — right-to-left, with its heading from ar.ts and not the
// English reference. The other page tests run in English (the default); this file is the Arabic half of ticket i18n-02.
import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { MessageKey } from '../i18n/en'
import { translate } from '../i18n/language'
import type { Board, Library, RoundPage as RoundPageData, TicketList } from '../lib/types'
import { boot, checkDetail, nodeRoutes, ticketDetail, member, result, tasks, type NodeStub, type StubRoutes } from './fixtures'
import { openAt } from './openAt'
import { LibraryPage } from '../modules/checks/pages/LibraryPage'
import { CheckPage } from '../modules/checks/pages/CheckPage'
import { TicketPage } from '../modules/tickets/pages/TicketPage'
import { TicketsPage } from '../modules/tickets/pages/TicketsPage'
import { NodePage } from '../modules/checks/pages/NodePage'
import { HomePage } from '../modules/views/pages/HomePage'
import { ProjectsPage } from '../modules/views/pages/ProjectsPage'
import { RoundPage } from '../modules/rounds/pages/RoundPage'
import { ReleasesPage } from '../modules/releases/pages/ReleasesPage'

const counts = { total: 1, tested: 0, passed: 0, failed: 0, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 0, open_tickets: 0, last_tested_at: null }
const monitor = { open: 0, urgent: 0, stale: 0, stale_oldest: null, reopened: 0, reopened_top: null, fix_days: null, closed: {} }
const emptyList: TicketList = {
  rows: [], scope_counts: { all: 0, mine: 0, pool: 0 }, kind_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
  status_counts: {}, open_count: 0, total: 0,
}
const emptyBoard: Board = {
  cards: [], kind_counts: emptyList.kind_counts, scope_counts: emptyList.scope_counts,
  monitor: { bug: monitor, enhancement: monitor, feature: monitor },
}
const roundPage: RoundPageData = {
  round: boot.round_in_view, started_by_id: null, counts, pass_rate: null, open_by_severity: {}, mine: 0, pool: 0, next_code: null, next_node_id: null, sections: [], attention: [],
  activity: [], open: null,
}
const node: NodeStub = {
  id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
  is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
  updated: null, counts, children: [], checks: [], prerequisites: [], tickets: [], next_untested_code: null, next_check_code: 'USR-001',
  ticket_counts: emptyList.kind_counts,
}

// the library at a section, where a new check is written (its card draws the notes only editing needs)
const library: Library = {
  nodes: [{ id: 1, parent_id: null, title: 'المستخدمون', description: null, depth: 0, code_prefix: 'USR', is_active: true, checks: 0, prerequisites: 0 }],
  place: 1, checks: [], coverage: {}, check: null, next_code: 'USR-001', panel: null, drafts: [], root_prerequisites: 0,
}

const ROUTES = {
  'GET /api/me': { ...member, lang: 'ar' },  // the account's language is the UI's
  'GET /api/me/projects': { projects: [{ slug: 'demo', name: boot.project.name, description: null, roles: ['owner'], waiting: 0, away: false, last_opened_at: null, pulse: null }], last_project: null, invitations: [] },
  'GET /api/p/{slug}/round': roundPage,
  ...nodeRoutes(node),
  'GET /api/p/{slug}/library': library,
  'GET /api/p/{slug}/checks/{code}': checkDetail,
  'GET /api/p/{slug}/board': emptyBoard,
  'GET /api/p/{slug}/tickets': emptyList,
  'GET /api/p/{slug}/tickets/{code}': ticketDetail,
  'GET /api/p/{slug}/releases': { releases: [], rounds: boot.round_in_view ? [boot.round_in_view] : [], no_release: { rounds: [], total: 0, offset: 0 }, newest_round_number: null, release_page: null },
  'GET /api/me/home': { projects: [], tasks, stuck: [] },
} satisfies StubRoutes

/** Open the page at `path` among every page this file draws, with the stand-in answering `routes`. */
const renderAt = (path: string, routes: StubRoutes) => openAt(path, {
  home: <HomePage />, projects: <ProjectsPage />, round: <RoundPage />, node: <NodePage />, library: <LibraryPage />,
  check: <CheckPage />, tickets: <TicketsPage />, ticket: <TicketPage />, releases: <ReleasesPage />,
}, routes)

beforeEach(() => localStorage.setItem('relayqa.lang', 'ar'))
afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

// each page with a text only it draws, by catalog key
const PAGES: [string, string, MessageKey][] = [
  ['home', '/p/demo/home', 'home.whatsNew'],
  ['projects', '/projects', 'projects.sub'],
  ['round', '/p/demo', 'round.page.attention'],
  ['tickets monitor', '/p/demo/tickets', 'monitor.title'],
  ['section', '/p/demo/nodes/1', 'node.noPrereq'],
  ['library, a new check', '/p/demo/library?place=1&new=1', 'library.newCheck'],
  ['check', '/p/demo/checks/USR-001', 'check.whatToDo'],
  ['tickets', '/p/demo/tickets', 'tickets.orderNote'],
  ['ticket', '/p/demo/tickets/BUG-001', 'ticket.details'],
  ['releases', '/p/demo/releases', 'releases.listTitle'],
]

describe('every page renders in Arabic', () => {
  it.each(PAGES)('%s', async (_name, path, key) => {
    renderAt(path, ROUTES)
    expect(await screen.findByText(translate('ar', key))).toBeTruthy()
    expect(document.documentElement.dir).toBe('rtl')
    expect(screen.queryByText(translate('en', key))).toBeNull()
  })
})

// value names come from the server in both languages (ticket i18n-03): the page shows the one of its language
describe('value names follow the language', () => {
  it.each<['ar' | 'en', string, string]>([['ar', 'بحاجة لمعلومة منك', 'Needs your info'], ['en', 'Needs your info', 'بحاجة لمعلومة منك']])(
    '%s', async (lang, shown, hidden) => {
      localStorage.setItem('relayqa.lang', lang)
      renderAt('/p/demo/tickets/BUG-001', { ...ROUTES, 'GET /api/me': { ...member, lang } })
      expect((await screen.findAllByText(shown)).length).toBeGreaterThan(0)
      expect(screen.queryAllByText(hidden)).toHaveLength(0)
    })
})

// the check page with two product languages: the switch, the card's title and the line on what is left
describe('the check page in two product languages renders in Arabic', () => {
  it('draws the switch, the title of the language picked and the partial line', async () => {
    const arabic = { id: 1, name: 'العربية' }
    const english = { id: 2, name: 'English' }
    const recorded = { ...result(), product_language: arabic }
    renderAt('/p/demo/checks/USR-001', {
      ...ROUTES,
      'GET /api/p/{slug}/checks/{code}': {
        ...checkDetail, current_result: recorded,
        product_languages: [{ product_language: arabic, result: recorded }, { product_language: english, result: null }],
      },
    })
    expect(await screen.findByText(translate('ar', 'check.language.label'))).toBeTruthy()
    expect(screen.getByRole('heading', { name: translate('ar', 'check.yourResultIn', { number: 1, language: 'English' }) })).toBeTruthy()
    expect(screen.getByText(translate('ar', 'check.language.partial', { number: 1, done: 1, left: 1 }))).toBeTruthy()
  })
})
