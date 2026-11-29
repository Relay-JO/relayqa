// @vitest-environment node
// reports.test.ts: the round the newest one is compared with.
import { describe, expect, it } from 'vitest'

import { roundBefore } from './reports'
import type { QualityRound } from '../../../lib/types'

/** A closed round on an environment. */
const round = (id: number, environment: string | null): QualityRound => ({
  id, number: id, release: null, environment, build: null, passed: 0, failed: 0, noted: 0, blocked: 0, not_checked: 0,
  pass_rate: null, opened_tickets: 0, regressions: 0, days: 1,
})

describe('roundBefore', () => {
  it('roundBefore finds the newest earlier round of the same environment, or none', () => {
    expect(roundBefore([round(1, 'Prod'), round(2, 'Staging'), round(3, 'Prod'), round(4, 'Staging'), round(5, 'Prod')])?.id).toBe(3)
    expect(roundBefore([round(1, null), round(2, 'Prod'), round(3, null)])?.id).toBe(1)
    expect(roundBefore([round(1, 'Staging'), round(2, 'Prod')])).toBeUndefined()
    expect(roundBefore([round(1, 'Prod')])).toBeUndefined()
    expect(roundBefore([])).toBeUndefined()
  })
})

