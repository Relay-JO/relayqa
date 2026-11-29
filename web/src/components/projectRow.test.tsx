// projectRow.test.tsx: from one project to another the project's row keeps its tabs, and the project's own values fade
// out, then the next one's fade in when its frame answers. It drives the app's own routes, as
// oneFrame.test.tsx does, with the next project's frame held back by a gate the test opens.
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { MemoryRouter, useNavigate, type NavigateFunction } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { SessionProvider } from '../lib/SessionContext'
import { boot, member, stubFetch } from '../test/fixtures'
import { ANSWERS } from '../test/pageAnswers'
import { AppRoutes } from './AppRoutes'
import { FADE_MS } from './Bar'

/** The router's move, taken from inside the tree. */
let go: NavigateFunction

/** Hand the test the router's move. */
function Mover() {
  go = useNavigate()
  return null
}

/** Open the first project's tickets, hold the next project's frame until `release`, and return the row's parts. */
async function openFirst() {
  const other = (url: URL) => url.pathname.startsWith('/api/p/other/')
  let firstCounts = 0
  const next = { ...boot, project: { ...boot.project, slug: 'other', name: 'Other lab' } }
  stubFetch({
    ...ANSWERS,
    'GET /api/me': member,
    'GET /api/p/{slug}/bootstrap': ({ url }) => (other(url) ? next : boot),
    // the fixture answers the whole frame for the counts too, so the next project's counts carry its name as well
    // the first project's counts read again answer a new count, so a row that keeps its old frame is seen
    'GET /api/p/{slug}/counts': ({ url }) => (other(url) ? { ...next, open_ticket_count: 4 }
      : { ...boot, open_ticket_count: (firstCounts += 1) === 1 ? boot.open_ticket_count : 9 }),
  })
  let release = () => {}
  const gate = new Promise<void>((resolve) => { release = resolve })
  const answer = fetch
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    if (String(url).includes('/api/p/other/bootstrap')) await gate
    return answer(url, init)
  })
  const { container } = render(
    <LanguageProvider><MemoryRouter initialEntries={['/p/demo/tickets']}>
      <SessionProvider><Mover /><AppRoutes /></SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
  const name = () => container.querySelector('.shell-bar2 .name')?.textContent
  await waitFor(() => expect(name()).toBe(boot.project.name))
  const row = container.querySelector('.shell-bar2') as HTMLElement
  const tabs = container.querySelector('.shell-bar2 nav.shell-tabs')
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
  act(() => { void go('/p/other/tickets') })
  await act(() => vi.advanceTimersByTimeAsync(0))
  return { container, row, tabs, name, release }
}

afterEach(() => {
  vi.useRealTimers()
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe("the project's row from one project to another", () => {
  it('from one project to another the tabs stay, lead to the next project, and the menus open nothing', async () => {
    const { container, row, tabs, release } = await openFirst()
    expect(container.querySelector('.shell-bar2')).toBe(row)
    expect(container.querySelector('.shell-bar2 nav.shell-tabs')).toBe(tabs)
    expect(row.classList.contains('faded')).toBe(true)
    expect(row.querySelector('a[href="/p/other/tickets"]')).not.toBeNull()
    expect(row.querySelector('.shell-rtab a')?.getAttribute('href')).toBe('/p/other')
    expect(row.querySelector('.shell-where-box')?.hasAttribute('inert')).toBe(true)
    expect(row.querySelector('.rt-more')?.hasAttribute('inert')).toBe(true)
    // the tabs are the same elements once the next project is drawn too: a fade-in runs on them (Mutation: a key on the
    // drawn project's slug around the parts; this line fails)
    release()
    await act(() => vi.advanceTimersByTimeAsync(FADE_MS))
    expect(row.classList.contains('faded')).toBe(false)
    expect(container.querySelector('.shell-bar2 nav.shell-tabs')).toBe(tabs)
  })

  it('the project left fades out, and the next one fades in when its frame answers', async () => {
    const { row, name, release } = await openFirst()
    await act(() => vi.advanceTimersByTimeAsync(FADE_MS * 3))
    expect(row.classList.contains('faded')).toBe(true)
    release()
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(row.classList.contains('faded')).toBe(false)
    expect(name()).toBe('Other lab')
    expect(row.querySelector('a[href="/p/other/tickets"] .n')?.textContent).toBe('4')
    expect(row.querySelector('[inert]')).toBeNull()
  })

  it('an answer before the fade-out ends waits for it', async () => {
    const { row, name, release } = await openFirst()
    release()
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(row.classList.contains('faded')).toBe(true)
    expect(name()).toBe(boot.project.name)
    await act(() => vi.advanceTimersByTimeAsync(FADE_MS))
    expect(row.classList.contains('faded')).toBe(false)
    expect(name()).toBe('Other lab')
  })

  it("the project button slides to the next name's width", async () => {
    vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('shell-where') ? (this.querySelector('.name')?.textContent?.length ?? 0) * 10 : 0
    })
    const { row, release } = await openFirst()
    release()
    await act(() => vi.advanceTimersByTimeAsync(FADE_MS))
    const button = row.querySelector('.shell-where') as HTMLElement
    expect(button.classList.contains('sliding')).toBe(true)
    expect(button.style.width).toBe('90px')
    await act(() => vi.advanceTimersByTimeAsync(FADE_MS))
    expect(button.classList.contains('sliding')).toBe(false)
    expect(button.style.width).toBe('')
  })

  // Mutation: the fade-out's cleanup without `setFadingOut(false)`; the row keeps the frame it held, and this fails
  it("a move back before the fade-out ends draws the project's fresh frame", async () => {
    const { row, name } = await openFirst()
    act(() => { void go('/p/demo/tickets') })
    await act(() => vi.advanceTimersByTimeAsync(FADE_MS * 3))
    expect(row.classList.contains('faded')).toBe(false)
    expect(name()).toBe(boot.project.name)
    expect(row.querySelector('a[href="/p/demo/tickets"] .n')?.textContent).toBe('9')
  })
})
