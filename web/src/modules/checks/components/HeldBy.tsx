/**
 * Who holds a check in the round in view, as a check's cell on the node page says it.
 *
 * The person is "You" in blue; a colleague is named, with a mark when they are away; no one is "In the pool". A button
 * takes the check when the row's `allowed_actions` hold `take_part` (the pool's, or an away colleague's), and does not
 * open the link around it. With no running round no one holds anything.
 */
import { AwayMark } from '../../../components/AwayMark'
import { useLanguage } from '../../../i18n/language'
import { useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import type { CheckRow } from '../../../lib/types'

/**
 * Draw the holder of a check's row.
 *
 * @param row - the check's row, which carries `holder_id` and `allowed_actions`.
 * @param onTake - called with the check's code when the person takes it from the pool.
 */
export function HeldBy({ row, onTake }: { row: CheckRow; onTake: (code: string) => void }) {
  const { t } = useLanguage()
  const { boot } = useProject()
  const { me } = useSession()
  const take = row.allowed_actions.includes('take_part') && (
    <button type="button" className="btn sm ms" onClick={(e) => { e.preventDefault(); e.stopPropagation(); onTake(row.code) }}>{t('check.takeIt')}</button>
  )
  if (boot.round_in_view?.status !== 'running') return <span className="muted">—</span>
  if (row.holder_id !== null && row.holder_id === me?.id) return <b className="tone-text t-info">{t('ticket.you')}</b>
  if (row.holder_id !== null) {
    const holder = boot.people.find((p) => p.id === row.holder_id)
    return <><span className="small">{holder?.name}</span>{holder?.away && <> <AwayMark /></>}{take}</>
  }
  return (
    <>
      <span className="muted small">{t('check.inPool')}</span>
      {take}
    </>
  )
}
