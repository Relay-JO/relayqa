/**
 * The open ticket (docs/design-system.md § 9.3): one column in the middle under the strip of its status, the way back to where
 * it was opened from, the bar that pins the ticket and its moves, the stepper, one card "Details" with the actions in
 * place, the steps to reproduce, the timeline that is never erased, and the reply at the window's bottom.
 *
 * The server computes the actions this person may take (`allowed_actions`) from the permissions table, the status and the
 * kind; the page only draws their buttons and their forms.
 */
import { useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'

import { StatusBadge } from '../../../components/Badge'
import { Icon } from '../../../components/Icon'
import { useLayout } from '../../../components/Layout'
import { LaneStrip } from '../components/LaneStrip'
import { OpenShell } from '../../../components/OpenShell'
import { TicketDetails } from '../components/TicketDetails'
import { TicketActs, TicketHead } from '../components/TicketHead'
import { Hint } from '../../../components/Hint'
import { TicketMenu } from '../components/TicketMenu'
import { TicketReply } from '../components/TicketReply'
import { TicketTimeline, useEventText } from '../components/TicketTimeline'
import { useLanguage } from '../../../i18n/language'
import { notify } from '../../../lib/notify'
import { pathOf } from '../../../lib/pages'
import { around, ticketMatches, type StripMove, type TicketStripView } from '../../../lib/strip'
import { useProject } from '../../../lib/ProjectContext'
import { toneClass } from '../../../lib/tone'
import { download, ticketMarkdown } from '../lib/ticketMarkdown'
import { DONE_TOAST } from '../../../lib/ticketEvents'
import type { Attachment, TicketAction, TicketDetail } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useDirection } from '../../../lib/useDirection'
import { useLoad } from '../../../lib/useLoad'
import { useHere, useWayBack } from '../../../lib/wayBack'

/**
 * The stages of a ticket's normal path, in the order a ticket moves through them.
 *
 * "reopened" shows in the work's step and "deferred" in the last one: neither is a step of its own.
 */
const STEPS = ['new', 'needs_info', 'in_progress', 'awaiting_retest', 'closed']

/** The ticket page. The code comes from the URL. */
export function TicketPage() {
  const { code = '' } = useParams()
  const { slug, label, nameOf } = useProject()
  const { t } = useLanguage()
  const { data, error, setData } = useLoad('GET /api/p/{slug}/tickets/{code}', { path: { slug, code } })
  // the search lives as long as the open ticket; the switch is the project's one, and Pool reads as All here
  const [typed, setTyped] = useState('')
  const { scope, setScope } = useLayout()
  const all = useMemo(() => (data?.lanes ?? []).flatMap((lane) => lane.tickets.map((x) => ({ ...x, status: lane.status }))), [data?.lanes])
  const shown = all.filter((x) => (scope !== 'mine' || x.mine) && ticketMatches(x, typed))
  const codes = data ? around(all, shown, data.code) : { prev: null, next: null }
  const direction = useDirection(data ? { code: data.code, prev_code: codes.prev, next_code: codes.next } : null)
  if (error) return <div className="error-box">{error}</div>
  // moving to another ticket keeps the page drawn until the next one is read: the shell stays, and the body slides
  if (!data) return <div className="loading">{t('common.loading')}</div>
  const own = all.find((x) => x.code === data.code)?.status
  /** A move to a ticket of the strip: its code and title, and its status when it stands in another; an end with none. */
  const toTicket = (way: 'prev' | 'next', to: string | null): StripMove<string | null> => {
    const target = all.find((x) => x.code === to)
    if (!target) return { to: null, hint: t(way === 'prev' ? 'strip.ticket.first' : 'strip.ticket.last') }
    const status = target.status === own ? '' : t('strip.ticket.inStatus', { status: nameOf(label('ticket_statuses', target.status)) ?? target.status })
    return { to: target.code, hint: t(way === 'prev' ? 'strip.ticket.prev' : 'strip.ticket.next', { code: target.code, title: target.title }) + status }
  }
  const chips = shown.filter((x) => x.status === own)
  const at = chips.findIndex((x) => x.code === data.code)
  return <TicketView ticket={data} onChanged={setData} direction={direction} view={{
    all, shown, scope, setScope, typed, setTyped, moves: { prev: toTicket('prev', codes.prev), next: toTicket('next', codes.next) },
    place: at < 0 ? null : { n: at + 1, total: chips.length },
  }} />
}

/** The stepper: the normal path, with the ticket's step lit, "reopened" in the work's step and "deferred" in the last. */
function Stepper({ ticket }: { ticket: TicketDetail }) {
  const { t } = useLanguage()
  const { label, nameOf } = useProject()
  const at = ticket.status === 'reopened' ? 'in_progress' : ticket.status === 'deferred' ? 'closed' : ticket.status
  const index = STEPS.indexOf(at)
  const now = label('ticket_statuses', ticket.status)
  return (
    <div className="stepper">
      {STEPS.map((step, i) => {
        // a reopened ticket is back in the work's step, and a deferred one stands in the last
        const named = step === at ? now : label('ticket_statuses', step)
        return (
          <span className="contents" key={step}>
            {i > 0 && <div className="line" />}
            <div className={`st ${step === at ? `now ${toneClass(now?.tone)}` : i < index ? 'done' : ''}`}>
              <span className="n">{i < index ? '✓' : step === at && step === 'needs_info' ? t('ticket.questionMark') : i + 1}</span>
              <span>
                {nameOf(named)}
                {step === 'closed' && label('ticket_statuses', 'deferred')?.kinds?.includes(ticket.kind) && ticket.status !== 'deferred' && <small className="ticket-st-or">{t('ticket.orDeferred')}</small>}
              </span>
            </div>
          </span>
        )
      })}
    </div>
  )
}

/** The page content. */
function TicketView({ ticket, onChanged, direction, view }: {
  ticket: TicketDetail; onChanged: (t: TicketDetail) => void; direction: 'next' | 'previous' | 'none'; view: TicketStripView
}) {
  const { api, slug, label, nameOf } = useProject()
  const { t } = useLanguage()
  const { openTicketModal } = useLayout()
  const way = useWayBack({ to: pathOf('tickets', { slug }), label: t('nav.tickets'), icon: 'ti-list-check', scroll: 0 }, ticket.code)
  const here = useHere(ticket.code, 'ti-ticket')
  const { bodyOf, lineOf } = useEventText()
  // the details' own: a refusal of its actions shows in its card, not under the reply
  const card = useCommand()
  const reply = useCommand()
  const stepCount = (ticket.steps_to_reproduce ?? '').split('\n').filter((line) => /^\s*\d+\./.test(line)).length

  /** Download the ticket as a Markdown file in the person's language, and say so. */
  function exportTicket() {
    const unset = t('common.unset')
    download(`${ticket.code}.md`, ticketMarkdown(ticket, {
      t, kind: nameOf(label('ticket_kinds', ticket.kind)) ?? ticket.kind, status: nameOf(label('ticket_statuses', ticket.status)) ?? ticket.status,
      priority: (ticket.priority && nameOf(label('priorities', ticket.priority))) || unset,
      severity: (ticket.severity && nameOf(label('severities', ticket.severity))) || unset, event: lineOf,
      body: (e) => bodyOf(e.event_type, e.body),
    }))
    notify.success(t('ticket.exported'), `${ticket.code}.md`)
  }

  /** Say an action was done, in the toast its name has. */
  function said(payload: TicketAction) {
    if (DONE_TOAST[payload.action]) notify.success(t(DONE_TOAST[payload.action]!, { code: ticket.code }))
  }

  /**
   * Send an action with the images it carries and show the ticket it returned.
   *
   * @param command - the `execute` whose refusal the caller shows: the reply's, or the details'.
   * @param then - what follows a success.
   * @returns null when it was done, or the rejection text.
   */
  async function send(command: typeof card.execute, payload: TicketAction, images: Attachment[], then: () => void) {
    const refused = await command(() => api.ticketAction(ticket.code, { ...payload, attachment_ids: images.map((i) => i.id) }), (next) => {
      onChanged(next)
      then()
    })
    return refused?.message ?? null
  }

  /** Send an action of the details (a button, a form, the severity, the priority); "wrong kind" goes on to a child ticket. */
  const work = (payload: TicketAction) => send(card.execute, payload, [], () => {
    said(payload)
    if (payload.action === 'close' && payload.close_reason === 'wrong_kind') openTicketModal({ kind: null, nodeId: ticket.node_id, parentCode: ticket.code })
  })

  /** Send the reply with the images pasted into it and the members it mentions. */
  const sendReply = (body: string, images: Attachment[], ids: number[]) =>
    send(reply.execute, { action: 'comment', body, ...(ids.length ? { mention_ids: ids } : {}) }, images, () => said({ action: 'comment' }))

  /** Follow the ticket, or stop following it, and say so. */
  const toggleFollow = () => card.execute(() => (ticket.following ? api.unfollowTicket(ticket.code) : api.followTicket(ticket.code)), (next) => {
    onChanged(next)
    notify.success(t(next.following ? 'ticket.followed' : 'ticket.unfollowed', { code: ticket.code }))
  })

  // the ticket's bell, beside its "⋯": yellow while the person follows it, crossed out while they do not; none for its
  // opener and its holder, whom its lines reach anyway (`following` is null)
  const bellLabel = t(ticket.following ? 'ticket.unfollow' : 'ticket.follow')
  const bell = ticket.following === null ? null : (
    <Hint text={bellLabel}>
      <button type="button" className={`icon-btn${ticket.following ? ' ticket-bell-on' : ''}`} aria-pressed={ticket.following}
        aria-label={bellLabel} onClick={toggleFollow}>
        <Icon name={ticket.following ? 'ti-bell' : 'ti-bell-off'} />
      </button>
    </Hint>
  )
  const menu = <>{bell}<TicketMenu onExport={exportTicket} onChild={() => openTicketModal({ kind: null, nodeId: ticket.node_id, parentCode: ticket.code })} /></>
  const canReply = ticket.allowed_actions.includes('comment')
  return (
    <OpenShell back={way} moveKey={ticket.code} direction={direction}
      strip={<LaneStrip view={view} here={ticket.code} origin={here} />}
      pin={<>
        <span className="code">{ticket.code}</span><b className="ticket-pin-title">{ticket.title}</b>
        <StatusBadge status={ticket.status} reason={ticket.close_reason} />
        <TicketActs onClose={() => way.goBack()} />
      </>}
      head={<TicketHead ticket={ticket} here={here} acts={<TicketActs onClose={() => way.goBack()} menu={menu} />} />}
      foot={canReply ? <TicketReply key={ticket.code} ticket={ticket} send={sendReply} /> : undefined}>
      <div className="ticket-body">
        <Stepper ticket={ticket} />
        <TicketDetails key={ticket.code + ticket.status} ticket={ticket} act={work} origin={here} />
        {ticket.steps_to_reproduce && (
          <details className="card ticket-repro">
            <summary>
              <h2><Icon name="ti-list-numbers" />{t('ticket.stepsToReproduce')}{stepCount > 1 && <span className="muted">{t('ticket.reproCount', { n: stepCount })}</span>}</h2>
            </summary>
            <div className="note-box pre-line">{ticket.steps_to_reproduce}</div>
          </details>
        )}
        <TicketTimeline events={ticket.events} />
      </div>
    </OpenShell>
  )
}
