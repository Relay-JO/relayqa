// reportQuality.test.tsx: the project and its quality (design-system.md § 9.4): the sentence against the round before on
// the same environment, the tiles, every round's label printed, the filters kept in the address, the three
// lists bounded by the server, and the tab of the bar that opens it.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ReportsRedirect } from '../../../components/ReportsRedirect'
import type { QualityReport, QualityRound } from '../../../lib/types'
import { findToast } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { ReportQualityPage } from './ReportQualityPage'

/** A closed round of the report: on Production, in release 2.6, with a pass rate of 80, unless the test says otherwise. */
const round = (id: number, over: Partial<QualityRound> = {}): QualityRound => ({
  id, number: id, release: '2.6', environment: 'Production', build: null, passed: 8, failed: 2, noted: 0, blocked: 0,
  not_checked: 0, pass_rate: 80, opened_tickets: 1, regressions: 0, days: 2, ...over,
})

/** A report of rounds 16 to 18, with nothing found after a release. */
const report = (over: Partial<QualityReport> = {}): QualityReport => ({
  choices: { releases: [{ id: 3, name: '2.6' }, { id: 2, name: '2.5' }], environments: [{ id: 5, name: 'Production' }] },
  rounds: [round(16, { pass_rate: 70 }), round(17, { pass_rate: 75, regressions: 2 }), round(18, { regressions: 3 })],
  regressions: [], found_after_release: [], found_after_release_total: 0, found_after_release_approximate: 0, ...over,
})

/** Say where the router stands. */
function Where() {
  const { pathname, search } = useLocation()
  return <div data-testid="where">{pathname}{search}</div>
}

/** Open the page at `path` with the stand-in answering the report. */
function renderPage(answer: QualityReport, path = '/p/demo/reports/quality', file?: Response) {
  const [pathname, search = ''] = path.split('?')
  return openAt({ pathname, search: search && `?${search}` }, { reports: <ReportsRedirect />, reportQuality: <ReportQualityPage /> }, {
    'GET /api/p/{slug}/reports/quality': answer,
    ...(file && { 'GET /api/p/{slug}/reports/{report}/file': file }),
  }, <Where />)
}

/** Return the calls of the report's file sent so far. */
const fileCalls = (fetched: ReturnType<typeof renderPage>) =>
  fetched.sent('GET /api/p/{slug}/reports/{report}/file').map(({ url }) => url.pathname + url.search)

/** Catch what the page saves: the names of the files handed to the browser. */
function stubSave(): string[] {
  const saved: string[] = []
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:file'), revokeObjectURL: vi.fn() }))
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) { saved.push(this.download) })
  return saved
}

/** Return the URLs of the reads of the report sent so far. */
const reads = (fetched: ReturnType<typeof renderPage>) =>
  fetched.sent('GET /api/p/{slug}/reports/quality').map(({ url }) => url.pathname + url.search)

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks() })

describe('the project and its quality', () => {
  it('draws the sentence, the tiles and each round\'s labels', async () => {
    renderPage(report())
    expect((await screen.findByText(/^Pass rose to 80%/)).textContent).toBe('Pass rose to 80%; regressions in the last round: 3.')
    const tiles = document.querySelector('.report-tiles')!
    expect(within(tiles as HTMLElement).getByText('80%')).toBeTruthy()
    expect(within(tiles as HTMLElement).getByText('5 points higher')).toBeTruthy()
    expect(within(tiles as HTMLElement).getByText('It was 2')).toBeTruthy()
    const axis = [...document.querySelectorAll('.report-ax')].map((label) => [...label.children].map((line) => line.textContent))
    expect(axis[2]).toEqual(['Round 18', 'Production', 'Release 2.6'])
    expect(axis).toHaveLength(3)
  })

  it('the Excel button saves the file the server made, with the filters picked', async () => {
    const saved = stubSave()
    const fetched = renderPage(report(), '/p/demo/reports/quality?release=3&rounds=16', new Response('xlsx', {
      headers: { 'Content-Disposition': 'attachment; filename="demo-quality-2026-11-11.xlsx"' } }))
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Excel' }))
    await waitFor(() => expect(saved).toEqual(['demo-quality-2026-11-11.xlsx']))
    expect(fileCalls(fetched)).toEqual(['/api/p/demo/reports/quality/file?release_id=3&rounds=16'])
  })

  it('presses while the server makes the file send one request and save one file', async () => {
    // mutation: `disabled={busy}` removed from the button; it stays pressable while its file is on its way, and fails here
    const saved = stubSave()
    const fetched = renderPage(report(), '/p/demo/reports/quality', new Response('xlsx', {
      headers: { 'Content-Disposition': 'attachment; filename="demo-quality-2026-11-11.xlsx"' } }))
    let release = () => {}
    const held = new Promise<void>((done) => { release = done })
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (String(url).includes('/file')) await held  // the server is slow to make the file
      return fetched.fetch(url, init)
    }))
    const user = userEvent.setup()
    const button = await screen.findByRole('button', { name: 'Excel' })
    await user.click(button)
    await user.click(button)
    await user.click(button)
    expect(button).toHaveProperty('disabled', true)
    release()
    await waitFor(() => expect(saved).toEqual(['demo-quality-2026-11-11.xlsx']))
    expect(fileCalls(fetched)).toHaveLength(1)
    await waitFor(() => expect(button).toHaveProperty('disabled', false))
  })

  it('the Excel button waits while the report of a new filter is on its way, then gives that report', async () => {
    // mutation: in ReportsFrame, `disabled={busy || !file.ready}` back to `disabled={busy}`; the button stays pressable
    // while the report of 2.5 is on its way, and fails here
    const saved = stubSave()
    const fetched = renderPage(report(), '/p/demo/reports/quality', new Response('xlsx', {
      headers: { 'Content-Disposition': 'attachment; filename="demo-quality-2026-11-12.xlsx"' } }))
    let release = () => {}
    const held = new Promise<void>((done) => { release = done })
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (String(url).includes('/reports/quality?release_id=2')) await held  // the server is slow to read 2.5
      return fetched.fetch(url, init)
    }))
    const user = userEvent.setup()
    const button = await screen.findByRole('button', { name: 'Excel' })
    expect(button).toHaveProperty('disabled', false)
    await user.click(screen.getByRole('button', { name: /Release/ }))
    await user.click(await screen.findByRole('option', { name: '2.5' }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/reports/quality?release=2')
    expect(button).toHaveProperty('disabled', true)
    release()
    await waitFor(() => expect(button).toHaveProperty('disabled', false))
    await user.click(button)
    await waitFor(() => expect(saved).toEqual(['demo-quality-2026-11-12.xlsx']))
    expect(fileCalls(fetched)).toEqual(['/api/p/demo/reports/quality/file?release_id=2&rounds=8'])
  })

  it('the Excel button waits while the report of a new filter failed', async () => {
    // mutation: in useReport, `ready: data.asked === asked` → `ready: true`; the button gives the old report's file
    // under the error box, and fails here (and in the test above)
    const fetched = renderPage(report())
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => (String(url).includes('/reports/quality?release_id=2')
      ? new Response(JSON.stringify({ code: 'NOT_FOUND', message: 'Not found', params: {} }),
        { status: 404, headers: { 'Content-Type': 'application/json' } })
      : fetched.fetch(url, init))))
    const user = userEvent.setup()
    const button = await screen.findByRole('button', { name: 'Excel' })
    await user.click(screen.getByRole('button', { name: /Release/ }))
    await user.click(await screen.findByRole('option', { name: '2.5' }))
    await waitFor(() => expect(document.querySelector('.error-box')).not.toBeNull())
    expect(screen.getByText(/^Pass rose/)).toBeTruthy()  // the old report stays under the error box
    expect(button).toHaveProperty('disabled', true)
  })

  it('a refused file is said in a toast and never offered to save', async () => {
    // mutation: the button saves whatever comes back (no fetch, or no check of the answer); `saved` holds a file
    const saved = stubSave()
    renderPage(report(), '/p/demo/reports/quality', new Response(JSON.stringify({ code: 'NOT_FOUND', message: 'Not found', params: {} }),
      { status: 404, headers: { 'Content-Type': 'application/json' } }))
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Excel' }))
    await findToast(/^The file could not be made/)
    expect(saved).toEqual([])
  })

  it('no Excel button while the report has too little to say', async () => {
    renderPage(report({ rounds: [round(1), round(2)] }))
    await screen.findByText('2 rounds so far')
    expect(screen.queryByRole('button', { name: 'Excel' })).toBeNull()
  })

  it('tells too few rounds', async () => {
    renderPage(report({ rounds: [round(1), round(2)] }))
    expect(await screen.findByText('2 rounds so far')).toBeTruthy()
    expect(screen.getByText('The trend shows after 3 closed rounds.')).toBeTruthy()
    expect(document.querySelector('.report-tiles')).toBeNull()
  })

  it('a filter stays in the address and sends the read again', async () => {
    const fetched = renderPage(report())
    await screen.findByText(/^Pass rose/)
    expect(reads(fetched).at(-1)).toMatch(/rounds=8/)
    await userEvent.click(screen.getByRole('button', { name: /Release/ }))
    await userEvent.click(await screen.findByRole('option', { name: '2.5' }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/reports/quality?release=2')
    await vi.waitFor(() => expect(reads(fetched).at(-1)).toMatch(/release_id=2/))
    // the rounds' filter too; its default is no pick in the address
    await userEvent.click(screen.getByRole('button', { name: /Rounds/ }))
    await userEvent.click(await screen.findByRole('option', { name: 'Last 16 rounds' }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/reports/quality?release=2&rounds=16')
    await vi.waitFor(() => expect(reads(fetched).at(-1)).toMatch(/rounds=16/))
    await userEvent.click(screen.getByRole('button', { name: /Rounds/ }))
    await userEvent.click(await screen.findByRole('option', { name: 'Last 8 rounds' }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/reports/quality?release=2')
  })

  it('marks an approximate row', async () => {
    renderPage(report({
      found_after_release: [
        { code: 'BUG-007', kind: 'bug', title: 'Seen by a client', section: 'Sales', release: '2.6', days_after: 3, approximate: true },
        { code: 'BUG-006', kind: 'bug', title: 'Named its release', section: 'Sales', release: '2.6', days_after: 1, approximate: false },
      ],
      found_after_release_total: 2, found_after_release_approximate: 1,
    }))
    await userEvent.click(await screen.findByRole('tab', { name: /^Found after release/ }))
    const rows = within(screen.getByRole('tabpanel')).getAllByRole('row').slice(1)
    expect(rows.map((row) => row.querySelector('.report-tag')?.textContent ?? null)).toEqual(['Approximate', null])
    expect(within(rows[0]).getByText(/3 days after the release/)).toBeTruthy()
    expect(within(rows[1]).getByText(/1 day after the release/)).toBeTruthy()
    // the tile says how many of its count are approximate: 1 of 2. Mutation: draw the rows' tag
    // on the tile; this goes red
    expect(document.querySelector('.report-tiles .report-tag')?.textContent).toBe('1 approximate')
  })

  it('the bar names Reports, and it opens the quality', async () => {
    renderPage(report(), '/p/demo/reports')
    await screen.findByText(/^Pass rose/)
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/reports/quality')
    const tab = screen.getByRole('link', { name: /Reports/ })
    expect(tab.getAttribute('href')).toBe('/p/demo/reports/quality')
    expect(screen.getByRole('link', { name: 'The project and its quality' }).getAttribute('aria-current')).toBe('page')
  })

  it('says the first 50 of a longer list', async () => {
    const regressions = Array.from({ length: 50 }, (_, i) => ({
      code: `SAL-${String(i + 1).padStart(3, '0')}`, element: 'x', section: 'Sales', round_number: 18, environment: 'Production',
    }))
    renderPage(report({ rounds: [round(16), round(17), round(18, { regressions: 64 })], regressions }))
    await userEvent.click(await screen.findByRole('tab', { name: /^Regressions/ }))
    expect(screen.getByText('The first 50 of 64')).toBeTruthy()
    // the twin: a list the server did not cut says nothing
    await userEvent.click(screen.getByRole('tab', { name: /^Rounds/ }))
    expect(screen.queryByText(/^The first/)).toBeNull()
  })

  // Mutation: in `roundBefore`, take the round before whatever its environment; the sentence says "fell to 80%", against
  // Staging's 90%.
  it('compares the last round with the one before it on its environment', async () => {
    renderPage(report({ rounds: [round(1, { pass_rate: 70 }), round(2, { environment: 'Staging', pass_rate: 90 }), round(3)] }))
    expect(await screen.findByText(/^Pass rose to 80%/)).toBeTruthy()
  })

  it('draws no comparison with no round before it on its environment', async () => {
    renderPage(report({ rounds: [round(1, { environment: 'Staging', pass_rate: 90 }), round(2, { pass_rate: 70 }), round(3, { environment: 'Beta' })] }))
    expect(await screen.findByText(/^Nothing to compare with on this environment yet/)).toBeTruthy()
    expect(screen.queryByText(/^It was/)).toBeNull()
    expect(screen.queryByText(/points (higher|lower)/)).toBeNull()
  })
})
