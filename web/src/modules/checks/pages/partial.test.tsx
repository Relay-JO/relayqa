// partial.test.tsx: a scenario saved with some steps lacking a result stays visibly "partial" — on its row in the branch
// list, and by code before the round is closed, because a one-off warning at save time is forgotten as soon as the
// tester moves to another check.
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { CheckRow } from '../../../lib/types'
import { nodeRoutes, type NodeStub } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { NodePage } from './NodePage'

afterEach(() => vi.unstubAllGlobals())

const counts = { total: 2, tested: 2, passed: 1, failed: 1, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 1, open_tickets: 0, last_tested_at: null }
const checkRow = (over: Partial<CheckRow>): CheckRow => ({
  id: 1, code: 'USR-001', node_id: 1, check_kind: 'scenario', element: 'بيع', check_type: 'scenario', first_action: 'خطوة 1',
  is_active: true, result: 'fail', severity: 'major', note: null, blocked_by: null, block_lifted: false, tested_at: null, tickets: [], awaiting_retest: false,
  text_changed: false, steps_total: 3, steps_recorded: 1, partial: true, created_at: '2026-10-06T10:00:00+00:00', in_scope: true,
  languages_taken: 1, languages_recorded: 1, holder_id: null, allowed_actions: [], ...over,
})
const node: NodeStub = {
  id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
  is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
  updated: null, counts, children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-003',
  checks: [checkRow({}), checkRow({ id: 2, code: 'USR-002', element: 'دفع', result: 'pass', steps_recorded: 3, partial: false })],
  tickets: [], ticket_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
}

describe('a partial scenario stays visible', () => {
  it('marks its row with how many steps have a result, and the filter keeps it alone', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/nodes/1', { node: <NodePage /> }, nodeRoutes(node))
    expect(await screen.findByText('Partial · 1 of 3')).toBeTruthy()
    expect(screen.getAllByText(/Partial ·/)).toHaveLength(1)  // the complete scenario carries no mark
    await user.click(screen.getByRole('button', { name: /^Partial/ }))
    expect(screen.getByText('بيع')).toBeTruthy()
    expect(screen.queryByText('دفع')).toBeNull()
  })
})
