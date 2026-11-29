/**
 * Who holds a ticket, as a table's "Held by" and a board card say it.
 */
import { useLanguage } from '../i18n/language'
import type { TicketRow } from '../lib/types'
import { AwayMark } from './AwayMark'

/** Draw who holds a ticket: "You" in blue, a colleague with "Away" beside an away one, the pool it waits in, or "—" for no one. */
export function HeldByCell({ held }: { held: TicketRow['held_by'] }) {
  const { t } = useLanguage()
  if (!held) return <span className="muted">—</span>
  if (held.you) return <b className="tone-text t-info">{t('ticket.you')}</b>
  if (held.pool_of) return <span className="small muted">{t('ticket.inPoolOf', { name: held.pool_of })}</span>
  return <>{held.name}{held.away && <> <AwayMark /></>}</>
}
