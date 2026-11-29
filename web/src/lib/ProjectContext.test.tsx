// ProjectContext.test.tsx: the frame's two halves keep the newest answer, and stop what is on its way when the project
// changes or the frame goes (as useLoad does for a page).
import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { ProjectProvider, useProjectLoad } from './ProjectContext'
import { markStale } from './stale'

/** One read the frame sent, which the test answers when it chooses. */
interface Asked { path: string; signal: AbortSignal | null | undefined; answer: (body: unknown) => void }

let asked: Asked[] = []

beforeEach(() => {
  asked = []
  vi.stubGlobal('fetch', vi.fn((path: string, init: RequestInit) => new Promise<Response>((resolve) => {
    asked.push({ path, signal: init.signal, answer: (body) => resolve(new Response(JSON.stringify(body), { status: 200 })) })
  })))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

/** Draw the open project's slug and its open ticket count, as the frame gives them. */
function Counts() {
  const { project } = useProjectLoad()
  return <p>{project === null ? 'none' : `${project.slug} ${project.boot.open_ticket_count}`}</p>
}

function Frame({ slug }: { slug: string }) {
  return <LanguageProvider><ProjectProvider slug={slug}><Counts /></ProjectProvider></LanguageProvider>
}

/** Answer the `n`-th read (from 0) whose path ends with `end`. */
async function answer(end: string, n: number, body: unknown) {
  const reads = asked.filter((a) => a.path.endsWith(end))
  await act(async () => reads[n].answer(body))
}

describe("the frame's halves", () => {
  // Mutation: in ProjectContext's `useInOrder`, drop `mine === latest.current &&` before `take`; this goes red.
  it('keep the newest of two refreshes of one project, whatever order they land in', async () => {
    render(<Frame slug="a" />)
    await answer('/api/p/a/bootstrap', 0, {})
    await answer('/api/p/a/counts', 0, { open_ticket_count: 1 })
    expect(screen.getByText('a 1')).toBeTruthy()
    act(() => { void markStale('POST /api/p/{slug}/nodes') })
    act(() => { void markStale('POST /api/p/{slug}/nodes') })
    await answer('/api/p/a/counts', 2, { open_ticket_count: 3 })
    await answer('/api/p/a/counts', 1, { open_ticket_count: 2 })
    expect(screen.getByText('a 3')).toBeTruthy()
  })

  it("drop a late answer of a project left, even after coming back to it", async () => {
    const view = render(<Frame slug="a" />)
    view.rerender(<Frame slug="b" />)
    view.rerender(<Frame slug="a" />)
    await answer('/api/p/a/bootstrap', 1, {})
    await answer('/api/p/a/counts', 1, { open_ticket_count: 2 })
    expect(screen.getByText('a 2')).toBeTruthy()
    await answer('/api/p/a/bootstrap', 0, {})
    await answer('/api/p/a/counts', 0, { open_ticket_count: 1 })
    expect(screen.getByText('a 2')).toBeTruthy()
  })

  // Mutation: in `useInOrder`'s cleanup, delete `controller.abort()`; this goes red.
  it('stop their reads on their way when the project changes, and when the frame goes', () => {
    const view = render(<Frame slug="a" />)
    const first = [...asked]
    expect(first.map((a) => a.signal?.aborted)).toEqual([false, false])
    view.rerender(<Frame slug="b" />)
    expect(first.map((a) => a.signal?.aborted)).toEqual([true, true])
    view.unmount()
    expect(asked.slice(2).map((a) => a.signal?.aborted)).toEqual([true, true])
  })
})
