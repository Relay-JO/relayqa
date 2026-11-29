// closeAndMonitor.test.tsx: closing with a reason — the badge says why a ticket was closed in the table and on the check
// page, the close form offers only the reasons of the ticket's kind and sends the owner's choice, "wrong kind" opens the
// child ticket after it, and a row carries the ↻ and ⏳ markers. The tickets monitor is tested with the board (tickets.test.tsx).
import { cleanup, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Bootstrap, CheckDetail, TicketDetail, TicketRow, NextTarget, ResultSaved } from '../lib/types'
import { boot, brief, byUrl, checkDetail, checkRow, counts, findToast, nodeRoutes, ticketDetail, pick, result, selectButton, type NodeStub } from './fixtures'
import { openAt } from './openAt'
import type { TestPages } from './testRoutes'
import { CheckPage } from '../modules/checks/pages/CheckPage'
import { TicketPage } from '../modules/tickets/pages/TicketPage'
import { TicketsPage } from '../modules/tickets/pages/TicketsPage'
import { NodePage } from '../modules/checks/pages/NodePage'

/** The pages this file opens. */
const PAGES: TestPages = {
  check: <CheckPage />, tickets: <TicketsPage />, ticket: <TicketPage />, node: <NodePage />,
}

const row = (over: Partial<TicketRow>): TicketRow => ({
  id: 1, code: 'BUG-001', kind: 'bug', title: 'خلل', parent_code: null, parent_kind: null, depth: 0, check_code: null,
  crumbs: [], priority: null, severity: null, status: 'new', close_reason: null, resolution: null,
  reopen_count: 0, stale_days: null, created_at: '2026-10-06T10:00:00+00:00', created_by: 'ليث', held_by: null, ...over,
})
afterEach(() => vi.unstubAllGlobals())

describe('status says why a ticket was closed', () => {
  it('shows each ticket and its status in the section table (the screen the owner could not read)', async () => {
    openAt('/p/demo/nodes/1', PAGES, {
      ...nodeRoutes({
        id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
        is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
        updated: null, counts: counts({ tested: 1, failed: 1 }), children: [], prerequisites: [], tickets: [], next_untested_code: null, next_check_code: 'USR-002',
        ticket_counts: { bug: { open: 1, urgent: 0 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
        checks: [checkRow({ code: 'USR-034', element: 'تعطيل حساب', first_action: 'ابحث', result: 'fail', severity: 'major',
          tickets: [brief({ code: 'QA-008', status: 'closed', close_reason: 'fixed' }), brief({ code: 'BUG-009', status: 'needs_info' })] })],
      }),
    })
    const cell = (await screen.findByText('QA-008')).closest('.place-cell') as HTMLElement
    expect(within(cell).getByText('Closed · Fixed')).toBeTruthy()
    expect(within(cell).getByText('Needs your info')).toBeTruthy()
    expect(cell.textContent).not.toContain('✓')
  })

  it('shows the reason on the check page too', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': { ...checkDetail, tickets: [brief({ code: 'BUG-004', status: 'closed', close_reason: 'fixed' })] },
    })
    // in the head's facts and in the tickets' card
    expect(await screen.findAllByText('Closed · Fixed')).toHaveLength(2)
  })
})

describe('closing in place', () => {
  const open: TicketDetail = { ...ticketDetail, status: 'in_progress', allowed_actions: ['comment', 'close'] }

  it('offers only the reasons that suit the kind and sends the chosen one', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': open,
      'POST /api/p/{slug}/tickets/{code}/actions': { ...open, status: 'closed', close_reason: 'duplicate' },
    })
    await user.click(await screen.findByRole('button', { name: /^Close$/ }))
    const modal = within(screen.getByRole('group', { name: 'Close BUG-001' }))
    const reasons = within(modal.getByRole('group', { name: 'Close reason' })).getAllByRole('button').map((b) => b.textContent)
    expect(reasons.some((t) => t?.startsWith('By design'))).toBe(true)
    expect(reasons.some((t) => t?.startsWith("Won't do"))).toBe(false)  // a bug is never «won't do»
    await user.click(modal.getByRole('button', { name: /^Duplicate/ }))
    expect((modal.getByRole('button', { name: /Confirm close/ }) as HTMLButtonElement).disabled).toBe(true)
    await user.type(modal.getByRole('textbox', { name: 'Original ticket' }), 'bug-004')
    await user.click(modal.getByRole('button', { name: /Confirm close/ }))
    // the page then reloads the ticket from the server (this stub keeps answering the old one), so the request is the proof
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Close BUG-001' })).toBeNull())
    const post = opened.sent('POST /api/p/{slug}/tickets/{code}/actions')[0]
    expect(post.body).toMatchObject({ action: 'close', close_reason: 'duplicate', duplicate_of: 'BUG-004' })
  })

  it('opens a child ticket after closing as wrong kind', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': open,
      'POST /api/p/{slug}/tickets/{code}/actions': { ...open, status: 'closed', close_reason: 'wrong_kind' },
    })
    await user.click(await screen.findByRole('button', { name: /^Close$/ }))
    await user.click(screen.getByRole('button', { name: /^Wrong kind/ }))
    await user.click(screen.getByRole('button', { name: /Confirm close/ }))
    const child = within(await screen.findByRole('dialog', { name: 'Child ticket of BUG-001' }))
    expect((child.getByRole('textbox', { name: 'Comes from' }) as HTMLInputElement).value).toBe('BUG-001')
  })
})

describe('section page tabs', () => {
  const node: NodeStub = {
    id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
    is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
    updated: null, counts: counts(), children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-002',
    checks: [checkRow()],
    tickets: [row({ code: 'BUG-001', title: 'خلل الباب' }), row({ id: 2, code: 'ENH-001', kind: 'enhancement', title: 'تعديل الباب', priority: 'urgent' })],
    ticket_counts: { bug: { open: 1, urgent: 0 }, enhancement: { open: 1, urgent: 1 }, feature: { open: 0, urgent: 0 } },
  }

  it('opens on the checks tab, and each tickets tab shows its kind alone with no extra call', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/nodes/1', PAGES, { ...nodeRoutes(node) })
    expect(await screen.findByText('كلمة المرور')).toBeTruthy()
    expect(screen.queryByText('خلل الباب')).toBeNull()
    expect(within(screen.getByRole('tab', { name: /Enhancements/ })).getByText('1 urgent')).toBeTruthy()
    await user.click(screen.getByRole('tab', { name: /Enhancements/ }))
    expect(screen.getByText('تعديل الباب')).toBeTruthy()
    expect(screen.queryByText('خلل الباب')).toBeNull()
    expect(screen.queryByText('كلمة المرور')).toBeNull()
    expect(opened.calls().filter((call) => call.includes('/nodes/'))).toHaveLength(1)
  })

  it('a check cell is one link into the check', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/nodes/1', PAGES, { ...nodeRoutes(node), 'GET /api/p/{slug}/checks/{code}': checkDetail })
    const cell = (await screen.findByText('كلمة المرور')).closest('a')!
    expect(cell.getAttribute('href')).toBe('/p/demo/checks/USR-001')
    await user.click(cell)
    expect(await screen.findByText('اكتب 3 أحرف')).toBeTruthy()
  })

  it('"add ticket" on a tickets tab starts on the tab kind with this section filled in', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/nodes/1', PAGES, { ...nodeRoutes(node) })
    await user.click(await screen.findByRole('tab', { name: /Enhancements/ }))
    await user.click(screen.getByRole('button', { name: /Add ticket/ }))
    const modal = within(screen.getByRole('dialog', { name: 'New ticket' }))
    expect(modal.getByRole('button', { name: /Enhancement/, pressed: true })).toBeTruthy()
    expect(selectButton(modal, 'Section').textContent).toContain('المستخدمون')
  })
})

describe('section page ticket filters', () => {
  const node: NodeStub = {
    id: 1, parent_id: null, title: 'المستخدمون', description: null, icon: null, code_prefix: 'USR',
    is_active: true, crumbs: [{ id: 1, title: 'المستخدمون' }], created: { at: '2026-10-06T10:00:00+00:00', by: 'المطوّر', agent: false },
    updated: null, counts: counts({ total: 0 }), children: [], prerequisites: [], next_untested_code: null, next_check_code: 'USR-001', checks: [],
    tickets: [
      row({ code: 'BUG-001', title: 'أمّ مغلقة', status: 'closed', close_reason: 'fixed' }),
      row({ id: 2, code: 'BUG-002', title: 'ابنة مفتوحة', parent_code: 'BUG-001', parent_kind: 'bug', depth: 1, priority: 'urgent' }),
      row({ id: 3, code: 'BUG-003', title: 'لاحقة', priority: 'later' }),
    ],
    ticket_counts: { bug: { open: 2, urgent: 1 }, enhancement: { open: 0, urgent: 0 }, feature: { open: 0, urgent: 0 } },
  }

  it('filters the open tickets locally and reads the closed tickets when All is picked', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/nodes/1', PAGES, { ...nodeRoutes(node) })
    await user.click(await screen.findByRole('tab', { name: /Bugs/ }))
    expect(screen.getByText('ابنة مفتوحة')).toBeTruthy()
    expect(screen.queryByText('أمّ مغلقة')).toBeNull()
    expect(within(screen.getByRole('button', { name: /^Open/ })).getByText('2')).toBeTruthy()
    // a ticket's line is one link to the ticket, with its priority and status
    expect(screen.getByText('ابنة مفتوحة').closest('a')!.getAttribute('href')).toBe('/p/demo/tickets/BUG-002')

    await pick(user, screen, 'Priority', 'Later')
    expect(screen.queryByText('ابنة مفتوحة')).toBeNull()
    expect(screen.getByText('لاحقة')).toBeTruthy()
    await pick(user, screen, 'Priority', 'All priorities')
      expect(opened.calls().filter((call) => call.includes('/nodes/'))).toHaveLength(1)
    await user.click(screen.getByRole('button', { name: /^All\s*\d/ }))
      expect(await screen.findByText('أمّ مغلقة')).toBeTruthy()
      expect(opened.calls().filter((call) => call.includes('/nodes/'))).toHaveLength(2)
      expect(opened.calls().at(-1)).toContain('/nodes/1/tickets/closed?kind=bug')
  })
})

describe('a note asks which kind of ticket it opens', () => {
  const saved: ResultSaved = { result: result({ result: 'note' }), ticket_changes: [{ code: 'ENH-001', change: 'opened' }], next_target: null }

  it('asks when the note opens a new ticket, blocks saving until answered, and sends the kind', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': checkDetail,
      'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': saved,
    })
    await user.click(await screen.findByRole('button', { name: /Fail/ }))
    expect(screen.queryByRole('group', { name: 'Ticket kind' })).toBeNull()  // a fail is always a bug
    await user.click(screen.getByRole('button', { name: /Note/ }))
    const kinds = within(screen.getByRole('group', { name: 'Ticket kind' }))
    expect((screen.getByRole('button', { name: /Save and exit/ }) as HTMLButtonElement).disabled).toBe(true)
    await user.click(kinds.getByRole('button', { name: /Enhancement/ }))
    // a note that opens a ticket names its severity, as a fail does
    expect((screen.getByRole('button', { name: /Save and exit/ }) as HTMLButtonElement).disabled).toBe(true)
    await user.click(screen.getByRole('button', { name: 'Major' }))
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    expect(await findToast(/^Saved USR-001/)).toContain('ENH-001')
    const put = opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0]
    expect(put.body).toMatchObject({ result: 'note', ticket_kind: 'enhancement', severity: 'major' })
  })

  it('does not ask when the check already has an open ticket (the note re-uses it)', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': {
        ...checkDetail,
        tickets: [brief({ code: 'BUG-004' })],
        new_ticket_at: [{ product_language_id: null, without_step: false, steps: [] }],
      },
    })
    await user.click(await screen.findByRole('button', { name: /Note/ }))
    expect(screen.queryByRole('group', { name: 'Ticket kind' })).toBeNull()
  })
})

describe('save and next', () => {
  const saved = (next: NextTarget | null): ResultSaved => ({ result: result(), ticket_changes: [], next_target: next })
  const same: NextTarget = { code: 'USR-002', node_id: 1, node_title: 'المستخدمون', same_node: true }
  const other: NextTarget = { code: 'USR-009', node_id: 2, node_title: 'حسابات اللوحة', same_node: false }

  it('names where it goes: the next check, another branch by name, or exit', async () => {
    for (const [target, name] of [[same, /Save and next · USR-002/], [other, /Save and go to the next branch: "حسابات اللوحة"/], [null, /Save and exit/]] as const) {
      openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': { ...checkDetail, next_target: target } })
      const button = await screen.findByRole('button', { name: name })
      // moving to another branch looks different from moving inside this one
      expect(button.className.includes('branch-next')).toBe(target === other)
      // its label is short (design-system.md § 5.1); the branch's name is in the button's name and its hint
      if (target === other) expect(button.textContent).toBe('Next branchEnter')  // the label, then its key
      cleanup()
      vi.unstubAllGlobals()
    }
  })

  it('goes to the destination the save itself returns, carrying the confirmation', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': byUrl<CheckDetail>({
        '/api/p/demo/checks/USR-001?scope=all': { ...checkDetail, next_target: same },
        '/api/p/demo/checks/USR-009?scope=all': { ...checkDetail, code: 'USR-009', next_target: null },
      }),
      'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': saved(other),
    })
    await user.click(await screen.findByRole('button', { name: /Pass/ }))
    await user.click(screen.getByRole('button', { name: /Save and next/ }))
    // now on USR-009; the save, the move and the next check's read can pass 1s under a full parallel run, on main too
    expect(await screen.findByRole('button', { name: /Save and exit/ }, { timeout: 5000 })).toBeTruthy()
    // the toast on the next check names the check that was saved and its result — it replaces the box at the top
    expect(await findToast(/^Saved USR-001 · Pass/)).toBeTruthy()
  })
})

describe('unclear: the check text was not enough to test', () => {
  it('asks what was unclear, drops severity, and sends the question', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': checkDetail,
      'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': {
        result: result({ result: 'unclear', note: 'أين الزر؟' }), ticket_changes: [], next_target: null,
      },
    })
    await user.click(await screen.findByRole('button', { name: /Unclear/ }))
    expect(screen.queryByRole('button', { name: 'Major' })).toBeNull()  // no severity for a question
    expect(screen.getByText(/What did you not understand\?/)).toBeTruthy()
    expect((screen.getByRole('button', { name: /Save and exit/ }) as HTMLButtonElement).disabled).toBe(true)
    await user.type(screen.getByRole('textbox', { name: 'Your note' }), 'أين الزر؟')
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await findToast(/^Saved USR-001 · Unclear/)
    const put = opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0]
    expect(put.body).toMatchObject({ result: 'unclear', note: 'أين الزر؟' })
    // the write names its round in its address
    expect(put.url.pathname).toContain(`/rounds/${boot.round_in_view!.id}/results/USR-001`)
  })

  it('tells the owner the text changed after their result', async () => {
    const recorded = result({ result: 'unclear', note: 'أين؟' })
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': { ...checkDetail, current: { ...checkDetail.current, version: 2 }, current_result: recorded },
    })
    expect((await screen.findByRole('note')).textContent).toContain('version 1 → 2')
  })
})

describe('a scenario is never better than its worst step', () => {
  const steps = [1, 2, 3].map((n) => ({ step_no: n, action: `خطوة ${n}`, expected: `متوقَّع ${n}` }))
  const scenario: CheckDetail = { ...checkDetail, check_kind: 'scenario', current: { ...checkDetail.current, steps } }
  const stepButtons = (n: number) => within(screen.getByRole('region', { name: `Step ${n}` }))

  it('lifts the overall result to the worst step and disables what is better', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': scenario })
    await screen.findByRole('region', { name: 'Step 1' })
    await user.click(stepButtons(1).getByRole('button', { name: 'Pass' }))
    await user.click(stepButtons(2).getByRole('button', { name: 'Fail' }))
    const overall = (name: RegExp) => screen.getAllByRole('button', { name }).at(-1) as HTMLButtonElement
    expect(overall(/Fail/).getAttribute('aria-pressed')).toBe('true')  // lifted to the failed step
    expect(overall(/Pass/).disabled).toBe(true)
    expect(overall(/Note/).disabled).toBe(true)
    expect(screen.getByRole('note', { name: 'Worst step' }).textContent).toContain('Step 2 · Fail')
  })

  it('needs every step for pass, and a reason when the overall is worse than all steps', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': scenario })
    await screen.findByRole('region', { name: 'Step 1' })
    await user.click(stepButtons(1).getByRole('button', { name: 'Pass' }))
    await user.click(stepButtons(2).getByRole('button', { name: 'Pass' }))
    const overall = (name: RegExp) => screen.getAllByRole('button', { name }).at(-1) as HTMLButtonElement
    expect(overall(/Pass/).disabled).toBe(true)  // step 3 not recorded yet
    await user.click(stepButtons(3).getByRole('button', { name: 'Pass' }))
    expect(overall(/Pass/).disabled).toBe(false)
    expect(overall(/Fail/).disabled).toBe(true)  // no step failed
    await user.click(overall(/Note/))
    expect(screen.getByText(/what did not happen at the end\?/)).toBeTruthy()
    expect((screen.getByRole('button', { name: /Save and exit/ }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('refuses pass and fail before any step is recorded, and fail until a step fails', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': scenario })
    await screen.findByRole('region', { name: 'Step 1' })
    const overall = (name: RegExp) => screen.getAllByRole('button', { name }).at(-1) as HTMLButtonElement
    expect(overall(/Pass/).disabled).toBe(true)
    expect(overall(/Fail/).disabled).toBe(true)
    expect(screen.getByRole('note', { name: 'Step rule' })).toBeTruthy()
    await user.click(stepButtons(1).getByRole('button', { name: 'Note' }))
    expect(overall(/Fail/).disabled).toBe(true)
    await user.click(stepButtons(2).getByRole('button', { name: 'Fail' }))
    expect(overall(/Fail/).disabled).toBe(false)
  })

  it('asks for the kind when a note lands on a step no open ticket covers', async () => {
    const open = brief({ code: 'ENH-001', kind: 'enhancement', step_no: 1 })
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': {
        ...scenario,
        tickets: [open],
        new_ticket_at: [{ product_language_id: null, without_step: true, steps: [2, 3] }],
      },
    })
    await screen.findByRole('region', { name: 'Step 1' })
    const kindQuestion = (n: number) => screen.queryByRole('group', { name: `The kind of the ticket step ${n} opens` })
    await user.click(stepButtons(1).getByRole('button', { name: 'Note' }))
    expect(kindQuestion(1)).toBeNull()  // ENH-001 already covers step 1 — and step 1 stays open for its note
    await user.click(stepButtons(2).getByRole('button', { name: 'Note' }))
    expect(kindQuestion(1)).toBeNull()
    expect(kindQuestion(2)).toBeTruthy()  // no open ticket covers step 2: its card asks the kind
  })

  it('asks each step that opens a ticket its severity, and a note its kind, and sends them', async () => {
    const saved: ResultSaved = { result: result({ result: 'fail', severity: 'major' }), ticket_changes: [], next_target: null }
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': { ...scenario, new_ticket_at: [{ product_language_id: null, without_step: true, steps: [2, 3] }] },
      'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': saved,
    })
    await screen.findByRole('region', { name: 'Step 1' })
    await user.click(stepButtons(1).getByRole('button', { name: 'Pass' }))
    await user.click(stepButtons(2).getByRole('button', { name: 'Fail' }))
    await user.click(stepButtons(3).getByRole('button', { name: 'Note' }))
    expect(stepButtons(2).getByRole('group', { name: 'The severity of the ticket step 2 opens' })).toBeTruthy()
    expect(stepButtons(2).queryByRole('group', { name: 'The kind of the ticket step 2 opens' })).toBeNull()  // a failed step is a bug
    expect(stepButtons(3).getByRole('group', { name: 'The kind of the ticket step 3 opens' })).toBeTruthy()
    expect(stepButtons(3).getByRole('group', { name: 'The severity of the ticket step 3 opens' })).toBeTruthy()
    const save = () => screen.getByRole('button', { name: /Save and exit/ }) as HTMLButtonElement
    await user.click(stepButtons(2).getByRole('button', { name: 'Major' }))
    expect(save().disabled).toBe(true)  // step 3 still lacks its kind and its severity
    await user.click(stepButtons(3).getByRole('button', { name: 'Minor' }))
    expect(save().disabled).toBe(true)
    await user.click(stepButtons(3).getByRole('button', { name: 'Enhancement' }))
    expect(save().disabled).toBe(false)
    await user.click(save())
    await findToast(/^Saved USR-001/)
    const put = opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0]
    const sent = put.body as Record<string, unknown>
    expect(sent.severity).toBeNull()  // the severities are the steps'
    expect(sent.steps).toEqual([
      { step_no: 1, result: 'pass', note: null, ticket_kind: null, severity: null, with_step: null },
      { step_no: 2, result: 'fail', note: null, ticket_kind: null, severity: 'major', with_step: null },
      { step_no: 3, result: 'note', note: null, ticket_kind: 'enhancement', severity: 'minor', with_step: null },
    ])
  })

  it('opens collapsed except the first step without a result', async () => {
    const recorded = result({ result: 'note', note: 'حُفظت', steps: [{ step_no: 1, result: 'pass', note: null }] })
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': { ...scenario, current_result: recorded } })
    await screen.findByRole('region', { name: 'Step 1' })
    const head = (n: number) => within(screen.getByRole('region', { name: `Step ${n}` })).getAllByRole('button')[0]
    expect(head(1).getAttribute('aria-expanded')).toBe('false')
    expect(head(2).getAttribute('aria-expanded')).toBe('true')
    expect(head(3).getAttribute('aria-expanded')).toBe('false')
    // the folded card's head row still names its step and its result; the result sits beside the fold button (design-system.md § 9.3)
    expect(head(1).parentElement!.textContent).toContain('خطوة 1')
    expect(head(1).parentElement!.textContent).toContain('Pass')
    expect(head(3).parentElement!.textContent).toContain('Not recorded')
    expect(screen.queryByText('متوقَّع 1')).toBeNull()
    expect(screen.getByText('متوقَّع 2')).toBeTruthy()
  })

  it('folds a step once it gets a result, opens the next, and a header click toggles it', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': scenario })
    await screen.findByRole('region', { name: 'Step 1' })
    const head = (n: number) => within(screen.getByRole('region', { name: `Step ${n}` })).getAllByRole('button')[0]
    await user.click(stepButtons(1).getByRole('button', { name: 'Pass' }))
    expect(head(1).getAttribute('aria-expanded')).toBe('false')
    expect(head(2).getAttribute('aria-expanded')).toBe('true')
    await user.click(head(1))
    expect(head(1).getAttribute('aria-expanded')).toBe('true')
    // changing a recorded result keeps the card open
    await user.click(stepButtons(1).getByRole('button', { name: 'Note' }))
    expect(head(1).getAttribute('aria-expanded')).toBe('true')
  })

  it('gives a step its own note once it has a result, keeps a non-pass step open for it, and sends it', async () => {
    const saved: ResultSaved = { result: result({ result: 'fail', severity: 'major' }), ticket_changes: [], next_target: null }
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': { ...scenario, new_ticket_at: [{ product_language_id: null, without_step: true, steps: [2, 3] }] },
      'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': saved,
    })
    await screen.findByRole('region', { name: 'Step 1' })
    const head = (n: number) => within(screen.getByRole('region', { name: `Step ${n}` })).getAllByRole('button')[0]
    expect(stepButtons(1).queryByRole('textbox')).toBeNull()  // no result yet: no note field
    await user.click(stepButtons(1).getByRole('button', { name: 'Pass' }))
    await user.click(stepButtons(2).getByRole('button', { name: 'Fail' }))
    expect(head(2).getAttribute('aria-expanded')).toBe('true')  // a failed step stays open for its note
    expect(head(3).getAttribute('aria-expanded')).toBe('true')  // and the next step still opens
    await user.type(stepButtons(2).getByRole('textbox', { name: /Step note/ }), '  the total does not change ')
    await user.click(stepButtons(2).getByRole('button', { name: 'Major' }))
    await user.click(head(2))
    expect(within(head(2)).getByText('This step has a note', { selector: '.sr-only' })).toBeTruthy()
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await findToast(/^Saved USR-001/)
    const put = opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0]
    expect((put.body as Record<string, unknown>).steps).toEqual([
      { step_no: 1, result: 'pass', note: null, ticket_kind: null, severity: null, with_step: null },
      { step_no: 2, result: 'fail', note: 'the total does not change', ticket_kind: null, severity: 'major', with_step: null },
    ])
  })

  it('shows a saved step note when no round is running', async () => {
    const recorded = result({ result: 'note', steps: [{ step_no: 1, result: 'note', note: 'slow to load' }] })
    const framed: Bootstrap = { ...boot, round_in_view: null }
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed, 'GET /api/p/{slug}/checks/{code}': { ...scenario, current_result: recorded } })
    await screen.findByRole('region', { name: 'Step 1' })
    await user.click(within(screen.getByRole('region', { name: 'Step 1' })).getAllByRole('button')[0])
    expect(stepButtons(1).getByText('slow to load')).toBeTruthy()
    expect(stepButtons(1).queryByRole('textbox')).toBeNull()
  })
})
