/**
 * The releases' page's address and its small rules (docs/design-system.md § 9.1).
 *
 * The page keeps what is chosen in its address (`releases?card=rel:1&form=verdict`): the card shown, the form open in it,
 * and what the right click's "the same round on a new build" and "Hotfix" prefill. A link names a card, the way back
 * keeps it, and Esc or "Cancel" only remove `form`.
 */
import { pathOf } from './pages'
import type { Release, Round } from './types'

/** The forms the card holds in place of its body, each on the card it belongs to. */
export type ReleaseForm = 'start' | 'newrel' | 'editrel' | 'verdict' | 'release' | 'close' | 'edit' | 'lang'

/** Which kind of card each form is on: a release's, a round's, or none (the project's). */
const FORM_ON: Record<ReleaseForm, 'rel' | 'rnd' | null> = {
  start: null, newrel: null, editrel: 'rel', verdict: 'rel', release: 'rel', close: 'rnd', edit: 'rnd', lang: 'rnd',
}

/** What the address chooses: a card, an open form, and what a form starts with. */
export interface ReleasesView {
  /** The card shown: a release (`rel`) or a round (`rnd`) and its id, or none. */
  card: { kind: 'rel' | 'rnd'; id: number } | null
  form: ReleaseForm | null
  /** The start form's release ("none" for no release), environment, scope and sections, and a new release's name. */
  release: string | null
  environment: string | null
  scope: 'tree' | 'nodes' | 'list' | null
  nodes: number[]
  name: string | null
}

/** Return the card's text as the address and the server write it: `rel:1`, `rnd:2`. */
export const cardText = (card: NonNullable<ReleasesView['card']>): string => `${card.kind}:${card.id}`

/** Return what an address chooses. A card that is not `rel:{n}` or `rnd:{n}`, or a form that does not fit the card, is none. */
export function viewOf(params: URLSearchParams): ReleasesView {
  const match = /^(rel|rnd):(\d{1,9})$/.exec(params.get('card') ?? '')
  const card = match ? { kind: match[1] as 'rel' | 'rnd', id: Number(match[2]) } : null
  const asked = params.get('form') as ReleaseForm | null
  const form = asked && Object.hasOwn(FORM_ON, asked) && (FORM_ON[asked] === null || FORM_ON[asked] === card?.kind) ? asked : null
  const scope = params.get('scope')
  return {
    card, form,
    release: params.get('release'),
    environment: params.get('environment'),
    scope: scope === 'tree' || scope === 'nodes' || scope === 'list' ? scope : null,
    nodes: (params.get('nodes') ?? '').split(',').map(Number).filter((id) => Number.isInteger(id) && id > 0),
    name: params.get('name'),
  }
}

/** Return the address of the page with these choices; a choice left out is not in the address. */
export function releasesPath(slug: string, view: Partial<ReleasesView>): string {
  return pathOf('releases', { slug }, {
    card: view.card ? cardText(view.card) : undefined,
    form: view.form ?? undefined,
    release: view.release ?? undefined,
    environment: view.environment ?? undefined,
    scope: view.scope ?? undefined,
    nodes: view.nodes?.length ? view.nodes.join(',') : undefined,
    name: view.name ?? undefined,
  })
}

/** Return the next hotfix's name after a released release: its last number plus one (2.3.2 gives 2.3.3, 2.4 gives 2.4.1). */
export function hotfixName(name: string): string {
  const parts = name.split('.')
  const last = Number(parts.at(-1))
  return parts.length > 2 && Number.isInteger(last) ? [...parts.slice(0, -1), last + 1].join('.') : `${name}.1`
}

/** Return the open release a round starts in when nothing else says: the newest, the one with the highest id. */
export function newestOpen(releases: Release[]): Release | undefined {
  return releases.filter((r) => r.status === 'open').sort((a, b) => b.id - a.id)[0]
}

/** Return the rounds once each, newest first: the read's, "No release"'s page and those read later may hold one twice. */
export function newestFirst(rounds: Round[]): Round[] {
  return [...new Map(rounds.map((r) => [r.id, r])).values()].sort((a, b) => b.number - a.number)
}

/** A group of the list: its release's id, or `none` for "No release". */
export type GroupKey = number | 'none'

/** One group of the list: a release with its rounds, or the rounds that count for no release. */
export interface ReleaseGroup { release: Release | null; rounds: Round[] }

/**
 * Return the list's groups in its order: the open releases (newest first), then "No release" when a round has none, then
 * the released ones (newest first). A group's rounds keep the server's order, the newest first. `withNone` draws "No release" even
 * when no round is in it, for a round lifted to be dropped there.
 */
export function groupsOf(releases: Release[], rounds: Round[], withNone = false): ReleaseGroup[] {
  const newestFirst = (a: Release, b: Release) => b.id - a.id
  const group = (release: Release | null): ReleaseGroup => ({ release, rounds: rounds.filter((r) => (r.release?.id ?? null) === (release?.id ?? null)) })
  const none = withNone || rounds.some((r) => r.release === null) ? [group(null)] : []
  return [
    ...releases.filter((r) => r.status === 'open').sort(newestFirst).map(group), ...none,
    ...releases.filter((r) => r.status === 'released').sort(newestFirst).map(group),
  ]
}
