/**
 * The mark of a ticket's kind (bug · enhancement · feature).
 *
 * The name, colour and prefix come from the server; only the icon lives here, because it is display, not a value. One
 * place for it instead of copies in the list, the ticket page and the form.
 */
import { Link } from 'react-router-dom'

import type { MessageKey } from '../i18n/en'
import { useProject } from '../lib/ProjectContext'
import { toneClass } from '../lib/tone'
import type { TicketKind } from '../lib/types'
import { pathOf } from '../lib/pages'
import type { Origin } from '../lib/wayBack'
import { Icon } from './Icon'
import { OpenLink } from './OpenLink'

/** The icon of each kind. */
export const KIND_ICON: Record<TicketKind, string> = {
  bug: 'ti-bug',
  enhancement: 'ti-adjustments-horizontal',
  feature: 'ti-sparkles',
}

/** Each ticket kind's plural name: the name of its tab and of the list it opens. The singular name comes from the server. */
export const TAB_LABEL: Record<TicketKind, MessageKey> = { bug: 'kinds.bugs', enhancement: 'kinds.enhancements', feature: 'kinds.features' }

/**
 * Return the kind a tickets address names (`?kind=`): the bugs when it names none, or one that does not exist. The tickets
 * page and the side menu's branches both read it here.
 */
export function kindOf(params: URLSearchParams): TicketKind {
  const asked = params.get('kind') ?? ''
  return Object.hasOwn(KIND_ICON, asked) ? (asked as TicketKind) : 'bug'
}

/** Return the icon of a kind the server named; the wire carries it as a plain string. */
function iconOf(kind: string): string {
  return KIND_ICON[kind as TicketKind]
}

/** The kind's icon in its colour. */
export function KindIcon({ kind }: { kind: string }) {
  const { label, nameOf } = useProject()
  const ticket = label('ticket_kinds', kind)
  return <Icon name={iconOf(kind)} className={`tone-text ${toneClass(ticket?.tone)}`} label={nameOf(ticket)} />
}

/** The kind's badge, with its icon and name. */
export function KindBadge({ kind }: { kind: string }) {
  const { label, nameOf } = useProject()
  const ticket = label('ticket_kinds', kind)
  return <span className={`badge ${toneClass(ticket?.tone)} kind-badge`}><Icon name={iconOf(kind)} />{nameOf(ticket)}</span>
}

/**
 * A ticket code with its kind's icon, linking to its page.
 *
 * @param here - the getter `useHere` returns for the page the link stands on: with it the link carries the way back.
 */
export function TicketLink({ code, kind, here }: { code: string; kind: string; here?: () => Origin }) {
  const { slug } = useProject()
  const to = pathOf('ticket', { slug, code })
  const inside = <><KindIcon kind={kind} /><span className="code">{code}</span></>
  return here
    ? <OpenLink className="origin" to={to} here={here} onClick={(e) => e.stopPropagation()}>{inside}</OpenLink>
    : <Link className="origin" to={to} onClick={(e) => e.stopPropagation()}>{inside}</Link>
}
