// reportTeam.test.tsx: the team and My performance (design-system.md § 9.4): an owner sees The team and a member My
// performance, an agent's card follows its owner dashed, a person with no fixes shows no fix line, and cards past 12 page.
import { cleanup, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { ProjectCommand, TeamCard, TeamReport } from '../../../lib/types'
import { boot } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { ReportMyPerformancePage } from './ReportMyPerformancePage'
import { ReportTeamPage } from './ReportTeamPage'

/** A member's card with these numbers. */
const card = (id: number, name: string, over: Partial<TeamCard> = {}): TeamCard => ({
  id, name, kind: 'human', owner: null, roles: ['tester'], results: 3, opened: 1, retests: 0, fixes: 0,
  back_percent: null, first_time_right_percent: null, unclear_checks: 0, ...over,
})

/** The owner, their agent right after them, and a tester with no fixes. */
const TEAM: TeamReport = {
  cards: [
    card(1, 'Laith', { roles: ['owner', 'tester'], fixes: 2, back_percent: 50 }),
    card(2, 'Scout', { kind: 'agent', owner: 'Laith', roles: ['developer'], fixes: 4, first_time_right_percent: 75, back_percent: 25 }),
    card(3, 'Sara'),
  ],
}

/** Open a report's page for a person the frame allows these commands. */
function renderPage(path: string, allowed: ProjectCommand[], team: TeamReport = TEAM) {
  const frame = { ...boot, allowed_commands: allowed }
  return openAt(path, { reportTeam: <ReportTeamPage />, reportMyPerformance: <ReportMyPerformancePage /> }, {
    'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, 'GET /api/p/{slug}/reports/team': team,
    'GET /api/p/{slug}/reports/my-performance': {
      cards: team.cards.slice(0, 2),
      months: ['2026-08-01', '2026-09-01', '2026-10-01', '2026-11-01'].map((month) => ({ month, mine: 1, agents: 2 })),
    },
  })
}

/** Return the tabs' names. */
const tabs = () => [...document.querySelectorAll('.kind-tab')].map((tab) => tab.textContent)

/** Return the cards' names, in order. */
const names = () => [...document.querySelectorAll('.report-person h4')].map((h) => h.textContent?.trim())

afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear() })

describe('the team and My performance', () => {
  it('an owner sees The team and not My performance', async () => {
    // Proven by mutation: ReportsFrame without `hiddenWith` draws both tabs
    renderPage('/p/demo/reports/team', ['report_team', 'report_my_performance'])
    await screen.findByText('Sara')
    expect(tabs()).toContain('The team')
    expect(tabs()).not.toContain('My performance')
  })

  it('a member sees My performance and not The team', async () => {
    renderPage('/p/demo/reports/my-performance', ['report_my_performance'])
    await screen.findByText('Fixes each month')
    expect(tabs()).toContain('My performance')
    expect(tabs()).not.toContain('The team')
    expect(screen.getByText('Aug 2026')).toBeTruthy()
  })

  it("an agent's card follows its owner and is dashed", async () => {
    renderPage('/p/demo/reports/team', ['report_team', 'report_my_performance'])
    await screen.findByText('Sara')
    expect(names()).toEqual(['Laith', 'Scout', 'Sara'])
    const agent = document.querySelectorAll('.report-person')[1]
    expect(agent.classList.contains('agent')).toBe(true)
    expect(agent.textContent).toContain('Agent of Laith')
    expect(agent.textContent).toContain('Right the first time75%')
  })

  it('a person with no fixes shows no fix line', async () => {
    renderPage('/p/demo/reports/team', ['report_team', 'report_my_performance'])
    await screen.findByText('Sara')
    const [owner, , sara] = document.querySelectorAll('.report-person')
    expect(owner.textContent).toContain('Fixes2')
    expect(sara.textContent).not.toContain('Fixes')
  })

  it('cards past 12 are paged', async () => {
    const many = { cards: Array.from({ length: 14 }, (_, i) => card(i + 1, `Member ${i + 1}`)) }
    renderPage('/p/demo/reports/team', ['report_team', 'report_my_performance'], many)
    await screen.findByText('Member 1')
    expect(names()).toHaveLength(12)
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }))
    expect(names()).toEqual(['Member 13', 'Member 14'])
  })
})
