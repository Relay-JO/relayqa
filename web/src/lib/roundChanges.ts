/**
 * What a round's change is called and drawn like, wherever one shows: the comparison's tabs and a round report's rows.
 *
 * One table of each change's word and tone, so a change is the same colour on every page.
 */
import type { MessageKey } from '../i18n/en'
import type { CompareResult } from './types'
import type { Tone } from './tone'

/** A change of a check between two rounds, as the server names it. */
export type Change = CompareResult['rows'][number]['change']

/** How a change is drawn: its icon, its tone, its word, and a longer word where a row has the room to explain it. */
interface ChangeLook {
  icon: string
  tone: Tone
  word: MessageKey
  explained?: MessageKey
}

/** Each change's look. */
export const CHANGES: Record<Change, ChangeLook> = {
  regression: { icon: 'ti-trending-down', tone: 'danger', word: 'compare.tab.regression', explained: 'compare.change.regression' },
  fixed: { icon: 'ti-check', tone: 'success', word: 'compare.change.fixed' },
  changed: { icon: 'ti-arrows-diff', tone: 'warning', word: 'compare.change.changed' },
  new: { icon: 'ti-circle-plus', tone: 'info', word: 'compare.tab.new' },
  gone: { icon: 'ti-circle-minus', tone: 'purple', word: 'compare.tab.gone' },
  same: { icon: 'ti-equal', tone: 'neutral', word: 'compare.tab.same' },
}

/** The comparison's tabs, one a change, in the server's order (design-system.md § 9.4): the order of the table's rows. */
export const CHANGE_ORDER = Object.keys(CHANGES) as Change[]
