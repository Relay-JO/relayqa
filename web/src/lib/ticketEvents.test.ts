// @vitest-environment node
// ticketEvents.test.ts: the UI's table of a ticket's events holds a row for each type the server writes, and the words of
// each row exist in both languages.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { translate } from '../i18n/language'
import { DONE_TOAST, TICKET_EVENTS } from './ticketEvents'

/** The event types the server's description lists for a ticket's timeline. */
const described: string[] = JSON.parse(readFileSync(join(process.cwd(), 'openapi.json'), 'utf-8'))
  .components.schemas.TimelineEventOut.properties.event_type.enum

describe('the table of a ticket\'s events', () => {
  it('reads the description (an empty read would pass for the wrong reason)', () => {
    expect(described.length).toBeGreaterThan(0)
  })

  it('has a row for each type the server writes, and no other', () => {
    expect(Object.keys(TICKET_EVENTS).sort()).toEqual([...described].sort())
  })

  it('names each row in both languages', () => {
    const keys = [...Object.values(TICKET_EVENTS).flatMap((row) => [row.verb, row.badge]), ...Object.values(DONE_TOAST)]
    const bare = keys.filter((key) => !translate('en', key!) || !translate('ar', key!))
    expect(bare).toEqual([])
  })
})
