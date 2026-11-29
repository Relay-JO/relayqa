// oneRequest.test.tsx: a page loads with one request (.claude/rules/architecture.md § Performance).
// Every row of the table of pages that draws a page is opened at an address of its own, through the app's own routes,
// with a stand-in that answers every read; once the page has settled, the reads it sent beside the frame's are exactly
// its row's `read`. A second read on any page fails here, by the page's name.
import { cleanup, render, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AppRoutes } from '../components/AppRoutes'
import { LanguageProvider } from '../i18n/language'
import { FRAME_READS, PAGES, patternsOf, pathOf, type PageId, type PageRow } from '../lib/pages'
import { SessionProvider } from '../lib/SessionContext'
import type { Me } from '../lib/types'
import type { ReadKey } from '../lib/wire'
import { admin, member, refusal, routeOf, settle, stubFetch, type StubRoutes } from './fixtures'
import { ANSWERS } from './pageAnswers'

/** The values a page's address needs, by the name of its `:part`: each answered by `ANSWERS`. */
const SAMPLE: Partial<Record<PageId, Record<string, string>>> = {
  node: { id: '1' },
  draftReview: { batch: '1' },
  check: { code: 'USR-001' },
  checkEdit: { code: 'USR-001' },
  ticket: { code: 'BUG-001' },
  roundReport: { id: '1' },
  roundSections: { id: '1' },
  release: { id: '1' },
  signUpByLink: { token: 'abc' },
  resetByLink: { token: 'abc' },
  inviteByLink: { token: 'abc' },
}

/** The answers a page needs to stay itself: a first run that is done, or a closed sign-up, moves to the sign-in. */
const STAYS: Partial<Record<PageId, StubRoutes>> = {
  firstRun: { 'GET /api/first-run': { state: 'create_admin', open_sign_up: false, email_on: false } },
  signUp: { 'GET /api/first-run': { state: 'done', open_sign_up: true, email_on: false } },
}

/**
 * The person who opens a page: their last project is the one opened, as after a sign-in, so the frame keeps nothing.
 * Opening another project keeps it by a write that reloads My projects and Home (stale.ts), not by the page's load.
 */
const PERSON: Me = { ...member, last_project: 'demo' }

/** The admin's pages, opened as the admin. */
const ADMIN_PAGES: readonly PageId[] = ['adminAccounts', 'adminProjects', 'adminSettings', 'adminSecurityLog', 'olderSecurityLog']

/** One opening of a page: its name, its address, the person who opens it (null for nobody), and the read it names. */
interface Opening { id: PageId; address: string; person: Me | null; read: ReadKey | null }

/** Return every address of every page that draws itself, with who opens it and the read its row names. */
function openings(): Opening[] {
  return (Object.entries(PAGES) as [PageId, PageRow][]).filter(([, row]) => !row.redirect).flatMap(([id, row]) => {
    const { outside, project } = patternsOf(id)
    const patterns = [...(outside !== null ? [outside] : []), ...(project !== null ? [`/p/:slug${project && `/${project}`}`] : [])]
    const person = row.open ? null : ADMIN_PAGES.includes(id) ? admin : PERSON
    return patterns.map((pattern) => ({
      id, person, read: row.read ?? null,
      address: pattern.replace(/:(\w+)/g, (_, name: string) => (name === 'slug' ? 'demo' : SAMPLE[id]?.[name] ?? `no-sample-${name}`)),
    }))
  })
}

/**
 * Return the frame's reads at an address: inside a project the lookups are the frame's `boot.lookups`, so a page there
 * that sends `GET /api/lookups` sends a second request (the ticket's decision 3).
 */
function frameReadsAt(address: string): readonly string[] {
  return address.startsWith('/p/') ? FRAME_READS.filter((key) => key !== 'GET /api/lookups') : FRAME_READS
}

/** Open the address through the app's routes, wait until no new call comes, and return the reads the page sent. */
async function readsAt(address: string, person: Me | null, stays: StubRoutes = {}): Promise<string[]> {
  const fetch = stubFetch({ ...ANSWERS, 'GET /api/me': person ?? refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first'), ...stays })
  render(
    <LanguageProvider><MemoryRouter initialEntries={[address]}>
      <SessionProvider><AppRoutes /></SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
  await waitFor(() => expect(fetch).toHaveBeenCalled())
  await settle(fetch)
  return fetch.mock.calls
    .filter(([, init]) => (init?.method ?? 'GET') === 'GET')
    .map(([url]) => {
      const path = new URL(url, 'http://stand-in').pathname
      return routeOf(ANSWERS, 'GET', path) ?? `GET ${path} (no answer)`
    })
    .filter((key) => !frameReadsAt(address).includes(key))
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('a page loads with one request', () => {
  it('reads the table and sees a page read (an empty run would pass for the wrong reason)', async () => {
    expect((Object.values(PAGES) as PageRow[]).filter((row) => !row.redirect).length).toBeGreaterThan(30)
    expect(await readsAt(pathOf('tickets', { slug: 'demo' }), PERSON)).toContain('GET /api/p/{slug}/board')
  })

  it.each(openings().map((o) => [`${o.id} at ${o.address}`, o] as const))('%s sends its one read', async (_, opening) => {
    expect(await readsAt(opening.address, opening.person, STAYS[opening.id])).toEqual(opening.read === null ? [] : [opening.read])
  })
})
