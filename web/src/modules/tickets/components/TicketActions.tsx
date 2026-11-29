/**
 * The buttons of a ticket's work (docs/design-system.md § 9.3): one for each action the server offers, in the tool's
 * words and order. A button with no field acts at once; the others open the form of their action under the details'
 * line (`TicketActForm`).
 *
 * The component never works out a role: it draws a button for each action in `allowed_actions`.
 */
import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import type { TicketAction, TicketActionName, TicketDetail } from '../../../lib/types'
import { Icon } from '../../../components/Icon'

/** The actions that open a form under the details' line; every other button of the work acts at once. */
export const FORM_ACTIONS = ['ready_for_retest', 'pause', 'give_back', 'request_info', 'assign', 'close', 'defer', 'reopen'] as const satisfies readonly TicketActionName[]

/** An action that opens a form under the details' line. */
export type FormAction = (typeof FORM_ACTIONS)[number]

/** One button of the work: its action, its words, its icon and its tone. */
interface WorkButton {
  action: TicketActionName
  label: MessageKey
  icon: string
  tone?: 'primary' | 'danger'
}

/**
 * What each action of the work is, as a button: its words, its icon and its tone.
 *
 * The order: the act of the work first, then give back, the request for info (a
 * person asks the opener from the page), assign, close, defer and reopen.
 */
const WORK_BUTTONS: WorkButton[] = [
  { action: 'take', label: 'ticket.take', icon: 'ti-hand-grab' },
  { action: 'start_fix', label: 'ticket.startWork', icon: 'ti-player-play', tone: 'primary' },
  { action: 'resume', label: 'ticket.resume', icon: 'ti-player-play', tone: 'primary' },
  { action: 'ready_for_retest', label: 'ticket.readyForRetest', icon: 'ti-check', tone: 'primary' },
  { action: 'pause', label: 'ticket.pause', icon: 'ti-clock-pause' },
  { action: 'give_back', label: 'ticket.giveBack', icon: 'ti-arrow-back-up' },
  { action: 'request_info', label: 'ticket.requestInfo', icon: 'ti-help' },
  { action: 'assign', label: 'ticket.assign', icon: 'ti-user-share' },
  { action: 'close', label: 'ticket.close', icon: 'ti-circle-check' },
  { action: 'defer', label: 'ticket.defer', icon: 'ti-player-pause' },
  { action: 'reopen', label: 'ticket.reopen', icon: 'ti-refresh', tone: 'danger' },
]

/**
 * The statuses whose work is a question or a retest, not the fix: the words that say whose turn it is and what an assign
 * hands over. A status not here asks the fix. The one place a status's "what" is read, so no page spells it again.
 */
export const ASKED_OF: Partial<Record<TicketDetail['status'], { held: MessageKey; assign: MessageKey }>> = {
  needs_info: { held: 'ticket.heldWhat.question', assign: 'ticket.assignQuestion' },
  awaiting_retest: { held: 'ticket.heldWhat.retest', assign: 'ticket.assignRetest' },
}

/** Return whether an action opens a form under the details' line. */
function isForm(action: TicketActionName): action is FormAction {
  return (FORM_ACTIONS as readonly TicketActionName[]).includes(action)
}

/** Return the buttons of the work the ticket offers, in the tool's order. */
export function workOf(ticket: TicketDetail): WorkButton[] {
  const paused = ticket.allowed_actions.includes('resume')
  return WORK_BUTTONS.filter((b) => ticket.allowed_actions.includes(b.action))
    // "Resume" is the primary act while offered: "Ready for retest" loses its tone on a paused ticket
    .map((b) => (paused && b.action === 'ready_for_retest' ? { ...b, tone: undefined } : b))
}

/**
 * Draw the work's buttons.
 *
 * @param onForm - called with the action whose form a button opens.
 * @param press - sends an action that needs no field.
 */
export function TicketActions({ ticket, onForm, press }: {
  ticket: TicketDetail
  onForm: (action: FormAction) => void
  press: (payload: TicketAction) => void
}) {
  const { t } = useLanguage()

  /** Return a button's words; the assign button names what the status assigns. */
  function labelOf(b: WorkButton): MessageKey {
    if (b.action !== 'assign') return b.label
    return ASKED_OF[ticket.status]?.assign ?? b.label
  }

  return (
    <>
      {workOf(ticket).map((b) => (
        <button key={b.action} type="button" className={`btn ${b.tone ?? ''}`}
          onClick={() => (isForm(b.action) ? onForm(b.action) : press({ action: b.action }))}>
          <Icon name={b.icon} />{t(labelOf(b))}
        </button>
      ))}
    </>
  )
}
