// confirmEmail.test.tsx: the page a new email's confirmation link opens sends its one write once,
// and says the email changed, or that the link no longer works.
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../../i18n/language'
import { SessionProvider } from '../../../lib/SessionContext'
import { refusal, stubFetch } from '../../../test/fixtures'
import { TestRoutes } from '../../../test/testRoutes'
import { ConfirmEmailPage } from './ConfirmEmailPage'

const NOBODY = refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first')

function renderAt(path: string) {
  return render(
    <LanguageProvider><MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <TestRoutes pages={{ confirmEmail: <ConfirmEmailPage />, signIn: <div>sign in</div> }} />
      </SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
}

const writes = (fn: ReturnType<typeof stubFetch>) =>
  fn.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${url}`).filter((call) => !call.startsWith('GET'))

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('the confirm-email page', () => {
  it('confirms the email once when the link opens', async () => {
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'POST /api/email-confirmations/{link}': { email: 'lina.saad@example.org' } })
    renderAt('/confirm-email/T0KEN')
    expect(await screen.findByText('Your email changed.')).toBeTruthy()
    expect(screen.getByText(/You now sign in with lina\.saad@example\.org\./)).toBeTruthy()
    expect(writes(fetch)).toEqual(['POST /api/email-confirmations/T0KEN'])
  })

  it('says a dead link no longer works', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'POST /api/email-confirmations/{link}': refusal(410, 'EMAIL_CONFIRMATION_INVALID',
      'This link no longer works: it was used, cancelled, or it expired after 24 hours. Change your email again from My account') })
    renderAt('/confirm-email/T0KEN')
    expect((await screen.findByRole('alert')).textContent).toContain('This link no longer works.')
  })
})
