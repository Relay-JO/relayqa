/**
 * The open project's context.
 *
 * The page frame is fetched once when the project opens, as its shell and its counts, and each half is refreshed after a write that makes it stale (stale.ts). Value names and
 * colours come from it, so no status or result is written in a component. Every value carries an English and an Arabic
 * name; `nameOf` picks the one of the current language.
 * Each half keeps its newest answer and stops what is on its way when the project changes.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'

import { useLanguage } from '../i18n/language'
import { ApiError, projectApi, rememberLastProject, withSignal, type ProjectApi } from './apiClient'
import type { components } from './apiSchema'
import { useSlug } from './pages'
import { useSession } from './SessionContext'
import { useReload } from './stale'
import type { Bootstrap, Lookup, ProjectCommand, Role } from './types'

/** The server's shapes, by their class name in each module's api/app/<module>/shapes.py. */
type Schemas = components['schemas']

/** The open project: its slug, its API calls and its bootstrap data. */
export interface ProjectState {
  slug: string
  api: ProjectApi
  boot: Bootstrap
  label: (kind: keyof Bootstrap['lookups'], code: string | null | undefined) => Lookup | null
  nameOf: (ticket: Lookup | null | undefined) => string | undefined
}

/**
 * What the provider holds: the open project, null with none open or while its frame is on its way, the refusal's text,
 * whether the refusal says the project does not exist, and the frame's read again.
 */
interface ProjectLoad { project: ProjectState | null; error: string | null; missing: boolean; retry: () => void }

/** One half's refusal: the project it was asked for, its text, and whether it says the project does not exist. */
interface FrameFailure { slug: string; message: string; missing: boolean }

const Ctx = createContext<ProjectLoad>({ project: null, error: null, missing: false, retry: () => {} })

/** Return a half's refusal as the provider keeps it. */
const failureOf = (slug: string, error: Error): FrameFailure => ({
  slug, message: error.message, missing: error instanceof ApiError && error.code === 'PROJECT_NOT_FOUND',
})

/**
 * Run one half of the frame's reads in order: an answer older than the half's latest read is dropped, and the reads
 * on their way stop when the project changes or the frame goes (`useLoad` keeps a page's reads so).
 */
function useInOrder(api: ProjectApi | null) {
  // the number of the half's latest read
  const latest = useRef(0)
  const flying = useRef(new Set<AbortController>())
  useEffect(() => () => {
    for (const controller of flying.current) controller.abort()
  }, [api])
  return useCallback(async <T,>(read: () => Promise<T>, take: (fresh: T) => void, fail: (error: Error) => void) => {
    const mine = ++latest.current
    const controller = new AbortController()
    flying.current.add(controller)
    try {
      const fresh = await withSignal(controller.signal, read)
      if (mine === latest.current) take(fresh)
    } catch (e) {
      if (mine === latest.current && !controller.signal.aborted) fail(e as Error)
    } finally {
      flying.current.delete(controller)
    }
  }, [])
}

/** Load the frame of the project the address names, and provide it to the bar and the pages; with no slug, provide none. */
export function ProjectProvider({ slug, children }: { slug: string | null; children: ReactNode }) {
  const { lang } = useLanguage()
  const api = useMemo(() => (slug === null ? null : projectApi(slug)), [slug])
  // each answer is kept with the slug it was asked for: a late answer for the project left is never shown as the new one's
  const [shell, setShell] = useState<{ slug: string; boot: Schemas['Bootstrap'] } | null>(null)
  const [counts, setCounts] = useState<{ slug: string; counts: Schemas['FrameCounts'] } | null>(null)
  // each half's own refusal: an answer of one half clears its own, never the other's
  const [shellFailed, setShellFailed] = useState<FrameFailure | null>(null)
  const [countsFailed, setCountsFailed] = useState<FrameFailure | null>(null)

  const shellInOrder = useInOrder(api)
  const countsInOrder = useInOrder(api)
  const refreshShell = useCallback(async () => {
    if (slug === null || api === null) return
    await shellInOrder(api.bootstrap, (boot) => {
      setShell({ slug, boot })
      setShellFailed(null)
    }, (error) => setShellFailed(failureOf(slug, error)))
  }, [api, slug, shellInOrder])
  const refreshCounts = useCallback(async () => {
    if (slug === null || api === null) return
    await countsInOrder(api.counts, (fresh) => {
      setCounts({ slug, counts: fresh })
      setCountsFailed(null)
    }, (error) => setCountsFailed(failureOf(slug, error)))
  }, [api, slug, countsInOrder])
  const refresh = useCallback(async () => {
    await Promise.all([refreshShell(), refreshCounts()])
  }, [refreshShell, refreshCounts])
  useReload('GET /api/p/{slug}/bootstrap', refreshShell)
  useReload('GET /api/p/{slug}/counts', refreshCounts)
  useEffect(() => { void refresh() }, [refresh])

  // a project opened other than the one kept: its own write keeps it for the person's next sign-in, after the shell
  // answered (a project refused keeps nothing); the frame's read keeps nothing (O105)
  const { me, tookLastProject } = useSession()
  const opened = shell !== null && shell.slug === slug ? slug : null
  // the project sent last: one write a project, and the answer of a write sent before it is not taken
  const sent = useRef<string | null>(null)
  // the writes go one after another, each once the one before answered: the server keeps the last sent
  const queue = useRef<Promise<void>>(Promise.resolve())
  useEffect(() => {
    if (opened === null || me === null || me.last_project === opened || sent.current === opened) return
    sent.current = opened
    queue.current = queue.current.then(() => rememberLastProject(opened)).then(() => {
      if (sent.current === opened) tookLastProject(opened)
    }, () => {
      if (sent.current === opened) sent.current = null
    })
  }, [opened, me, tookLastProject])

  // the frame carries names the server worded in the language of the request: a language chosen here reads it again
  const shown = useRef(lang)
  useEffect(() => {
    if (shown.current === lang) return
    shown.current = lang
    void refresh()
  }, [lang, refresh])

  // the two halves as one frame: a page reads `boot` as it did before the split
  const boot = useMemo<Bootstrap | null>(
    () => (shell !== null && counts !== null && shell.slug === slug && counts.slug === slug
      ? { ...shell.boot, ...counts.counts } : null),
    [shell, counts, slug],
  )
  const label = useCallback(
    (kind: keyof Bootstrap['lookups'], code: string | null | undefined) =>
      (code && boot?.lookups[kind].find((l) => l.code === code)) || null,
    [boot],
  )
  /** Return a value's name in the current language, or undefined. */
  const nameOf = useCallback(
    (ticket: Lookup | null | undefined) => (ticket ? (lang === 'ar' ? ticket.label_ar : ticket.label_en) : undefined),
    [lang],
  )

  // one object while nothing changes: every page and the bar read it, and a move between pages must not draw them all again
  const failed = [shellFailed, countsFailed].find((f) => f !== null && f.slug === slug)
  const value = useMemo<ProjectLoad>(() => ({
    project: slug !== null && api !== null && boot !== null ? { slug, api, boot, label, nameOf } : null,
    error: failed?.message ?? null,
    missing: failed?.missing === true,
    retry: () => { void refresh() },
  }), [slug, api, boot, label, nameOf, failed, refresh])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

/** Return the roles the person holds in the open project, as the frame gave them. */
export function useMyRoles(): Role[] {
  return useProject().boot.my_roles
}

/** Return the question "may the person run this command in the open project?", answered by the frame. */
export function useAllowed(): (command: ProjectCommand) => boolean {
  const allowed = useProject().boot.allowed_commands
  return (command) => allowed.includes(command)
}

/**
 * Return the name a new check, node or ticket will carry as its writer: the person signed in, or with nobody signed in
 * the migrated owner, as whom a write is then made (apiClient.ts).
 */
export function useWriterName(): string {
  const { me } = useSession()
  const { boot } = useProject()
  return me?.name ?? boot.people.find((p) => p.key === 'owner')?.name ?? ''
}

/** Return the open project's context, or null outside every project: for a hook that serves both. */
export function useProjectIfOpen(): ProjectState | null {
  return useContext(Ctx).project
}

/** Return the address's project for the bar's links, or undefined when it does not exist: a link never leads into it. */
export function useBarSlug(): string | undefined {
  const slug = useSlug()
  return useContext(Ctx).missing ? undefined : slug
}

/** Return the open project's load: the project when its frame is in, and the refusal's text when it failed. */
export function useProjectLoad(): ProjectLoad {
  return useContext(Ctx)
}

/**
 * Provide a project the bar's project row still draws: the project left, while its values fade out and the next
 * project's frame is on its way. Only `Bar.tsx`'s project row uses it.
 */
export function ProjectDrawn({ project, children }: { project: ProjectState; children: ReactNode }) {
  const value = useMemo<ProjectLoad>(() => ({ project, error: null, missing: false, retry: () => {} }), [project])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

/** Read the project context. */
export function useProject(): ProjectState {
  const value = useContext(Ctx).project
  if (!value) throw new Error('useProject outside a loaded project')
  return value
}
