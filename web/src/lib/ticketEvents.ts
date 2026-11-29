/**
 * How the UI names and colours a ticket's timeline events: one row for each event type the server writes
 * (`transitions.TICKET_EVENT_TYPES`), so a type with no row fails `npm run typecheck`, and a row for a type the server does
 * not write fails it too.
 */
import type { MessageKey } from '../i18n/en'
import type { Bootstrap, TicketAction, TicketEventType } from './types'

/** How one event type is drawn. */
export interface EventRow {
  /** The verb in "recent activity", placed before the ticket's code. */
  verb: MessageKey
  /** The badge naming the event in the ticket's timeline. */
  badge: MessageKey
  /** The tone class of the badge in the timeline; neutral when absent. */
  tone?: string
  /** The lookup that names the codes of a "before → after" body, for the events that carry them. */
  changes?: keyof Bootstrap['lookups']
}

/** The events of a ticket's timeline, by type. */
export const TICKET_EVENTS: Record<TicketEventType, EventRow> = {
  opened: { verb: 'event.verb.opened', badge: 'event.badge.opened', tone: 't-danger' },
  comment: { verb: 'event.verb.comment', badge: 'event.badge.comment' },
  reply: { verb: 'event.verb.reply', badge: 'event.badge.reply' },
  request_info: { verb: 'event.verb.requestInfo', badge: 'event.badge.requestInfo', tone: 't-info' },
  assigned: { verb: 'event.verb.assigned', badge: 'event.badge.assigned', tone: 't-info' },
  taken: { verb: 'event.verb.taken', badge: 'event.badge.taken' },
  given_back: { verb: 'event.verb.givenBack', badge: 'event.badge.givenBack' },
  paused: { verb: 'event.verb.paused', badge: 'event.badge.paused', tone: 't-warning' },
  resumed: { verb: 'event.verb.resumed', badge: 'event.badge.resumed' },
  start_fix: { verb: 'event.verb.startFix', badge: 'event.badge.startFix' },
  ready_for_retest: { verb: 'event.verb.readyForRetest', badge: 'event.badge.readyForRetest' },
  close: { verb: 'event.verb.close', badge: 'event.badge.close', tone: 't-success' },
  reopen: { verb: 'event.verb.reopen', badge: 'event.badge.reopen', tone: 't-danger' },
  defer: { verb: 'event.verb.defer', badge: 'event.badge.defer' },
  severity_changed: { verb: 'event.verb.severityChanged', badge: 'filters.severity', changes: 'severities' },
  priority_changed: { verb: 'event.verb.priorityChanged', badge: 'filters.priority', changes: 'priorities' },
  fixed: { verb: 'event.verb.fixed', badge: 'event.badge.fixed', tone: 't-success' },
  not_fixed: { verb: 'event.verb.notFixed', badge: 'event.badge.notFixed', tone: 't-danger' },
  done: { verb: 'event.verb.done', badge: 'event.badge.done', tone: 't-success' },
  not_done: { verb: 'event.verb.notDone', badge: 'event.badge.notDone', tone: 't-danger' },
  child_opened: { verb: 'event.verb.childOpened', badge: 'event.badge.childOpened', tone: 't-info' },
}

/** The toast confirming an action whose effect the ticket page shows only in the timeline. */
export const DONE_TOAST: Partial<Record<TicketAction['action'], MessageKey>> = {
  close: 'toast.closed', reopen: 'toast.reopened', defer: 'toast.deferred', comment: 'toast.replied',
  fixed: 'toast.closed', done: 'toast.closed', not_fixed: 'toast.reopened', not_done: 'toast.reopened',
}
