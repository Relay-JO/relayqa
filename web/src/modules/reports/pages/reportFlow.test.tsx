// reportFlow.test.tsx: the tickets' flow (design-system.md § 9.4): each week named by the date it starts, the came-back
// percent and its fraction, the line drawn while no ticket closed, and the period kept in the address.
import { cleanup, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { FlowReport } from '../../../lib/types'
import { openAt } from '../../../test/openAt'
import { ReportFlowPage } from './ReportFlowPage'

/** The Mondays of the 8 weeks, the last this week's. */
const MONDAYS = ['2026-10-05', '2026-10-12', '2026-10-19', '2026-10-26', '2026-11-02', '2026-11-09', '2026-11-16', '2026-11-23']

/** A report with a ticket closed: 9 of 64 fixes came back. */
const report = (over: Partial<FlowReport> = {}): FlowReport => ({
  choices: { releases: [{ id: 3, name: '2.6' }], environments: [{ id: 5, name: 'Production' }] },
  closed_count: 12, came_back: 9, judged: 64, came_back_percent: 14,
  weeks: MONDAYS.map((start, i) => ({ start, opened: i + 1, closed: i, came_back_percent: i === 3 ? null : 10 + i })),
  statuses: [{ status: 'new', open_now: 2, share_percent: 30 }, { status: 'awaiting_retest', open_now: 1, share_percent: 70 }],
  severities: [{ severity: 'major', median_days: 3.2, p90_days: 11 }],
  oldest: [{ code: 'BUG-004', kind: 'bug', title: 'Login fails', status: 'new', severity: 'major', age_days: 41 }],
  ...over,
})

/** Say where the router stands. */
function Where() {
  const { pathname, search } = useLocation()
  return <div data-testid="where">{pathname}{search}</div>
}

/** Open the page with the stand-in answering the report. */
const renderPage = (answer: FlowReport) =>
  openAt('/p/demo/reports/flow', { reportFlow: <ReportFlowPage /> }, { 'GET /api/p/{slug}/reports/flow': answer }, <Where />)

/** Return the addresses of the reads of the report sent so far. */
const reads = (opened: ReturnType<typeof renderPage>) =>
  opened.sent('GET /api/p/{slug}/reports/flow').map(({ url }) => url.pathname + url.search)

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe("the tickets' flow", () => {
  it("prints each week's date and This week", async () => {
    renderPage(report())
    await screen.findByText('Came back after a fix')
    const bars = [...document.querySelectorAll('.report-pairs .report-ax')].map((label) => label.textContent)
    expect(bars).toEqual(['5 Oct', '12 Oct', '19 Oct', '26 Oct', '2 Nov', '9 Nov', '16 Nov', 'This week'])
    const line = [...document.querySelectorAll('.report-xax small')].map((label) => label.textContent)
    expect(line).toEqual(bars)
  })

  // Each status is drawn in its lookup's tone, as everywhere else: awaiting retest is purple, not green.
  // Mutation: key the share bar's colours by status in ReportFlowPage again, awaiting retest green; the second part fails.
  it("draws each status of the share bar in the status lookup's tone", async () => {
    renderPage(report())
    await screen.findByText('Came back after a fix')
    const parts = [...document.querySelectorAll('.report-share span')].map((part) => (part as HTMLElement).style.getPropertyValue('--part'))
    expect(parts).toEqual(['var(--text-muted)', 'var(--purple)'])
  })

  it('draws the came-back percent and its fraction', async () => {
    renderPage(report())
    expect(await screen.findByText('14%')).toBeTruthy()
    expect(screen.getByText('9 of 64')).toBeTruthy()
    // a week with no verdict has no point: 7 points for 8 weeks
    expect(document.querySelectorAll('.report-line circle')).toHaveLength(7)
  })

  it('tells when no ticket closed', async () => {
    renderPage(report({ closed_count: 0 }))
    expect(await screen.findByText('No ticket closed in this period')).toBeTruthy()
    expect(screen.getByText('The durations show after the first close.')).toBeTruthy()
    expect(document.querySelector('.report-grid')).toBeNull()
  })

  it('a period stays in the address and is sent', async () => {
    const fetched = renderPage(report())
    await screen.findByText('Came back after a fix')
    expect(reads(fetched).at(-1)).toMatch(/days=90/)
    await userEvent.click(screen.getByRole('button', { name: /Period/ }))
    await userEvent.click(await screen.findByRole('option', { name: 'Last 30 days' }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/reports/flow?days=30')
    await vi.waitFor(() => expect(reads(fetched).at(-1)).toMatch(/days=30/))
    // the default is no pick in the address
    await userEvent.click(screen.getByRole('button', { name: /Period/ }))
    await userEvent.click(await screen.findByRole('option', { name: 'Last 90 days' }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/reports/flow')
  })
})
