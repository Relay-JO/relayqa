/**
 * Load a page's data with one call, with its error state, and keep it fresh after the writes that make it stale. A load
 * still on its way when its page goes, or its parts change, is stopped.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

import { useLanguage } from '../i18n/language'
import { callRead, withSignal } from './apiClient'
import { useReload } from './stale'
import type { AnswerOf, Operation, Parts, PathOf, ReadKey } from './wire'

/** The parts the read an operation key names takes: its path's values, its query. */
export type ReadParts<K extends ReadKey> = K extends `GET ${infer P extends PathOf<'get'>}` ? Parts<Operation<P, 'get'>> : never

/**
 * Read the operation `read` names with its `parts`, whenever they change, and keep its answer. The key is the call: the
 * path is read from it, so what a write makes stale (stale.ts) and what is read are one value, and the answer takes its
 * type from it.
 *
 * @param parts - what the operation takes (`{}` for none); null asks nothing and leaves no answer, for a page that
 *   reads once something it waits for is there.
 * @param atSend - fills what the send reads as it stands then and no change of which reloads: the load stays keyed by
 *   `parts` alone.
 * @returns `{data, error, failure, asked, setData}`: `asked` is the parts the answer in `data` is of, which an earlier
 *   answer keeps while a new one is on its way; `failure` is the rejection itself, for a page that tells one code from
 *   another. No screen reloads a read itself: `reload` stays inside, where `useReload` registers it.
 */
export function useLoad<K extends ReadKey>(read: K, parts: ReadParts<K> | null, atSend?: (parts: ReadParts<K>) => ReadParts<K>) {
  const [data, setData] = useState<AnswerOf<K> | null>(null)
  const [asked, setAsked] = useState<ReadParts<K> | null>(null)
  const [failure, setFailure] = useState<Error | null>(null)
  // the parts as the load reads them, and the rule that fills the rest: the latest of each
  const current = useRef({ parts, atSend })
  current.current = { parts, atSend }
  // the number of the latest load: an older answer that lands after a newer one is dropped
  const latest = useRef(0)
  // the loads still on their way, stopped when the page goes or its parts change
  const flying = useRef(new Set<AbortController>())
  const key = JSON.stringify(parts)

  const reload = useCallback(async () => {
    const mine = ++latest.current
    const { parts: sending, atSend: fill } = current.current
    if (sending === null) {
      setData(null)
      setAsked(null)
      setFailure(null)
      return
    }
    const controller = new AbortController()
    flying.current.add(controller)
    try {
      const sent = fill ? fill(sending) : sending
      const fresh = await withSignal(controller.signal, () => callRead(read, sent)) as AnswerOf<K>
      if (mine === latest.current) {
        setData(fresh)
        setAsked(sending)
        setFailure(null)
      }
    } catch (e) {
      if (mine === latest.current && !controller.signal.aborted) setFailure(e as Error)
    } finally {
      flying.current.delete(controller)
    }
    // `key` stands for the parts: a change of them is a new load
  }, [read, key])

  useEffect(() => {
    // the previous data stays on screen while reloading after a write, so the page does not flicker
    setFailure(null)
    void reload()
    // the page left, or its parts changed: its loads on their way stop
    return () => {
      latest.current++
      for (const controller of flying.current) controller.abort()
    }
  }, [reload])

  // the server words some of what it sends (a round's title, a lookup's name) in the language of the request: a language
  // chosen on this page reads it again, and the data stays on screen meanwhile
  const { lang } = useLanguage()
  const shown = useRef(lang)
  useEffect(() => {
    if (shown.current === lang) return
    shown.current = lang
    void reload()
  }, [lang, reload])

  useReload(read, reload)
  return { data, error: failure?.message ?? null, failure, asked, setData }
}
