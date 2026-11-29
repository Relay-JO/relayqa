/** Email switch changes and a saved server keep the session in step with the saved settings: the invitation's
 * capability, and the tool's address My agents writes in each client's setup. */
import { useState } from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../../i18n/language'
import { SessionProvider, useSession } from '../../../lib/SessionContext'
import type { ToolSettings } from '../../../lib/types'
import { EMAIL_ON, admin, refusal, stubFetch } from '../../../test/fixtures'
import { EmailPart } from './EmailPart'

/** Draw the real settings state and expose the capability the invitation dialog reads from its session. */
function Settings({ on }: { on: boolean }) {
  const { me } = useSession()
  const [settings, setSettings] = useState<ToolSettings>({
    open_sign_up: false, email: { ...EMAIL_ON, state: on ? 'on' : 'off' },
  })
  return <>
    <output data-testid="email-capability">{String(me?.email_on)}</output>
    <output data-testid="tool-address">{String(me?.tool_address)}</output>
    <EmailPart settings={settings} onSaved={setSettings} />
  </>
}

/** Open settings with an established session, as when the admin moves there from their project. */
async function openSettings(on: boolean) {
  render(<LanguageProvider><MemoryRouter><SessionProvider><Settings on={on} /></SessionProvider></MemoryRouter></LanguageProvider>)
  await waitFor(() => expect(screen.getByTestId('email-capability').textContent).toBe(String(on)))
}

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

it.each([false, true])('updates the invitation capability when email changes from %s', async (on) => {
  const user = userEvent.setup()
  const fetch = stubFetch({ 'GET /api/me': { ...admin, email_on: on },
    'PUT /api/admin/settings/email': { open_sign_up: false, email: { ...EMAIL_ON, state: on ? 'off' : 'on' } } })
  await openSettings(on)
  await user.click(screen.getByRole('switch', { name: 'Email on' }))
  await waitFor(() => expect(screen.getByRole('switch', { name: 'Email on' }).getAttribute('aria-checked')).toBe(String(!on)))
  expect(screen.getByTestId('email-capability').textContent).toBe(String(!on))
  expect(fetch.mock.calls.filter(([url]) => url === '/api/me')).toHaveLength(1)
})

it('keeps the session capability when the switch is refused', async () => {
  const user = userEvent.setup()
  stubFetch({ 'GET /api/me': { ...admin, email_on: true },
    'PUT /api/admin/settings/email': refusal(403, 'ADMIN_ONLY', 'Only the admin may do this') })
  await openSettings(true)
  await user.click(screen.getByRole('switch', { name: 'Email on' }))
  expect(await screen.findByText('Only the admin may do this')).toBeTruthy()
  expect(screen.getByTestId('email-capability').textContent).toBe('true')
})

it("puts a saved tool's address in the session, without reading it again", async () => {
  const user = userEvent.setup()
  const fetch = stubFetch({ 'GET /api/me': { ...admin, email_on: true, tool_address: EMAIL_ON.tool_address },
    'PUT /api/admin/settings/mail-server': { open_sign_up: false, email: { ...EMAIL_ON, tool_address: 'https://qa.other.example' } } })
  await openSettings(true)
  expect(screen.getByTestId('tool-address').textContent).toBe(EMAIL_ON.tool_address)
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  const address = screen.getByLabelText("The tool's address")
  await user.clear(address)
  await user.type(address, 'https://qa.other.example')
  await user.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => expect(screen.getByTestId('tool-address').textContent).toBe('https://qa.other.example'))
  expect(fetch.mock.calls.filter(([url]) => url === '/api/me')).toHaveLength(1)
})
