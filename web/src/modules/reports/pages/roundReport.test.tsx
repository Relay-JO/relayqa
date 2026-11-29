// roundReport.test.tsx: the round report page, as design-system.md § 9.4 draws it: what a round
// checked, failed and blocked (one row per product language, each with who recorded it), the tickets it opened, what was
// fixed and what regressed against the round before it, the partial checks, and who recorded how many. The rounds table
// links each round to its report. A page of the full width with the way back to where it was opened from.
import { cleanup, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { ReportRow, Round, RoundReport } from '../../../lib/types'
import { boot, brief, counts } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { RoundReportPage } from './RoundReportPage'

/** A round as the list reads it: closed, over the whole tree, unless the test says otherwise. */
const round = (id: number, over: Partial<Round> = {}): Round => ({
  ...boot.round_in_view!, id, number: id, title: `Round ${id}`, status: 'closed', build: '2.4.0-rc2',
  closed_at: '2026-10-12T16:00:00+00:00', counts: counts({ total: 24, tested: 7, failed: 3, noted: 1, blocked: 1 }), ...over,
})

/** A failed check in the report: SAL-012, recorded by Sara, in no product language, unless the test says otherwise. */
const row = (over: Partial<ReportRow> = {}): ReportRow => ({
  code: 'SAL-012', element: 'Cancel a card payment', result: 'fail', severity: null, note: null, blocked_by: null,
  block_lifted: false, product_language: null, tested: { at: '2026-10-12T13:57:00+00:00', by: 'Sara', agent: false }, tickets: [], ...over,
})

/** A report with nothing in it: round 2 with no round before it. */
const EMPTY: RoundReport = {
  round: round(2), previous: null, failed: [], blocked: [], opened_tickets: [], fixed: [], regressions: [], partial: [],
  languages_left: {}, testers: [],
}

/** Say where the router stands: the page a way back leads to. */
function Where({ name }: { name: string }) {
  const { pathname, search } = useLocation()
  return <div>{name}: {pathname}{search}</div>
}

/** Open the report of round 2 (or the page at `path`, with the router's state) with the stand-in answering it. */
function renderReport(report: RoundReport, path = '/p/demo/rounds/2/report', state?: unknown) {
  const [pathname, search = ''] = path.split('?')
  return openAt({ pathname, search: search && `?${search}`, state },
    { roundReport: <RoundReportPage />, releases: <Where name="releases" />, tickets: <Where name="tickets" /> },
    { 'GET /api/p/{slug}/rounds/{round_id}/report': report })
}

/** Open the report's tab whose name starts with this text, and return its list. */
const tabOf = async (name: string) => {
  await userEvent.click(await screen.findByRole('tab', { name: new RegExp(`^${name}`) }))
  return screen.getByRole('tabpanel')
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('the round report page', () => {
  it('the report shows the failed and blocked checks with who recorded them', async () => {
    renderReport({
      ...EMPTY,
      failed: [row({ severity: 'major', note: 'The card stays charged', tickets: [brief({ code: 'BUG-003', title: 'Charged twice' })] })],
      blocked: [
        row({ code: 'SAL-010', element: 'Pay with a gift voucher', result: 'blocked', note: 'No vouchers in the test data' }),
        row({ code: 'SAL-013', element: 'Tax in the summary', result: 'blocked', blocked_by: 'BUG-001', block_lifted: true,
          tested: { at: '2026-10-12T12:00:00+00:00', by: 'Omar', agent: false } }),
      ],
      opened_tickets: [brief({ code: 'BUG-003', title: 'Charged twice' })],
      testers: [{ name: 'Sara', results: 5, agent: false, owner: null }, { name: 'Omar', results: 2, agent: false, owner: null }],
    })
    expect(await screen.findByRole('heading', { name: 'Report of round 2' })).toBeTruthy()

    const failed = await tabOf('Failed')
    // the check links to its page; the row names who recorded it and the note it carries
    expect(within(failed).getByRole('link', { name: 'SAL-012' }).getAttribute('href')).toBe('/p/demo/checks/SAL-012')
    expect(within(failed).getByText('The card stays charged')).toBeTruthy()
    expect(within(failed).getByText('Sara')).toBeTruthy()
    expect(within(failed).getByRole('link', { name: /BUG-003/ })).toBeTruthy()

    const blocked = await tabOf('Blocked')
    expect(within(blocked).getByText('No vouchers in the test data')).toBeTruthy()
    // a lifted block is marked, and says what closed
    const lifted = within(blocked).getByText('Tax in the summary').closest('tr') as HTMLElement
    expect(within(lifted).getByText('Block lifted')).toBeTruthy()
    expect(within(lifted).getByText('BUG-001 closed; waits for a result again')).toBeTruthy()
    expect(within(lifted).getByText('Omar')).toBeTruthy()

    // who recorded how many
    const who = await tabOf('Who recorded')
    expect(within(who.querySelectorAll('tbody tr')[0] as HTMLElement).getByText('5')).toBeTruthy()
  })

  it("an agent's result carries the robot, and the agent sits under its owner in who recorded", async () => {
    const bot = "Claude (Ahmad's agent)"
    renderReport({
      ...EMPTY,
      failed: [row(), row({ code: 'SAL-013', tested: { at: '2026-10-12T14:00:00+00:00', by: bot, agent: true } })],
      testers: [{ name: 'Sara', results: 1, agent: false, owner: null }, { name: 'Ahmad', results: 0, agent: false, owner: null },
        { name: bot, results: 1, agent: true, owner: 'Ahmad' }],
    })
    const failed = await tabOf('Failed')
    const [human, agent] = Array.from(failed.querySelectorAll('tbody tr')) as HTMLElement[]
    expect(within(agent).getByText(bot).closest('.who')?.querySelector('.ti-robot')).toBeTruthy()
    expect(human.querySelector('.ti-robot')).toBeNull()  // the twin: a user's cell is as before

    const who = await tabOf('Who recorded')
    const rows = Array.from(who.querySelectorAll('tbody tr')) as HTMLElement[]
    expect(rows.map((r) => r.textContent)).toEqual(['Sara1', 'Ahmad0', `${bot}1`])
    expect(rows[2].querySelector('.sections-place .ti-corner-down-left')).toBeTruthy()
    expect(rows[1].querySelector('.sections-place')).toBeNull()
  })

  it('the line under the title names the round, its release, its build and its dates', async () => {
    renderReport({
      ...EMPTY, round: round(2, { name: 'Receipt hotfix', title: 'Receipt hotfix · Windows 11', release: { id: 1, name: '2.4' } }),
    })
    await screen.findByRole('heading', { name: 'Report of round 2' })
    // each part stands in its own isolate, so a name of the other language keeps its place in the line
    const parts = Array.from(document.querySelectorAll('.sub bdi')).map((part) => part.textContent)
    expect(parts).toEqual(['Receipt hotfix', 'Windows 11', 'build \u20662.4.0-rc2\u2069', 'Release 2.4', 'Started 6 Oct 2026 · closed 12 Oct 2026'])
  })

  it('the blocked card counts what blocks and says how many blocks lifted besides', async () => {
    renderReport({
      ...EMPTY, round: round(2, { counts: counts({ total: 24, tested: 7, failed: 3, noted: 1, blocked: 1 }) }),
      blocked: [row({ code: 'SAL-010', result: 'blocked' }), row({ code: 'SAL-013', result: 'blocked', blocked_by: 'BUG-001', block_lifted: true })],
    })
    const card = (await screen.findByText('1 lifted')).closest('.report-tile') as HTMLElement
    expect(within(card).getByText('1')).toBeTruthy()
  })

  it('the report shows fixed and regressions against the round before', async () => {
    renderReport({
      ...EMPTY,
      previous: { id: 1, number: 1, title: 'Round 1', build: '2.3', environment: null },
      fixed: [{ code: 'SAL-016', element: 'Print the receipt', result_a: 'fail', result_b: 'pass', change: 'fixed', ticket: null }],
      regressions: [{ code: 'CUS-001', element: 'Search by phone', result_a: 'pass', result_b: 'fail', change: 'regression', ticket: brief({ code: 'BUG-007' }) }],
    })
    const card = await tabOf('Fixed and regressions')
    expect(within(card).getByText('Against round 1')).toBeTruthy()
    const fixed = within(card).getByRole('link', { name: 'SAL-016' }).closest('tr') as HTMLElement
    expect(within(fixed).getByText('Fixed')).toBeTruthy()
    const regression = within(card).getByRole('link', { name: 'CUS-001' }).closest('tr') as HTMLElement
    expect(within(regression).getByText('Regression — it used to work')).toBeTruthy()
    // the regression's ticket stands on its row
    expect(within(regression).getByRole('link', { name: /BUG-007/ })).toBeTruthy()
    expect(within(card).queryByText(/Nothing to compare/)).toBeNull()
  })

  it('a first round\'s report says there is nothing to compare', async () => {
    renderReport(EMPTY)
    const panel = await tabOf('Fixed and regressions')
    expect(within(panel).getByText('Nothing to compare: no round before this one checked the same environment.')).toBeTruthy()
  })

  it('a check failed in two product languages is two rows, each naming its language', async () => {
    renderReport({
      ...EMPTY,
      failed: [row({ product_language: 'العربية' }), row({ product_language: 'English' })],
      partial: [{ code: 'SAL-007', element: 'Split the payment', steps_total: 5, steps_recorded: 3 }, { code: 'SHT-001', element: 'Close a shift', steps_total: 1, steps_recorded: 1 }],
      languages_left: { 'SHT-001': ['English', 'Français'] },
    })
    const failed = await tabOf('Failed')
    await within(failed).findAllByRole('link', { name: 'SAL-012' })
    const rows = Array.from(failed.querySelectorAll('tbody tr'))
    expect(rows).toHaveLength(2)
    expect(within(rows[0] as HTMLElement).getByText('العربية')).toBeTruthy()
    expect(within(rows[1] as HTMLElement).getByText('English')).toBeTruthy()

    // a partial check says how far its steps got, or the languages it still waits for
    const partial = await tabOf('Partial')
    expect(within(partial).getByText('3 of 5 steps')).toBeTruthy()
    expect(within(partial).getByText('English, Français left')).toBeTruthy()
    expect(within(partial).queryByText('1 of 1 steps')).toBeNull()
  })

  it('a project with no product language draws no language column', async () => {
    renderReport({ ...EMPTY, failed: [row()] })
    const failed = await tabOf('Failed')
    await within(failed).findByRole('link', { name: 'SAL-012' })
    expect(within(failed).queryByText('Language')).toBeNull()
  })
})

describe("the report's tabs", () => {
  it('the parts are six tabs with their counts, and the report opens on Failed', async () => {
    renderReport({
      ...EMPTY,
      failed: [row(), row({ code: 'SAL-013' })],
      blocked: [row({ code: 'SAL-010', result: 'blocked' })],
    })
    await screen.findByRole('heading', { name: 'Report of round 2' })
    const tabs = screen.getAllByRole('tab')
    expect(tabs.map((tab) => tab.textContent)).toEqual(['Failed2', 'Blocked1', 'Other tickets0', 'Fixed and regressions0', 'Partial0', 'Who recorded0'])
    expect(tabs[0].getAttribute('aria-selected')).toBe('true')
    const panel = screen.getByRole('tabpanel')
    expect(within(panel).getByRole('link', { name: 'SAL-012' })).toBeTruthy()
    expect(within(panel).queryByRole('link', { name: 'SAL-010' })).toBeNull()
  })

  it('the tab stands in the address', async () => {
    renderReport({ ...EMPTY, failed: [row()], blocked: [row({ code: 'SAL-010', result: 'blocked' })] }, '/p/demo/rounds/2/report?tab=blocked')
    const panel = await screen.findByRole('tabpanel')
    expect(screen.getByRole('tab', { name: /^Blocked/ }).getAttribute('aria-selected')).toBe('true')
    expect(within(panel).getByRole('link', { name: 'SAL-010' })).toBeTruthy()
  })

  it('a failed line holds its note under the element, and its tickets side by side', async () => {
    renderReport({
      ...EMPTY,
      failed: [row({ note: 'The card stays charged', tickets: [brief({ code: 'BUG-003' }), brief({ code: 'BUG-006' })] })],
    })
    const panel = await tabOf('Failed')
    const line = within(panel).getByText('Cancel a card payment').closest('td') as HTMLElement
    const note = within(line).getByText('The card stays charged').closest('.report-note') as HTMLElement
    expect(note).toBeTruthy()
    // the block follows the tool's language (no `dir` of its own), so a note typed in the other language aligns with the element
    expect(note.hasAttribute('dir')).toBe(false)
    // the two tickets stand in one cell, each in a span: a div would stack them
    const cell = within(panel).getByRole('link', { name: /BUG-003/ }).closest('td') as HTMLElement
    expect(within(cell).getByRole('link', { name: /BUG-006/ })).toBeTruthy()
    expect(cell.querySelector(':scope > div')).toBeNull()
  })

  it('a long list is paged', async () => {
    const user = userEvent.setup()
    renderReport({ ...EMPTY, failed: Array.from({ length: 11 }, (_, i) => row({ code: `SAL-${100 + i}` })), blocked: [row({ code: 'SAL-010', result: 'blocked' })] })
    let panel = await tabOf('Failed')
    expect(panel.querySelectorAll('tbody tr')).toHaveLength(10)
    expect(screen.getByText('1–10 of 11')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    panel = screen.getByRole('tabpanel')
    expect(panel.querySelectorAll('tbody tr')).toHaveLength(1)
    expect(within(panel).getByRole('link', { name: 'SAL-110' })).toBeTruthy()
    // a tab chosen starts at its first page
    await tabOf('Blocked')
    panel = await tabOf('Failed')
    expect(within(panel).getByRole('link', { name: 'SAL-100' })).toBeTruthy()
    expect(screen.getByText('1–10 of 11')).toBeTruthy()
  })

  it('a tab chosen keeps the way back', async () => {
    const user = userEvent.setup()
    const from = [{ to: '/p/demo/tickets?kind=bug', label: 'Tickets', icon: 'ti-list-check', scroll: 0 }]
    renderReport(EMPTY, '/p/demo/rounds/2/report', { from })
    await user.click(await screen.findByRole('tab', { name: /^Blocked/ }))
    expect(screen.getByRole('button', { name: 'Back to Tickets' })).toBeTruthy()
  })

  it('the blocked reason stands under the element, its ticket in its own column', async () => {
    renderReport({
      ...EMPTY,
      blocked: [
        row({ code: 'SAL-010', element: 'Pay with a gift voucher', result: 'blocked', blocked_by: 'BUG-001' }),
        row({ code: 'SAL-011', element: 'Pay by transfer', result: 'blocked', note: 'No bank in the test data' }),
      ],
    })
    const panel = await tabOf('Blocked')
    const first = within(panel).getByText('Pay with a gift voucher').closest('tr') as HTMLElement
    expect(within(first).getByRole('link', { name: 'BUG-001' }).closest('td')!.getAttribute('data-column')).toBe('Ticket')
    const second = within(panel).getByText('Pay by transfer').closest('td') as HTMLElement
    expect(within(second).getByText('No bank in the test data')).toBeTruthy()
  })
})

describe('a text typed in either language', () => {
  it('a check name that mixes the two languages stands in its own isolate', async () => {
    renderReport({ ...EMPTY, failed: [row({ element: 'زر Save لا يحفظ الاسم' })] })
    const failed = await tabOf('Failed')
    await within(failed).findByRole('link', { name: 'SAL-012' })
    expect(failed.querySelector('bdi')!.textContent).toBe('زر Save لا يحفظ الاسم')
  })
})

describe('a page of the full width', () => {
  it('fills the width and goes back where it was opened from', async () => {
    const user = userEvent.setup()
    const from = [{ to: '/p/demo/tickets?kind=bug', label: 'Tickets', icon: 'ti-list-check', scroll: 0 }]
    renderReport(EMPTY, '/p/demo/rounds/2/report', { from })
    await screen.findByRole('heading', { name: 'Report of round 2' })
    expect(document.querySelector('.shell-page')!.classList.contains('full')).toBe(true)
    // "Compare" opens the comparison with this round as the later one
    expect(screen.getByRole('link', { name: 'Compare' }).getAttribute('href')).toBe('/p/demo/rounds/compare?b=2')
    // the button names the place it was opened from
    await user.click(screen.getByRole('button', { name: 'Back to Tickets' }))
    expect(await screen.findByText('tickets: /p/demo/tickets?kind=bug')).toBeTruthy()
  })

  it('goes back on Esc, with no way back to the round card on the releases page', async () => {
    const user = userEvent.setup()
    renderReport(EMPTY)
    await screen.findByRole('heading', { name: 'Report of round 2' })
    expect(screen.getByRole('button', { name: 'Back to Releases' })).toBeTruthy()
    await user.keyboard('{Escape}')
    expect(await screen.findByText('releases: /p/demo/releases?card=rnd%3A2')).toBeTruthy()
  })

  it('shows each ticket once, on its row', async () => {
    renderReport({
      ...EMPTY,
      previous: { id: 1, number: 1, title: 'Round 1', build: null, environment: null },
      failed: [row({ tickets: [brief({ code: 'BUG-003', title: 'Charged twice' })] })],
      regressions: [{ code: 'CUS-001', element: 'Search by phone', result_a: 'pass', result_b: 'fail', change: 'regression', ticket: brief({ code: 'BUG-005', title: 'No search' }) }],
      opened_tickets: [
        brief({ code: 'BUG-003', title: 'Charged twice' }), brief({ code: 'BUG-004', title: 'Typo on the receipt' }), brief({ code: 'BUG-005', title: 'No search' }),
      ],
    })
    await screen.findByRole('heading', { name: 'Report of round 2' })
    // the two a row shows stand on their rows alone; the third stands in the list of the tickets no row shows
    expect(within(await tabOf('Failed')).getAllByText('BUG-003')).toHaveLength(1)
    expect(within(await tabOf('Fixed and regressions')).getAllByText('BUG-005')).toHaveLength(1)
    const rest = await tabOf('Other tickets')
    expect(within(rest).getByText('BUG-004')).toBeTruthy()
    expect(within(rest).queryByText('BUG-003')).toBeNull()
    expect(within(rest).queryByText('BUG-005')).toBeNull()
    expect(within(rest).getByText('Tickets opened that no row above shows')).toBeTruthy()
  })
})

describe('the way into the report', () => {
  it('the menu of the round tab links to the report of the round in view', async () => {
    const user = userEvent.setup()
    renderReport(EMPTY)
    await user.click(await screen.findByRole('button', { name: 'Your rounds: switch or start one' }))
    const link = await screen.findByRole('menuitem', { name: 'Report of round 1' })
    expect(link.getAttribute('href')).toBe('/p/demo/rounds/1/report')
  })
})
