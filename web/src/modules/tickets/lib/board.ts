/**
 * The tickets' board's rules (docs/design-system.md § 9.1): the filters the address carries, which cards pass them, which
 * tabs the board draws, and how old a card is.
 *
 * The server answers every open ticket, the closed of 30 days and the deferred in one read; everything here narrows that
 * answer on the page, so a filter sends no request.
 */
import type { BoardCard, TicketKind, TicketsQuery } from '../../../lib/types'

/** The three scopes of a list. */
type Scope = NonNullable<TicketsQuery['scope']>

/** The kinds, in the order the board draws them; a record, so a kind the server adds fails the type check here. */
const KIND_ORDER: Record<TicketKind, true> = { bug: true, enhancement: true, feature: true }

/** The kinds, in the order the board draws them. */
export const KINDS = Object.keys(KIND_ORDER) as TicketKind[]

/** What narrows the board: a kind (or all), then four filters; an empty filter lets every card pass. */
export interface BoardFilter { kind: TicketKind | 'all'; priority: string; severity: string; section: string; by: string }

/** Nothing narrows the board. */
export const NO_FILTER: BoardFilter = { kind: 'all', priority: '', severity: '', section: '', by: '' }

/** The query names of the filters, in the order the address carries them. */
const KEYS = ['kind', 'priority', 'severity', 'section', 'by'] as const

/** Return the filters an address carries: a kind that does not exist reads as all kinds. */
export function filterOf(params: URLSearchParams): BoardFilter {
  const kind = params.get('kind') ?? ''
  return {
    kind: KINDS.find((k) => k === kind) ?? 'all', priority: params.get('priority') ?? '', severity: params.get('severity') ?? '',
    section: params.get('section') ?? '', by: params.get('by') ?? '',
  }
}

/** Return the query that carries the filters; a filter that lets everything pass is left out. */
export function queryOf(filter: BoardFilter): Record<string, string> {
  return Object.fromEntries(KEYS.flatMap((key) => (filter[key] && filter[key] !== 'all' ? [[key, filter[key]]] : [])))
}

/** Return whether one of the four filters is set (the kind is not one of them). */
export const filtering = (filter: BoardFilter): boolean => !!(filter.priority || filter.severity || filter.section || filter.by)

/** Return the section a card stands under: the first step of its place, none for a card with no place. */
export const sectionOf = (card: BoardCard) => card.crumbs[0] ?? null

/** Return whether the card passes the filters; `withKind` false leaves the kind out, to count the kinds themselves. */
export function passes(card: BoardCard, filter: BoardFilter, withKind = true): boolean {
  return (!withKind || filter.kind === 'all' || card.kind === filter.kind)
    && (!filter.priority || card.priority === filter.priority)
    && (!filter.severity || card.severity === filter.severity)
    && (!filter.section || String(sectionOf(card)?.id) === filter.section)
    && (!filter.by || card.created_by === filter.by)
}

/** Return whether the card falls in the scope: every card in "all", the person's own in "mine", the pool's in "pool". */
export const inScope = (card: BoardCard, scope: Scope): boolean => scope === 'all' || (scope === 'mine' ? card.mine : card.pool)

/** The open statuses, left to right; the reopened tab is drawn only while a card is in it. The closed tab follows them. */
export const OPEN_LANES = ['new', 'needs_info', 'in_progress', 'reopened', 'awaiting_retest'] as const

/** A tab of the board: an open status, or the closed (the deferred stand under it). */
export type BoardTab = (typeof OPEN_LANES)[number] | 'closed'

/** The statuses the triage queue can hold: Pool draws these tabs alone, always. */
export const POOL_TABS: readonly BoardTab[] = ['new', 'in_progress', 'reopened']

/** Return the tab an address names (`?status=`); New for none or for one that is not a tab. */
export function tabOf(params: URLSearchParams): BoardTab {
  const status = params.get('status')
  return ([...OPEN_LANES, 'closed'] as BoardTab[]).find((tab) => tab === status) ?? 'new'
}

/**
 * Return the tabs a scope draws (design-system.md § 9.1): Pool's three; else every open status, Reopened only while a card is in it,
 * then Closed.
 *
 * @param cards - the cards in the scope under the filters.
 */
export function tabsOf(scope: Scope, cards: BoardCard[]): BoardTab[] {
  if (scope === 'pool') return [...POOL_TABS]
  return [...OPEN_LANES.filter((s) => s !== 'reopened' || cards.some((c) => c.status === 'reopened')), 'closed']
}

/** Return how many whole days ago the card's ticket was opened. */
export function daysOld(card: BoardCard, now: number = Date.now()): number {
  return Math.max(0, Math.floor((now - Date.parse(card.created_at)) / 86_400_000))
}
