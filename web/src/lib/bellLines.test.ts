import { renderHook } from '@testing-library/react'
import { createElement, type ReactNode } from 'react'
import { describe, expect, it } from 'vitest'

import bell from '../i18n/bell.json'
import { en } from '../i18n/en'
import { LanguageProvider } from '../i18n/language'
import { isImportant, kindKey, NO_FACTS, poolLine, rowsOf, targetOf, useLineWords, type Target } from './bellLines'
import { pathOf } from './pages'
import { save } from './storage'
import type { Notification } from './types'

const TODAY = '2026-10-28T10:00:00'
const YESTERDAY = '2026-10-27T10:00:00'

/** A line of one kind about BUG-1, unread. */
const line = (id: number, kind: Notification['kind'], created_at = TODAY, over: Partial<Notification> = {}): Notification => ({
  id, kind, project_slug: 'demo', project_name: 'Demo', done_by_name: 'Karim', done_by_kind: 'human', subject_id: 1, subject_name: null,
  needs_answer: false, roles: [], transfer: false, ticket_title: 'Login fails', urgent: false, waits_for_reply: false, important: false, created_at, read_at: null,
  facts: { checks: null, place: null, round: null, round_id: null, node_id: null, batch_id: null, code: 'BUG-1', what: null, why: null, reason: null, tickets: null, since: null, excerpt: 'x', attachments: null },
  ...over,
})

describe('rowsOf', () => {
  it("joins four comments on one ticket today into one row of 4, which opens the ticket", () => {
    const rows = rowsOf([4, 3, 2, 1].map((id) => line(id, 'ticket_comment')))
    expect(rows).toHaveLength(1)
    expect(rows[0].lines.map((l) => l.id)).toEqual([4, 3, 2, 1])
    expect(rows[0].target).toEqual({ to: '/p/demo/tickets/BUG-1' })
  })

  it('keeps a comment and a reply apart', () => {
    expect(rowsOf([line(2, 'ticket_comment'), line(1, 'ticket_reply')])).toHaveLength(2)
  })

  it("keeps yesterday's comment apart from today's", () => {
    expect(rowsOf([line(2, 'ticket_comment'), line(1, 'ticket_comment', YESTERDAY)])).toHaveLength(2)
  })

  it('never joins a mention', () => {
    expect(rowsOf([line(2, 'mentioned'), line(1, 'mentioned')])).toHaveLength(2)
  })

  it('keeps a joined row unread while one of its lines is', () => {
    const [row] = rowsOf([line(2, 'ticket_comment', TODAY, { read_at: TODAY }), line(1, 'ticket_comment')])
    expect(row.unread).toBe(true)
  })
})

describe('isImportant', () => {
  it("reads the server's word", () => {
    expect(isImportant(line(1, 'ticket_comment', TODAY, { important: true }))).toBe(true)
    expect(isImportant(line(1, 'mentioned', TODAY, { important: false }))).toBe(false)
  })
})

describe('the words of a line, from bell.json', () => {
  it('every key a kind is worded by is a key of the catalogs', () => {
    const kinds = Object.entries(bell.kinds)
    expect(kinds.length).toBeGreaterThan(25)
    for (const [kind, entry] of kinds) {
      const picks = typeof entry === 'string' ? [{}] : Object.keys(entry.keys).map((value) => ({ [entry.by]: value === '*' ? 'BUG-1' : value === 'none' ? null : value }))
      for (const pick of picks) {
        const key = kindKey(kind as Notification['kind'], { ...NO_FACTS, ...pick })
        expect(key in en || `${key}.one` in en, `${kind} → ${key}`).toBe(true)
      }
    }
  })

  /** Return a line's sentence without its project, as the pop-up says it, in English. */
  const said = (line: Notification) => {
    const wrapper = ({ children }: { children: ReactNode }) => createElement(LanguageProvider, null, children)
    return renderHook(() => useLineWords(), { wrapper }).result.current.sentenceWithoutProject(line)
  }
  /** A line of a kind by Karim with these facts alone. */
  const of = (kind: Notification['kind'], facts: Partial<Notification['facts'] & object>, over: Partial<Notification> = {}) =>
    line(1, kind, TODAY, { facts: { ...NO_FACTS, ...facts }, ...over })

  it.each([
    ['en', 'Karim turned on “The person who fixed does not judge”: 2 tickets waiting for a tester'],
    ['ar', 'Karim شغّل «من أصلح لا يحكم»: تذكرتان بانتظار فاحص'],
  ] as const)('words retests_to_assign in %s and opens My tasks', (lang, expected) => {
    save('lang', lang)
    try {
      const moved = of('retests_to_assign', { tickets: 2 })
      expect(said(moved)).toBe(expected)
      expect(targetOf(moved)).toEqual({ to: pathOf('tasks', { slug: 'demo' }) })
    } finally {
      save('lang', 'en')
    }
  })

  it.each([
    ['en', 1, 'Karim wrote 1 draft in “Users”'],
    ['en', 3, 'Karim wrote 3 drafts in “Users”'],
    ['ar', 1, 'Karim كتب مسودة واحدة في «Users»'],
    ['ar', 2, 'Karim كتب مسودتين في «Users»'],
    ['ar', 3, 'Karim كتب 3 مسودات في «Users»'],
  ] as const)('words drafts_written in %s for %i drafts', (lang, count, expected) => {
    save('lang', lang)
    try {
      const draft = of('drafts_written', { checks: count, place: 'Users', node_id: 5, batch_id: 9 })
      expect(said(draft)).toBe(expected)
      expect(poolLine(draft)?.byAgent).toBe(true)
      expect(targetOf(draft)).toEqual({ to: pathOf('draftReview', { slug: 'demo', batch: '9' }) })
    } finally {
      save('lang', 'en')
    }
  })

  it.each<[Notification, string]>([
    [of('checks_joined', { checks: 10, place: 'Users', round: 4, node_id: 5 }), 'Karim أضاف 10 فحوص إلى جزئك من «Users» · الجولة 4'],
    [of('checks_joined', { checks: 2, place: '#4', round: 4 }), 'Karim أضاف فحصين إلى جزئك من الجولة 4'],
  ])('words the checks that joined in Arabic: %#', (given, words) => {
    save('lang', 'ar')
    try {
      expect(said(given)).toBe(words)
    } finally {
      save('lang', 'en')
    }
  })

  // Mutation: move `ticket_ready` out of `glued` in bell.json; its row reads "Hala Mansour : BUG-118" and fails.
  it.each<[Notification, string]>([
    [of('ticket_ready', { code: 'BUG-118' }, { done_by_name: 'Hala Mansour' }), 'Hala Mansour: BUG-118 ready for retest'],
    [of('set_away', {}), 'Karim set you away in Demo'],
    [of('work_returned', { why: 'left', checks: 3, tickets: 1 }), 'Karim left the project: 3 checks and 1 ticket came back to the pools'],
    [of('ticket_assigned', { what: 'retest', code: 'BUG-7' }), 'Karim assigned you the retest of BUG-7'],
    [of('taken_while_away', { code: 'BUG-7' }), 'Karim took BUG-7 from your queue while you were away'],
    [of('parts_assigned', { checks: 2, place: 'Login', round: 3 }), 'Karim assigned you 2 checks of “Login” · round 3'],
    [of('roles_changed', {}, { facts: null }), 'Karim changed your roles in Demo'],
    [of('checks_joined', { checks: 1, place: 'Users', round: 4, round_id: 40, node_id: 5 }), 'Karim added 1 check to your part of “Users” · round 4'],
    [of('checks_joined', { checks: 12, place: 'Users', round: 4, round_id: 40, node_id: 5 }), 'Karim added 12 checks to your part of “Users” · round 4'],
    [of('checks_joined', { checks: 4, place: '#4', round: 4, round_id: 40 }), 'Karim added 4 checks to your part of round 4'],
  ])('words each kind as before the move: %#', (given, words) => {
    expect(said(given)).toBe(words)
  })
})

describe('targetOf', () => {
  /** A line of one kind with these facts and nothing else. */
  const of = (kind: Notification['kind'], facts: Partial<Notification['facts'] & object> = {}, over: Partial<Notification> = {}) =>
    line(1, kind, TODAY, { facts: { ...NO_FACTS, ...facts }, ...over })

  it.each<[string, Notification, Target | null]>([
    ['a ticket', of('ticket_assigned', { code: 'BUG-7' }), { to: '/p/demo/tickets/BUG-7' }],
    ['a section with both ids', of('parts_assigned', { place: 'Login', round: 3, round_id: 30, node_id: 5 }), { to: '/p/demo/nodes/5', round: 30 }],
    ['the whole round', of('parts_assigned', { place: '#3', round: 3, round_id: 30 }), { to: '/p/demo', round: 30 }],
    ['an old section line', of('taken_while_away', { place: 'Login', round: 3 }), { to: '/p/demo' }],
    ['checks that joined a section', of('checks_joined', { place: 'Users', round: 4, round_id: 40, node_id: 5 }), { to: '/p/demo/nodes/5', round: 40 }],
    ['checks that joined across sections', of('checks_joined', { place: '#4', round: 4, round_id: 40 }), { to: '/p/demo', round: 40 }],
    ['given back', of('parts_given_back', { round: 3, round_id: 30 }), { to: '/p/demo', round: 30 }],
    ['set away', of('set_away'), { to: '/p/demo/tasks' }],
    ['work returned', of('work_returned', { why: 'left' }), { to: '/p/demo/tasks' }],
    ['roles changed', of('roles_changed'), { to: '/p/demo/members' }],
    ['an invitation declined', of('invitation_declined'), { to: '/p/demo/invitations' }],
    ['a reset link', of('reset_link_asked', {}, { project_slug: null, project_name: null }), { to: '/admin/accounts' }],
    ['an invitation that needs an answer', of('invitation', {}, { needs_answer: true }), null],
  ])('%s', (_, given, target) => {
    expect(targetOf(given)).toEqual(target)
  })
})
