// emailOff.test.tsx: the page a notifications message's "Turn them off" link opens turns them off
// once, with no sign-in, and "Turn back on" turns them on again.
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../../i18n/language'
import { SessionProvider } from '../../../lib/SessionContext'
import { refusal, stubFetch } from '../../../test/fixtures'
import { TestRoutes } from '../../../test/testRoutes'
import { EmailOffPage } from './EmailOffPage'

const NOBODY = refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first')

function renderAt(path: string) {
  return render(
    <LanguageProvider><MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <TestRoutes pages={{ emailOff: <EmailOffPage />, signIn: <div>sign in</div> }} />
      </SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
}

const writes = (fn: ReturnType<typeof stubFetch>) =>
  fn.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${url}`).filter((call) => !call.startsWith('GET'))

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('the turn-off page', () => {
  it('turns notification emails off once the link opens, and on again', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'POST /api/email-off/{link}': { email: 'lina@example.com', on: false },
      'POST /api/email-off/{link}/on': { email: 'lina@example.com', on: true } })
    renderAt('/email-off/T0KEN')
    expect(await screen.findByText('Notification emails are off')).toBeTruthy()
    expect(screen.getByText(/no longer be emailed to lina@example\.com/)).toBeTruthy()
    expect(writes(fetch)).toEqual(['POST /api/email-off/T0KEN'])
    await user.click(screen.getByRole('button', { name: 'Turn back on' }))
    expect(await screen.findByText('Notification emails are on')).toBeTruthy()
    expect(writes(fetch)).toEqual(['POST /api/email-off/T0KEN', 'POST /api/email-off/T0KEN/on'])
    expect(screen.getByRole('button', { name: 'Turn off' })).toBeTruthy()
  })

  it('says a link that names no account', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'POST /api/email-off/{link}': refusal(404, 'EMAIL_OFF_LINK_INVALID',
      "This link turns off no account's notification emails") })
    renderAt('/email-off/T0KEN')
    expect((await screen.findByRole('alert')).textContent).toContain("This link turns off no account's notification emails")
  })
})
