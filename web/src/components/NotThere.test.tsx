// NotThere.test.tsx: what a person reads at an address no page has, at a project that does not exist, and when the server
// does not give a project's frame. It drives the app's own routes, as oneFrame.test.tsx does.
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { SessionProvider } from '../lib/SessionContext'
import { boot, member, settle, stubFetch } from '../test/fixtures'
import { ANSWERS } from '../test/pageAnswers'
import { AppRoutes } from './AppRoutes'

/** A refusal in the server's shape. */
const refusal = (status: number, code: string, message: string) =>
  new Response(JSON.stringify({ code, message, params: {} }), { status, headers: { 'Content-Type': 'application/json' } })

/** Draw the app at an address. */
function renderAt(path: string) {
  return render(
    <LanguageProvider><MemoryRouter initialEntries={[path]}>
      <SessionProvider><AppRoutes /></SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
}

/** The server of a person signed in, whose project answers its frame. */
const signedIn = () => stubFetch({ ...ANSWERS, 'GET /api/me': member, 'GET /api/p/{slug}/bootstrap': boot, 'GET /api/p/{slug}/counts': boot })

/** Return the href of every link of the bar. */
const barLinks = (container: HTMLElement) => [...container.querySelectorAll('.shell-bar a')].map((a) => a.getAttribute('href'))

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('what is not there', () => {
  it('an address no page has says so, under the bar, and leads to My projects', async () => {
    signedIn()
    const { container } = renderAt('/sfsfd')
    expect(await screen.findByRole('heading', { name: "This page doesn't exist" })).toBeTruthy()
    expect(screen.getByText('/sfsfd')).toBeTruthy()
    expect(container.querySelector('.not-there a')?.getAttribute('href')).toBe('/projects')
    expect(container.querySelector('.shell-bar nav.shell-tabs')).not.toBeNull()
  })

  it('an address no page has inside a project that exists says so too', async () => {
    signedIn()
    renderAt('/p/demo/nowhere')
    expect(await screen.findByRole('heading', { name: "This page doesn't exist" })).toBeTruthy()
    expect(screen.getByText('/p/demo/nowhere')).toBeTruthy()
  })

  // the positive twin: a page that exists draws no such page
  it('a page that exists draws itself', async () => {
    signedIn()
    const { container } = renderAt('/p/demo/tickets')
    await waitFor(() => expect(container.querySelector('.shell-bar2')).not.toBeNull())
    expect(container.querySelector('.not-there')).toBeNull()
    await settle()
  })

  it('a person with no session is led to sign in, with no tab of a person in the bar', async () => {
    stubFetch({ ...ANSWERS, 'GET /api/me': () => refusal(401, 'SIGN_IN_REQUIRED', 'Sign in') })
    const { container } = renderAt('/sfsfd')
    expect(await screen.findByRole('heading', { name: "This page doesn't exist" })).toBeTruthy()
    expect(container.querySelector('.not-there a')?.getAttribute('href')).toBe('/sign-in')
    expect(container.querySelector('.shell-bar nav.shell-tabs')).toBeNull()
  })

  it('a project that does not exist says it in the server\'s words, and no link of the bar leads into it', async () => {
    const missing = () => refusal(404, 'PROJECT_NOT_FOUND', 'Project "sfsfd" does not exist')
    stubFetch({ ...ANSWERS, 'GET /api/me': member, 'GET /api/p/{slug}/bootstrap': missing, 'GET /api/p/{slug}/counts': missing })
    const { container } = renderAt('/p/sfsfd')
    expect(await screen.findByRole('heading', { name: 'Project "sfsfd" does not exist' })).toBeTruthy()
    expect(container.querySelector('.not-there a')?.getAttribute('href')).toBe('/projects')
    const links = barLinks(container)
    expect(links.length).toBeGreaterThan(0)
    expect(links.filter((href) => href?.startsWith('/p/sfsfd'))).toEqual([])
  })

  it('a server that does not answer offers the read again, and the read that answers draws the project', async () => {
    const served = signedIn()
    let away = true
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
      if (away && String(url).includes('/api/p/demo/')) throw new TypeError('Failed to fetch')
      return served(url, init)
    })
    const user = userEvent.setup()
    const { container } = renderAt('/p/demo/tickets')
    await user.click(await screen.findByRole('button', { name: 'Try again' }))
    expect(container.querySelector('.not-there')).not.toBeNull()
    away = false
    await user.click(await screen.findByRole('button', { name: 'Try again' }))
    await vi.waitFor(() => expect(container.querySelector('.not-there')).toBeNull())
    expect(container.querySelector('.shell-bar2')).not.toBeNull()
  })
})
