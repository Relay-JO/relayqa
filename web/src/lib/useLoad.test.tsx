// useLoad.test.tsx: a page's read is named once, by its key; a language chosen while a page is open reads its data again,
// because the server words some of it (a round's title, a lookup's name); the old data stays on screen until the new arrives.
import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider, useLanguage } from '../i18n/language'
import { useLoad } from './useLoad'

/** A stand-in that answers every call with one agent named by how many calls came. */
function stubAgents() {
  const fetch = vi.fn(async (_path: string, _init?: RequestInit) => new Response(JSON.stringify([{ name: `read ${fetch.mock.calls.length}` }]), { status: 200 }))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

/** Draw what the read answers, and a button that chooses the other language. */
function Page() {
  const { setLang } = useLanguage()
  const { data } = useLoad('GET /api/me/agents', {})
  return <><p>{data?.[0].name ?? 'loading'}</p><button onClick={() => setLang('ar')}>arabic</button></>
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('a read after a language change', () => {
  it('reads again when the language changes, and not before', async () => {
    const fetch = stubAgents()
    render(<LanguageProvider><Page /></LanguageProvider>)
    expect(await screen.findByText('read 1')).toBeTruthy()
    expect(fetch).toHaveBeenCalledTimes(1)
    act(() => screen.getByRole('button', { name: 'arabic' }).click())
    await waitFor(() => expect(screen.getByText('read 2')).toBeTruthy())
    expect(fetch).toHaveBeenCalledTimes(2)
  })
})

describe('the key is the call', () => {
  /** Read one ticket, or nothing while `code` is null. */
  function Ticket({ code }: { code: string | null }) {
    useLoad('GET /api/p/{slug}/tickets/{code}', code === null ? null : { path: { slug: 'demo', code } })
    return null
  }

  // Mutation: read another path than the key's in `useLoad`; the address below is not the one asked.
  it('asks the path its key names, with its parts filled, and reads again only when the parts change', async () => {
    const fetch = stubAgents()
    const shown = render(<LanguageProvider><Ticket code="BUG-001" /></LanguageProvider>)
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1))
    expect(fetch.mock.calls[0][0]).toBe('/api/p/demo/tickets/BUG-001')
    shown.rerender(<LanguageProvider><Ticket code="BUG-001" /></LanguageProvider>)
    shown.rerender(<LanguageProvider><Ticket code="BUG-002" /></LanguageProvider>)
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2))
    expect(fetch.mock.calls[1][0]).toBe('/api/p/demo/tickets/BUG-002')
  })

  it('asks nothing for null parts', async () => {
    const fetch = stubAgents()
    render(<LanguageProvider><Ticket code={null} /></LanguageProvider>)
    await act(async () => { await Promise.resolve() })
    expect(fetch).not.toHaveBeenCalled()
  })
})

describe('a page read left behind', () => {
  it('stops when its page goes, and shows nothing', () => {
    // mutation — delete `controller.abort()` in useLoad's cleanup; this test fails.
    const fetch = vi.fn((_path: string, _init: RequestInit) => new Promise<Response>(() => {}))
    vi.stubGlobal('fetch', fetch)
    const shown = render(<LanguageProvider><Page /></LanguageProvider>)
    expect(fetch).toHaveBeenCalledTimes(1)
    const signal = fetch.mock.calls[0][1].signal
    expect(signal?.aborted).toBe(false)
    shown.unmount()
    expect(signal?.aborted).toBe(true)
  })
})
