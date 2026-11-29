/** A place's bar of results: passed, failed, unclear and blocked, each its share of the place's checks. */
import type { Counts } from '../lib/types'

/** Draw the bar of a place's counts. */
export function ResultBar({ counts }: { counts: Counts }) {
  const share = (n: number) => `${counts.total ? (100 * n) / counts.total : 0}%`
  return (
    <span className="result-bar" aria-hidden>
      <i className="p" style={{ width: share(counts.passed) }} />
      <i className="f" style={{ width: share(counts.failed) }} />
      <i className="u" style={{ width: share(counts.unclear) }} />
      <i className="b" style={{ width: share(counts.blocked) }} />
    </span>
  )
}
