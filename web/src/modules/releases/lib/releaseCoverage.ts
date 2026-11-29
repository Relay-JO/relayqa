/** A release's coverage on its card (docs/design-system.md § 9.4): what its latest rounds left and found. */
import type { ReleasePage } from '../../../lib/types'

/** The card's four numbers. */
export interface Coverage { notChecked: number; environments: number; failed: number; blocker: number; major: number }

/** Return the numbers of a release's page: its latest round in each environment, and its own open tickets. */
export function coverageOf(page: ReleasePage): Coverage {
  const taken = page.environments.filter((row) => row.latest)
  return {
    notChecked: taken.reduce((sum, row) => sum + (row.not_checked ?? 0), 0),
    environments: taken.length,
    failed: taken.reduce((sum, row) => sum + (row.latest?.counts.failed ?? 0), 0),
    blocker: page.open_tickets.filter((ticket) => ticket.severity === 'blocker').length,
    major: page.open_tickets.filter((ticket) => ticket.severity === 'major').length,
  }
}
