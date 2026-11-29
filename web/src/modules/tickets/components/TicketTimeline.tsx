/**
 * The timeline of an open ticket (docs/design-system.md § 9.3): who acted (an agent with its mark and "agent"), the
 * event's badge, from → to, when, the round, the build, its text and its attachments as links.
 *
 * The timeline is never erased: a correction is a new event.
 */
import { useLanguage } from '../../../i18n/language'
import { fmtShort } from '../../../lib/format'
import { splitMentions } from '../lib/mentions'
import { useProject } from '../../../lib/ProjectContext'
import { TICKET_EVENTS } from '../../../lib/ticketEvents'
import type { TicketDetail, TicketEventType } from '../../../lib/types'
import { Icon } from '../../../components/Icon'
import { Who } from '../../../components/Who'

/** One event of the ticket's timeline. */
type TicketEvent = TicketDetail['events'][number]

/** The events whose text may mention a member: a comment, a reply and a question. */
const MENTIONING: TicketEventType[] = ['comment', 'reply', 'request_info']

/** Draw a text with each "@Name" of the project's members in the accent colour. */
function WithMentions({ text, names }: { text: string; names: string[] }) {
  return <>{splitMentions(text, names).map((part, i) => (part.mention ? <span key={i} className="mention">{part.text}</span> : part.text))}</>
}

/**
 * Return the words of an event: its text as the person reads it, and its line in the exported file.
 *
 * A "before → after" text names the values (a severity, a priority), not their codes.
 */
export function useEventText() {
  const { t } = useLanguage()
  const { label, nameOf } = useProject()

  /** Return an event's text: "before → after" with value names, not codes. */
  const bodyOf = (type: TicketEventType, body: string | null) => {
    const table = TICKET_EVENTS[type].changes
    if (!table || !body) return body
    return body.split(' → ').map((c) => nameOf(label(table, c)) ?? c).join(` ${t('common.arrow')} `)
  }

  /** Return an event's line in the exported file: its badge's words, and "from → to" with a status change. */
  const lineOf = (e: TicketEvent) => {
    const move = e.to_status && e.from_status ? ` ${nameOf(label('ticket_statuses', e.from_status))} ${t('common.arrow')} ${nameOf(label('ticket_statuses', e.to_status))}` : ''
    return `${t(TICKET_EVENTS[e.event_type].badge)}${move}`
  }
  return { bodyOf, lineOf }
}

/** Draw the timeline's card. */
export function TicketTimeline({ events }: { events: TicketEvent[] }) {
  const { t, lang } = useLanguage()
  const { api, boot, label, nameOf } = useProject()
  const { bodyOf } = useEventText()
  const names = boot.people.filter((p) => p.kind === 'human').map((p) => p.name)  // an agent is never mentioned
  return (
    <div className="card">
      <h2><Icon name="ti-timeline" />{t('ticket.timeline')}</h2>
      <div className="timeline">
        {events.map((e) => (
          <div key={e.id} className="ev">
            {/* the dot tells who acted by their kind: a human in danger, an agent in info */}
            <span className={`dot ${e.done_by_kind === 'human' ? 't-danger' : 't-info'}`} />
            <div className="head">
              <Who name={e.done_by_name} kind={e.done_by_kind} />
              {e.done_by_kind === 'agent' && <span className="badge t-purple">{t('ticket.agent')}</span>}
              <span className={`badge ${TICKET_EVENTS[e.event_type].tone ?? 't-neutral'}`}>{t(TICKET_EVENTS[e.event_type].badge)}</span>
              {e.to_status && e.from_status && (
                <span className="small muted">{nameOf(label('ticket_statuses', e.from_status))} {t('common.arrow')} {nameOf(label('ticket_statuses', e.to_status))}</span>
              )}
              <span className="when">
                {fmtShort(e.created_at, lang)}{e.round_number ? ` · ${t('rounds.roundN', { number: e.round_number })}` : ''}
                {e.build ? <> · <bdi className="ltr">{t('dashboard.build', { build: e.build })}</bdi></> : ''}
              </span>
            </div>
            {e.body && (
              <div className="body pre-line">
                {MENTIONING.includes(e.event_type) ? <WithMentions text={e.body} names={names} /> : bodyOf(e.event_type, e.body)}
              </div>
            )}
            {e.attachments.length > 0 && (
              <div className="ticket-files">
                {e.attachments.map((a) => (
                  <a key={a.id} className="ticket-file" href={api.attachmentUrl(a)} target="_blank" rel="noreferrer">
                    <Icon name="ti-photo" /><bdi>{a.original_name ?? t('image.alt')}</bdi>
                  </a>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
