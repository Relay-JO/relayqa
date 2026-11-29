// reportStability.test.tsx: the checks' stability (design-system.md § 9.4): a tile asks the server for its pattern and the
// first page, a page never splits a check's lines, the columns are named by position, and too few rounds say so.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { StabilityReport } from '../../../lib/types'
import { openAt } from '../../../test/openAt'
import { ReportStabilityPage } from './ReportStabilityPage'

/** A check with one strip an environment, each strip its 5 cells. */
const check = (code: string, pattern: StabilityReport['checks'][number]['pattern'], environments = ['Web']) => ({
  code, element: `Element ${code}`, pattern,
  strips: environments.map((environment) => ({ environment, cells: [null, 'pass', 'fail', 'pass', 'fail'] as ('pass' | 'fail' | null)[] })),
})

/** Each pattern at 0, the counts a report starts from. */
const NONE: StabilityReport['counts'] = {
  fix_did_not_hold: 0, broke_after_stable: 0, chronic_failure: 0, swing: 0, differs_by_environment: 0, conflict_in_round: 0,
  unclear_again: 0,
}

/** A report with 5 closed rounds over these checks, all of them on one page. */
const report = (checks: StabilityReport['checks'], over: Partial<StabilityReport> = {}): StabilityReport => ({
  choices: { releases: [], environments: [] }, enough: true, closed_rounds: 5, counts: NONE, total: checks.length, checks,
  upkeep: [], untaken: [], untaken_total: 0, ...over,
})

/** A stand-in for the server over these checks: it counts them, narrows them by the pattern asked and sends the page asked. */
const served = (checks: StabilityReport['checks']) => ({ url }: { url: URL }): StabilityReport => {
  const pattern = url.searchParams.get('pattern')
  const offset = Number(url.searchParams.get('offset') ?? 0)
  const limit = Number(url.searchParams.get('limit') ?? 10)
  const under = pattern ? checks.filter((c) => c.pattern === pattern) : checks
  const counts = { ...NONE }
  for (const c of checks) counts[c.pattern] = (counts[c.pattern] ?? 0) + 1
  return report(under.slice(offset, offset + limit), { counts, total: under.length })
}

/** Say where the router stands. */
function Where() {
  const { pathname, search } = useLocation()
  return <div data-testid="where">{pathname}{search}</div>
}

/** Open the page with the stand-in answering the report. */
function renderPage(answer: StabilityReport | ReturnType<typeof served>) {
  openAt('/p/demo/reports/stability', { reportStability: <ReportStabilityPage /> }, { 'GET /api/p/{slug}/reports/stability': answer }, <Where />)
}

/** Return the codes the matrix shows, in order. */
const codes = () => [...document.querySelectorAll('.report-matrix tbody .code')].map((link) => link.textContent)

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe("the checks' stability", () => {
  it('a tile asks the server for its pattern and the first page', async () => {
    const swings = Array.from({ length: 12 }, (_, i) => check(`USR-${String(i + 1).padStart(3, '0')}`, 'swing'))
    renderPage(served([check('USR-100', 'fix_did_not_hold'), ...swings]))
    await screen.findByText('Last 5 results per check and environment')
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }))
    await waitFor(() => expect(codes()).toEqual(['USR-010', 'USR-011', 'USR-012']))
    const tile = screen.getByRole('button', { name: /A fix that did not hold/ })
    expect(tile.textContent).toContain('1')
    await userEvent.click(tile)
    expect(tile.getAttribute('aria-pressed')).toBe('true')
    await waitFor(() => expect(codes()).toEqual(['USR-100']))
    expect(screen.getByTestId('where').textContent).toContain('pattern=fix_did_not_hold')
    await userEvent.click(tile)
    expect(tile.getAttribute('aria-pressed')).toBe('false')
    await waitFor(() => expect(codes()).toHaveLength(10))
    expect(codes()[0]).toBe('USR-100')
  })

  it('a page whose checks left the list goes to the last page there is', async () => {
    const checks = Array.from({ length: 12 }, (_, i) => check(`USR-${String(i + 1).padStart(3, '0')}`, 'swing'))
    renderPage(served(checks))
    await screen.findByText('Last 5 results per check and environment')
    checks.splice(5)  // 7 checks left the list after the pager was drawn
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }))
    await waitFor(() => expect(codes()).toEqual(['USR-001', 'USR-002', 'USR-003', 'USR-004', 'USR-005']))
  })

  it("one check's lines are never split by a page", async () => {
    // 11 checks of two environments each: the first page holds 10 checks, 20 lines
    const both = Array.from({ length: 11 }, (_, i) => check(`USR-${String(i + 1).padStart(3, '0')}`, 'swing', ['Web', 'Mobile']))
    renderPage(served(both))
    await screen.findByText('Last 5 results per check and environment')
    expect(codes()).toHaveLength(10)
    expect(document.querySelectorAll('.report-matrix tbody tr')).toHaveLength(20)
  })

  it('prints the columns by position, with no round number', async () => {
    renderPage(report([check('USR-001', 'swing')]))
    await screen.findByText('Last 5 results per check and environment')
    const heads = [...document.querySelectorAll('.report-matrix thead th')].map((th) => th.textContent)
    expect(heads).toEqual(['Check', 'Environment', '4 before', '3 before', '2 before', 'Before it', 'Latest', 'Pattern'])
    const row = document.querySelector('.report-matrix tbody tr') as HTMLElement
    within(row).getByText('Swing')
    expect(row.querySelectorAll('.report-cell')).toHaveLength(5)
  })

  it('a release with fewer than 5 rounds shows its patterns, with the count above them', async () => {
    openAt('/p/demo/reports/stability?release=2', { reportStability: <ReportStabilityPage /> }, {
      'GET /api/p/{slug}/reports/stability': report([check('USR-001', 'swing')], { enough: false, closed_rounds: 3 }),
    })
    await screen.findByText('Only 3 rounds in this release: the patterns read fewer than 5 rounds.')
    expect(codes()).toEqual(['USR-001'])
  })

  it('says nothing shows a pattern in place of an empty matrix', async () => {
    renderPage(report([]))
    await screen.findByText('Last 5 results per check and environment')
    expect(document.querySelector('.report-matrix')).toBeNull()
    expect(screen.getAllByText('None.').length).toBeGreaterThan(1)  // the matrix's card, beside the untaken one
  })

  it('tells too few rounds', async () => {
    renderPage(report([], { enough: false, closed_rounds: 2 }))
    await screen.findByText('2 rounds so far')
    screen.getByText('Stability shows after 5 rounds on an environment.')
    expect(document.querySelector('.report-matrix')).toBeNull()
  })
})
