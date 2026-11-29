// sessionZone.test.tsx: an automatic zone follows the browser — the session shows the browser's zone at once and
// tells the server when the two differ, a zone the person picked is left alone, and nobody signed in reads the browser's.
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { admin, stubFetch } from '../test/fixtures'
import { browserZone, fmtTime, setTimeZone } from './format'
import { SessionProvider, useSession } from './SessionContext'

/** A moment that reads 00:59 in Amman, the suite's browser, and 06:59 in Tokyo. */
const MOMENT = '2026-10-05T21:59:00Z'

/** Draw who the session holds and a time as the UI shows it, with the way out. */
function Person() {
  const { me, signOut } = useSession()
  return <><div>{me?.name ?? 'nobody'}</div><div>{fmtTime(MOMENT)}</div><button onClick={() => void signOut()}>out</button></>
}

function renderSession() {
  render(<LanguageProvider><MemoryRouter><SessionProvider><Person /></SessionProvider></MemoryRouter></LanguageProvider>)
}

const zoneCalls = (fn: ReturnType<typeof stubFetch>) =>
  fn.mock.calls.filter(([url]) => url === '/api/me/browser-zone').map(([, init]) => JSON.parse(init!.body as string))

afterEach(() => {
  vi.unstubAllGlobals()
  setTimeZone(browserZone())
  localStorage.clear()
})

describe('the session and the browser\'s zone', () => {
  it('tells the server the browser\'s zone once for an automatic zone', async () => {
    const fetch = stubFetch({ 'GET /api/me': { ...admin, time_zone: 'Mars/Nowhere', time_zone_picked: false },
      'PUT /api/me/browser-zone': { ...admin, time_zone: browserZone(), time_zone_picked: false } })
    renderSession()
    await screen.findByText(admin.name)
    await waitFor(() => expect(zoneCalls(fetch)).toEqual([{ time_zone: browserZone() }]))
  })

  it('shows an automatic zone in the browser\'s at once, not in the zone the account last held', async () => {
    const stub = stubFetch({ 'GET /api/me': { ...admin, time_zone: 'Asia/Tokyo', time_zone_picked: false } })
    vi.stubGlobal('fetch', (url: string, init?: RequestInit) =>
      (url === '/api/me/browser-zone' ? new Promise(() => {}) : stub(url, init)))  // the server's answer never comes
    renderSession()
    await screen.findByText(admin.name)
    expect(screen.getByText('00:59')).toBeTruthy()
  })

  it('leaves a picked zone alone, and shows every time in it', async () => {
    const fetch = stubFetch({ 'GET /api/me': { ...admin, time_zone: 'Asia/Tokyo', time_zone_picked: true } })
    renderSession()
    await screen.findByText(admin.name)
    expect(zoneCalls(fetch)).toEqual([])
    expect(screen.getByText('06:59')).toBeTruthy()
  })

  it('goes back to the browser\'s zone when the person signs out', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': { ...admin, time_zone: 'Asia/Tokyo', time_zone_picked: true }, 'POST /api/sign-out': undefined })
    renderSession()
    await screen.findByText(admin.name)
    await user.click(screen.getByRole('button', { name: 'out' }))
    await screen.findByText('nobody')
    expect(screen.getByText('00:59')).toBeTruthy()
  })

  it('takes no late answer of the zone once the person signed out', async () => {
    const user = userEvent.setup()
    let answer = () => {}
    const held = new Promise<void>((resolve) => { answer = resolve })
    const stub = stubFetch({ 'GET /api/me': { ...admin, time_zone: 'Mars/Nowhere', time_zone_picked: false },
      'POST /api/sign-out': undefined, 'PUT /api/me/browser-zone': { ...admin, time_zone: browserZone(), time_zone_picked: false } })
    const sent = vi.fn(async (url: string, init?: RequestInit) => {
      if (url === '/api/me/browser-zone') await held
      return stub(url, init)
    })
    vi.stubGlobal('fetch', sent)
    renderSession()
    await screen.findByText(admin.name)
    await user.click(screen.getByRole('button', { name: 'out' }))
    await screen.findByText('nobody')
    answer()
    await waitFor(() => expect(stub.mock.calls.some(([url]) => url === '/api/me/browser-zone')).toBe(true))
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(screen.getByText('nobody')).toBeTruthy()
  })
})
