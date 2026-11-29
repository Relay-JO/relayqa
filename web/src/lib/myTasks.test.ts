// @vitest-environment node
// myTasks.test.ts: the order of a list, the tab of a row, the kind a filter knows a task by, the priority's clicks,
// and the people a task of To assign may go to.
import { describe, expect, it } from 'vitest'

import { assigneesOf, byLastAct, byOrder, daysSince, isReturnedTo, kindOf, pickPriority, projectTone, tabOf, type Task } from './myTasks'
import type { Member, TaskRetest, TaskRow, TaskTicket } from './types'
import { assignableTo, tasks } from '../test/fixtures'

/** A ticket row with these fields over a plain one. */
const ticket = (over: Partial<TaskTicket>): TaskTicket => ({
  row: 'ticket', code: 'BUG-001', kind: 'bug', title: 'x', status: 'new', priority: null, severity: null, question: null, given_back: null, given_back_by: null,
  why: 'queue', how: null, lane: 'fix', since: null, started: false, waits_on: 0, taken_by: null, taken_by_acted_at: null, paused_at: null, pause_reason: null, last_act_at: null, ...over,
})

/** An task of the first project of the fixtures with this row. */
const task = (row: TaskRow): Task => ({ project: tasks.projects[0], row })

/** Return the codes of the rows in the order `byOrder` puts them. */
const order = (rows: TaskTicket[]) => rows.map((r) => task(r)).sort(byOrder).map((i) => (i.row as TaskTicket).code)

describe('the order of a lane', () => {
  it('puts what others wait on before what the person started, before the priority, before the age', () => {
    const rows = [
      ticket({ code: 'OLD', priority: 'urgent', since: '2026-10-10T08:00:00Z' }),
      ticket({ code: 'NEW', priority: 'urgent', since: '2026-10-18T08:00:00Z' }),
      ticket({ code: 'SOON', priority: 'soon', since: '2026-10-01T08:00:00Z' }),
      ticket({ code: 'STARTED', priority: 'later', started: true, since: '2026-10-18T08:00:00Z' }),
      ticket({ code: 'WAITED', priority: 'later', waits_on: 2, since: '2026-10-18T08:00:00Z' }),
      ticket({ code: 'NONE', priority: null, since: '2026-10-01T08:00:00Z' }),
      ticket({ code: 'LATER', priority: 'later', since: '2026-10-01T08:00:00Z' }),
    ]
    // waits on 2 · started · urgent oldest first · soon · none · later
    expect(order(rows)).toEqual(['WAITED', 'STARTED', 'OLD', 'NEW', 'SOON', 'NONE', 'LATER'])
  })

  it('puts a row with no moment last among equals', () => {
    expect(order([ticket({ code: 'NO', since: null }), ticket({ code: 'DATED', since: '2026-10-01T08:00:00Z' })])).toEqual(['DATED', 'NO'])
  })
})

describe('the kind a filter knows an task by', () => {
  it('names each row', () => {
    const [demo] = tasks.projects
    const section = demo.checks[0]
    const retest: TaskRetest = demo.retests[0]
    expect([kindOf(section), kindOf(demo.tickets[0]), kindOf(retest)]).toEqual(['section', 'bug', 'bug'])
    expect([section.row, demo.tickets[0].row, retest.row]).toEqual(['section', 'ticket', 'retest'])
    expect(kindOf({ ...section, row: 'unclear' } as unknown as TaskRow)).toBe('check')
    expect(kindOf({ ...section, row: 'blocked' } as unknown as TaskRow)).toBe('check')
    expect(kindOf(ticket({ kind: 'feature' }))).toBe('feature')
  })
})

describe("a project's mark", () => {
  it("takes one of four tones by the project's place in slug order, cycling", () => {
    const five = { projects: ['e', 'a', 'd', 'b', 'c'].map((slug) => ({ ...tasks.projects[0], slug })) }
    expect(['a', 'b', 'c', 'd', 'e'].map((slug) => projectTone(five, slug))).toEqual(['accent', 'purple', 'info', 'warning', 'accent'])
  })
})

describe('the age', () => {
  it('counts whole days, and none for a row with no moment', () => {
    const now = Date.parse('2026-10-19T12:00:00Z')
    expect([daysSince('2026-10-19T08:00:00Z', now), daysSince('2026-10-18T08:00:00Z', now), daysSince('2026-10-14T12:00:00Z', now), daysSince(null, now)])
      .toEqual([0, 1, 5, null])
  })
})

describe('the tab of a row', () => {
  it('puts the lane assign in To assign even when started, a started row in In progress, the rest in Next', () => {
    const section = tasks.projects[0].checks[0]
    expect(tabOf(ticket({ lane: 'assign', started: true }))).toBe('to_assign')
    expect(tabOf(ticket({ started: true }))).toBe('in_progress')
    expect(tabOf({ ...section, started: true })).toBe('in_progress')
    expect(tabOf(ticket({ lane: 'answer' }))).toBe('next')
    expect(tabOf(section)).toBe('next')
  })
})

describe('the order of In progress', () => {
  it('puts the newest last act first, and a row with none last', () => {
    const rows = [
      ticket({ code: 'NONE', last_act_at: null }),
      ticket({ code: 'OLD', last_act_at: '2026-10-20T08:00:00Z' }),
      ticket({ code: 'NEW', last_act_at: '2026-10-28T08:00:00Z' }),
    ]
    expect(rows.map((r) => task(r)).sort(byLastAct).map((i) => (i.row as TaskTicket).code)).toEqual(['NEW', 'OLD', 'NONE'])
  })
})

describe("the priority's clicks", () => {
  const all = ['urgent', 'soon', 'later', 'none']

  it('shows one alone from all, adds a second, takes one out, and brings all back when the last goes', () => {
    expect(pickPriority(all, all, 'soon')).toEqual(['soon'])
    expect(pickPriority(all, ['soon'], 'urgent')).toEqual(['urgent', 'soon'])
    expect(pickPriority(all, ['urgent', 'soon'], 'urgent')).toEqual(['soon'])
    // mutation: return `next` without the "none left" rule, and this goes red
    expect(pickPriority(all, ['soon'], 'soon')).toEqual(all)
  })
})

describe('the people a task of To assign may go to', () => {
  /** A member with these fields over a plain human. */
  const member = (id: number, name: string, roles: Member['roles'], over: Partial<Member> = {}): Member => ({
    id, name, email: null, kind: 'human', owner_id: null, roles, last_active_at: null, suspended: false, away_since: null,
    holds: { tickets: [], checks: 0 }, allowed_actions: [], assignable_to: assignableTo(over.kind ?? 'human', roles, over.suspended), ...over,
  })
  const members = [
    member(7, 'Me', ['owner', 'developer', 'tester']), member(8, 'Hala', ['developer'], { away_since: '2026-10-28T08:00:00Z' }),
    member(9, 'Lina', ['tester']), member(10, 'Agent', ['developer', 'tester'], { kind: 'agent', owner_id: 7 }),
    member(11, 'Gone', ['developer', 'tester'], { suspended: true }),
  ]
  const ids = (row: TaskRow) => assigneesOf(row, members, 7).map((p) => p.id)

  it('offers developers for a ticket, testers for a section and a retest, no agent and no suspended member, the person last', () => {
    // mutation: drop the `assignable_to` filter, and the ticket offers Lina and the section Hala; drop the bar, and the retest names Lina
    expect(ids(ticket({ lane: 'assign', why: 'assign' }))).toEqual([8, 7])
    expect(ids(tasks.projects[0].checks[0])).toEqual([9, 7])
    expect(ids(tasks.projects[0].retests[0])).toEqual([9, 7])
    // a retest never names the person it bars from judging, the one who fixed it
    expect(ids({ ...tasks.projects[0].retests[0], barred_from_judging: 9 })).toEqual([7])
    expect(assigneesOf(ticket({}), members, 7)).toEqual([
      { id: 8, name: 'Hala', away: true, me: false }, { id: 7, name: 'Me', away: false, me: true },
    ])
  })
})

describe('the task the way back returned to', () => {
  const project = tasks.projects[0]
  const section: Task = { project, row: project.checks[0] }
  const bug: Task = { project, row: project.tickets[0] }

  it("rings a section's row by its project and section, a ticket's by its code, and nothing with no way back", () => {
    const place = (slug: string, id: number) => ({ was: 'SAL-004', scroll: 0, place: { slug, section: id, node: 9 } })
    expect([isReturnedTo(section, place('demo', 1)), isReturnedTo(section, place('demo', 2)), isReturnedTo(section, place('shop', 1))])
      .toEqual([true, false, false])
    expect([isReturnedTo(bug, { was: 'BUG-003', scroll: 0 }), isReturnedTo(bug, { was: 'BUG-004', scroll: 0 })]).toEqual([true, false])
    expect([isReturnedTo(section, null), isReturnedTo(bug, null)]).toEqual([false, false])
  })
})
