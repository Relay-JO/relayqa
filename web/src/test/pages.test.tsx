// pages.test.tsx: saving a result sends what the owner chose and shows its effect on the tickets, the ticket buttons come
// from allowed_actions and not from UI logic, and every page draws with two calls only (the frame + the page).
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { CheckVersion } from '../lib/types'
import { checkDetail, findToast, ticketDetail, result } from './fixtures'
import { openAt } from './openAt'
import type { TestPages } from './testRoutes'
import { CheckPage } from '../modules/checks/pages/CheckPage'
import { TicketPage } from '../modules/tickets/pages/TicketPage'

/** The pages this file opens. */
const PAGES: TestPages = {
  check: <CheckPage />, ticket: <TicketPage />, node: <div>section page</div>, round: <div>round page</div>,
}

afterEach(() => vi.unstubAllGlobals())

describe('CheckPage', () => {
  it('draws with one bootstrap call and one check call', async () => {
    const opened = openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': checkDetail })
    await screen.findByText('اكتب 3 أحرف')
    expect(opened.sent('GET /api/p/{slug}/bootstrap')).toHaveLength(1)
    expect(opened.sent('GET /api/p/{slug}/counts')).toHaveLength(1)
    expect(opened.calls()).toEqual(['GET /api/p/demo/checks/USR-001?scope=all'])
  })

  it('saves the chosen result, severity and note and shows the ticket it opened', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': checkDetail,
      'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': {
        result: result({ result: 'fail', severity: 'major', note: 'حُفظت' }),
        ticket_changes: [{ code: 'BUG-001', change: 'opened' }], next_target: null,
      },
    })
    await user.click(await screen.findByRole('button', { name: /Fail/ }))
    await user.click(screen.getByRole('button', { name: 'Major' }))
    await user.type(screen.getByRole('textbox', { name: 'Your note' }), 'حُفظت')
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    // back where the check was opened from (the round, with no earlier screen), with the save confirmed in a toast
    await screen.findByText('round page')
    // the check is not read again before the page is left: the save, then the frame
    expect(opened.calls().filter((c) => c.endsWith('/checks/USR-001?scope=all'))).toEqual(['GET /api/p/demo/checks/USR-001?scope=all'])
    expect(opened.sent('GET /api/p/{slug}/bootstrap').length).toBeGreaterThan(0)
    expect(await findToast(/^Saved USR-001 · Fail/)).toContain('opened BUG-001')
    const put = opened.fetch.mock.calls.find(([url, init]) => init?.method === 'PUT' && url.includes('/results/'))!
    expect(JSON.parse(put[1]!.body as string)).toMatchObject({ result: 'fail', severity: 'major', note: 'حُفظت' })
    expect(put[1]!.credentials).toBe('same-origin')  // the session's cookie carries the person
  })

  it('draws the result form for a person who may record', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': checkDetail })
    expect(await screen.findByRole('button', { name: /Fail/ })).toBeTruthy()
    expect(screen.getByRole('button', { name: /Save and exit/ })).toBeTruthy()
    expect(screen.queryByText(/Only a tester records a result/)).toBeNull()
  })

  it('draws no result form for a person who may not, and says why', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': { ...checkDetail, allowed_actions: [] } })
    expect(await screen.findByText(/Only a tester records a result/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Fail/ })).toBeNull()
    expect(screen.queryByRole('button', { name: /Save and exit/ })).toBeNull()
    expect(screen.queryByRole('textbox', { name: 'Your note' })).toBeNull()
    // the page stays readable: the check's text, and its edit in the "⋯" menu, are still there
    expect(screen.getByText('اكتب 3 أحرف')).toBeTruthy()
    await userEvent.setup().click(screen.getByRole('button', { name: 'More' }))
    expect(screen.getByRole('menuitem', { name: /Edit/ })).toBeTruthy()
    // 08f: disabling is the library's alone
    expect(screen.queryByRole('menuitem', { name: /Disable|Enable/ })).toBeNull()
  })

  it('draws no step buttons of a scenario for a person who may not record', async () => {
    const steps = [{ step_no: 1, action: 'افتح', expected: 'تفتح' }, { step_no: 2, action: 'اضغط', expected: 'تعمل' }]
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/checks/{code}': { ...checkDetail, allowed_actions: [], check_kind: 'scenario', current: { ...checkDetail.current, steps } },
    })
    await screen.findAllByText('افتح')  // the first step is open (its text shows in the steps and in the open card)
    expect(screen.queryByRole('button', { name: 'Pass' })).toBeNull()
  })
})

describe('CheckPage text versions', () => {
  it('shows each version folded, unfolding with a click on its row', async () => {
    const older = { ...checkDetail.current, version: 1, steps: [{ step_no: 1, action: 'اكتب حرفين', expected: 'رفض' }] }
    const newer = { ...checkDetail.current, version: 2 }
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': { ...checkDetail, current: newer, versions: [older, newer] } })
    const head = await screen.findByRole('button', { name: /Version 2/ })
    expect(head.getAttribute('aria-expanded')).toBe('false')
    expect(head.closest('.ev')!.textContent).toContain('اكتب 3 أحرف')  // the folded line still names the change
    await user.click(head.closest('.ev')!.querySelector('.body')!)  // the whole row is the target, not only the head
    expect(head.getAttribute('aria-expanded')).toBe('true')
  })
  it('names the reason for the change in the head of its version', async () => {
    const older = { ...checkDetail.current, version: 1, steps: [{ step_no: 1, action: 'اكتب حرفين', expected: 'رفض' }] }
    const newer: CheckVersion = { ...checkDetail.current, version: 2, change_reason: 'wrong_steps', change_note: 'الحد صار 3' }
    openAt('/p/demo/checks/USR-001', PAGES, { 'GET /api/p/{slug}/checks/{code}': { ...checkDetail, current: newer, versions: [older, newer] } })
    const head = await screen.findByRole('button', { name: /Version 2/ })
    expect(head.textContent).toContain('Why: Wrong steps · الحد صار 3')
    expect(screen.getByRole('button', { name: /Version 1/ }).textContent).not.toContain('Why:')
  })
})

describe('TicketPage', () => {
  it('shows only the owner actions the server allows', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, { 'GET /api/p/{slug}/tickets/{code}': ticketDetail })
    expect(await screen.findByRole('button', { name: /Send reply/ })).toBeTruthy()
    expect(screen.getByRole('button', { name: /^Close$/ })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Reopen$/ })).toBeNull()
  })

  it('hides close when the server does not allow it', async () => {
    openAt('/p/demo/tickets/BUG-001', PAGES, {
      'GET /api/p/{slug}/tickets/{code}': { ...ticketDetail, allowed_actions: ['comment'] },
    })
    await screen.findByRole('button', { name: /Send reply/ })
    expect(screen.queryByRole('button', { name: /^Close$/ })).toBeNull()
  })
})
