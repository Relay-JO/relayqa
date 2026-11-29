/**
 * The bell's last answer, for a page that shows a count it carries (the account's tab of invitations).
 *
 * The bell (`components/Bell.tsx`) asks the server every 30 seconds and keeps its answer here, so such a page sends no
 * second request (.claude/rules/architecture.md § Performance).
 */
import { useSyncExternalStore } from 'react'

import type { Notifications } from './types'

let last: Notifications | null = null
const readers = new Set<() => void>()

/** Keep the bell's latest answer, or null for nobody signed in, and tell every reader. */
export function setBell(answer: Notifications | null): void {
  last = answer
  readers.forEach((reader) => reader())
}

/** Add a reader until the returned function is called: the store's side of `useSyncExternalStore`. */
function subscribe(reader: () => void): () => void {
  readers.add(reader)
  return () => readers.delete(reader)
}

/** Return the bell's latest answer, or null before its first one. */
export function useBell(): Notifications | null {
  return useSyncExternalStore(subscribe, () => last)
}
