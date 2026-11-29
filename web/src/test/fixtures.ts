// fixtures.ts: small server responses for the tests, and a fetch stub that records every call and answers from a map
// of routes. The Arabic values are server data (lookup labels, project data), not UI strings.
import { act, screen, waitFor, type BoundFunctions, type queries } from '@testing-library/react'
import type { UserEvent } from '@testing-library/user-event'
import { vi } from 'vitest'

import type {
  Bootstrap, CheckDetail, CheckRow, ClosedCount, Counts, ErrorCode, NodeDetail, PlaceChecksQuery, PlaceRow, TicketBrief, TicketDetail, Lookup, Me, MyTasks, Result, ToolSettings,
} from '../lib/types'
import type { AnswerOf, OperationKey } from '../lib/wire'

/** The Email part of "Tool settings" before the admin's first save. */
export const EMAIL_NOT_SET: ToolSettings['email'] = {
  state: 'not_set', tool_address: null, host: null, port: 587, security: 'starttls', user_name: '', has_password: false,
  sender: null, admin_email: 'admin@example.com', last_test: null, failed: 0, tries: 3, failed_reason: null, failed_at: null,
  turned_off_at: null, removed: 0,
}

/** The Email part once the mail server is saved and email is on. */
export const EMAIL_ON: ToolSettings['email'] = {
  ...EMAIL_NOT_SET, state: 'on', tool_address: 'https://qa.example.com', host: 'smtp.example.com', user_name: 'qa-mail',
  has_password: true, sender: 'qa@example.com',
}

/** A node's or a round's counters: one check, not tested. */
export const counts = (over: Partial<Counts> = {}): Counts => ({
  total: 1, tested: 0, passed: 0, failed: 0, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 0, open_tickets: 0, last_tested_at: null, ...over,
})

/** A ticket in short, as another page lists it: a new bug, from no step. */
export const brief = (over: Partial<TicketBrief> = {}): TicketBrief => ({
  code: 'BUG-001', kind: 'bug', title: 'x', status: 'new', priority: null, severity: null, close_reason: null, parent_code: null,
  step_no: null, joined_steps: [], ...over,
})

/** A check's result in the first round: "pass", with no note, no step and no image. */
export const result = (over: Partial<Result> = {}): Result => ({
  round_id: 1, round_number: 1, check_version: 1, result: 'pass', severity: null, note: null, blocked_by: null,
  tested: { at: '2026-10-06T10:05:00+00:00', by: 'ليث', agent: false }, attachments: [], steps: [], product_language: null, ...over,
})

/** A check in a node's table: USR-001, a field check not tested in the running round. */
export const checkRow = (over: Partial<CheckRow> = {}): CheckRow => ({
  id: 1, code: 'USR-001', node_id: 1, check_kind: 'field', element: 'كلمة المرور', check_type: 'boundary', first_action: 'اكتب',
  is_active: true, result: null, severity: null, note: null, blocked_by: null, block_lifted: false, tested_at: null, tickets: [], awaiting_retest: false,
  created_at: '2026-10-06T10:00:00+00:00', partial: false, steps_recorded: 0, steps_total: 0, text_changed: false, in_scope: true,
  languages_taken: 1, languages_recorded: 0, holder_id: null, allowed_actions: [], ...over,
})

/** The page's fields the server works out from the checks of the node and below it. */
type Derived = 'joined' | 'own' | 'open' | 'chips' | 'checks_total' | 'in_round' | 'mine' | 'pool' | 'held_left' | 'closed_counts'

/** A section's or branch's page as a test writes it: with every check of the node and below it, as the server holds them. */
export type NodeStub = Omit<NodeDetail, Derived | 'children'> & { children: Omit<PlaceRow, 'checks' | 'in_scope' | 'mine' | 'pool'>[]; checks: CheckRow[] }

/** A section's page: the section USR, with no place below it, no check, no prerequisite and no ticket. */
export const nodeDetail = (over: Partial<NodeStub> = {}): NodeStub => ({
  id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR', is_active: true,
  crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false }, updated: null, counts: counts({ total: 0 }),
  children: [], checks: [], prerequisites: [], tickets: [], next_untested_code: null, next_check_code: 'USR-001',
  ticket_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } }, ...over,
})

/** A branch below a section, as the branches' table lists it: depth 1, its own counters, no prerequisite mark. */
export const placeRow = (over: Partial<PlaceRow> = {}): PlaceRow => ({
  id: 2, title: 'تسجيل الدخول', depth: 1, is_active: true, counts: counts(), prerequisites: null, checks: 0, in_scope: 0, mine: 0, pool: 0, ...over,
})

/** The server's chip rules (`rows.CHIP_RULES`), on a check's facts. */
const CHIP_TESTS: Record<NonNullable<PlaceChecksQuery['chip']>, (c: CheckRow) => boolean> = {
  all: () => true,
  pass: (c) => c.result === 'pass',
  fail: (c) => c.result === 'fail',
  note: (c) => c.result === 'note',
  unclear: (c) => c.result === 'unclear' && !c.text_changed,
  blocked: (c) => c.result === 'blocked',
  untested: (c) => !c.result && c.is_active && c.in_scope,
  retest: (c) => c.awaiting_retest,
  changed: (c) => c.text_changed,
  partial: (c) => c.partial,
}

/** Return the checks a scope keeps, for the person `me`, as the server keeps them. */
const scopeKeeps = (scope: string | null, me: number | null) => (c: CheckRow) =>
  scope === 'mine' ? c.holder_id !== null && c.holder_id === me : scope === 'pool' ? c.in_scope && c.holder_id === null : true

/** "More" on a kind's tab reads this many closed tickets at a time, as the server does (`CLOSED_PAGE_SIZE`). */
const CLOSED_PAGE = 100

/**
 * Return the page's answer and the read of a place's window for a page a test writes with all its checks, as the server
 * gives them: the counts from the checks, the first place with one open on arrival (the next
 * check's place first), and the window of a place, a chip and a scope read from the same checks.
 *
 * @param me - the id of the person signed in, whose checks are Mine.
 */
export function nodeRoutes(stub: NodeStub, me: number | null = null) {
  const { checks: rows, tickets, ...rest } = stub
  // the page's read holds no closed ticket: their counts by kind, priority and severity, and a read of their own, in
  // the order the test wrote them, newest closed first
  const open = tickets.filter((r) => r.status !== 'closed')
  const closed = tickets.filter((r) => r.status === 'closed')
  const closedCounts: ClosedCount[] = []
  for (const r of closed) {
    const kept = closedCounts.find((c) => c.kind === r.kind && c.priority === r.priority && c.severity === r.severity)
    if (kept) kept.n++
    else closedCounts.push({ kind: r.kind, priority: r.priority, severity: r.severity, n: 1 })
  }
  const at = (id: number) => rows.filter((c) => c.node_id === id)
  const inScope = (list: CheckRow[]) => list.filter((c) => c.in_scope)
  const place = <P extends { id: number }>(p: P) => ({
    ...p, checks: at(p.id).length, in_scope: inScope(at(p.id)).length,
    mine: inScope(at(p.id)).filter(scopeKeeps('mine', me)).length, pool: at(p.id).filter(scopeKeeps('pool', me)).length,
  })
  const own = place({ id: stub.id, title: stub.title, depth: stub.crumbs.length - 1, is_active: stub.is_active, counts: counts({ total: 0 }), prerequisites: null })
  const children = stub.children.map(place)
  const window = (id: number, chip = 'all', scope: string | null = null) =>
    at(id).filter(CHIP_TESTS[chip as keyof typeof CHIP_TESTS]).filter(scopeKeeps(scope, me))
  /** The place open on arrival in the scope: the next check's, else the first that holds one of the scope's. */
  const openIn = (scope: string | null) => {
    const next = rows.find((c) => c.code === stub.next_untested_code)
    const first = [own, ...children].find((p) => window(p.id, 'all', scope).length > 0)
    const id = next ? next.node_id : first?.id
    return id === undefined ? null : { node_id: id, total: window(id, 'all', scope).length, offset: 0, rows: window(id, 'all', scope) }
  }
  const page: NodeDetail = {
    ...rest, joined: [], tickets: open, closed_counts: closedCounts, children, own, open: openIn(null),
    chips: Object.fromEntries(Object.entries(CHIP_TESTS).map(([key, test]) => [key, rows.filter(test).length])),
    checks_total: rows.length, in_round: inScope(rows).length,
    mine: inScope(rows).filter(scopeKeeps('mine', me)).length, pool: rows.filter(scopeKeeps('pool', me)).length,
    held_left: inScope(rows).filter((c) => !c.result && c.holder_id !== null && c.holder_id !== me).length,
  }
  return {
    'GET /api/p/{slug}/nodes/{node_id}': ({ url }: StubCall) => ({ ...page, open: openIn(url.searchParams.get('scope')) }),
    'GET /api/p/{slug}/nodes/{node_id}/checks': ({ url }: StubCall) => {
      const q = url.searchParams
      const kept = window(Number(q.get('place')), q.get('chip') ?? 'all', q.get('scope'))
      const limit = Number(q.get('limit') ?? 104)
      const code = q.get('at')
      const index = code ? kept.findIndex((c) => c.code === code) : -1
      const offset = index >= 0 ? Math.floor(index / limit) * limit : Number(q.get('offset') ?? 0)
      return { node_id: Number(q.get('place')), total: kept.length, offset, rows: kept.slice(offset, offset + limit) }
    },
    'GET /api/p/{slug}/nodes/{node_id}/tickets/closed': ({ url }: StubCall) => {
      const q = url.searchParams
      const kept = closed.filter((r) => r.kind === q.get('kind') && (!q.get('priority') || r.priority === q.get('priority'))
        && (!q.get('severity') || r.severity === q.get('severity')))
      const before = q.get('before_id')
      const from = before ? kept.findIndex((r) => r.id === Number(before)) + 1 : 0
      const shown = kept.slice(from, from + CLOSED_PAGE)
      return { rows: shown, next_before_id: from + CLOSED_PAGE < kept.length ? shown[shown.length - 1].id : null }
    },
  } satisfies StubRoutes
}

/** Return the page's answer the server gives for a page a test writes with all its checks (`nodeRoutes`). */
export const nodePage = (stub: NodeStub, me: number | null = null): NodeDetail =>
  nodeRoutes(stub, me)['GET /api/p/{slug}/nodes/{node_id}']({ url: new URL('http://stand-in/') } as StubCall)

/** A lookup value as the server sends it: every field present, the ones its table does not fill null; its code as written. */
const lookup = <C extends string>(value: { code: C } & Pick<Lookup, 'label_ar' | 'label_en'> & Partial<Omit<Lookup, 'code'>>): Lookup & { code: C } => ({
  tone: null, prefix: null, kinds: null, rank: null, is_open: null, ...value,
})

/** The work the server's rule says a person can be assigned: a human holding the developer role the fix, the tester role a test; an agent or a suspended person none. */
export const assignableTo = (kind: 'human' | 'agent', roles: readonly string[], suspended = false): ('fix' | 'test')[] =>
  kind === 'agent' || suspended ? [] : [...(roles.includes('developer') ? ['fix' as const] : []), ...(roles.includes('tester') ? ['test' as const] : [])]

export const boot: Bootstrap = {
  project: { slug: 'demo', name: 'تجربة', description: null, repo_url: null, fixer_does_not_judge: false, check_count: 1, open_ticket_count: 0 },
  my_projects: [{ slug: 'demo', name: 'تجربة', description: null, roles: ['owner', 'tester'], waiting: 0, away: false, last_opened_at: null, pulse: null }],
  my_roles: ['owner', 'tester'],
  allowed_commands: ['start_rounds', 'close_round', 'set_round_release', 'add_round_language', 'preview_round_language',
    'tick_prerequisite', 'record_result', 'create_release', 'update_release', 'give_verdict', 'mark_released',
    'add_environment'],
  people: [{ id: 1, key: 'owner', name: 'ليث', kind: 'human', roles: ['owner', 'tester'], away: false, assignable_to: ['test'] }, { id: 2, key: 'developer', name: 'المطوّر', kind: 'agent', roles: ['developer'], away: false, assignable_to: [] }],
  two_people: true,
  lookups: {
    check_types: [lookup({ code: 'boundary', label_ar: 'حدود', label_en: 'Boundary', tone: null, is_open: null })],
    results: [
      { ...lookup({ code: 'pass', label_ar: 'نجح', label_en: 'Pass', tone: 'green', is_open: null, rank: 0 }), takes_severity: false },
      { ...lookup({ code: 'fail', label_ar: 'فشل', label_en: 'Fail', tone: 'red', is_open: null, rank: 3 }), takes_severity: true },
      { ...lookup({ code: 'note', label_ar: 'ملاحظة', label_en: 'Note', tone: 'amber', is_open: null, rank: 1 }), takes_severity: true },
      { ...lookup({ code: 'unclear', label_ar: 'غير واضح', label_en: 'Unclear', tone: 'blue', is_open: null, rank: 2 }), takes_severity: false },
      { ...lookup({ code: 'blocked', label_ar: 'محجوب', label_en: 'Blocked', tone: 'olive', is_open: null }), takes_severity: false },
    ],
    severities: [
      { ...lookup({ code: 'blocker', label_ar: 'يوقف العمل', label_en: 'Blocker', tone: 'red', is_open: null }), for_note: false },
      { ...lookup({ code: 'major', label_ar: 'مهم', label_en: 'Major', tone: 'amber', is_open: null }), for_note: true },
      { ...lookup({ code: 'minor', label_ar: 'شكلي', label_en: 'Minor', tone: 'grey', is_open: null }), for_note: true },
    ],
    ticket_statuses: [
      lookup({ code: 'new', label_ar: 'جديد', label_en: 'New', tone: 'grey', is_open: true }),
      lookup({ code: 'needs_info', label_ar: 'بحاجة لمعلومة منك', label_en: 'Needs your info', tone: 'blue', is_open: true }),
      lookup({ code: 'in_progress', label_ar: 'قيد العمل', label_en: 'In progress', tone: 'amber', is_open: true }),
      lookup({ code: 'reopened', label_ar: 'أُعيد فتحها', label_en: 'Reopened', tone: 'red', is_open: true }),
      lookup({ code: 'awaiting_retest', label_ar: 'بانتظار إعادة الفحص', label_en: 'Awaiting retest', tone: 'olive', is_open: true }),
      lookup({ code: 'closed', label_ar: 'مغلق', label_en: 'Closed', tone: 'green', is_open: false }),
      lookup({ code: 'deferred', label_ar: 'مؤجَّل', label_en: 'Deferred', tone: 'grey', is_open: false, kinds: ['enhancement', 'feature'] }),
    ],
    ticket_kinds: [
      lookup({ code: 'bug', label_ar: 'خلل', label_en: 'Bug', tone: 'red', is_open: null, prefix: 'BUG' }),
      lookup({ code: 'enhancement', label_ar: 'تحسين', label_en: 'Enhancement', tone: 'blue', is_open: null, prefix: 'ENH' }),
      lookup({ code: 'feature', label_ar: 'ميزة', label_en: 'Feature', tone: 'olive', is_open: null, prefix: 'FEA' }),
    ],
    priorities: [
      lookup({ code: 'urgent', label_ar: 'عاجل', label_en: 'Urgent', tone: 'red', is_open: null }),
      lookup({ code: 'soon', label_ar: 'قريب', label_en: 'Soon', tone: 'amber', is_open: null }),
      lookup({ code: 'later', label_ar: 'لاحقاً', label_en: 'Later', tone: 'grey', is_open: null }),
    ],
    close_reasons: [
      lookup({ code: 'fixed', label_ar: 'أُصلح', label_en: 'Fixed', tone: 'green', is_open: null, kinds: ['bug'] }),
      lookup({ code: 'done', label_ar: 'تم', label_en: 'Done', tone: 'green', is_open: null, kinds: ['enhancement', 'feature'] }),
      lookup({ code: 'by_design', label_ar: 'سلوك مقصود', label_en: 'By design', tone: 'grey', is_open: null, kinds: ['bug'] }),
      lookup({ code: 'cannot_reproduce', label_ar: 'لا يتكرر', label_en: 'Cannot reproduce', tone: 'grey', is_open: null, kinds: ['bug'] }),
      lookup({ code: 'duplicate', label_ar: 'مكرر', label_en: 'Duplicate', tone: 'grey', is_open: null, kinds: ['bug', 'enhancement', 'feature'] }),
      lookup({ code: 'wont_do', label_ar: 'لن يُنفَّذ', label_en: "Won't do", tone: 'grey', is_open: null, kinds: ['enhancement', 'feature'] }),
      lookup({ code: 'wrong_kind', label_ar: 'نوع خاطئ', label_en: 'Wrong kind', tone: 'grey', is_open: null, kinds: ['bug', 'enhancement', 'feature'] }),
    ],
    change_reasons: [
      lookup({ code: 'unclear', label_ar: 'غير واضح للمختبِر', label_en: 'Unclear to the tester', tone: null, is_open: null }),
      lookup({ code: 'wrong_steps', label_ar: 'خطوات خاطئة', label_en: 'Wrong steps', tone: null, is_open: null }),
      lookup({ code: 'screen_changed', label_ar: 'الشاشة تغيّرت', label_en: 'The screen changed', tone: null, is_open: null }),
      lookup({ code: 'wording', label_ar: 'تصحيح صياغة', label_en: 'Wording fix', tone: null, is_open: null }),
      lookup({ code: 'other', label_ar: 'أخرى', label_en: 'Other', tone: null, is_open: null }),
    ],
  },
  round_in_view: {
    id: 1, number: 1, name: null, title: 'Round 1', status: 'running', build: null, release: null, environment: null,
    product_languages: [], scope: 'tree', scope_node_ids: [], scope_check_codes: [], note: null,
    started_by: 'ليث', started_at: '2026-10-06T10:00:00+00:00', closed_at: null, partial_codes: [], counts: counts(),
    allowed_actions: ['add_round_language', 'set_round_release', 'update_round', 'close_round'], held: [],
  },
  round_menu: {
    running: [{ id: 1, number: 1, title: 'Round 1', build: null, environment: null, release: null, status: 'running', counts: counts(), started_by: 'ليث' }],
    last_closed: null,
  },
  tree: [{ id: 1, parent_id: null, title: 'المستخدمون', icon: null, code_prefix: 'USR', is_active: true, depth: 0, child_count: 0, counts: counts() }],
  open_ticket_count: 0,
  open_by_kind: { bug: 0, enhancement: 0, feature: 0 },
  away: false,
  away_since: null,
  environments: [],
  product_languages: [],
}

export const checkDetail: CheckDetail = {
  id: 1, code: 'USR-001', check_kind: 'field', is_active: true, node_id: 1, joined: [], crumbs: [{ id: 1, title: 'المستخدمون' }],
  current: { version: 1, element: 'كلمة المرور', check_type: 'boundary', change_reason: null, change_note: null, steps: [{ step_no: 1, action: 'اكتب 3 أحرف', expected: 'رفض' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false } },
  versions: [], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false }, position: 1, siblings_total: 1,
  prev_code: null, next_code: null, next_target: null, current_result: null, history: [], history_total: 0, tickets: [], related_ticket: null,
  languages: 'none', product_language_ids: [], in_scope: null, not_in_round_languages: false, place_is_live: true, earlier_results: [], block_lifted: null,
  product_languages: [],
  new_ticket_at: [{ product_language_id: null, without_step: true, steps: [1] }],
  holder_id: null, allowed_actions: ['record_result'], held_elsewhere: [], strip: [], strip_line: null, round_counts: null, prerequisites: [],
}
checkDetail.versions = [checkDetail.current]

export const ticketDetail: TicketDetail = {
  id: 1, code: 'BUG-001', kind: 'bug', title: 'مشكلة', steps_to_reproduce: null, status: 'needs_info', priority: null, severity: null, commit_ref: null, retest_build: null,
  close_reason: null, resolution: null, duplicate_of: null, duplicates: [], ball: { people: [1], owners: false }, assignee_id: null, answer_assignee_id: null, barred_from_judging: null, close_reasons_refused: [], held_by: null, taken_by: null, taken_by_acted_at: null, pause: null, agent_at_work: null, return_release: null, return_date: null, return_releases: [], step_no: null, joined_steps: [], check_code: 'USR-001', node_id: 1, crumbs: [{ id: 1, title: 'المستخدمون' }],
  ancestors: [], children: [], check_tickets: [],
  created: { at: '2026-10-06T10:00:00+00:00', by: 'ليث', agent: false }, opened_round: { id: 1, number: 1, title: 'Round 1', build: null, environment: null }, found_in_release: null, events: [],
  allowed_actions: ['comment', 'close', 'set_severity', 'set_priority'], product_language: null,
  lanes: [],
  following: null,
}

/** A person signed in, and the same person as the admin. */
export const member: Me = { id: 7, key: 'human-7', name: 'سارة النجار', email: 'sara@example.com', lang: 'en', is_admin: false, last_project: null, stall_days: 7, time_zone: 'Asia/Amman', time_zone_picked: false, projects: 1, agents: 0, email_on: false, tool_address: null, email_waiting: null, notify_every: 15 }
export const admin: Me = { ...member, id: 3, key: 'human-3', name: 'عمر الخطيب', email: 'omar@example.com', is_admin: true }

/** Build the rejection the server sends: its status, its code from the server's catalog, its text and its params. */
export function refusal(status: number, code: ErrorCode, message: string, params: Record<string, unknown> = {}): Response {
  return new Response(JSON.stringify({ code, message, params }), { status, headers: { 'Content-Type': 'application/json' } })
}

/** A call the stand-in received, for a stub that answers by what was asked. */
export interface StubCall {
  url: URL
  body: unknown
}

/**
 * What a stub answers for its operation: the operation's answer (nothing for a 204), a Response as it is (a refusal),
 * or a function of the call that returns one of the two.
 */
type StubAnswer<K extends OperationKey> = AnswerOf<K> | Response | ((call: StubCall) => AnswerOf<K> | Response)

/**
 * The stand-in's routes: each names a described operation by its method and its path as the description spells it
 * (`'GET /api/p/{slug}/tickets/{code}'`), and its answer takes that operation's type.
 */
export type StubRoutes = { [K in OperationKey]?: StubAnswer<K> }

/** The answer of a call no route names: a 404, so a test that forgot a stub fails by its name. */
const noStub = (call: string) => new Response(JSON.stringify({ code: 'X', message: `no stub: ${call}` }), { status: 404 })

/**
 * Return the route of a call: the one whose path matches the call's, the one with the most fixed segments when several
 * do (`/nodes/{node_id}/prerequisites` before `/nodes/{node_id}/{state}`).
 */
export function routeOf(routes: StubRoutes, method: string, path: string): OperationKey | undefined {
  let best: OperationKey | undefined
  let bestFixed = -1
  for (const key of Object.keys(routes) as OperationKey[]) {
    const [verb, template] = key.split(' ')
    if (verb !== method) continue
    const pattern = new RegExp(`^${template.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\{\w+\}/g, '[^/]+')}$`)
    const fixed = template.split('/').filter((segment) => segment && !segment.startsWith('{')).length
    if (pattern.test(path) && fixed > bestFixed) [best, bestFixed] = [key, fixed]
  }
  return best
}

/**
 * Return a stub that answers by the call's own path and query, written as the browser sends it
 * (`'/api/p/demo/tickets?kind=bug&status=open'`): for one operation asked with several values in one test. A call it
 * does not list is answered 404.
 */
export function byUrl<T>(answers: Record<string, T | Response>): (call: StubCall) => T | Response {
  return ({ url }) => answers[url.pathname + url.search] ?? noStub(url.pathname + url.search)
}

/**
 * Replace fetch with the stand-in for the server, and return it, so a test reads the calls it received.
 *
 * A call is answered by the route of its operation. A Response is sent as it is; nothing is a 204; anything else is
 * the JSON of a 200.
 */
export function stubFetch(routes: StubRoutes) {
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    const asked = new URL(url, 'http://stand-in')
    const key = routeOf(routes, method, asked.pathname)
    if (!key) return noStub(`${method} ${url}`)
    const stub = routes[key] as StubAnswer<OperationKey> | undefined
    const answer = typeof stub === 'function'
      ? stub({ url: asked, body: typeof init?.body === 'string' ? JSON.parse(init.body) : init?.body })
      : stub
    if (answer instanceof Response) return answer.clone()
    if (answer === undefined) return new Response(null, { status: 204 })
    return new Response(JSON.stringify(answer), { status: 200, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

/**
 * Wait until the stand-in gets no new call for five ticks of 40 ms, inside `act`, so the page's updates meanwhile are
 * React's.
 *
 * The window is time, not a count of renders: a page whose read waits for the session's answer sends it late under load.
 *
 * With no argument it watches the stand-in `stubFetch` put in place last.
 */
export async function settle(fetch: ReturnType<typeof stubFetch> = globalThis.fetch as ReturnType<typeof stubFetch>): Promise<void> {
  let seen = -1
  while (seen !== fetch.mock.calls.length) {
    seen = fetch.mock.calls.length
    await act(async () => {
      for (let tick = 0; tick < 5; tick++) await new Promise((r) => setTimeout(r, 40))
    })
  }
}

/** Return the whole text (title and description) of the toast whose title matches: toasts only, not the page. */
export async function findToast(title: RegExp): Promise<string> {
  return waitFor(() => {
    const toast = toastsMatching(title)[0]
    if (!toast) throw new Error(`no toast matches ${title}`)
    return toast.textContent ?? ''
  })
}

/** Return the toasts on screen whose text matches. */
export function toastsMatching(text: RegExp): Element[] {
  return [...document.querySelectorAll('[data-sonner-toast]')].filter((el) => text.test(el.textContent ?? ''))
}

/** Return a dropdown (Select.tsx) by its name: React Aria names the button by its value, then its label. */
export function selectButton(scope: BoundFunctions<typeof queries>, label: string): HTMLElement {
  return scope.getByRole('button', { name: new RegExp(`${label}$`) })
}

/** Open a dropdown and choose an option by its text. */
export async function pick(user: UserEvent, scope: BoundFunctions<typeof queries>, label: string, option: string) {
  await user.click(selectButton(scope, label))
  await user.click(screen.getByRole('option', { name: option }))
}

/**
 * The person's "My tasks" for the tests of the pools' pages: `demo` holds one section (7 of 17 left in Sales), one ticket
 * and one retest, all in the person's queue; `shop` holds one ticket that awaits an assignment.
 */
export const tasks: MyTasks = {
  projects: [
    {
      slug: 'demo', name: 'Demo', away: false, away_since: null, roles: ['tester'],
      checks: [{
        row: 'section', round: { id: 11, number: 2, title: 'Round 2', build: '2.4', environment: 'Windows 11' }, section: { id: 1, title: 'Sales' },
        left: 7, total: 17, next_code: 'SAL-003', why: 'queue', how: { code: 'taken', person: null, round_number: null },
        lane: 'check', since: '2026-10-14T08:00:00Z', started: false, waits_on: 0, partial: null, taken_by: null, taken_by_acted_at: null,
        last_act_at: null, continue_code: null,
      }],
      tickets: [{
        row: 'ticket', code: 'BUG-003', kind: 'bug', title: 'Cancel a card payment', status: 'needs_info', priority: 'soon', severity: null, question: 'Does it happen with every card?',
        given_back: null, given_back_by: null, why: 'queue', how: { code: 'assigned', person: 'Omar Khatib', round_number: null },
        lane: 'answer', since: '2026-10-17T08:00:00Z', started: false, waits_on: 1, taken_by: null, taken_by_acted_at: null,
        paused_at: null, pause_reason: null, last_act_at: null,
      }],
      drafts: [],
      retests: [{
        row: 'retest', code: 'BUG-001', kind: 'bug', title: 'Receipt: the tax line twice', commit_ref: 'a1b2c3d', environment: 'Windows 11', check_code: 'SAL-016', step_no: 1, joined_steps: [],
        barred_from_judging: null, why: 'queue', how: null, priority: 'urgent', severity: null, lane: 'verdict', since: '2026-10-18T08:00:00Z', started: false, waits_on: 0, taken_by: null,
      }],
    },
    {
      slug: 'shop', name: 'Shop', away: false, away_since: null, roles: ['developer'], checks: [], drafts: [], retests: [],
      tickets: [{
        row: 'ticket', code: 'BUG-002', kind: 'bug', title: 'The coupon is not applied', status: 'new', priority: 'later', severity: null, question: null, given_back: null,
        given_back_by: null, why: 'assign', how: { code: 'opened', person: null, round_number: null },
        lane: 'assign', since: '2026-10-18T08:00:00Z', started: false, waits_on: 0, taken_by: null, taken_by_acted_at: null,
        paused_at: null, pause_reason: null, last_act_at: null,
      }],
    },
  ],
}
