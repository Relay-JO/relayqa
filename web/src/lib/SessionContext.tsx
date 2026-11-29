/**
 * The person signed in, for the whole app.
 *
 * Asked once when the app opens (`GET /api/me`), then kept: a sign-in, a sign-out and a profile change update it here.
 * The UI language follows the account: it is taken from the account when the person arrives, and saved to the account
 * when they switch it, so it reaches any device they sign in from. The time zone follows the account too: the session
 * shows every time in it, and an automatic one follows the browser. Outside the provider nobody is signed in, which is
 * what a page drawn alone in a test sees.
 *
 * A call the server refuses for want of a session (`SIGN_IN_REQUIRED`) sends the person to the sign-in page, which
 * brings them back to where they were (`?next=`). The pages a visitor with no session reaches are left alone.
 *
 * The lookups outside a project are the session's too: the first page outside a project that needs them asks once
 * (`needLookups`), and the session keeps them until sign-out; nothing writes them (.claude/rules/architecture.md §
 * Performance: they are a frame's read, not a page's).
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { loadMe, lookups as loadLookups, onSignInRequired, setBrowserZone, signOut as endSession, updateProfile } from './apiClient'
import { browserZone, setTimeZone } from './format'
import type { Lookups, Me } from './types'
import { isOpen, pathOf } from './pages'

/** Return the sign-in page's address that brings the person back to `here` (a path with its query) once signed in. */
export const signInPath = (here: string) => pathOf('signIn', undefined, { next: here })

/**
 * What `useSession()` returns: the person (null for nobody), whether the first answer came, the three changes, and the
 * lookups outside a project (null until a page asks for them with `needLookups`).
 */
interface SessionValue {
  me: Me | null
  ready: boolean
  setMe: (me: Me | null) => void
  /** Take the project just kept as the person's last project, and nothing else of the account (ProjectContext). */
  tookLastProject: (slug: string) => void
  signOut: () => Promise<void>
  lookups: Lookups | null
  needLookups: () => void
}

/** Return the zone a save of the profile sends: the one picked, or null for automatic. */
export const zoneToSave = (me: Me) => (me.time_zone_picked ? me.time_zone : null)

/** Nobody signed in: what a tree with no provider reads. */
const NOBODY: SessionValue = { me: null, ready: true, setMe: () => {}, tookLastProject: () => {}, signOut: async () => {}, lookups: null, needLookups: () => {} }

const Ctx = createContext<SessionValue>(NOBODY)

/** Hold the person signed in and keep the UI language and their account in step. */
export function SessionProvider({ children }: { children: ReactNode }) {
  const { lang, setLang } = useLanguage()
  const [me, setMeState] = useState<Me | null>(null)
  const [ready, setReady] = useState(false)
  const [lookups, setLookups] = useState<Lookups | null>(null)
  // the lookups were asked for: a second page that needs them waits for the same answer
  const lookupsAsked = useRef(false)
  // the latest person, for the language effect: it must run when the language changes, not when the person does
  const current = useRef<Me | null>(null)
  const navigate = useNavigate()
  const location = useLocation()
  // where the person is now, for the refusal's listener, which is set once
  const here = useRef('')
  useEffect(() => {
    here.current = location.pathname + location.search
  }, [location])

  /** Keep the person, and take the UI language and the time zone from their account; nobody reads the browser's zone. */
  const setMe = useCallback((next: Me | null) => {
    current.current = next
    setMeState(next)
    // an automatic zone is the browser's from this draw on: the server's word on it comes after the page
    setTimeZone(next?.time_zone_picked ? next.time_zone : browserZone())
    if (!next) return
    setLang(next.lang)
    // told once a session, at the first answer that differs
    if (!next.time_zone_picked && next.time_zone !== browserZone()) {
      setBrowserZone(browserZone()).then((moved) => {
        // the person may have signed out while it was on its way
        if (current.current?.id !== moved.id) return
        current.current = moved
        setMeState(moved)
      }, () => undefined)
    }
  }, [setLang])

  /** Take the last project into the person as they stand now: their language and zone are left as they are. */
  const tookLastProject = useCallback((slug: string) => {
    if (!current.current) return
    current.current = { ...current.current, last_project: slug }
    setMeState(current.current)
  }, [])

  /** Forget the lookups: the next person who signs in asks for them again. */
  const dropLookups = useCallback(() => {
    lookupsAsked.current = false
    setLookups(null)
  }, [])

  /** Ask for the lookups once; a failed ask lets the next page ask again. */
  const needLookups = useCallback(() => {
    if (lookupsAsked.current) return
    lookupsAsked.current = true
    loadLookups().then(setLookups, () => { lookupsAsked.current = false })
  }, [])

  // a call refused for want of a session: nobody is signed in any more, and the person signs in to come back here
  useEffect(() => onSignInRequired(() => {
    setMe(null)
    dropLookups()
    // the pages a person with no session reaches are rows of the table of pages (`open`): a refusal there sends nobody
    if (!isOpen(here.current)) navigate(signInPath(here.current), { replace: true })
  }), [navigate, dropLookups, setMe])

  useEffect(() => {
    let alive = true
    loadMe().then(
      (person) => alive && setMe(person),
      () => undefined,  // nobody is signed in, or the server is away: the pages stay reachable
    ).finally(() => alive && setReady(true))
    return () => { alive = false }
  }, [setMe])

  // the person switched the language: their account takes it
  useEffect(() => {
    const person = current.current
    if (!person || person.lang === lang) return
    // a save that fails leaves the account as it was: the next switch tries again
    updateProfile({ name: person.name, lang, stall_days: person.stall_days, time_zone: zoneToSave(person) }).then(setMe, () => undefined)
  }, [lang, setMe])

  const signOut = useCallback(async () => {
    await endSession()
    setMe(null)
    dropLookups()
  }, [setMe, dropLookups])

  return <Ctx.Provider value={{ me, ready, setMe, tookLastProject, signOut, lookups, needLookups }}>{children}</Ctx.Provider>
}

/** Return the person signed in, or null for nobody. */
export function useSession(): SessionValue {
  return useContext(Ctx)
}
