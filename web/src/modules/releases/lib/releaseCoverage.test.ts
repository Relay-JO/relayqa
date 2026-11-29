// @vitest-environment node
// releaseCoverage.test.ts: a release's coverage on its card: sums of what the server sends, no rule of its own.
import { describe, expect, it } from 'vitest'

import { boot, brief, counts } from '../../../test/fixtures'
import type { ReleasePage, Round } from '../../../lib/types'
import { coverageOf } from './releaseCoverage'

const round = (failed: number): Round => ({ ...boot.round_in_view!, counts: counts({ total: 10, tested: 5, failed }) })

/** A release's page with the environments and tickets given, nothing else. */
const page = (over: Partial<ReleasePage>): ReleasePage => ({
  release: { id: 1, name: '2.4', status: 'open', target_date: null, released_at: null, released_by: null, created: { at: '2026-10-12T10:00:00+00:00', by: 'Omar', agent: false }, round_count: 2, verdict: null },
  verdict: null, dropped_verdict: null, dropped_by_round: null, release_blockers: [], environments: [], open_tickets: [], carried_tickets: [], ...over,
})

describe('coverageOf', () => {
  it('sums what the server says is not checked', () => {
    const numbers = coverageOf(page({ environments: [
      { environment: 'Chrome', latest: round(0), rounds: 1, not_checked: 3 },
      { environment: 'Firefox', latest: round(0), rounds: 2, not_checked: 4 },
      { environment: 'Edge', latest: null, rounds: 0, not_checked: null },
    ] }))
    expect([numbers.notChecked, numbers.environments]).toEqual([7, 2])
  })

  it('sums the latest round\'s failures of each environment', () => {
    // an environment with no round adds none, even with a number the server should not send
    const numbers = coverageOf(page({ environments: [
      { environment: 'Chrome', latest: round(2), rounds: 1, not_checked: 0 },
      { environment: 'Firefox', latest: round(1), rounds: 1, not_checked: 0 },
      { environment: 'Edge', latest: null, rounds: 0, not_checked: 5 },
    ] }))
    expect([numbers.failed, numbers.environments, numbers.notChecked]).toEqual([3, 2, 0])
  })

  it('counts its own open tickets by severity', () => {
    const numbers = coverageOf(page({
      open_tickets: [brief({ code: 'BUG-001', severity: 'blocker' }), brief({ code: 'BUG-002', severity: 'major' }), brief({ code: 'BUG-003', severity: 'minor' })],
      carried_tickets: [{ ticket: brief({ code: 'BUG-009', severity: 'blocker' }), release: '2.3' }, { ticket: brief({ code: 'BUG-010', severity: 'major' }), release: '2.3' }],
    }))
    expect([numbers.blocker, numbers.major]).toEqual([1, 1])
  })
})
