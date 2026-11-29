/**
 * The security log's detail column in the reader's language. The server stores `detail` as one plain text: role codes
 * joined by commas (before and after a change, "a -> b"), or one of two fixed words, or an email with a note after " · "
 * (why a reset request sent nothing); an email, a link's id and the slugs of projects are the same in every language
 * and stay as they are.
 */
import type { MessageKey } from '../../../i18n/en'
import { ROLE_NAME } from '../../../components/Roles'
import type { Role, SecurityEvent } from '../../../lib/types'

/** The events whose `detail` is roles, as role codes joined by commas. */
const ROLE_EVENTS: readonly SecurityEvent['event_type'][] = ['member_added', 'roles_changed', 'member_removed']

/** The two fixed words a detail may be, and the message each is told by. */
const WORDS: Readonly<Record<string, MessageKey>> = { transfer: 'securityLog.transfer', 'reset link': 'securityLog.resetLink' }

/** The notes a detail may carry after its email, and the message each is told by. */
const NOTES: Readonly<Record<string, MessageKey>> = { 'over the limit': 'securityLog.overLimit', suspended: 'securityLog.suspended' }

/** Return the event's detail in the reader's language: role codes by name, the fixed words translated, the rest as stored. */
export function detailText(event: SecurityEvent, t: (key: MessageKey) => string): string | null {
  const detail = event.detail
  if (!detail) return null
  if (WORDS[detail]) return t(WORDS[detail])
  const [email, note] = detail.split(' · ')
  if (NOTES[note]) return `${email} · ${t(NOTES[note])}`
  if (!ROLE_EVENTS.includes(event.event_type)) return detail
  return detail.split(' -> ').map((side) => side.split(',').map((role) => t(ROLE_NAME[role as Role])).join(t('common.listSep'))).join(' -> ')
}
