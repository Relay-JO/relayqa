/**
 * The rounds a list reads after its page's read, a page at a time, under "More rounds": a
 * released release's rounds and the older ones of "No release" on the releases page, and the older rounds of a check's
 * history. They reload with the page's read: every write that makes it stale makes them stale too, and the rounds a
 * person opened stay open.
 */
import { useCallback, useRef, useState } from 'react'

import { useReload } from './stale'
import type { ReadKey } from './wire'

/** A page of a list's rounds as read: its rows and where it began. */
export interface RoundsRead<T> { rows: T[]; offset: number }

/** What was read of one list: its rows, and where its next page begins. */
interface ListRead<T> { rows: T[]; next: number }

/**
 * Keep the rounds read of each list, and read the next page of one.
 *
 * @param page - the page's read: when it is stale, each list read here is read again from its start, as far as it had come.
 * @param read - the read of a list's page from an offset.
 * @param start - where a list's first page read here begins: after the rows the page's read carries.
 * @returns the rows read of every list, the list being read, and `more`, which reads a list's next page.
 */
export function useMoreRounds<K, T>(page: ReadKey, read: (key: K, offset: number) => Promise<RoundsRead<T>>,
  start: (key: K) => number) {
  const [reads, setReads] = useState<Map<K, ListRead<T>>>(new Map())
  const [reading, setReading] = useState<K | null>(null)
  // the reload is registered once, and reads what the latest render holds
  const held = useRef({ reads, read, start })
  held.current = { reads, read, start }

  const more = async (key: K) => {
    setReading(key)
    try {
      const got = await read(key, reads.get(key)?.next ?? start(key))
      setReads((was) => new Map(was).set(key, { rows: [...(was.get(key)?.rows ?? []), ...got.rows], next: got.offset + got.rows.length }))
    } finally {
      setReading(null)
    }
  }

  const reload = useCallback(async () => {
    const { reads: was, read: readPage, start: startOf } = held.current
    const again = new Map<K, ListRead<T>>()
    for (const [key, list] of was) {
      const rows: T[] = []
      let at = startOf(key)
      while (at < list.next) {
        const got = await readPage(key, at)
        if (got.rows.length === 0) break
        rows.push(...got.rows)
        at = got.offset + got.rows.length
      }
      again.set(key, { rows, next: at })
    }
    setReads(again)
  }, [])
  useReload(page, reload)

  return { rows: [...reads.values()].flatMap((r) => r.rows), reading, more }
}
