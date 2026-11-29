// openAt.test.tsx: a page test opens its page inside the frame with the standard answers: the
// frame's reads are answered once each and are not the page's calls, a route the test gives wins, and what the page
// sent is read by its operation key.
import { cleanup, screen } from '@testing-library/react'
import { useEffect } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { boot } from './fixtures'
import { openAt } from './openAt'

/** A page that creates a ticket as it opens. */
function Sends() {
  useEffect(() => {
    void fetch('/api/p/demo/tickets', { method: 'POST', body: JSON.stringify({ title: 'x' }) })
  }, [])
  return <p>sent</p>
}

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('a page opened inside the frame', () => {
  it("answers the frame's reads and lists none of them among the page's calls", async () => {
    // mutation: in openAt, leave `FRAME` out of `answered`; the frame's reads are refused and the page never draws
    const opened = openAt('/p/demo/tickets', { tickets: <p>the page</p> })
    expect(await screen.findByText('the page')).toBeTruthy()
    expect(opened.sent('GET /api/p/{slug}/bootstrap')).toHaveLength(1)
    expect(opened.sent('GET /api/me')).toHaveLength(1)
    expect(opened.calls()).toEqual([])
  })

  it('reads what the page sent by its key, and a route the test gives wins', async () => {
    // mutation: in openAt, `{ ...routes, ...FRAME }`; the frame's own answer wins and the project's name is Demo's
    // the frame draws its counts' answer over its shell's, and the standard counts answer is the whole `boot`
    const another = { ...boot, project: { ...boot.project, name: 'Another' } }
    const opened = openAt('/p/demo/tickets', { tickets: <Sends /> }, {
      'GET /api/p/{slug}/bootstrap': another,
      'GET /api/p/{slug}/counts': another,
      'POST /api/p/{slug}/tickets': new Response(null, { status: 204 }),
    })
    expect(await screen.findByText('sent')).toBeTruthy()
    await vi.waitFor(() => expect(opened.calls()).toEqual(['POST /api/p/demo/tickets']))
    expect(opened.sent('POST /api/p/{slug}/tickets').map((call) => call.body)).toEqual([{ title: 'x' }])
    // mutation: in openAt, ignore `address`; the call to demo's tickets is read at another project's address too
    expect(opened.sent('POST /api/p/{slug}/tickets', '/api/p/demo/tickets')).toHaveLength(1)
    expect(opened.sent('POST /api/p/{slug}/tickets', '/api/p/other/tickets')).toEqual([])
    expect((await screen.findAllByText('Another')).length).toBeGreaterThan(0)
  })
})
