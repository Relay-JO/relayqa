// oneFrame.test.tsx: a move between pages draws the page alone (.claude/rules/architecture.md § Performance). The
// app's own routes open a page, then move to another: the person's row stays the same element and is never removed,
// and the move sends the next page's read alone, with the project's frame when it enters a project. The frame's other
// reads (the session, the lookups, the bell) load once, when the app opens.
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { MemoryRouter, useNavigate, type NavigateFunction } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AppRoutes } from '../components/AppRoutes'
import { LanguageProvider } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { SessionProvider } from '../lib/SessionContext'
import { member, routeOf, settle, stubFetch } from './fixtures'
import { ANSWERS } from './pageAnswers'

/** The router's move, taken from inside the tree. */
let go: NavigateFunction

/** Hand the test the router's move. */
function Mover() {
  go = useNavigate()
  return null
}

/** Return the reads among calls, each by its key in the table of answers, sorted. */
function readsOf(calls: unknown[][]): string[] {
  return calls
    .filter(([, init]) => ((init as RequestInit | undefined)?.method ?? 'GET') === 'GET')
    .map(([url]) => {
      const path = new URL(url as string, 'http://stand-in').pathname
      return routeOf(ANSWERS, 'GET', path) ?? `GET ${path} (no answer)`
    })
    .sort()
}

/** Open `from`, move to `to`, and return what the move did to the bar and the reads it sent. */
async function move(from: string, to: string) {
  const fetch = stubFetch({ ...ANSWERS, 'GET /api/me': member })
  const { container } = render(
    <LanguageProvider><MemoryRouter initialEntries={[from]}>
      <SessionProvider><Mover /><AppRoutes /></SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
  await waitFor(() => expect(container.querySelector('.shell-bar')).not.toBeNull())
  await settle(fetch)
  const bar = container.querySelector('.shell-bar')
  const row = container.querySelector('.shell-bar2')
  const before = fetch.mock.calls.length
  let removed = false
  let emptied = false
  let stale = false
  const left = from.match(/^\/p\/[^/]+/)?.[0]
  const watch = new MutationObserver(() => {
    if (!container.contains(bar)) removed = true
    // the project's row never comes in empty
    if (container.querySelector('.shell-bar2')?.childElementCount === 0) emptied = true
    // once the move began, the row never leads to the project left
    if (left && !to.startsWith(left) && container.querySelector(`.shell-bar2 a[href="${left}"], .shell-bar2 a[href^="${left}/"]`)) stale = true
  })
  watch.observe(container, { childList: true, subtree: true })
  act(() => { void go(to) })
  await settle(fetch)
  watch.disconnect()
  return {
    sameBar: container.querySelector('.shell-bar') === bar,
    removed,
    emptied,
    stale,
    row: container.querySelector('.shell-bar2'),
    sameRow: row !== null && container.querySelector('.shell-bar2') === row,
    reads: readsOf(fetch.mock.calls.slice(before)),
  }
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('a move draws the page alone', () => {
  it('entering a project keeps the person\'s row and draws the project\'s under it', async () => {
    const moved = await move(pathOf('home'), pathOf('tickets', { slug: 'demo' }))
    expect(moved).toMatchObject({ sameBar: true, removed: false, emptied: false })
    expect(moved.row).not.toBeNull()
    expect(moved.reads).toEqual(['GET /api/p/{slug}/board', 'GET /api/p/{slug}/bootstrap', 'GET /api/p/{slug}/counts'])
  })

  it('leaving a project keeps the person\'s row and takes the project\'s away', async () => {
    const moved = await move(pathOf('tickets', { slug: 'demo' }), pathOf('home'))
    expect(moved).toMatchObject({ sameBar: true, removed: false, row: null })
    expect(moved.reads).toEqual(['GET /api/me/home'])
  })

  // C6: the row and its tabs stay; the values fade, and the row never empties
  it('another project keeps both rows and reads its frame', async () => {
    const moved = await move(pathOf('tickets', { slug: 'demo' }), pathOf('tickets', { slug: 'other' }))
    expect(moved).toMatchObject({ sameBar: true, removed: false, emptied: false, sameRow: true, stale: false })
    expect(moved.row?.querySelector('a[href="/p/other/tickets"]')).not.toBeNull()
    expect(moved.reads).toEqual(['GET /api/p/{slug}/board', 'GET /api/p/{slug}/bootstrap', 'GET /api/p/{slug}/counts'])
  })

  // from My tasks: it is the first page to need the lookups, which the session asks for once, the first time
  it('a page to a page outside a project sends its read alone', async () => {
    const moved = await move(pathOf('tasks'), pathOf('home'))
    expect(moved).toMatchObject({ sameBar: true, removed: false })
    expect(moved.reads).toEqual(['GET /api/me/home'])
  })

  it('a page to a page inside a project sends its read alone (the positive twin: today\'s move that already works)', async () => {
    const moved = await move(pathOf('round', { slug: 'demo' }), pathOf('tickets', { slug: 'demo' }))
    expect(moved).toMatchObject({ sameBar: true, removed: false, sameRow: true })
    expect(moved.reads).toEqual(['GET /api/p/{slug}/board'])
  })
})
