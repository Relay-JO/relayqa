/**
 * A ticket as a card of the board (docs/design-system.md § 9.1): its kind, code, star and "urgent"; its title; its place,
 * its check or "manual", its parent and its reopenings; who holds it, its severity and its age.
 *
 * A closed or deferred ticket is a dimmed card that says why it is shut, with no holder. The card is one link into the
 * ticket, carrying the board as it stands so the way back returns here.
 */
import { useLanguage } from '../../../i18n/language'
import { daysOld } from '../lib/board'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { BoardCard } from '../../../lib/types'
import type { Origin } from '../../../lib/wayBack'
import { Badge } from '../../../components/Badge'
import { HeldByCell } from '../../../components/HeldByCell'
import { Icon } from '../../../components/Icon'
import { KindIcon } from '../../../components/KindMark'
import { OpenLink } from '../../../components/OpenLink'

/** Return the words of a card's age: today, yesterday, or "N days ago". */
function useAge(card: BoardCard): string {
  const { t, tn } = useLanguage()
  const days = daysOld(card)
  return days === 0 ? t('tasks.today') : tn('tasks.age', days)
}

/** The holder of an open card: the first letter of their name in a circle, then who they are. */
function Holder({ card }: { card: BoardCard }) {
  const held = card.held_by
  if (!held) return <span className="grow" />
  return (
    <>
      <span className="who-avatar" aria-hidden>{[...(held.name ?? held.pool_of ?? '·')][0]}</span>
      <span className="grow"><HeldByCell held={held} /></span>
    </>
  )
}

/**
 * Draw one card.
 *
 * @param was - the code the way back returned from, which the card holding it is ringed for.
 * @param star - the card is the person's own and the scope is "All", where the star tells them apart.
 */
export function TicketCard({ card, was, star = false, here }: {
  card: BoardCard
  was?: string
  star?: boolean
  here: () => Origin
}) {
  const { slug, label } = useProject()
  const { t } = useLanguage()
  const age = useAge(card)
  const shut = !label('ticket_statuses', card.status)?.is_open
  const place = card.crumbs.map((c) => c.title).join(' › ')
  const classes = ['ticket-card', shut && 'shut', was === card.code && 'was'].filter(Boolean).join(' ')
  return (
    <OpenLink to={pathOf('ticket', { slug, code: card.code })} here={here} className={classes}>
      <span className="ticket-card-top">
        <KindIcon kind={card.kind} />
        <span className="code">{card.code}</span>
        {star && card.mine && <span className="mine-star" aria-label={t('scope.mine')}>★</span>}
        <span className="grow" />
        {shut ? (card.close_reason ? <Badge kind="close_reasons" code={card.close_reason} /> : <Badge kind="ticket_statuses" code={card.status} />)
          : card.priority === 'urgent' && <Badge kind="priorities" code="urgent" />}
        <span className="ticket-card-age">{age}</span>
      </span>
      <span className="ticket-card-title">{card.title}</span>
      <span className="ticket-card-at">
        {[
          card.reopen_count > 0 && <span key="reopened" className="tone-text t-danger">{t('tickets.reopened', { n: card.reopen_count })}</span>,
          card.parent_code && <span key="parent">↳ {card.parent_code}</span>,
          place && <span key="place">{place}</span>,
          <span key="check">{card.check_code ?? t('tickets.manual')}</span>,
        ].filter(Boolean).flatMap((part, i) => (i ? [' · ', part] : [part]))}
      </span>
      {!shut && (
        <span className="ticket-card-foot">
          <Holder card={card} />
          {card.paused_at && <span className="badge t-warning"><Icon name="ti-clock-pause" />{t('ticket.paused')}</span>}
          {card.severity && <Badge kind="severities" code={card.severity} />}
        </span>
      )}
    </OpenLink>
  )
}
