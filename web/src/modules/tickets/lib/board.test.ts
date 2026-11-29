// @vitest-environment node
// board.test.ts: a card with no section passes the board's open filter and drops out the moment a section is chosen.
import { describe, expect, it } from 'vitest'

import { NO_FILTER, passes } from './board'
import type { BoardCard } from '../../../lib/types'

const card = (over: Partial<BoardCard>): BoardCard => ({
  code: 'BUG-001', kind: 'bug', title: 'خلل', status: 'new', priority: null, severity: null, close_reason: null,
  crumbs: [{ id: 5, title: 'المستخدمون' }], check_code: null, parent_code: null, reopen_count: 0, held_by: null,
  created_by: 'ليث', created_at: '2026-10-06T10:00:00+00:00', closed_at: null, paused_at: null, mine: false, pool: false, ...over,
})

describe('a card with no section', () => {
  it('passes with no filter and does not pass a section filter', () => {
    const loose = card({ crumbs: [] })
    expect(passes(loose, NO_FILTER)).toBe(true)
    expect(passes(loose, { ...NO_FILTER, section: '5' })).toBe(false)
  })

  it('a card under section 5 passes both', () => {
    expect(passes(card({}), NO_FILTER)).toBe(true)
    expect(passes(card({}), { ...NO_FILTER, section: '5' })).toBe(true)
  })
})
