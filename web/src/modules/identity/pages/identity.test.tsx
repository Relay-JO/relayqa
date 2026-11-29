// identity.test.tsx: the first run sends nothing while the two passwords differ and
// puts a rejection beside its field, the sign-in shows the server's one message and leads to the first run when it is
// not done, "My account" changes the profile, and the UI language follows the account.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../../i18n/language'
import { setBell } from '../../../lib/bell'
import { SessionProvider } from '../../../lib/SessionContext'
import type { Agent, SecurityEvent, SecurityLog } from '../../../lib/types'
import { admin, byUrl, findToast, member, refusal, settle, stubFetch, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { TestRoutes } from '../../../test/testRoutes'
import { AccountPage } from './AccountPage'
import { FirstRunPage } from './FirstRunPage'
import { SignInPage } from './SignInPage'

const NOBODY = refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first')

function renderAt(path: string) {
  return render(
    <LanguageProvider><MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <TestRoutes pages={{
          root: <div>the tool</div>, adminProjects: <div>the home of the admin</div>,
          signIn: <SignInPage />, firstRun: <FirstRunPage />, account: <AccountPage tab="profile" />,
          accountSecurity: <AccountPage tab="security" />, accountAgents: <AccountPage tab="agents" />,
        }} />
      </SessionProvider>
    </MemoryRouter></LanguageProvider>,
  )
}

const sent = (fn: ReturnType<typeof stubFetch>) => fn.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${url}`)
const bodyOf = (fn: ReturnType<typeof stubFetch>, call: string) =>
  JSON.parse(fn.mock.calls.find(([url, init]) => `${init?.method ?? 'GET'} ${url}` === call)![1]!.body as string)

afterEach(() => {
  vi.unstubAllGlobals()
  act(() => setBell(null))
  localStorage.clear()
})

/** Fill the first-run form, with the two passwords given. */
async function fillFirstRun(user: ReturnType<typeof userEvent.setup>, password: string, confirm: string) {
  await user.type(await screen.findByLabelText('Setup code'), 'K7QF-2M9X-AAAA-BBBB-CCCC')
  await user.type(screen.getByLabelText('Name'), 'Omar')
  await user.type(screen.getByLabelText('Email'), 'omar@example.com')
  await user.type(screen.getByLabelText('Password'), password)
  await user.type(screen.getByLabelText('Confirm the password'), confirm)
}

describe('the first run', () => {
  it('with two different passwords shows "The two passwords do not match" and sends nothing', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'create_admin', open_sign_up: false, email_on: false }, 'POST /api/first-run/admin': admin })
    renderAt('/first-run')
    await fillFirstRun(user, 'one password', 'another one')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(screen.getByRole('alert').textContent).toBe('The two passwords do not match')
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual([])
    // the twin: once the two match, the same button sends one password, and the tool opens
    await user.clear(screen.getByLabelText('Confirm the password'))
    await user.type(screen.getByLabelText('Confirm the password'), 'one password')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText(/the home of the admin/)).toBeTruthy()
    expect(bodyOf(fetch, 'POST /api/first-run/admin')).toEqual({
      setup_code: 'K7QF-2M9X-AAAA-BBBB-CCCC', name: 'Omar', email: 'omar@example.com', password: 'one password' })
  })

  it('puts a wrong setup code beside its field', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'create_admin', open_sign_up: false, email_on: false },
      'POST /api/first-run/admin': refusal(403, 'SETUP_CODE_INVALID', 'The setup code is wrong') })
    renderAt('/first-run')
    await fillFirstRun(user, 'one password', 'one password')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    const error = await screen.findByRole('alert')
    expect(error.textContent).toBe('The setup code is wrong')
    expect(error.previousElementSibling).toBe(screen.getByLabelText('Setup code'))
  })

  it('once done, leads to the sign-in', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false } })
    renderAt('/first-run')
    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
  })
})

describe('the sign-in', () => {
  it("shows the server's one message for a wrong email or password, then signs in", async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'POST /api/sign-in': refusal(401, 'SIGN_IN_FAILED', 'The email or the password is wrong') }
    stubFetch(routes)
    renderAt('/sign-in')
    await user.type(await screen.findByLabelText('Email'), 'omar@example.com')
    await user.type(screen.getByLabelText('Password'), 'not the password')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect((await screen.findByRole('alert')).textContent).toBe('The email or the password is wrong')
    routes['POST /api/sign-in'] = admin
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByText(/the home of the admin/)).toBeTruthy()
  })

  // Mutation: give the warning tone back to `SIGN_IN_LOCKED` alone in `SignInPage`; the paused attempt then draws as danger.
  it('shows a pause by address as a warning, and a wrong password as a refusal', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'POST /api/sign-in': refusal(401, 'SIGN_IN_FAILED', 'The email or the password is wrong') }
    stubFetch(routes)
    renderAt('/sign-in')
    await user.type(await screen.findByLabelText('Email'), 'omar@example.com')
    await user.type(screen.getByLabelText('Password'), 'not the password')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect((await screen.findByRole('alert')).className).toContain('t-danger')
    routes['POST /api/sign-in'] = refusal(429, 'SIGN_IN_ADDRESS_PAUSED',
      'Too many failed sign-ins from this address. Try again in a minute')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    await waitFor(() => expect(screen.getByRole('alert').textContent).toBe(
      'Too many failed sign-ins from this address. Try again in a minute'))
    expect(screen.getByRole('alert').className).toContain('t-warning')
  })

  // Mutation: remove `REQUEST_LIMIT_REACHED` from the warning tones in `SignInPage`; the limit then draws as danger.
  it('shows the request limit as a warning', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'POST /api/sign-in': refusal(429, 'REQUEST_LIMIT_REACHED', 'Too many requests. Try again in 12 seconds') })
    renderAt('/sign-in')
    await user.type(await screen.findByLabelText('Email'), 'omar@example.com')
    await user.type(screen.getByLabelText('Password'), 'a password')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect((await screen.findByRole('alert')).textContent).toBe('Too many requests. Try again in 12 seconds')
    expect(screen.getByRole('alert').className).toContain('t-warning')
  })

  it('leads to the first run while no account exists', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'create_admin', open_sign_up: false, email_on: false } })
    renderAt('/sign-in')
    expect(await screen.findByLabelText('Setup code')).toBeTruthy()
  })
})

/** Open a section of the account's card by its "Edit", and return the section as drawn open. */
async function openSection(user: ReturnType<typeof userEvent.setup>, name: string) {
  const section = await screen.findByRole('form', { name })
  await user.click(within(section).getByRole('button', { name: 'Edit' }))
  // the section is drawn again when it opens (its key holds that): the one found before is gone
  return screen.getByRole('form', { name })
}

describe('"My account"', () => {
  it('opens on a card about you, with what you hold, and no fact of 0', async () => {
    stubFetch({ 'GET /api/me': { ...admin, projects: 3, agents: 0 } })
    renderAt('/account')
    const card = (await screen.findByRole('heading', { level: 1 })).closest('.acc-you') as HTMLElement
    // the invitations that wait come in the bell's answer, which the bar's bell shares
    act(() => setBell({ notifications: [], unread: 0, invitations_waiting: 1 }))
    expect(within(card).getByRole('heading', { level: 1 }).textContent).toBe('عمر الخطيبAdmin')
    expect(within(card).getByText('omar@example.com')).toBeTruthy()
    expect(card.querySelector('.acc-you-facts')!.textContent).toBe('3 projects1 invitation waits')
    expect(within(card).queryByText(/agent/)).toBeNull()
    await settle()
  })

  it("draws a member's card without the admin's badge", async () => {
    stubFetch({ 'GET /api/me': member })
    renderAt('/account')
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe(member.name)
  })

  it('saves the name alone from Profile', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': { ...admin, stall_days: 3 }, 'PUT /api/me/profile': { ...admin, name: 'Omar K', stall_days: 3 } })
    renderAt('/account')
    const section = await openSection(user, 'Profile')
    const name = within(section).getByLabelText('Name')
    await user.clear(name)
    await user.type(name, 'Omar K')
    await user.click(within(section).getByRole('button', { name: 'Save' }))
    expect(await findToast(/Profile saved/)).toBeTruthy()
    // the session's language and days go with the name, unchanged
    expect(bodyOf(fetch, 'PUT /api/me/profile')).toEqual({ name: 'Omar K', lang: 'en', stall_days: 3, time_zone: null })
    // saved, the section reads its new name
    expect(within(screen.getByRole('form', { name: 'Profile' })).getByText('Omar K')).toBeTruthy()
    expect(screen.queryByLabelText('Name')).toBeNull()
  })

  it('saves a picked time zone from Preferences, and automatic as null', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': admin, 'PUT /api/me/profile': admin })
    renderAt('/account')
    const saveZone = async (zone: RegExp) => {
      const section = await openSection(user, 'Preferences')
      await user.click(within(section).getByRole('button', { name: /Time zone/ }))
      await user.click(screen.getByRole('option', { name: zone }))
      await user.click(within(section).getByRole('button', { name: 'Save' }))
      await waitFor(() => expect(screen.queryByRole('button', { name: /Time zone/ })).toBeNull())
    }
    await saveZone(/^Cairo, UTC/)
    await saveZone(/^Automatic from your browser/)
    const bodies = fetch.mock.calls.filter(([url]) => url === '/api/me/profile').map(([, init]) => JSON.parse(init!.body as string))
    expect(bodies.map((body) => body.time_zone)).toEqual(['Africa/Cairo', null])
  })

  it('reads the zone in Preferences: automatic with its zone, or the zone picked', async () => {
    stubFetch({ 'GET /api/me': admin })
    renderAt('/account')
    expect(await screen.findByText('Automatic from your browser · Amman, UTC+3')).toBeTruthy()
  })

  it('reads a picked zone in Preferences by its name alone', async () => {
    stubFetch({ 'GET /api/me': { ...admin, time_zone: 'Asia/Dubai', time_zone_picked: true } })
    renderAt('/account')
    expect(await screen.findByText('Dubai, UTC+4')).toBeTruthy()
  })

  it('keeps a picked zone this browser\'s list does not name', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': { ...admin, time_zone: 'Asia/Kolkata', time_zone_picked: true } })
    renderAt('/account')
    const section = await openSection(user, 'Preferences')
    expect(within(section).getByRole('button', { name: /Time zone/ }).textContent).toContain('Kolkata, UTC+5:30')
  })

  // Decides whether the zone list can be the tool's `Select` (a comment on the field once said it could not).
  it('reaches a time zone by its first letters, on the open list and on the closed button', async () => {
    // the letters reach the list with no pause between them: React Aria forgets them 1 s after the last, and a busy
    // machine once spent that second between two letters
    const user = userEvent.setup({ delay: null })
    stubFetch({ 'GET /api/me': admin })
    renderAt('/account')
    const section = await openSection(user, 'Preferences')
    const zone = within(section).getByRole('button', { name: /Time zone/ })
    await user.click(zone)
    // the letters go where the focus is: wait for it on the open list, then back on the button
    await waitFor(() => expect(screen.getByRole('listbox').contains(document.activeElement)).toBe(true))
    await user.keyboard('Cai')
    expect(document.activeElement?.textContent).toMatch(/^Cairo, UTC/)
    await user.keyboard('{Escape}')
    await waitFor(() => expect(document.activeElement).toBe(zone))
    await user.keyboard('Ath')
    expect(zone.textContent).toContain('Athens, UTC')
  })

  it('saves the language and the stall\'s days from Preferences', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': { ...admin, stall_days: 3 }, 'PUT /api/me/profile': { ...admin, stall_days: 5 } })
    renderAt('/account')
    const section = await openSection(user, 'Preferences')
    const days = within(section).getByLabelText('Tell me about a ticket in my hands after') as HTMLInputElement
    expect(days.value).toBe('3')  // the person's own days, not the default 7
    await user.clear(days)
    expect(days.value).toBe('')  // a cleared field stays empty for the next number, never "0"
    await user.type(days, '5')
    await user.click(within(section).getByRole('button', { name: 'Save' }))
    expect(await findToast(/Preferences saved/)).toBeTruthy()
    expect(bodyOf(fetch, 'PUT /api/me/profile')).toEqual({ name: admin.name, lang: 'en', stall_days: 5, time_zone: null })
  })

  it('puts a stall of 31 days under its own field', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': admin,
      'PUT /api/me/profile': refusal(422, 'STALL_DAYS_OUT_OF_RANGE', 'Write a number from 1 to 30', { minimum: 1, maximum: 30 }) })
    renderAt('/account')
    const section = await openSection(user, 'Preferences')
    const days = within(section).getByLabelText('Tell me about a ticket in my hands after')
    await user.clear(days)
    await user.type(days, '31')
    await user.click(within(section).getByRole('button', { name: 'Save' }))
    const error = await screen.findByRole('alert')
    expect(error.textContent).toBe('Write a number from 1 to 30')
    expect(section.contains(error)).toBe(true)
    expect(screen.getByRole('form', { name: 'Profile' }).contains(error)).toBe(false)
  })

  it('puts a wrong current password beside its field when the email changes', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': admin, 'PUT /api/me/email': refusal(403, 'PASSWORD_WRONG', 'The current password is wrong') })
    renderAt('/account')
    const email = within(await openSection(user, 'Email'))
    await user.type(email.getByLabelText('New email'), 'omar.k@example.com')
    await user.type(email.getByLabelText('Current password'), 'not it')
    await user.click(email.getByRole('button', { name: 'Change email' }))
    expect((await screen.findByRole('alert')).textContent).toBe('The current password is wrong')
  })

  it('clears the refusal and the form once the email change goes through, even to the same email', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin,
      'PUT /api/me/email': refusal(403, 'PASSWORD_WRONG', 'The current password is wrong') }
    stubFetch(routes)
    renderAt('/account')
    const email = within(await openSection(user, 'Email'))
    await user.type(email.getByLabelText('New email'), 'OMAR@example.com')
    await user.type(email.getByLabelText('Current password'), 'not it')
    await user.click(email.getByRole('button', { name: 'Change email' }))
    await screen.findByRole('alert')
    routes['PUT /api/me/email'] = admin  // the server lower-cases it: the account's email is the one it had
    await user.click(email.getByRole('button', { name: 'Change email' }))
    expect(await findToast(/Your email changed/)).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
    // the change went through: the section closed
    expect(within(screen.getByRole('form', { name: 'Email' })).queryByLabelText('Current password')).toBeNull()
  })

  it('with email on, a changed email waits and may be cancelled', async () => {
    const user = userEvent.setup()
    const on = { ...admin, email_on: true }
    const waits = { ...on, email_waiting: { email: 'omar.k@example.com', expires_at: '2026-10-11T09:00:00+00:00' } }
    const fetch = stubFetch({ 'GET /api/me': on, 'PUT /api/me/email': waits, 'DELETE /api/me/email-confirmation': on })
    renderAt('/account')
    const email = within(await openSection(user, 'Email'))
    await user.type(email.getByLabelText('New email'), 'omar.k@example.com')
    await user.type(email.getByLabelText('Current password'), 'the one')
    await user.click(email.getByRole('button', { name: 'Change email' }))
    expect(await findToast(/We sent a confirmation link to the new address/)).toBeTruthy()
    const section = within(screen.getByRole('form', { name: 'Email' }))
    expect(section.getByText('Waiting for confirmation')).toBeTruthy()
    expect(section.getByText('omar.k@example.com')).toBeTruthy()
    await user.click(section.getByRole('link', { name: 'Cancel the change' }))
    expect(await findToast(/The change of email was cancelled/)).toBeTruthy()
    expect(sent(fetch)).toContain('DELETE /api/me/email-confirmation')
    expect(within(screen.getByRole('form', { name: 'Email' })).queryByText('Waiting for confirmation')).toBeNull()
  })

  it('picks how often notifications are emailed, saved at once', async () => {
    const user = userEvent.setup()
    const on = { ...admin, email_on: true }
    const fetch = stubFetch({ 'GET /api/me': on, 'PUT /api/me/notify-every': { ...on, notify_every: 360 } })
    renderAt('/account')
    const list = await screen.findByRole('button', { name: /Email me my notifications/ })
    expect(list.textContent).toContain('Every 15 minutes')
    await user.click(list)
    await user.click(screen.getByRole('option', { name: 'Every 6 hours' }))
    expect(await findToast(/Your notifications come every 6 hours at most/)).toBeTruthy()
    expect(sent(fetch).filter((call) => call === 'PUT /api/me/notify-every')).toHaveLength(1)
    expect(bodyOf(fetch, 'PUT /api/me/notify-every')).toEqual({ every: 360 })
  })

  it('picks "Off" for the notifications by email: saved as null, with its own toast', async () => {
    const user = userEvent.setup()
    const on = { ...admin, email_on: true }
    const fetch = stubFetch({ 'GET /api/me': on, 'PUT /api/me/notify-every': { ...on, notify_every: null } })
    renderAt('/account')
    await user.click(await screen.findByRole('button', { name: /Email me my notifications/ }))
    await user.click(screen.getByRole('option', { name: 'Off' }))
    expect(await findToast(/Your notifications are no longer emailed/)).toBeTruthy()
    expect(bodyOf(fetch, 'PUT /api/me/notify-every')).toEqual({ every: null })
  })

  it('shows no interval while email is off', async () => {
    stubFetch({ 'GET /api/me': admin })
    renderAt('/account')
    await screen.findByRole('form', { name: 'Email' })
    expect(screen.queryByLabelText('Email me my notifications')).toBeNull()
  })

  it('with email off, the email changes at once', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': admin, 'PUT /api/me/email': { ...admin, email: 'omar.k@example.com' } })
    renderAt('/account')
    const email = within(await openSection(user, 'Email'))
    await user.type(email.getByLabelText('New email'), 'omar.k@example.com')
    await user.type(email.getByLabelText('Current password'), 'the one')
    await user.click(email.getByRole('button', { name: 'Change email' }))
    expect(await findToast(/Your email changed/)).toBeTruthy()
    expect(within(screen.getByRole('form', { name: 'Email' })).getByText('omar.k@example.com')).toBeTruthy()
  })

  it('sends a new password only when it is typed the same twice', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': admin, 'PUT /api/me/password': undefined })
    renderAt('/account')
    const password = within(await openSection(user, 'Password'))
    await user.type(password.getByLabelText('Current password'), 'the old one')
    await user.type(password.getByLabelText('New password'), 'a new password')
    await user.type(password.getByLabelText('Confirm the password'), 'a new passwrod')
    await user.click(password.getByRole('button', { name: 'Change' }))
    expect(screen.getByRole('alert').textContent).toBe('The two passwords do not match')
    expect(sent(fetch)).not.toContain('PUT /api/me/password')
    await user.clear(password.getByLabelText('Confirm the password'))
    await user.type(password.getByLabelText('Confirm the password'), 'a new password')
    await user.click(password.getByRole('button', { name: 'Change' }))
    expect(await findToast(/Password changed/)).toBeTruthy()
    expect(bodyOf(fetch, 'PUT /api/me/password')).toEqual({ current_password: 'the old one', new_password: 'a new password' })
  })

  it('reads each section, and "Edit" opens one at a time, with "Cancel" and the act where "Edit" stood', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': { ...admin, stall_days: 3 } })
    renderAt('/account')
    expect((await screen.findAllByRole('form')).map((f) => f.getAttribute('aria-label'))).toEqual(['Profile', 'Preferences', 'Email', 'Password'])
    const profile = screen.getByRole('form', { name: 'Profile' })
    expect(within(profile).getAllByRole('button').map((b) => b.textContent)).toEqual(['Edit'])
    expect(within(profile).getByText(admin.name)).toBeTruthy()
    expect(within(profile).queryByRole('textbox')).toBeNull()
    await user.click(within(profile).getByRole('button', { name: 'Edit' }))
    expect(within(screen.getByRole('form', { name: 'Profile' })).getAllByRole('button').map((b) => b.textContent)).toEqual(['Cancel', 'Save'])
    await user.click(within(screen.getByRole('form', { name: 'Email' })).getByRole('button', { name: 'Edit' }))
    expect(within(screen.getByRole('form', { name: 'Profile' })).getAllByRole('button').map((b) => b.textContent)).toEqual(['Edit'])
    expect(screen.queryByLabelText('Name')).toBeNull()
    expect(screen.getByLabelText('New email')).toBeTruthy()
  })

  it('drops what was typed when a section is cancelled', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': admin })
    renderAt('/account')
    const first = await openSection(user, 'Profile')
    const typed = within(first).getByLabelText('Name')
    await user.clear(typed)
    await user.type(typed, 'Someone else')
    await user.click(within(first).getByRole('button', { name: 'Cancel' }))
    const again = await openSection(user, 'Profile')
    expect((within(again).getByLabelText('Name') as HTMLInputElement).value).toBe(admin.name)
  })

  it('sends a person who is not signed in to the sign-in', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false } })
    renderAt('/account')
    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
  })
})

describe('"My agents"', () => {
  beforeEach(() => {
    // the stand-in lays nothing out, and has no scrolling into view: a new token moves the page to the card
    Element.prototype.scrollIntoView = vi.fn()
  })
  const TOKEN = 'rqa_made-up-for-the-test-iMnKtE'
  const claude: Agent = {
    id: 9, name: 'Claude', drafts_on: false, display_name: "Claude (Omar's agent)", token_issued_at: '2026-10-02T10:00:00+00:00',
    token_ending: 'iMnK', token_revoked_at: null, last_used_at: null, projects: ['Demo shop'],
  }
  const scout: Agent = { ...claude, id: 10, name: 'Scout', display_name: "Scout (Omar's agent)", token_issued_at: null, token_ending: null, projects: [] }
  /** The card "Connect an agent", once the list is drawn. */
  const findCard = async () => (await screen.findByRole('heading', { name: 'Connect an agent' })).closest('.connect-agent') as HTMLElement
  /** The card's first box of lines, the one that holds the token. */
  const tokenBox = (card: HTMLElement) => card.querySelector('pre.code')!.closest('.secret') as HTMLElement
  /** The list's row of an agent: its name shows in the card's agent switch too. */
  const rowOf = async (name: string) => within(await screen.findByRole('table')).getByText(name).closest('tr')!

  it("creates an agent and fills the card's lines with its token once", async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/agents': [], 'POST /api/me/agents': scout,
      'POST /api/me/agents/{agent_id}/token': { agent: { ...scout, token_issued_at: '2026-10-10T10:00:00+00:00' }, token: TOKEN } }
    const fetch = stubFetch(routes)
    renderAt('/account/agents')
    expect(await screen.findByText('You have no agents yet')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'New agent' }))
    await user.type(screen.getByLabelText('Agent name'), 'Scout')
    // the dialog says how the timeline will name it, with its owner
    expect(screen.getByText(/Shown in the timeline as Scout \(عمر الخطيب's agent\)/)).toBeTruthy()
    routes['GET /api/me/agents'] = [{ ...scout, token_issued_at: '2026-10-10T10:00:00+00:00', token_ending: TOKEN.slice(-4) }]
    await user.click(screen.getByRole('button', { name: 'Create' }))
    const card = await findCard()
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(bodyOf(fetch, 'POST /api/me/agents')).toEqual({ name: 'Scout' })
    expect(within(card).getByRole('alert').textContent).toMatch(/Copy it now\. Once you leave this page/)
    const lines = card.querySelector('pre.code')!.textContent!
    expect(lines).toContain(TOKEN)
    await user.click(within(tokenBox(card)).getByRole('button', { name: 'Copy' }))
    expect(await navigator.clipboard.readText()).toBe(lines)
    expect(await findToast(/Lines copied/)).toBeTruthy()
    expect(sent(fetch).filter((call) => call.includes('/token'))).toEqual(['POST /api/me/agents/10/token'])
  })

  it("once the page is left, the lines show the token's last 4 characters", async () => {
    stubFetch({ 'GET /api/me': admin, 'GET /api/me/agents': [claude] })
    renderAt('/account/agents')
    const card = await findCard()
    expect(card.querySelector('pre.code')!.textContent).toContain('rqa_…iMnK')
    expect(within(tokenBox(card)).getByRole('button', { name: 'New token' })).toBeTruthy()
    expect(within(tokenBox(card)).queryByRole('button', { name: 'Copy' })).toBeNull()
    expect(within(card).queryByRole('alert')).toBeNull()
    expect(document.body.textContent).not.toContain(TOKEN)
  })

  it('a new token over an active one asks first', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': admin, 'GET /api/me/agents': [claude, scout],
      'POST /api/me/agents/{agent_id}/token': { agent: claude, token: TOKEN } })
    const posts = () => sent(fetch).filter((call) => call.startsWith('POST'))
    renderAt('/account/agents')
    await user.click(within(tokenBox(await findCard())).getByRole('button', { name: 'New token' }))
    const dialog = screen.getByRole('dialog', { name: 'Create a new agent token for Claude?' })
    expect(within(dialog).getByText(/Claude's current agent token stops at once in all its projects/)).toBeTruthy()
    expect(posts()).toEqual([])
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(posts()).toEqual([])
    // the positive twin: the same button, then the dialog's own action fills Claude's lines
    await user.click(within(tokenBox(await findCard())).getByRole('button', { name: 'New token' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'New token' }))
    await waitFor(async () => expect((await findCard()).querySelector('pre.code')!.textContent).toContain(TOKEN))
    expect(posts()).toEqual(['POST /api/me/agents/9/token'])
    expect(screen.queryByRole('dialog')).toBeNull()
    // the token is Claude's alone. Mutation: `whole = issued ? issued.token : null` in ConnectAgent.tsx shows it here.
    await user.click(within(await findCard()).getByRole('radio', { name: 'Scout' }))
    const card = await findCard()
    expect(card.textContent).not.toContain(TOKEN)
    expect(within(tokenBox(card)).getByRole('button', { name: 'New token' })).toBeTruthy()
  })

  it("a revoked token leaves the card's lines", async () => {
    // Mutation: MyAgents' `ended` keeps `issued`; the dead token stays in the lines under "Copy it now".
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/agents': [scout],
      'POST /api/me/agents/{agent_id}/token': { agent: { ...scout, token_issued_at: '2026-10-10T10:00:00+00:00' }, token: TOKEN },
      'POST /api/me/agents/{agent_id}/token/revoke': scout }
    stubFetch(routes)
    renderAt('/account/agents')
    const card = await findCard()
    routes['GET /api/me/agents'] = [{ ...scout, token_issued_at: '2026-10-10T10:00:00+00:00', token_ending: TOKEN.slice(-4) }]
    await user.click(within(tokenBox(card)).getByRole('button', { name: 'New token' }))
    await waitFor(async () => expect((await findCard()).textContent).toContain(TOKEN))
    routes['GET /api/me/agents'] = [{ ...scout, token_revoked_at: '2026-10-11T10:00:00+00:00' }]
    await user.click(within(await rowOf('Scout')).getByRole('button', { name: 'Revoke token' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Revoke token' }))
    expect(await findToast(/Scout's agent token was revoked/)).toBeTruthy()
    await waitFor(async () => expect((await findCard()).textContent).not.toContain(TOKEN))
    expect(within(await findCard()).queryByRole('alert')).toBeNull()
  })

  it.each([
    ['https://qa.example.com', 'https://qa.example.com', 'The address is from Tool settings.'],
    [null, window.location.origin, "Taken from your browser's address"],
  ])("the lines carry the tool's address (saved: %s), or the browser's", async (saved, address, said) => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': { ...admin, tool_address: saved }, 'GET /api/me/agents': [claude] })
    renderAt('/account/agents')
    await user.click(within(await findCard()).getByRole('tab', { name: 'Codex' }))
    const card = await findCard()
    expect(card.querySelectorAll('pre.code')[1].textContent).toContain(`url = "${address}/mcp"`)
    expect(card.textContent).toContain(said)
  })

  it("flips an agent's draft setting from its row, and says so", async () => {
    const user = userEvent.setup()
    const drafting = { ...claude, drafts_on: true }
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/agents': [drafting], 'PATCH /api/me/agents/{agent_id}/drafts': { ...claude } }
    const fetch = stubFetch(routes)
    renderAt('/account/agents')
    const flip = await screen.findByRole('switch', { name: 'Its checks' })
    expect(flip.getAttribute('aria-checked')).toBe('true')
    expect(screen.getByText('Drafts')).toBeTruthy()
    expect(document.querySelector('.hint-line')!.textContent).toMatch(/one agent token at a time\. Drafts: every check this agent writes waits/)
    routes['GET /api/me/agents'] = [claude]
    await user.click(flip)
    expect(bodyOf(fetch, 'PATCH /api/me/agents/9/drafts')).toEqual({ on: false })
    expect(await findToast(/written directly from now on/)).toBeTruthy()
    expect(await screen.findByText('Direct')).toBeTruthy()
    expect(screen.getByRole('switch', { name: 'Its checks' }).getAttribute('aria-checked')).toBe('false')
  })

  it('a flip on its way holds the switch', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': admin, 'GET /api/me/agents': [claude], 'PATCH /api/me/agents/{agent_id}/drafts': claude })
    renderAt('/account/agents')
    const flip = await screen.findByRole('switch', { name: 'Its checks' }) as HTMLButtonElement
    let answer: (response: Response) => void = () => {}
    fetch.mockImplementationOnce(() => new Promise<Response>((resolve) => { answer = resolve }))
    await user.click(flip)
    expect(flip.disabled).toBe(true)
    answer(new Response(JSON.stringify({ ...claude, drafts_on: true }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    await waitFor(() => expect(flip.disabled).toBe(false))
  })

  it('counts a new agent on the card', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/agents': [], 'POST /api/me/agents': scout,
      'POST /api/me/agents/{agent_id}/token': { agent: scout, token: TOKEN } }
    const fetch = stubFetch(routes)
    renderAt('/account/agents')
    await user.click(await screen.findByRole('button', { name: 'New agent' }))
    await user.type(screen.getByLabelText('Agent name'), 'Scout')
    routes['GET /api/me'] = { ...admin, agents: 1 }
    await user.click(screen.getByRole('button', { name: 'Create' }))
    expect(await screen.findByText('1 agent')).toBeTruthy()
    expect(sent(fetch).filter((call) => call === 'GET /api/me')).toHaveLength(2)
  })

  it('asks before revoking an agent token, and sends nothing until the answer', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/agents': [claude, scout],
      'POST /api/me/agents/{agent_id}/token/revoke': { ...claude, token_issued_at: null } }
    const fetch = stubFetch(routes)
    renderAt('/account/agents')
    const row = await rowOf('Claude')
    // an agent with a token offers its revocation, one without offers a new token
    expect(within(row).queryByRole('button', { name: 'New token' })).toBeNull()
    expect(within(await rowOf('Scout')).getByRole('button', { name: 'New token' })).toBeTruthy()
    expect(within(row).getByText(/Member of Demo shop/)).toBeTruthy()
    await user.click(within(row).getByRole('button', { name: 'Revoke token' }))
    const dialog = screen.getByRole('dialog', { name: "Revoke Claude's agent token?" })
    expect(within(dialog).getByText(/Claude stops at once in all its projects/)).toBeTruthy()
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual([])
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual([])
    // the positive twin: the same button, then the dialog's own action
    await user.click(within(row).getByRole('button', { name: 'Revoke token' }))
    routes['GET /api/me/agents'] = [{ ...claude, token_issued_at: null, token_revoked_at: '2026-10-10T10:00:00+00:00' }, scout]
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Revoke token' }))
    expect(await findToast(/Claude's agent token was revoked/)).toBeTruthy()
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual(['POST /api/me/agents/9/token/revoke'])
    await waitFor(() => expect(within(screen.getByRole('table')).getAllByRole('button', { name: 'New token' })).toHaveLength(2))
  })

  it('asks before retiring an agent, and sends the retirement only from the dialog', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/agents': [claude, scout],
      'POST /api/me/agents/{agent_id}/retire': undefined }
    const fetch = stubFetch(routes)
    renderAt('/account/agents')
    const row = await rowOf('Claude')
    await user.click(within(row).getByRole('button', { name: 'Retire' }))
    const dialog = screen.getByRole('dialog', { name: 'Retire Claude?' })
    expect(within(dialog).getByText(/Claude stops at once and leaves every project/)).toBeTruthy()
    // Cancel sends nothing
    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual([])
    // the positive twin: the same button, then the dialog's own action; the list is read again, without Claude
    await user.click(within(row).getByRole('button', { name: 'Retire' }))
    routes['GET /api/me/agents'] = [scout]
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Retire' }))
    expect(await findToast(/Claude was retired/)).toBeTruthy()
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual(['POST /api/me/agents/9/retire'])
    await waitFor(() => expect(screen.queryByText('Claude')).toBeNull())
    expect(sent(fetch).filter((call) => call === 'GET /api/me/agents')).toHaveLength(2)
    // the card at the page's head counts the agents: the session is read again
    expect(sent(fetch).filter((call) => call === 'GET /api/me')).toHaveLength(2)
  })

  it('renames an agent, and puts a rejection under the field', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/agents': [claude],
      'PATCH /api/me/agents/{agent_id}': refusal(403, 'AGENT_NOT_YOURS', "Only the agent's owner may do this") }
    const fetch = stubFetch(routes)
    renderAt('/account/agents')
    await user.click(await screen.findByRole('button', { name: 'Rename' }))
    const field = screen.getByLabelText('Agent name') as HTMLInputElement
    expect(field.value).toBe('Claude')
    await user.type(field, ' 2')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByText("Only the agent's owner may do this")).toBeTruthy()
    routes['PATCH /api/me/agents/{agent_id}'] = { ...claude, name: 'Claude 2' }
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(bodyOf(fetch, 'PATCH /api/me/agents/9')).toEqual({ name: 'Claude 2' })
  })
})

describe('the UI language follows the account', () => {
  it("takes the account's language on arrival, and saves a switch to the account", async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': { ...admin, lang: 'ar', stall_days: 3 },
      'PUT /api/me/profile': { ...admin, lang: 'en', stall_days: 3 } })
    renderAt('/')
    // the browser started in English; the account says Arabic
    await waitFor(() => expect(document.documentElement.lang).toBe('ar'))
    // arriving saves nothing back (the frame reads the bell beside the session)
    expect(sent(fetch).filter((call) => !call.startsWith('GET '))).toEqual([])
    await user.click(screen.getByRole('button', { name: /اللغة/ }))
    await user.click(screen.getByRole('menuitemradio', { name: 'English' }))
    await waitFor(() => expect(sent(fetch)).toContain('PUT /api/me/profile'))
    // the switch keeps the person's stall days: the server would take a missing one as 7
    expect(bodyOf(fetch, 'PUT /api/me/profile')).toEqual({ name: admin.name, lang: 'en', stall_days: 3, time_zone: null })
  })

  it('with nobody signed in, a switch stays in the browser', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY })
    renderAt('/')
    await user.click(await screen.findByRole('button', { name: /Language/ }))
    await user.click(screen.getByRole('menuitemradio', { name: 'العربية' }))
    expect(document.documentElement.lang).toBe('ar')
    expect(sent(fetch).filter((call) => !call.startsWith('GET '))).toEqual([])
  })
})

describe('"My sign-ins" on the Security tab', () => {
  const signIn = (id: number, name_en: string, detail: string | null, ip: string | null): SecurityEvent => ({
    id, at: '2026-10-10T09:00:00+00:00', event_type: 'sign_in', name_ar: 'تسجيل دخول', name_en, done_by: 3,
    done_by_name: 'عمر الخطيب', subject_id: null, subject_name: null, project_slug: null, ip, detail,
  })

  it('lists the attempts, newest first, with the way out of one that is not theirs', async () => {
    stubFetch({ 'GET /api/me': admin, 'GET /api/me/security-log': {
      events: [signIn(2, 'Failed sign-in', 'omar@example.com', '203.0.113.7'), signIn(1, 'Signed in', null, '198.51.100.4')],
      total: 2, projects: [] } })
    renderAt('/account/security')
    expect(await screen.findByText('Failed sign-in')).toBeTruthy()
    const rows = screen.getAllByRole('row').map((row) => row.textContent)
    expect(rows[0]).toContain('203.0.113.7')
    expect(rows[1]).toContain('Signed in')
    // the person's own attempts: when, what and from where, with no column for who (it is them) or the detail, and no head row
    expect(screen.queryAllByRole('columnheader')).toHaveLength(0)
    expect(screen.getByText(/A sign-in you did not make\?/)).toBeTruthy()
    expect(document.querySelector('.pager')).toBeNull()  // two lines: no pager
  })

  /** The person's sign-ins, 11 of them: the first page holds one line, and the second another. */
  const TWO_PAGES = {
    '/api/me/security-log?offset=0&limit=10': { events: [signIn(2, 'Signed in', null, '198.51.100.4')], total: 11, projects: [] },
    '/api/me/security-log?offset=10&limit=10': { events: [signIn(1, 'Failed sign-in', 'omar@example.com', '203.0.113.7')], total: 11, projects: [] },
  }

  it('asks for the page a number names, with its offset and the lines chosen', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': admin, 'GET /api/me/security-log': byUrl<SecurityLog>(TWO_PAGES) })
    renderAt('/account/security')
    expect(await screen.findByText('Signed in')).toBeTruthy()
    expect(screen.getByText('1–10 of 11')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    expect(await screen.findByText('Failed sign-in')).toBeTruthy()
    expect(screen.queryByText('Signed in')).toBeNull()  // a page replaces the page, it does not add under it
    expect(sent(fetch)).toContain('GET /api/me/security-log?offset=10&limit=10')
  })

  it('keeps the page read when the next one fails, and shows the page last asked for', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = { 'GET /api/me': admin, 'GET /api/me/security-log': byUrl<SecurityLog>(TWO_PAGES) }
    const answer = stubFetch(routes)
    // the second page is slow, so the person goes back to the first while it is on its way
    let release!: (page: Response) => void
    const slow = new Promise<Response>((resolve) => { release = resolve })
    vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => (url.includes('offset=10') ? slow : answer(url, init))))
    renderAt('/account/security')
    expect(await screen.findByText('Signed in')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    await user.click(screen.getByRole('button', { name: 'Page 1' }))
    // a refusal that sends nobody away (a lost session would send the person to sign in, and that is tested elsewhere)
    release(refusal(403, 'PERMISSION_DENIED', 'Not allowed now'))
    await waitFor(() => expect(screen.getByText('Signed in')).toBeTruthy())
    expect(screen.queryByText('Not allowed now')).toBeNull()  // an older ask's answer is dropped
    // the twin: a page that answers at once shows, with no error
    vi.stubGlobal('fetch', stubFetch(routes))
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    expect(await screen.findByText('Failed sign-in')).toBeTruthy()
    expect(screen.queryByText('Not allowed now')).toBeNull()
  })

  it('drops the answer of a page asked before the one last asked', async () => {
    const user = userEvent.setup()
    const answer = stubFetch({ 'GET /api/me': admin, 'GET /api/me/security-log': byUrl<SecurityLog>(TWO_PAGES) })
    let release!: (page: Response) => void
    const slow = new Promise<Response>((resolve) => { release = resolve })
    vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => (url.includes('offset=10') ? slow : answer(url, init))))
    renderAt('/account/security')
    expect(await screen.findByText('Signed in')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    await user.click(screen.getByRole('button', { name: 'Page 1' }))
    release(await answer('/api/me/security-log?offset=10&limit=10'))
    await waitFor(() => expect(screen.queryByText('Failed sign-in')).toBeNull())
    expect(screen.getByText('Signed in')).toBeTruthy()  // the page last asked for stays
  })

  it('says so when nothing is recorded', async () => {
    stubFetch({ 'GET /api/me': admin, 'GET /api/me/security-log': { events: [], total: 0, projects: [] } })
    renderAt('/account/security')
    expect(await screen.findByText('Nothing recorded yet.')).toBeTruthy()
  })
})

describe('"My account" inside a project', () => {
  /** Open the account page as a page of the project's frame, the way main.tsx routes it. */
  const renderInProject = (path: string, routes: StubRoutes) =>
    openAt(path, { account: <AccountPage tab="profile" />, accountSecurity: <AccountPage tab="security" /> }, routes)

  it('keeps the side menu, and its tabs stay inside the project', async () => {
    renderInProject('/p/demo/account', { 'GET /api/me': admin, 'GET /api/me/security-log': { events: [], total: 0, projects: [] } })
    expect(await screen.findByRole('heading', { level: 1 })).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Project' })).toBeTruthy()  // the side menu
    expect(document.querySelectorAll('.shell')).toHaveLength(1)  // the page is drawn in the project's frame, not in a second one
    expect(within(screen.getByRole('navigation', { name: 'My account' })).getByRole('link', { name: 'My sign-ins' }).getAttribute('href')).toBe('/p/demo/account/security')
    await settle()
  })

  it('opens from the person menu of a project inside that project, and from outside one with no project', async () => {
    const user = userEvent.setup()
    renderInProject('/p/demo/account', { 'GET /api/me': admin })
    await user.click(await screen.findByRole('button', { name: /Omar|عمر/ }))
    expect(screen.getByRole('menuitem', { name: 'My account' }).getAttribute('href')).toBe('/p/demo/account')
    await settle()
  })
})
