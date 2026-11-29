// pageAnswers.ts: one answer for every read a page or the frame sends, for the guard of one request per page
// (oneRequest.test.tsx). Each is built from the fixtures, or is the smallest answer its type accepts; the type is the
// wire's, so an answer the server does not describe fails the type check.
import type { AnswerOf, ReadKey } from '../lib/wire'
import { EMAIL_NOT_SET, boot, checkDetail, counts, member, nodePage, tasks, ticketDetail } from './fixtures'

/** When every sample happened. */
const AT = '2026-10-06T10:00:00+00:00'

/** The tickets' monitor of one kind, with nothing in it. */
const monitor = { open: 0, urgent: 0, stale: 0, stale_oldest: null, reopened: 0, reopened_top: null, fix_days: null, closed: {} }

/** The open tickets of each kind, none. */
const kindCounts = { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } }

/** The round of the samples, in short. */
const roundBrief = { id: 1, number: 1, title: 'Round 1', build: null, environment: null }

/** A release of the samples: open, with no date. */
const release = {
  id: 1, name: '2.4', status: 'open' as const, target_date: null, released_at: null, released_by: null,
  created: { at: AT, by: 'ليث', agent: false }, round_count: 0, verdict: null,
}

/** One answer for each read, by its key. */
export const ANSWERS: { [K in ReadKey]?: AnswerOf<K> } = {
  // the frame's
  'GET /api/me': member,
  'GET /api/lookups': boot.lookups,
  'GET /api/me/notifications': { notifications: [], unread: 0, invitations_waiting: 0 },
  'GET /api/p/{slug}/drafts/{batch_id}': { batch: { id: 1, place: 'Users', path: ['Users'], node_id: 1, project_name: 'Demo', agent_name: 'Agent', written_at: AT, left: 1 }, drafts: [], checks: [], next_code: 'USR-001', rounds: [], next_batch: null },
  'GET /api/p/{slug}/bootstrap': boot,
  'GET /api/p/{slug}/counts': boot,
  // the person's own pages
  'GET /api/me/projects': { projects: boot.my_projects, last_project: 'demo', invitations: [] },
  'GET /api/me/tasks': tasks,
  'GET /api/me/home': { projects: boot.my_projects.map((p) => ({ ...p, pulse: null })), tasks, stuck: [] },
  'GET /api/me/security-log': { events: [], total: 0, projects: [] },
  'GET /api/me/agents': [],
  'GET /api/me/invitations': [],
  // the project's pages
  // a section with a card open, its tiles in the one answer: the pane reads nothing more as the page opens
  'GET /api/p/{slug}/round': {
    round: null, started_by_id: null, counts: counts(), pass_rate: null, open_by_severity: {}, mine: 0, pool: 0, next_code: null, next_node_id: null,
    sections: [{
      id: 1, title: 'المستخدمون', is_active: true, counts: counts({ total: 1 }), branch_count: 0, open_bugs: 0, in_round: 1, in_scope: 1,
      mine: 0, pool: 0, total: 1, prerequisites: null,
      rows: [{ id: 1, title: 'المستخدمون', depth: 1, own: true, is_active: true, counts: counts({ total: 1 }), in_round: 1, in_scope: 1,
        mine: 0, pool: 0, total: 1, prerequisites: null }],
    }],
    attention: [],
    open: { node_id: 1, total: 1, offset: 0, before: null, tiles: [{ code: 'USR-001', title: 'الدخول', result: null, partial: false, in_round: true, mine: false, pool: false, dot: null }] },
    activity: [],
  },
  'GET /api/p/{slug}/nodes/{node_id}': nodePage({
    id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR', is_active: true,
    crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: AT, by: 'المطوّر', agent: false }, updated: null, counts: counts(), children: [],
    checks: [], prerequisites: [], tickets: [], next_untested_code: null, next_check_code: 'USR-001', ticket_counts: kindCounts,
  }),
  'GET /api/p/{slug}/library': { nodes: [], place: null, checks: [], coverage: {}, check: null, next_code: null, panel: null, drafts: [], root_prerequisites: 0 },
  'GET /api/p/{slug}/rounds/{round_id}/sections': {
    round: roundBrief, started_by_id: 1, started_by: 'ليث', holders: [], rows: [], allowed_actions: [],
  },
  'GET /api/p/{slug}/checks/{code}': checkDetail,
  'GET /api/p/{slug}/rounds/{round_id}/report': {
    round: boot.round_in_view!, previous: null, failed: [], blocked: [], opened_tickets: [], fixed: [], regressions: [],
    partial: [], languages_left: {}, testers: [],
  },
  'GET /api/p/{slug}/reports/quality': {
    choices: { releases: [], environments: [] },
    rounds: [1, 2].map((id) => ({
      id, number: id, release: null, environment: null, build: null, passed: 1, failed: 0, noted: 0, blocked: 0,
      not_checked: 0, pass_rate: 100, opened_tickets: 0, regressions: 0, days: 1,
    })),
    regressions: [], found_after_release: [], found_after_release_total: 0, found_after_release_approximate: 0,
  },
  'GET /api/p/{slug}/reports/flow': {
    choices: { releases: [], environments: [] }, closed_count: 0, came_back: 0, judged: 0, came_back_percent: null, weeks: [], statuses: [],
    severities: [], oldest: [],
  },
  'GET /api/p/{slug}/reports/stability': {
    choices: { releases: [], environments: [] }, enough: false, closed_rounds: 0, total: 0, checks: [], upkeep: [], untaken: [], untaken_total: 0,
    counts: {
      fix_did_not_hold: 0, broke_after_stable: 0, chronic_failure: 0, swing: 0, differs_by_environment: 0, conflict_in_round: 0,
      unclear_again: 0,
    },
  },
  'GET /api/p/{slug}/reports/hot-spots': { choices: { releases: [], environments: [] }, sections: [] },
  'GET /api/p/{slug}/reports/team': { cards: [] },
  'GET /api/p/{slug}/reports/my-performance': { cards: [], months: [] },
  'GET /api/p/{slug}/rounds/compare': {
    round_a: roundBrief, round_b: roundBrief, environment_a: null, environment_b: null, same_environment: true, rows: [], rounds: [roundBrief],
  },
  'GET /api/p/{slug}/releases': {
    releases: [release], rounds: [boot.round_in_view!], no_release: { rounds: [], total: 0, offset: 0 }, newest_round_number: boot.round_in_view!.number,
    release_page: {
      release, verdict: null, dropped_verdict: null, dropped_by_round: null, release_blockers: [], environments: [], open_tickets: [], carried_tickets: [],
    },
  },
  'GET /api/p/{slug}/board': {
    cards: [], scope_counts: { all: 0, mine: 0, pool: 0 }, kind_counts: kindCounts,
    monitor: { bug: monitor, enhancement: monitor, feature: monitor },
  },
  'GET /api/p/{slug}/tickets': {
    rows: [], scope_counts: { all: 0, mine: 0, pool: 0 }, kind_counts: kindCounts, status_counts: {}, open_count: 0, total: 0,
  },
  'GET /api/p/{slug}/tickets/closed': { cards: [], next_before_id: null },
  'GET /api/p/{slug}/tickets/{code}': ticketDetail,
  'GET /api/p/{slug}/members': { members: [], owner_grants: [], invitations: [] },
  'GET /api/p/{slug}/security-log': { events: [], total: 0, projects: [] },
  'GET /api/p/{slug}/settings': { environments: [], product_languages: [] },
  // the admin's pages
  'GET /api/admin/accounts': { accounts: [], sign_up_links: [] },
  'GET /api/admin/projects': [],
  'GET /api/admin/settings': { open_sign_up: false, email: EMAIL_NOT_SET },
  'GET /api/admin/security-log': { events: [], total: 0, projects: [] },
  // the pages a person with no session reaches
  'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
  'GET /api/sign-up-links/{link}': { created_by_name: 'عمر', expires_at: AT },
  'GET /api/reset-links/{link}': { email: 'sara@example.com', expires_at: AT },
  'GET /api/invitations/{link}': { project_name: 'تجربة', project_slug: 'demo', roles: ['tester'], invited_by_name: 'عمر', expires_at: AT },
}
