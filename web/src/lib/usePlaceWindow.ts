/**
 * A window of one place's rows, read a page at a time: the round map's open row of tiles and
 * the open place of a section's or branch's page share it.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

/** A page is 4 rows of as many items as the width holds. */
export const PAGE_ROWS = 4

/** A read's answer: the index of its first row in the place, how many the place holds, and the rows. */
export interface PlaceWindow<T> {
  offset: number
  total: number
  rows: T[]
}

/** What a read asks for: a window, and the code whose page it is. */
export interface WindowQuery {
  offset: number
  limit: number
  at?: string
}

/** Return the rows a read answered, by their index in the place. */
const byIndex = <T>(answer: PlaceWindow<T> | null) => new Map(answer ? answer.rows.map((row, i) => [answer.offset + i, row]) : [])

/** Return the index of the first of these codes the window holds, or 0. */
function indexOf<T extends { code: string }>(answer: PlaceWindow<T> | null, codes: (string | null | undefined)[]): number {
  for (const code of codes) {
    const i = answer?.rows.findIndex((row) => row.code === code) ?? -1
    if (answer && i >= 0) return answer.offset + i
  }
  return 0
}

/** Return whether two lists of values hold the same values in the same order. */
const same = (a: readonly unknown[], b: readonly unknown[]) => a.length === b.length && a.every((v, i) => v === b[i])

/**
 * Hold a place's rows by their index, first the page's own window when the place is the one open on arrival.
 *
 * A page shown whose rows are not all held is read; after an act (the place opened, a control pressed) the page after it
 * too, once. On arrival nothing more is read when the seed holds the page shown. A change of `reset` drops what is held
 * and reads the page of the first row shown; `reload` reads the page shown again. A read answered after a reset, a reload
 * or the place folded is dropped.
 *
 * @param seed - the window the page's read carried for this place, or null when the place opens on a click.
 * @param size - the rows of a page: `PAGE_ROWS` × the columns the width holds.
 * @param ready - the width is measured: nothing is read before.
 * @param read - the caller's read of a window, kept stable while its filters stay.
 * @param reset - the filters the rows are read with (the scope, the chip): a change drops what is held.
 * @param opening - the codes the first page shown should hold, the first one held wins.
 */
export function usePlaceWindow<T extends { code: string }>({ seed, size, ready, read, reset, opening }: {
  seed: PlaceWindow<T> | null
  size: number
  ready: boolean
  read: (query: WindowQuery) => Promise<PlaceWindow<T>>
  reset: readonly unknown[]
  opening: (string | null | undefined)[]
}) {
  const [{ held, total }, setRows] = useState(() => ({ held: byIndex(seed), total: seed ? seed.total : null }))
  // the index of the first row shown: the page shown is the one that holds it, whatever the width
  const [start, setStart] = useState(() => indexOf(seed, opening))
  const [failed, setFailed] = useState(false)
  const pages = Math.max(1, Math.ceil((total ?? 0) / size))
  const page = Math.min(Math.floor(start / size), pages - 1)
  // a read answered after a reset, a reload or the place folded is dropped
  const generation = useRef(0)
  const flying = useRef(false)
  // an act asks for the page after the one shown too; the place opened by a click is one
  const armed = useRef(seed === null)

  const fetchPage = useCallback(async (query: WindowQuery, replace = false) => {
    const mine = generation.current
    flying.current = true
    setFailed(false)
    try {
      const answer = await read(query)
      if (mine !== generation.current) return null
      setRows((was) => {
        const kept = replace ? new Map<number, T>() : new Map(was.held)
        answer.rows.forEach((row, i) => kept.set(answer.offset + i, row))
        return { held: kept, total: answer.total }
      })
      return answer
    } catch {
      if (mine === generation.current) setFailed(true)
      return null
    } finally {
      if (mine === generation.current) flying.current = false
    }
  }, [read])

  // what a reset and a reload start from: the page shown now
  const shown = useRef({ first: page * size, size, code: held.get(page * size)?.code })
  shown.current = { first: page * size, size, code: held.get(page * size)?.code }
  const readWith = useRef(reset)
  useEffect(() => {
    if (same(readWith.current, reset)) return
    readWith.current = reset
    generation.current++
    setRows({ held: new Map(), total: null })
    void fetchPage({ offset: 0, limit: shown.current.size, at: shown.current.code }).then((answer) => { if (answer) setStart(answer.offset) })
  }, [reset, fetchPage])

  useEffect(() => {
    if (!ready || flying.current || failed) return
    const first = page * size
    const missing = (from: number) => {
      for (let i = from; i < Math.min(from + size, total ?? from + size); i++) if (!held.has(i)) return true
      return false
    }
    if (total === null || missing(first)) {
      void fetchPage({ offset: first, limit: size })
      return
    }
    if (!armed.current) return
    armed.current = false
    if (first + size < total && missing(first + size)) void fetchPage({ offset: first + size, limit: size })
  }, [ready, page, size, total, held, failed, fetchPage])

  useEffect(() => () => { generation.current++ }, [])

  const reload = useCallback(async () => {
    generation.current++
    await fetchPage({ offset: shown.current.first, limit: shown.current.size }, true)
  }, [fetchPage])

  return {
    /** The rows read so far, by their index in the place. */
    held,
    /** How many rows the place holds under the filters; null until the first read answers. */
    total,
    /** The index of the page shown, and how many pages there are. */
    page,
    pages,
    /** Move a page before (-1) or after (1): an act, so the page after it is read too. */
    go: (step: number) => {
      armed.current = true
      setStart((page + step) * size)
    },
    /** A read failed; `retry` reads again. */
    failed,
    retry: () => setFailed(false),
    /** Read the page shown again, dropping what is held. */
    reload,
  }
}
