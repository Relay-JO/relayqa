/**
 * Open a page as the app draws it, for a page test: the app's providers in its order, the test's
 * pages at their addresses inside the frame (`TestRoutes`, with the project's `Layout`), and a stand-in that answers the
 * frame's reads with the standard answers (`pageAnswers.ts`). A test gives the address, its pages and only the answers
 * that differ; an answer it gives for a frame's read (another person, a frame with other commands) wins.
 *
 * The frame sends one write of its own too: the standard person has no last project, so opening a project keeps it
 * (`PUT /api/me/last-project`, ProjectContext). It is answered, and is no page's call.
 */
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter, type Location } from 'react-router-dom'

import { Layout } from '../components/Layout'
import { LanguageProvider } from '../i18n/language'
import { FRAME_READS } from '../lib/pages'
import { SessionProvider } from '../lib/SessionContext'
import type { OperationKey, ReadKey } from '../lib/wire'
import { routeOf, stubFetch, type StubRoutes } from './fixtures'
import { ANSWERS } from './pageAnswers'
import { TestRoutes, type TestPages } from './testRoutes'

/** One call the stand-in received: its method, its address and its body, read as JSON when it is text. */
export interface SentCall { method: string; url: URL; body: unknown }

/** What a test reads of the stand-in once its page is open. */
export interface OpenedPage {
  /** The stand-in itself, for a test that wraps it (a slow answer) or counts it. */
  fetch: ReturnType<typeof stubFetch>
  /** Return the calls sent to one operation so far, in order; at one address ("path?query") when it is given. */
  sent: (key: OperationKey, address?: string) => SentCall[]
  /** Return the calls sent so far beside the frame's reads and its write, each as "METHOD path?query". */
  calls: () => string[]
}

/** The frame's write: opening a project other than the person's last one keeps it. */
const REMEMBER_LAST_PROJECT: OperationKey = 'PUT /api/me/last-project'

/** The frame's reads, each with its standard answer, and its write, answered 204. */
const FRAME: StubRoutes = { ...Object.fromEntries(FRAME_READS.map((key) => [key, ANSWERS[key]])), [REMEMBER_LAST_PROJECT]: undefined }

/**
 * Draw the page at `address` inside the app's providers and frame, with the stand-in answering `routes` over the
 * frame's standard answers, and return what the test reads of the stand-in.
 *
 * @param address - the address, or the router's entry when the page reads its state (the page it was opened from).
 * @param extra - drawn beside the routes, inside the router: a probe of the address, for one.
 */
export function openAt(address: string | Partial<Location>, pages: TestPages, routes: StubRoutes = {}, extra?: ReactNode): OpenedPage {
  const answered: StubRoutes = { ...FRAME, ...routes }
  const fetch = stubFetch(answered)
  render(
    <LanguageProvider><MemoryRouter initialEntries={[address]}>
      <SessionProvider>
        <TestRoutes shell={<Layout />} pages={pages} />
        {extra}
      </SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
  const received = (): (SentCall & { key: OperationKey | undefined })[] => fetch.mock.calls.map(([url, init]) => {
    const asked = new URL(url, 'http://stand-in')
    const method = init?.method ?? 'GET'
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : init?.body
    return { method, url: asked, body, key: routeOf(answered, method, asked.pathname) }
  })
  return {
    fetch,
    sent: (key, address) => received()
      .filter((call) => call.key === key && (address === undefined || call.url.pathname + call.url.search === address))
      .map(({ method, url, body }) => ({ method, url, body })),
    calls: () => received().filter((call) => !FRAME_READS.includes(call.key as ReadKey) && call.key !== REMEMBER_LAST_PROJECT)
      .map((call) => `${call.method} ${call.url.pathname}${call.url.search}`),
  }
}
