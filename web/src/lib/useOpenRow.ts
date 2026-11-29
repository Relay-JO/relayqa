/** Opening a row of the bell's lines, from the bell and from Home alike: its lines are read, its event opens. */
import { useNavigate } from 'react-router-dom'

import { projectApi, readNotifications } from './apiClient'
import { setBell } from './bell'
import type { BellRow } from './bellLines'
import { notify } from './notify'
import { useCommand } from './useCommand'

/**
 * Read a row's lines, share the bell's new answer and open its event. `after` runs first (the bell closes).
 *
 * A section's or a round's line enters its round before it opens: a check is recorded in the round the person entered.
 * A refused read or entry says why in a toast and opens nothing: the click was the person's own act.
 */
export function useOpenRow(after?: () => void): (row: BellRow) => Promise<void> {
  const navigate = useNavigate()
  const { execute } = useCommand()
  return async (row) => {
    const target = row.target!
    const refused = await execute(() => readNotifications(row.lines.map((l) => l.id)), (next) => {
      setBell(next); after?.()
    })
    if (refused) { notify.error(refused.message); return }
    if (target.round !== undefined) {
      const entry = await execute(() => projectApi(row.lines[0].project_slug!).enterRound(target.round!))
      if (entry) { notify.error(entry.message); return }
    }
    navigate(target.to)
  }
}
