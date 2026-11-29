/**
 * A ticket as a Markdown file: its title, its fields, its steps and its timeline, in the person's language.
 * Built from the ticket page's own answer; the page downloads it.
 */
import type { MessageKey } from '../../../i18n/en'
import type { TicketDetail } from '../../../lib/types'
import { saveFile } from '../../../lib/saveFile'

/** The words and names the file needs, from the page (its `t`, and the names of statuses, kinds and events). */
export interface MarkdownWords {
  t: (key: MessageKey, params?: Record<string, string | number>) => string
  kind: string
  status: string
  priority: string
  severity: string
  event: (e: TicketDetail['events'][number]) => string
  /** An event's text as the timeline draws it: a change with the names of its values, not their codes. */
  body: (e: TicketDetail['events'][number]) => string | null
}

/** Return the ticket as Markdown. */
export function ticketMarkdown(ticket: TicketDetail, w: MarkdownWords): string {
  const lines = [`# ${ticket.code} · ${ticket.title}`, '',
    `- ${w.t('ticket.kind')}: ${w.kind}`, `- ${w.t('rounds.col.status')}: ${w.status}`,
    `- ${w.t('filters.priority')}: ${w.priority}`, `- ${w.t('filters.severity')}: ${w.severity}`]
  if (ticket.check_code) lines.push(`- ${w.t('rounds.col.check')}: ${ticket.check_code}`)
  if (ticket.crumbs.length) lines.push(`- ${w.t('ticket.section')}: ${ticket.crumbs.map((c) => c.title).join(' › ')}`)
  if (ticket.commit_ref) lines.push(`- ${w.t('ticket.commit')}: ${ticket.commit_ref}`)
  if (ticket.steps_to_reproduce) lines.push('', `## ${w.t('ticket.stepsToReproduce')}`, '', ticket.steps_to_reproduce)
  lines.push('', `## ${w.t('ticket.timeline')}`, '')
  for (const e of ticket.events) {
    lines.push(`- ${e.created_at.slice(0, 16).replace('T', ' ')} · ${e.done_by_name} · ${w.event(e)}`)
    const body = w.body(e)
    if (body) lines.push(...body.split('\n').map((l) => `  > ${l}`))
  }
  return `${lines.join('\n')}\n`
}

/** Download a text as a file of this name, as the browser saves a link it is given. */
export function download(name: string, text: string): void {
  saveFile(name, new Blob([text], { type: 'text/markdown;charset=utf-8' }))
}
