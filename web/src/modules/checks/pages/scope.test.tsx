// scope.test.tsx: a check out of the running round's scope is drawn as out of it — its row on the node
// page says "Not in the round" where a result would be, and the check page offers no form to record one.
import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { checkDetail, checkRow, nodeRoutes, type NodeStub } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import type { TestPages } from '../../../test/testRoutes'
import { CheckPage } from './CheckPage'
import { NodePage } from './NodePage'

afterEach(() => vi.unstubAllGlobals())

/** The pages this file opens. */
const PAGES: TestPages = { node: <NodePage />, check: <CheckPage /> }

const counts = { total: 1, tested: 0, passed: 0, failed: 0, noted: 0, na: 0, unclear: 0, blocked: 0, partial: 0, open_tickets: 0, last_tested_at: null }
const node: NodeStub = {
  id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
  is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
  updated: null, counts, children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-003',
  checks: [checkRow({}), checkRow({ id: 2, code: 'USR-002', element: 'دفع', in_scope: false })],
  tickets: [], ticket_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
}

describe('a check out of the round\'s scope', () => {
  it('says "Not in the round" on the node page, for that check alone', async () => {
    openAt('/p/demo/nodes/1', PAGES, nodeRoutes(node))
    expect(await screen.findByText('Not in the round')).toBeTruthy()
    expect(screen.getAllByText('Not in the round')).toHaveLength(1)
  })

  it('offers no result form on the check page, and says why', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': { ...checkDetail, in_scope: false } })
    expect(await screen.findByText(/not in the scope of round 1/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Pass/ })).toBeNull()
  })

  it('keeps the result form for a check in the scope', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': { ...checkDetail, in_scope: true } })
    expect(await screen.findByRole('button', { name: /Pass/ })).toBeTruthy()
    expect(screen.queryByText(/not in the scope of round/)).toBeNull()
  })
})
