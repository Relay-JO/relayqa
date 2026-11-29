/**
 * The catalog's values read for a page outside a project, where the open project's frame is not at hand: a code's name
 * and colour come from `GET /api/lookups` (`useLookups`), and the page keeps no copy of them.
 */
import type { Lang } from '../i18n/language'
import type { Lookup, Lookups } from './types'

/** Return the value of this code in this table, or null while the lookups load or when the code is unknown. */
export function lookupOf(
  lookups: Lookups | null | undefined,
  table: keyof Lookups,
  code: string | null | undefined,
): Lookup | null {
  return lookups?.[table].find((value) => value.code === code) ?? null
}

/** Return a value's name in the language given: the same rule as `ProjectContext.nameOf`, which needs an open project. */
export function lookupName(value: Lookup | null, lang: Lang): string | undefined {
  return value ? (lang === 'ar' ? value.label_ar : value.label_en) : undefined
}
