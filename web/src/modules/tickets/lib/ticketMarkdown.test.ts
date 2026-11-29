// @vitest-environment node
// ticketMarkdown.test.ts: the file a ticket is exported as — its title, its fields, its steps and its timeline.
import { describe, expect, it } from 'vitest'

import { ticketDetail } from '../../../test/fixtures'
import type { TicketDetail, TimelineEvent } from '../../../lib/types'
import { ticketMarkdown, type MarkdownWords } from './ticketMarkdown'

const words: MarkdownWords = {
  t: (key) => key, kind: 'Bug', status: 'Open', priority: 'Urgent', severity: 'Major', event: (e) => `<${e.event_type}>`, body: (e) => e.body,
}
const event = (over: Partial<TimelineEvent>): TimelineEvent => ({
  id: 1, event_type: 'comment', done_by_name: 'سارة', done_by_key: 'human-7', done_by_kind: 'human', from_status: null, to_status: null,
  body: null, round_number: null, build: null, created_at: '2026-10-06T10:00:30+00:00', attachments: [], ...over,
})

describe('a ticket as a Markdown file', () => {
  it('writes the title, the fields, the steps and the timeline', () => {
    const ticket: TicketDetail = {
      ...ticketDetail, title: 'خلل', steps_to_reproduce: 'افتح الصفحة', commit_ref: 'abc123',
      events: [event({ id: 1 }), event({ id: 2, done_by_name: 'عمر', body: 'سطر أول\nسطر ثان', created_at: '2026-10-07T11:30:00+00:00' })],
    }
    const text = ticketMarkdown(ticket, words)
    expect(text.startsWith('# BUG-001 · خلل\n')).toBe(true)
    expect(text).toContain('- ticket.kind: Bug')
    expect(text).toContain('- rounds.col.check: USR-001')
    expect(text).toContain('- ticket.section: المستخدمون')
    expect(text).toContain('- ticket.commit: abc123')
    expect(text).toContain('## ticket.stepsToReproduce\n\nافتح الصفحة')
    expect(text).toContain('- 2026-10-06 10:00 · سارة · <comment>')
    expect(text).toContain('- 2026-10-07 11:30 · عمر · <comment>\n  > سطر أول\n  > سطر ثان')
  })

  it("writes an event's body as the page gives it, not as the server stored it", () => {
    const ticket: TicketDetail = { ...ticketDetail, events: [event({ event_type: 'priority_changed', body: 'urgent → soon' })] }
    const text = ticketMarkdown(ticket, { ...words, body: () => 'Urgent → Soon' })
    expect(text).toContain('  > Urgent → Soon')
    expect(text).not.toContain('urgent → soon')
  })

  it('leaves out what the ticket does not have', () => {
    const text = ticketMarkdown({ ...ticketDetail, check_code: null, commit_ref: null, crumbs: [], steps_to_reproduce: null }, words)
    expect(text).not.toContain('rounds.col.check')
    expect(text).not.toContain('ticket.commit')
    expect(text).not.toContain('ticket.section')
    expect(text).not.toContain('ticket.stepsToReproduce')
    expect(text).toContain('## ticket.timeline')
  })
})
