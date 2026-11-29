// reportHotSpots.test.tsx: hot spots (design-system.md § 9.4): a measure colours and sorts what was read with no read of its
// own, the Arabic names a section by its glossary word, and the panel opens the section picked.
import { cleanup, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { HotSpotsReport } from '../../../lib/types'
import { member, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { ReportHotSpotsPage } from './ReportHotSpotsPage'

/** A section with these measures; heat is the four added up, as the server sends it. */
const section = (id: number, title: string, tickets: number, failures: number, branch: string | null = null) => ({
  id, title, checks: 10, tickets, failures, swings: 0, outside: 0, heat: tickets + failures, branch,
})

/** Two sections: Users is hotter, Billing fails more. */
const REPORT: HotSpotsReport = {
  choices: { releases: [], environments: [] },
  sections: [section(2, 'Users', 6, 1), section(3, 'Billing', 0, 4, 'Invoices')],
}

/** Say where the router stands. */
function Where() {
  const { pathname } = useLocation()
  return <div data-testid="where">{pathname}</div>
}

/** Open the page with the stand-in answering the report. */
const renderPage = (routes: StubRoutes = {}) =>
  openAt('/p/demo/reports/hot-spots', { reportHotSpots: <ReportHotSpotsPage /> }, { 'GET /api/p/{slug}/reports/hot-spots': REPORT, ...routes }, <Where />)

/** Return the boxes' names, in order. */
const boxes = () => [...document.querySelectorAll('.report-box bdi')].map((b) => b.textContent)

/** Return how many reads of the report were sent. */
const reads = (opened: ReturnType<typeof renderPage>) => opened.sent('GET /api/p/{slug}/reports/hot-spots').length

afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear() })

describe('hot spots', () => {
  it('a measure button colours and sorts without a read', async () => {
    const fetch = renderPage()
    await screen.findByText('Sections map')
    expect(boxes()).toEqual(['Users', 'Billing'])
    const sent = reads(fetch)
    await userEvent.click(screen.getByRole('button', { name: /^Failures/ }))
    expect(boxes()).toEqual(['Billing', 'Users'])
    expect(screen.getByRole('button', { name: /^Failures/ }).getAttribute('aria-pressed')).toBe('true')
    const first = document.querySelector('.report-box') as HTMLElement
    expect(first.style.getPropertyValue('--heat')).toBe('60%')
    expect(reads(fetch)).toBe(sent)
  })

  it('says section and never the avoided word', async () => {
    localStorage.setItem('relayqa.lang', 'ar')
    renderPage({ 'GET /api/me': { ...member, lang: 'ar' } })
    await screen.findByText('خريطة الأبواب')
    await userEvent.click(screen.getByRole('button', { name: /Billing/ }))
    await screen.findByText('افتح الباب')
    expect(document.body.textContent).not.toContain('القسم')
  })

  it('opens the section picked', async () => {
    renderPage()
    await screen.findByText('Sections map')
    await userEvent.click(screen.getByRole('button', { name: /Billing/ }))
    expect(screen.getByText('Most failing branch: Invoices')).toBeTruthy()
    await userEvent.click(screen.getByRole('link', { name: 'Open the section' }))
    await waitFor(() => expect(screen.getByTestId('where').textContent).toBe('/p/demo/nodes/3'))
  })
})
