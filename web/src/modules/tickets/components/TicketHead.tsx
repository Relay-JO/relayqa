/**
 * The head of an open ticket (docs/design-system.md § 9.3), the acts of its line, and the bar they also stand in
 * once the head scrolls away.
 *
 * The head holds the ticket's path, its lineage when it has ancestors, its title with its acts at the line's end, and the
 * facts the details do not repeat: its kind, the check it came from, who opened it and where, its priority and its status.
 */
import type { ReactNode } from 'react'
import { Fragment } from 'react'

import { useLanguage } from '../../../i18n/language'
import { isolated } from '../../../lib/format'
import { daysSince } from '../../../lib/myTasks'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { TicketDetail } from '../../../lib/types'
import { stepsLabel } from '../../../lib/steps'
import type { Origin } from '../../../lib/wayBack'
import { Badge, StatusBadge } from '../../../components/Badge'
import { Icon } from '../../../components/Icon'
import { KindBadge, KindIcon } from '../../../components/KindMark'
import { OpenLink } from '../../../components/OpenLink'

/**
 * The acts of the head and the pinned bar: the menu in the head, and close; the moves stand in the strip.
 *
 * @param menu - the "⋯" menu; the pinned bar has none.
 */
export function TicketActs({ menu, onClose }: { menu?: ReactNode; onClose: () => void }) {
  const { t } = useLanguage()
  return (
    <span className="open-acts">
      {menu}
      <button type="button" className="icon-btn" aria-label={t('open.close')} onClick={onClose}><Icon name="ti-x" /></button>
    </span>
  )
}

/** Draw the holder's pause of the ticket (docs/design-system.md § 9.3): when and by whom, the reason, and where it reached. */
function PauseLine({ pause }: { pause: NonNullable<TicketDetail['pause']> }) {
  const { t, tn } = useLanguage()
  const days = daysSince(pause.at) ?? 0
  return (
    <div className="pause-line">
      <Icon name="ti-clock-pause" />
      <div className="grow">
        <b>
          {pause.by_kind === 'agent' && <Icon name="ti-robot" className="agent-mark" />}
          {t('ticket.pausedLine', { age: days === 0 ? t('tasks.today') : tn('tasks.age', days), who: pause.by })}
        </b>
        <bdi>{pause.reason}</bdi>
        <span className="muted">{t('ticket.reachedLine', { text: isolated(pause.reached) })}</span>
      </div>
    </div>
  )
}

/** Draw the head: the path, the lineage, the title with the moves, and the facts. */
export function TicketHead({ ticket, here, acts }: { ticket: TicketDetail; here: () => Origin; acts: ReactNode }) {
  const { slug, label, nameOf } = useProject()
  const { t } = useLanguage()
  const kind = nameOf(label('ticket_kinds', ticket.kind)) ?? ticket.kind
  const place = ticket.crumbs.map((c) => c.title).join(' › ')
  const round = ticket.opened_round
  return (
    <>
      <div className="ticket-head">
        <div className="grow">
          <div className="ticket-path">{t('ticket.path', { kind, place }).replace(/ · $/, '')}</div>
          {ticket.ancestors.length > 0 && (
            <nav className="lineage ticket-lineage" aria-label={t('ticket.lineage')}>
              <span className="muted small">{t('ticket.arose')}</span>
              {ticket.ancestors.map((a) => (
                <Fragment key={a.code}>
                  <OpenLink className="link-ticket" to={pathOf('ticket', { slug, code: a.code })} here={here}>
                    <KindIcon kind={a.kind} /><span className="code">{a.code}</span>{a.title}
                  </OpenLink>
                  <Icon name="ti-chevron-left" />
                </Fragment>
              ))}
              <span className="link-ticket here" aria-current="page"><KindIcon kind={ticket.kind} /><span className="code">{ticket.code}</span>{ticket.title}</span>
            </nav>
          )}
          <h2><span className="code">{ticket.code}</span> · {ticket.title}</h2>
        </div>
        {acts}
      </div>
      <div className="ticket-facts">
        <KindBadge kind={ticket.kind} />
        {ticket.check_code && (
          <span>
            {t('ticket.fromCheck')} <OpenLink className="code" to={pathOf('check', { slug, code: ticket.check_code })} here={here}>{ticket.check_code}</OpenLink>
            {ticket.step_no ? ` · ${stepsLabel(ticket.step_no, ticket.joined_steps, t)}` : ''}
          </span>
        )}
        <span>
          {round ? t('ticket.openedByInRound', { by: ticket.created.by, round: round.number }) : t('ticket.openedBy', { by: ticket.created.by })}
          {round?.build && <> · <bdi className="ltr">{t('dashboard.build', { build: round.build })}</bdi></>}
          {round?.environment && <> · <bdi>{round.environment}</bdi></>}
          {ticket.product_language && <> · {t('ticket.productLanguage', { language: ticket.product_language.name })}</>}
          {ticket.found_in_release && <> · {t('ticket.foundInReleaseName', { name: ticket.found_in_release })}</>}
        </span>
        <Badge kind="priorities" code={ticket.priority} />
        <StatusBadge status={ticket.status} reason={ticket.close_reason} />
      </div>
      {ticket.pause && <PauseLine pause={ticket.pause} />}
    </>
  )
}
