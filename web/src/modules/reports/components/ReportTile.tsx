/**
 * One of the four tiles at the top of a round's report (docs/design-system.md § 9.4): a small label, a big number and a
 * line under it. The number takes the tone of what it counts.
 */
import type { ReactNode } from 'react'

import type { Tone } from '../../../lib/tone'

/** Draw a tile; `tone` is an interface tone, none for the plain number. */
export function ReportTile({ label, value, tone, children }: { label: string; value: ReactNode; tone?: Tone; children?: ReactNode }) {
  return (
    <div className="report-tile">
      <small>{label}</small>
      <b className={tone ? `tone-text t-${tone}` : undefined}>{value}</b>
      {children && <span>{children}</span>}
    </div>
  )
}
