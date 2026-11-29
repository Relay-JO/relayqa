// blocked.test.tsx: "blocked": a result of the whole check, never of a step, with its reason
// as a note or a pick among the open tickets, no severity, and a place in the progress bar and the counts line; and the
// mark on a check whose block lifted.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { TicketList, TicketRow, ResultSaved, Round } from '../lib/types'
import { checkDetail, checkRow, counts, nodeRoutes, result, type NodeStub } from './fixtures'
import { openAt } from './openAt'
import type { TestPages } from './testRoutes'
import { CheckPage } from '../modules/checks/pages/CheckPage'
import { NodePage } from '../modules/checks/pages/NodePage'
import { ReleasesPage } from '../modules/releases/pages/ReleasesPage'

/** The pages this file opens. */
const PAGES: TestPages = { check: <CheckPage />, node: <NodePage />, releases: <ReleasesPage /> }

/** An open bug of the tickets read. */
const row = (over: Partial<TicketRow>): TicketRow => ({
  id: 1, code: 'BUG-001', kind: 'bug', title: 'الطابعة لا تعمل', parent_code: null, parent_kind: null, depth: 0, check_code: null,
  crumbs: [], priority: null, severity: null, status: 'new', close_reason: null, resolution: null,
  reopen_count: 0, stale_days: null, created_at: '2026-10-06T10:00:00+00:00', created_by: 'ليث', held_by: null, ...over,
})
/** The tickets read: the open bug and the open enhancement of the project, in the one read of every kind. */
const openTickets = ({ url }: { url: URL }): TicketList => {
  const kind = url.searchParams.get('kind') ?? 'bug'
  const rows = [row({}), row({ id: 2, code: 'ENH-001', kind: 'enhancement', title: 'شاشة جديدة' })].filter((r) => kind === 'all' || r.kind === kind)
  return {
    rows, scope_counts: { all: 1, mine: 0, pool: 0 }, kind_counts: { bug: { open: 1, urgent: 0 }, enhancement: { open: 1, urgent: 0 }, feature: { open: 0, urgent: 0 } },
    status_counts: {}, open_count: rows.length, total: rows.length,
  }
}
const saved: ResultSaved = { result: result({ result: 'blocked', blocked_by: 'BUG-001' }), ticket_changes: [], next_target: null }

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('the check page records blocked', () => {
  it('the check page records blocked with a ticket', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': checkDetail,
      'GET /api/p/{slug}/tickets': openTickets, 'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': saved,
    })
    await user.click(await screen.findByRole('button', { name: /Blocked/ }))
    // the reason replaces the severity, and nothing saves until there is one
    expect(screen.queryByRole('button', { name: /Major/ })).toBeNull()
    const save = screen.getByRole('button', { name: /Save and exit/ }) as HTMLButtonElement
    expect(save.disabled).toBe(true)
    await user.click(screen.getByRole('button', { name: /The open ticket that blocks it$/ }))
    // an enhancement blocks as well as a bug, from one read of every kind
    expect(screen.getByRole('option', { name: 'ENH-001 · شاشة جديدة' })).toBeTruthy()
    expect(opened.sent('GET /api/p/{slug}/tickets').map(({ url }) => url.search)).toEqual(['?kind=all&status=open'])
    await user.click(screen.getByRole('option', { name: 'BUG-001 · الطابعة لا تعمل' }))
    expect(save.disabled).toBe(false)
    await user.click(save)
    await waitFor(() => expect(opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}').length > 0).toBe(true))
    const put = opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0]
    expect(put.body).toMatchObject({ result: 'blocked', blocked_by: 'BUG-001', note: null })
  })

  it('a note alone is a reason, and then no ticket is sent', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': checkDetail,
      'GET /api/p/{slug}/tickets': openTickets, 'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': saved,
    })
    await user.click(await screen.findByRole('button', { name: /Blocked/ }))
    await user.type(screen.getByRole('textbox', { name: 'Your note' }), 'The server is down')
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await waitFor(() => expect(opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}').length > 0).toBe(true))
    const put = opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0]
    expect(put.body).toMatchObject({ result: 'blocked', blocked_by: null, note: 'The server is down' })
  })

  it('a step has no blocked button', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': {
        ...checkDetail, check_kind: 'scenario',
        current: { ...checkDetail.current, steps: [{ step_no: 1, action: 'افتح', expected: 'يفتح' }] },
      },
    })
    const step = (await screen.findByRole('region', { name: 'Step 1' }))
    expect(within(step).getByRole('button', { name: 'Pass' })).toBeTruthy()
    expect(within(step).queryByRole('button', { name: 'Blocked' })).toBeNull()
    // the twin: the whole check has the button
    expect(screen.getByRole('button', { name: /Blocked/ })).toBeTruthy()
  })
})

describe('the progress shows the blocked checks', () => {
  it('the progress bar shows the blocked checks', async () => {
    const round: Round = {
      id: 1, number: 1, name: null, title: 'Round 1', status: 'running', build: null, release: null, environment: null, product_languages: [], scope: 'tree',
      scope_node_ids: [], scope_check_codes: [], note: null, started_by: 'ليث', started_at: '2026-10-12T10:00:00+00:00', closed_at: null, partial_codes: [],
      allowed_actions: ['add_round_language', 'set_round_release', 'update_round', 'close_round'], held: [],
      counts: counts({ total: 10, tested: 3, passed: 3, blocked: 2, partial: 1 }),
    }
    openAt('/p/demo/releases?card=rnd:1', PAGES, {
      'GET /api/p/{slug}/releases': { releases: [], rounds: [round], no_release: { rounds: [], total: 0, offset: 0 }, newest_round_number: null, release_page: null },
      'GET /api/p/{slug}/settings': { environments: [], product_languages: [] },
    })
    // blocked sits after note and before partial, and it is not in the 3 checked
    expect(await screen.findByText('3 / 10 · pass 3 · blocked 2 · partial 1')).toBeTruthy()
    const bar = document.querySelector('.releases-bar .bar .blocked') as HTMLElement
    expect(bar.style.width).toBe('20%')
  })
})

describe('the block lifted shows as a mark', () => {
  it('the branch table marks a check whose block lifted, and only that check', async () => {
    const node: NodeStub = {
      id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR', is_active: true,
      crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false }, updated: null,
      counts: counts({ total: 2 }), children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-001',
      checks: [checkRow({ block_lifted: true }), checkRow({ id: 2, code: 'USR-002', element: 'دفع' })],
      tickets: [], ticket_counts: { bug: { open: 0, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
    }
    openAt('/p/demo/nodes/1', PAGES, { ...nodeRoutes(node) })
    expect(await screen.findAllByText('Block lifted')).toHaveLength(1)
  })

  it('the check page says which ticket closed and that the check can be tested now', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': { ...checkDetail, block_lifted: { at: '2026-10-12T10:00:00+00:00', ticket: 'BUG-001' } },
    })
    expect(await screen.findByText(/BUG-001 closed on .*: the block lifted\. Test this check now\./)).toBeTruthy()
  })
})
