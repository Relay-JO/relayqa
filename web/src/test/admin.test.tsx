// admin.test.tsx: the admin's pages — the admin lands on the projects overview, their home, with a
// side menu that holds the Admin group alone when they have no project; the overview names an owner for a project with
// none; the accounts page suspends with one of two actions, shows a reset link once and offers nothing on the admin's
// own row; the settings page opens sign-up; and the pages of a forgotten password give one message for every email.
// The sign-up link: made on the accounts page, shown once, and the page it opens.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { SessionProvider } from '../lib/SessionContext'
import type { AccountMemberships, AdminAccount, Notification, OwnerCandidate, ProjectOverview, SignUpLink, ToolSettings } from '../lib/types'
import { EMAIL_NOT_SET, EMAIL_ON, admin, findToast, member, refusal, stubFetch, type StubRoutes } from './fixtures'
import { TestRoutes } from './testRoutes'
import { AdminAccountsPage } from '../modules/admin/pages/AdminAccountsPage'
import { AdminProjectsPage } from '../modules/admin/pages/AdminProjectsPage'
import { AdminSettingsPage } from '../modules/admin/pages/AdminSettingsPage'
import { ForgotPasswordPage } from '../modules/identity/pages/ForgotPasswordPage'
import { ResetPasswordPage } from '../modules/identity/pages/ResetPasswordPage'
import { SignInPage } from '../modules/identity/pages/SignInPage'
import { SignUpPage } from '../modules/identity/pages/SignUpPage'

const NOBODY = refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first')
const NO_PROJECTS = { projects: [], last_project: null, invitations: [] }
const NO_BELL = { notifications: [], unread: 0, invitations_waiting: 0 }
const SEEN = '2026-10-10T09:00:00+00:00'

const project = (slug: string, name: string, over: Partial<ProjectOverview> = {}): ProjectOverview => ({
  slug, name, owners: [{ name: 'Sara', suspended: false }], member_count: 3, row_count: 1200, attachment_bytes: 5_242_880,
  has_active_owner: true, named_owner: null, ...over,
})
const account = (id: number, name: string, over: Partial<AdminAccount> = {}): AdminAccount => ({
  person_id: id, name, email: `${name}@example.com`, is_admin: false, suspended_at: null, agent_count: 0,
  membership_count: 1, last_sign_in_at: SEEN, reset_asked_at: null, ...over,
})

/** What every admin page asks for besides its own data: who is signed in, their projects, and the bell. */
const asAdmin = { 'GET /api/me': admin, 'GET /api/me/projects': NO_PROJECTS, 'GET /api/me/notifications': NO_BELL }

function renderAt(path: string) {
  return render(
    <LanguageProvider><MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <TestRoutes pages={{
          projects: <div>my projects</div>, home: <div>home</div>, tasks: <div>my tasks</div>, signIn: <SignInPage />, signUp: <SignUpPage />, signUpByLink: <SignUpPage />,
          forgotPassword: <ForgotPasswordPage />, resetByLink: <ResetPasswordPage />, adminAccounts: <AdminAccountsPage />,
          adminSettings: <AdminSettingsPage />,
          adminProjects: { outside: <AdminProjectsPage />, project: <div>the overview inside a project</div> },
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
  localStorage.clear()
})

describe("the admin's home", () => {
  it('an admin with no membership lands on the overview after sign-in, and the menu holds no project page', async () => {
    const user = userEvent.setup()
    const routes: StubRoutes = {
      'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false }, 'POST /api/sign-in': admin,
      'GET /api/me/projects': NO_PROJECTS, 'GET /api/me/notifications': NO_BELL,
      'GET /api/admin/projects': [project('alpha', 'Alpha')],
    }
    stubFetch(routes)
    renderAt('/sign-in')
    await user.type(await screen.findByLabelText('Email'), 'omar@example.com')
    await user.type(screen.getByLabelText('Password'), 'correct horse')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Projects' })).toBeTruthy()
    // outside every project the bar is the bare one, with no project button; the shield holds the admin's pages
    expect(screen.queryByRole('button', { name: /^Project:/ })).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Admin panel' }))
    expect(within(screen.getByRole('menu')).getAllByRole('menuitem').map((entry) => entry.textContent)).toEqual(
      ['Accounts', 'Projects', 'Tool settings', 'Security log'])
  })

  it('a member who signs in lands on Home, never on the overview', async () => {
    // the twin: the same sign-in by a person without the admin mark
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'POST /api/sign-in': member, 'GET /api/me/projects': NO_PROJECTS })
    renderAt('/sign-in')
    await user.type(await screen.findByLabelText('Email'), 'sara@example.com')
    await user.type(screen.getByLabelText('Password'), 'correct horse')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByText('home')).toBeTruthy()
    expect(sent(fetch).filter((call) => call.includes('/api/admin/'))).toEqual([])
  })

  it('a person who is not the admin is sent away from the overview, and asks for nothing of it', async () => {
    const fetch = stubFetch({ 'GET /api/me': member })
    renderAt('/admin/projects')
    expect(await screen.findByText('home')).toBeTruthy()
    expect(sent(fetch).filter((call) => call.includes('/api/admin/'))).toEqual([])
  })

  it("opens inside the admin's own project once they have one, so the side menu holds its pages too", async () => {
    // the session names the project the admin opened last
    stubFetch({ ...asAdmin, 'GET /api/me': { ...admin, last_project: 'demo' } })
    renderAt('/admin/projects')
    expect(await screen.findByText('the overview inside a project')).toBeTruthy()
  })

  it('with no project in the tool, says so and offers "New project"', async () => {
    stubFetch({ ...asAdmin, 'GET /api/admin/projects': [] })
    renderAt('/admin/projects')
    expect(await screen.findByText('No project in the tool yet')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'New project' }).getAttribute('href')).toBe('/projects?new=1')
    expect(screen.queryByRole('table')).toBeNull()
  })
})

describe('the projects overview', () => {
  const orphan = project('orphan', 'Supplier portal', { owners: [{ name: 'Lina', suspended: true }], has_active_owner: false })
  const candidates: OwnerCandidate[] = [{ person_id: 9, name: 'Sara', email: 'sara@example.com', roles: ['tester'] }]
  const grant = { id: 4, person_id: 9, person_name: 'Sara', granted_by_id: 3, granted_by_name: 'Omar', drop_mine: false,
    created_at: SEEN, expires_at: SEEN }
  const routes = () => ({ ...asAdmin, 'GET /api/admin/projects': [project('alpha', 'Alpha'), orphan],
    'GET /api/admin/projects/{slug}/owner-candidates': candidates })

  it('shows each project with its owners, members and size, and "Name owner" only where no owner is active', async () => {
    stubFetch(routes())
    renderAt('/admin/projects')
    await screen.findByText('Supplier portal')
    const rows = screen.getAllByRole('row').slice(1)
    expect(rows.map((row) => row.textContent)).toEqual([
      expect.stringContaining('Alpha'), expect.stringContaining('Supplier portal')])
    expect(rows[0].textContent).toContain('5.0 MB')
    expect(rows[0].textContent).toContain('1,200 rows')
    expect(within(rows[0]).queryByRole('button')).toBeNull()
    expect(rows[1].textContent).toContain('No active owner')
    expect(rows[1].textContent).toContain('Suspended')
    expect(within(rows[1]).getByRole('button', { name: 'Name owner' })).toBeTruthy()
    expect(screen.getByText('Projects: 2 · With no active owner: 1')).toBeTruthy()
  })

  it('names a member, who becomes an owner on accepting', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...routes(), 'POST /api/admin/projects/{slug}/owner': grant })
    renderAt('/admin/projects')
    await user.click(await screen.findByRole('button', { name: 'Name owner' }))
    const dialog = await screen.findByRole('dialog', { name: 'Name an owner for "Supplier portal"' })
    expect(dialog.textContent).toContain('The account of its last owner is suspended: Lina.')
    const name = within(dialog).getByRole('button', { name: 'Name owner' }) as HTMLButtonElement
    expect(name.disabled).toBe(true)  // nobody is chosen yet
    await user.click(await within(dialog).findByRole('radio', { name: /Sara/ }))
    await user.click(name)
    expect(await findToast(/Sara was named owner/)).toContain('They become an owner on accepting.')
    expect(bodyOf(fetch, 'POST /api/admin/projects/orphan/owner')).toEqual({ person_id: 9 })
  })

  it('names a person from outside the project by their email, and puts an unknown email beside its field', async () => {
    const user = userEvent.setup()
    const calls: StubRoutes = { ...routes(),
      'POST /api/admin/projects/{slug}/owner': refusal(404, 'NO_SUCH_ACCOUNT', 'No account has the email nobody@example.com: send the person an invitation link instead') }
    const fetch = stubFetch(calls)
    renderAt('/admin/projects')
    await user.click(await screen.findByRole('button', { name: 'Name owner' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('radio', { name: /A person with an account, not a member/ }))
    await user.type(within(dialog).getByLabelText("Their account's email"), 'nobody@example.com')
    await user.click(within(dialog).getByRole('button', { name: 'Name owner' }))
    const error = await within(dialog).findByRole('alert')
    expect(error.textContent).toBe('No account has this email.')  // the admin invites no one: no word of a link
    expect(bodyOf(fetch, 'POST /api/admin/projects/orphan/owner')).toEqual({ email: 'nobody@example.com' })
  })
})

describe('the accounts page', () => {
  const rows = [
    account(3, 'Omar', { is_admin: true }), account(9, 'Sara', { agent_count: 1 }),
    account(10, 'Ahmed', { reset_asked_at: SEEN }),
    account(11, 'Lina', { suspended_at: SEEN, agent_count: 1, membership_count: 2 }),
    account(12, 'Yusuf', { suspended_at: SEEN, membership_count: 0 }),
  ]
  const memberships: AccountMemberships = { agents: ["Claude (Sara's agent)"], memberships: [
    { project_slug: 'delivery', project_name: 'Delivery app', roles: ['owner', 'developer'], other_owners: [] },
    { project_slug: 'demo', project_name: 'Demo shop', roles: ['tester'], other_owners: [] }] }
  const routes = () => ({ ...asAdmin, 'GET /api/admin/accounts': { accounts: rows, sign_up_links: [] },
    'GET /api/admin/accounts/{person_id}/memberships': memberships })
  /** The row of an account, by the person's name. */
  const rowOf = (name: string) => waitFor(() => {
    const row = screen.getAllByRole('row').find((found) => found.textContent?.includes(`${name}@example.com`))
    if (!row) throw new Error(`no row of ${name} yet`)
    return row
  })

  it("offers each account what fits its state, and nothing on the admin's own row", async () => {
    stubFetch(routes())
    renderAt('/admin/accounts')
    const buttons = async (name: string) => within(await rowOf(name)).queryAllByRole('button').map((button) => button.textContent)
    expect(await buttons('Omar')).toEqual([])
    expect((await rowOf('Omar')).textContent).toContain('Your account')
    expect(await buttons('Sara')).toEqual(['Reset link', 'Suspend'])
    expect(await buttons('Ahmed')).toEqual(['Give link', 'Suspend'])
    expect((await rowOf('Ahmed')).textContent).toContain('Asked for a reset link')
    expect(await buttons('Lina')).toEqual(['Reset link', 'Reactivate', 'Remove'])
    expect(await buttons('Yusuf')).toEqual(['Reset link', 'Reactivate'])  // no membership is left to remove
    expect(screen.getByText(/Accounts: 5 · Suspended: 2/).textContent).toContain('Reset requests that wait for you: 1')
  })

  it('suspends with one of two actions: the account only, or the account and every membership', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...routes(), 'POST /api/admin/accounts/{person_id}/suspend': undefined })
    renderAt('/admin/accounts')
    await user.click(within(await rowOf('Sara')).getByRole('button', { name: 'Suspend' }))
    const dialog = await screen.findByRole('dialog', { name: "Suspend Sara's account" })
    expect(await within(dialog).findByText('Delivery app')).toBeTruthy()
    expect(dialog.textContent).toContain("These agents stop: Claude (Sara's agent).")
    const [only, andRemove] = within(dialog).getAllByRole('radio') as HTMLInputElement[]
    expect([only.checked, andRemove.checked]).toEqual([true, false])
    expect(within(dialog).queryByText(/shows to you as "No active owner"/)).toBeNull()
    await user.click(andRemove)
    // she is the only owner of one of her projects: the dialog says what follows before it happens
    expect(within(dialog).getByText(/shows to you as "No active owner"/)).toBeTruthy()
    await user.click(within(dialog).getByRole('button', { name: 'Suspend, remove' }))
    expect(await findToast(/Sara's account was suspended/)).toContain('They were removed from all projects.')
    expect(bodyOf(fetch, 'POST /api/admin/accounts/9/suspend')).toEqual({ remove_from_projects: true })
  })

  it('"Suspend account" keeps the memberships', async () => {
    // the twin: the first of the two actions sends the other body
    const user = userEvent.setup()
    const fetch = stubFetch({ ...routes(), 'POST /api/admin/accounts/{person_id}/suspend': undefined })
    renderAt('/admin/accounts')
    await user.click(within(await rowOf('Sara')).getByRole('button', { name: 'Suspend' }))
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Delivery app')
    await user.click(within(dialog).getByRole('button', { name: 'Suspend account' }))
    expect(await findToast(/Sara's account was suspended/)).toContain('Their memberships stay.')
    expect(bodyOf(fetch, 'POST /api/admin/accounts/9/suspend')).toEqual({ remove_from_projects: false })
  })

  it('gives a reset link that is shown once, with the word to make sure the person asked', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...routes(), 'POST /api/admin/accounts/{person_id}/reset-link': { token: 'T0KEN', expires_at: SEEN } })
    renderAt('/admin/accounts')
    await user.click(within(await rowOf('Ahmed')).getByRole('button', { name: 'Give link' }))
    const dialog = await screen.findByRole('dialog', { name: 'A reset link for Ahmed' })
    expect(dialog.textContent).toContain(`${window.location.origin}/reset/T0KEN`)
    expect(dialog.textContent).toContain('Make sure the person asked before you send the link.')
    expect(dialog.textContent).toContain('You never see the password.')
    await user.click(within(dialog).getByRole('button', { name: 'Done' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    // read again: the request is closed
    expect(sent(fetch).filter((call) => call === 'GET /api/admin/accounts')).toHaveLength(2)
  })

  it('makes a sign-up link that is shown once, then lists it with "Cancel"', async () => {
    const user = userEvent.setup()
    const waiting: SignUpLink = { id: 4, created_by_name: 'Omar', created_at: SEEN, expires_at: '2099-01-01T09:00:00+00:00', state: 'waiting' }
    let made = false
    const fetch = stubFetch({
      ...routes(),
      'GET /api/admin/accounts': () => ({ accounts: rows, sign_up_links: made ? [waiting] : [] }),
      'POST /api/admin/sign-up-links': () => { made = true; return { link: waiting, token: 'T0KEN' } },
      'POST /api/admin/sign-up-links/{link_id}/cancel': undefined,
    })
    renderAt('/admin/accounts')
    await rowOf('Sara')
    expect(screen.queryByText('Sign-up links')).toBeNull()  // none waits yet
    await user.click(screen.getByRole('button', { name: 'Sign-up link' }))
    const dialog = await screen.findByRole('dialog', { name: 'A sign-up link' })
    expect(dialog.textContent).toContain(`${window.location.origin}/sign-up/T0KEN`)
    expect(dialog.textContent).toContain('with no project')
    // the make itself reloads the list (stale.ts), so "Done" reads nothing more
    await user.click(within(dialog).getByRole('button', { name: 'Done' }))
    expect(await screen.findByText('Sign-up links')).toBeTruthy()
    expect(screen.queryByText(/T0KEN/)).toBeNull()  // never shown again
    expect(sent(fetch)).toContain('POST /api/admin/sign-up-links')
    const linkRow = screen.getAllByRole('row').find((row) => row.textContent?.includes('Not used yet'))!
    expect(linkRow.textContent).toContain('Omar')
    await user.click(within(linkRow).getByRole('button', { name: 'Cancel' }))
    expect(await findToast(/The sign-up link was cancelled/)).toBeTruthy()
  })

  it('reactivates a suspended account, and removes it from all projects only through its dialog', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...routes(), 'POST /api/admin/accounts/{person_id}/reactivate': undefined,
      'GET /api/admin/accounts/{person_id}/memberships': memberships, 'POST /api/admin/accounts/{person_id}/remove-from-projects': undefined })
    renderAt('/admin/accounts')
    await user.click(within(await rowOf('Lina')).getByRole('button', { name: 'Remove Lina from all projects' }))
    const dialog = await screen.findByRole('dialog', { name: 'Remove Lina from all projects' })
    await within(dialog).findByText('Demo shop')
    expect(sent(fetch)).not.toContain('POST /api/admin/accounts/11/remove-from-projects')  // nothing before the dialog's own button
    await user.click(within(dialog).getByRole('button', { name: 'Remove' }))
    expect(await findToast(/Lina was removed from all projects/)).toContain('A project waits for you to name an owner.')
    await user.click(within(await rowOf('Lina')).getByRole('button', { name: 'Reactivate' }))
    expect(await findToast(/Lina's account was reactivated/)).toContain('Their agents work again.')
    expect(sent(fetch)).toContain('POST /api/admin/accounts/11/reactivate')
  })
})

describe('the bell', () => {
  const line = (id: number, kind: Notification['kind'], over: Partial<Notification> = {}): Notification => ({
    id, kind, project_slug: null, project_name: null, done_by_name: 'Omar', done_by_kind: 'human', subject_id: null, subject_name: null,
    needs_answer: false, roles: [], transfer: false, facts: null, ticket_title: null, urgent: false, waits_for_reply: false, important: false, created_at: SEEN, read_at: null, ...over,
  })

  it('tells the admin who asked for a reset link, and leads to the accounts page', async () => {
    const user = userEvent.setup()
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': { open_sign_up: false, email: EMAIL_NOT_SET },
      'GET /api/me/notifications': { unread: 1, invitations_waiting: 0, notifications: [line(1, 'reset_link_asked', { done_by_name: 'Ahmed' })] } })
    renderAt('/admin/settings')
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    const bell = screen.getByRole('menu', { name: 'Notifications' })
    expect(bell.textContent).toContain('Ahmed asked for a password-reset link')
    expect(within(bell).getByRole('link', { name: 'Give link' }).getAttribute('href')).toBe('/admin/accounts')
  })

  it("tells an owner whose account the admin suspended, and what followed in their project", async () => {
    const user = userEvent.setup()
    const about: Partial<Notification> = { project_slug: 'demo', project_name: 'Demo shop', subject_id: 9, subject_name: 'Sara', roles: ['tester'] }
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': { open_sign_up: false, email: EMAIL_NOT_SET }, 'GET /api/me/notifications': { unread: 2, invitations_waiting: 0, notifications: [
      line(2, 'account_suspended_removed', about), line(1, 'account_suspended', about)] } })
    renderAt('/admin/settings')
    await user.click(await screen.findByRole('button', { name: 'Notifications (2)' }))
    const [removed, kept] = [...screen.getByRole('menu', { name: 'Notifications' }).querySelectorAll('.notif')].map((el) => el.textContent)
    expect(removed).toContain('Omar suspended the account of Sara')
    expect(removed).toContain('Their membership in Demo shop ended. They come back only by a new invitation.')
    expect(kept).toContain('Their membership in Demo shop stays, and their agents stopped.')
    expect(kept).toContain('Tester')  // the roles the person had there
  })
})

describe('the tool settings', () => {
  it('opens sign-up with the switch, and says what that means', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': { open_sign_up: false, email: EMAIL_NOT_SET }, 'PUT /api/admin/settings': { open_sign_up: true, email: EMAIL_NOT_SET } })
    renderAt('/admin/settings')
    const toggle = await screen.findByRole('switch', { name: 'Open sign-up' })
    expect(toggle.getAttribute('aria-checked')).toBe('false')
    expect(screen.getByText(/This is the default/)).toBeTruthy()
    await user.click(toggle)
    await waitFor(() => expect(toggle.getAttribute('aria-checked')).toBe('true'))
    expect(screen.getByText(/Anyone who reaches the tool's address can create an account/)).toBeTruthy()
    expect(bodyOf(fetch, 'PUT /api/admin/settings')).toEqual({ open_sign_up: true })
  })

  const settings = (email: ToolSettings['email']) => ({ open_sign_up: false, email })
  const WHEN = '2026-11-06T10:52:00+00:00'

  it('opens the email fields while email is not set, the address taken from the browser', async () => {
    const user = userEvent.setup()
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_NOT_SET) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    expect(part.getByText('Not set')).toBeTruthy()
    expect(part.getByLabelText<HTMLInputElement>("The tool's address").value).toBe(window.location.origin)
    expect(part.getByText(/Taken from your browser's address/)).toBeTruthy()
    const toggle = part.getByRole<HTMLButtonElement>('switch', { name: 'Email on' })
    expect(toggle.disabled).toBe(true)
    await user.hover(toggle.parentElement!)
    await waitFor(() => expect(document.querySelector('.tooltip')?.textContent).toBe('Save the server first'))
    expect(part.getByRole<HTMLButtonElement>('button', { name: 'Send a test message' }).disabled).toBe(true)
    expect(part.getByRole('button', { name: 'Save' })).toBeTruthy()
    expect(part.queryByRole('button', { name: 'Cancel' })).toBeNull()
  })

  it('keeps "Save" closed until the fields the server requires are filled', async () => {
    const user = userEvent.setup()
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_NOT_SET) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    const save = part.getByRole<HTMLButtonElement>('button', { name: 'Save' })
    expect(save.disabled).toBe(true)
    await user.type(part.getByLabelText('Mail server (SMTP)'), 'localhost')
    expect(save.disabled).toBe(true)
    await user.type(part.getByLabelText("Sender's address"), 'qa@localhost.test')
    expect(save.disabled).toBe(false)
  })

  it('saves the mail server, and an empty password keeps the saved one', async () => {
    const user = userEvent.setup()
    const saved = { ...EMAIL_ON, host: 'mail.example.com' }
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'PUT /api/admin/settings/mail-server': settings(saved) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    const host = part.getByLabelText('Mail server (SMTP)')
    await user.clear(host)
    await user.type(host, 'mail.example.com')
    await user.click(part.getByRole('button', { name: 'Save' }))
    await findToast(/Mail server saved/)
    expect(bodyOf(fetch, 'PUT /api/admin/settings/mail-server')).toEqual({
      tool_address: 'https://qa.example.com', host: 'mail.example.com', port: 587, security: 'starttls', user_name: 'qa-mail', password: null, sender: 'qa@example.com',
    })
    expect(part.getByText('mail.example.com:587 · STARTTLS')).toBeTruthy()
    expect(part.queryByLabelText('Mail server (SMTP)')).toBeNull()
  })

  it('sends a password typed in the field', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'PUT /api/admin/settings/mail-server': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    await user.type(part.getByLabelText('Password'), 'new-secret')
    await user.click(part.getByRole('button', { name: 'Save' }))
    await findToast(/Mail server saved/)
    expect(bodyOf(fetch, 'PUT /api/admin/settings/mail-server')).toMatchObject({ password: 'new-secret' })
  })

  it('reads the settings as lines, the password as dots', async () => {
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    expect(part.getByText('On')).toBeTruthy()
    expect(part.getByText('https://qa.example.com')).toBeTruthy()
    expect(part.getByText('smtp.example.com:587 · STARTTLS')).toBeTruthy()
    expect(part.getByText('qa-mail')).toBeTruthy()
    expect(part.getByText('••••••••')).toBeTruthy()
    expect(part.getByText('qa@example.com')).toBeTruthy()
  })

  it('"Cancel" drops what was typed and what was refused', async () => {
    const user = userEvent.setup()
    stubFetch({
      ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON),
      'PUT /api/admin/settings/mail-server': refusal(422, 'TOOL_ADDRESS_INVALID', "The tool's address starts with https:// or http://"),
    })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    const address = part.getByLabelText("The tool's address")
    await user.clear(address)
    await user.type(address, 'qa.example.com')
    await user.click(part.getByRole('button', { name: 'Save' }))
    await part.findByText(/starts with https/)
    await user.click(part.getByRole('button', { name: 'Cancel' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    expect(part.getByLabelText<HTMLInputElement>("The tool's address").value).toBe('https://qa.example.com')
    expect(part.queryByText(/starts with https/)).toBeNull()
  })

  it('turns email off and says what it removed', async () => {
    const user = userEvent.setup()
    const off = { ...EMAIL_ON, state: 'off' as const, turned_off_at: WHEN, removed: 4 }
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'PUT /api/admin/settings/email': settings(off) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('switch', { name: 'Email on' }))
    await findToast(/Email is off/)
    expect(bodyOf(fetch, 'PUT /api/admin/settings/email')).toEqual({ on: false })
    expect(part.getByText(/Email was turned off .* 4 messages waiting to be sent were removed\./)).toBeTruthy()
    expect(part.getByText('Off')).toBeTruthy()
  })

  it('sends a test message and shows its result', async () => {
    const user = userEvent.setup()
    const arrived = { ...EMAIL_ON, last_test: { at: WHEN, to: 'admin@example.com', failure: null } }
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'POST /api/admin/settings/test-message': settings(arrived) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Send a test message' }))
    await findToast(/The test message was sent to admin@example.com/)
    expect(sent(fetch).filter((call) => call === 'POST /api/admin/settings/test-message')).toHaveLength(1)
    expect(part.getByText(/Last test message: arrived, .* to admin@example.com/)).toBeTruthy()
  })

  it('shows why a test message failed, in its line and its toast', async () => {
    const user = userEvent.setup()
    const failed = { ...EMAIL_ON, last_test: { at: WHEN, to: 'admin@example.com', failure: 'Connection refused' } }
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'POST /api/admin/settings/test-message': settings(failed) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Send a test message' }))
    await findToast(/The test message failed: Connection refused/)
    expect(part.getByText(/Last test message: failed, .*: Connection refused/)).toBeTruthy()
  })

  it('reads the tries from the wire, and one message reads right', async () => {
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings({ ...EMAIL_ON, failed: 1, tries: 2, failed_reason: 'Refused', failed_at: WHEN }) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    expect(part.getByRole('alert').textContent).toMatch(/^1 message was not sent after 2 tries\. Last reason, .*: Refused$/)
  })

  it('says how to remove the saved password', async () => {
    const user = userEvent.setup()
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    expect(part.getByText(/clear the user name to remove it/)).toBeTruthy()
  })

  it('shows the failed messages with their last reason', async () => {
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings({ ...EMAIL_ON, failed: 3, failed_reason: 'Connection timed out', failed_at: WHEN }) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    expect(part.getByText('3 messages were not sent')).toBeTruthy()
    expect(part.getByRole('alert').textContent).toContain('Connection timed out')
  })

  /** Hold the next call's answer until the test lets it go. */
  const held = (fetch: ReturnType<typeof stubFetch>) => {
    let answer = (_: Response) => {}
    fetch.mockImplementationOnce(() => new Promise<Response>((resolve) => { answer = resolve }))
    return (body: unknown) => answer(new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }))
  }

  it('a save on its way takes no second save and no "Cancel"', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    const release = held(fetch)
    await user.click(part.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(part.getByRole<HTMLButtonElement>('button', { name: 'Save' }).disabled).toBe(true))
    expect(part.getByRole<HTMLButtonElement>('button', { name: 'Cancel' }).disabled).toBe(true)
    expect(part.getByRole<HTMLButtonElement>('switch', { name: 'Email on' }).disabled).toBe(true)
    release(settings(EMAIL_ON))
    await findToast(/Mail server saved/)
  })

  it('a switch on its way takes no save: the older answer would put old values back', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    const release = held(fetch)
    await user.click(part.getByRole('switch', { name: 'Email on' }))
    const save = part.getByRole<HTMLButtonElement>('button', { name: 'Save' })
    await waitFor(() => expect(save.disabled).toBe(true))
    release(settings({ ...EMAIL_ON, state: 'off' }))
    await findToast(/Email is off/)
    expect(save.disabled).toBe(false)
  })

  it('a test on its way holds the switch and the test button, until its answer', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    const send = part.getByRole<HTMLButtonElement>('button', { name: 'Send a test message' })
    const toggle = part.getByRole<HTMLButtonElement>('switch', { name: 'Email on' })
    const edit = part.getByRole<HTMLButtonElement>('button', { name: 'Edit' })
    const release = held(fetch)
    await user.click(send)
    await waitFor(() => expect(send.disabled).toBe(true))
    expect(toggle.disabled).toBe(true)
    expect(edit.disabled).toBe(true)
    release(settings({ ...EMAIL_ON, last_test: { at: WHEN, to: 'admin@example.com', failure: null } }))
    await findToast(/The test message was sent/)
    expect(send.disabled).toBe(false)
    expect(toggle.disabled).toBe(false)
    expect(edit.disabled).toBe(false)
  })

  it('claims no result for a test whose server another save changed', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'POST /api/admin/settings/test-message': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    const toastsBefore = screen.queryAllByText(/The test message was sent/).length  // a toast outlives its test
    await user.click(part.getByRole('button', { name: 'Send a test message' }))
    await waitFor(() => expect(sent(fetch)).toContain('POST /api/admin/settings/test-message'))
    await waitFor(() => expect(part.getByRole<HTMLButtonElement>('button', { name: 'Send a test message' }).disabled).toBe(false))
    expect(screen.queryAllByText(/The test message was sent/)).toHaveLength(toastsBefore)
  })

  it('tests the saved server alone: the test button waits while the fields are open', async () => {
    const user = userEvent.setup()
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    const send = part.getByRole<HTMLButtonElement>('button', { name: 'Send a test message' })
    expect(send.disabled).toBe(false)
    await user.click(part.getByRole('button', { name: 'Edit' }))
    expect(send.disabled).toBe(true)
    // in the page's text: a touch or a keyboard never reaches a tooltip on a disabled button
    expect(part.getByText('Save the server first')).toBeTruthy()
    await user.click(part.getByRole('button', { name: 'Cancel' }))
    expect(send.disabled).toBe(false)
    expect(part.getByText('The test message goes to your email, admin@example.com.')).toBeTruthy()
  })

  it('closes the password while the user name is empty, so nothing typed is lost', async () => {
    const user = userEvent.setup()
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_NOT_SET) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    const password = part.getByLabelText<HTMLInputElement>('Password')
    expect(password.disabled).toBe(true)
    expect(part.getByText(/Needs a user name/)).toBeTruthy()
    await user.type(part.getByLabelText('User name'), 'qa-mail')
    expect(password.disabled).toBe(false)
    expect(part.queryByText(/Needs a user name/)).toBeNull()
    await user.type(password, 'secret')
    await user.clear(part.getByLabelText('User name'))
    expect(password.disabled).toBe(true)
    expect(password.value).toBe('')
  })

  it('stops showing a saved password once the user name is cleared', async () => {
    const user = userEvent.setup()
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    const password = part.getByLabelText<HTMLInputElement>('Password')
    expect(password.placeholder).not.toBe('')
    await user.clear(part.getByLabelText('User name'))
    expect(password.placeholder).toBe('')
    expect(part.getByText(/A save without one keeps no password/)).toBeTruthy()
  })

  it("keeps a refused field's message when the switch then works", async () => {
    const user = userEvent.setup()
    stubFetch({
      ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'PUT /api/admin/settings/email': settings({ ...EMAIL_ON, state: 'off' }),
      'PUT /api/admin/settings/mail-server': refusal(422, 'TOOL_ADDRESS_INVALID', "The tool's address starts with https:// or http://"),
    })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    await user.click(part.getByRole('button', { name: 'Save' }))
    await part.findByText(/starts with https/)
    await user.click(part.getByRole('switch', { name: 'Email on' }))
    await findToast(/Email is off/)
    expect(part.getByText(/starts with https/)).toBeTruthy()
  })

  it('shows a refused switch in the part', async () => {
    const user = userEvent.setup()
    stubFetch({
      ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON),
      'PUT /api/admin/settings/email': refusal(409, 'MAIL_SERVER_NOT_SET', 'Save the mail server first'),
    })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('switch', { name: 'Email on' }))
    expect(await part.findByText('Save the mail server first')).toBeTruthy()
  })

  it('drops a refused switch once a save goes through', async () => {
    const user = userEvent.setup()
    stubFetch({
      ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON), 'PUT /api/admin/settings/mail-server': settings(EMAIL_ON),
      'PUT /api/admin/settings/email': refusal(409, 'MAIL_SERVER_NOT_SET', 'Save the mail server first'),
    })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('switch', { name: 'Email on' }))
    await part.findByText('Save the mail server first')
    await user.click(part.getByRole('button', { name: 'Edit' }))
    await user.click(part.getByRole('button', { name: 'Save' }))
    await findToast(/Mail server saved/)
    expect(part.queryByText('Save the mail server first')).toBeNull()
  })

  it("closes \"Save\" on a port outside the server's range, read from the wire's description", async () => {
    const user = userEvent.setup()
    const { minimum, maximum } = JSON.parse(readFileSync(join(process.cwd(), 'openapi.json'), 'utf-8')).components.schemas.MailServerIn.properties.port
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON) })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    const port = part.getByLabelText('Port')
    const save = part.getByRole<HTMLButtonElement>('button', { name: 'Save' })
    for (const [typed, opens] of [[minimum, true], [maximum, true], [minimum - 1, false], [maximum + 1, false], ['587.5', false]] as const) {
      await user.clear(port)
      await user.type(port, String(typed))
      expect(save.disabled).toBe(!opens)
    }
  })

  it('draws no empty state block once email is back on after a turn-off', async () => {
    stubFetch({ ...asAdmin, 'GET /api/admin/settings': settings({ ...EMAIL_ON, turned_off_at: WHEN, removed: 4 }) })
    const { container } = renderAt('/admin/settings')
    await screen.findByRole('form', { name: 'Email' })
    expect(container.querySelector('.mail-state')).toBeNull()
  })

  it("puts a refused tool's address under its field", async () => {
    const user = userEvent.setup()
    stubFetch({
      ...asAdmin, 'GET /api/admin/settings': settings(EMAIL_ON),
      'PUT /api/admin/settings/mail-server': refusal(422, 'TOOL_ADDRESS_INVALID', "The tool's address starts with https:// or http://"),
    })
    renderAt('/admin/settings')
    const part = within(await screen.findByRole('form', { name: 'Email' }))
    await user.click(part.getByRole('button', { name: 'Edit' }))
    await user.click(part.getByRole('button', { name: 'Save' }))
    const message = await part.findByText(/starts with https/)
    const address = part.getByLabelText("The tool's address")
    expect(address.className).toContain('bad')
    expect(address.nextElementSibling?.contains(message)).toBe(true)
  })
})

describe('a forgotten password', () => {
  it('the sign-in page leads to the request, and offers "Create one" only while sign-up is open', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false } })
    const closed = renderAt('/sign-in')
    expect((await screen.findByRole('link', { name: 'Forgot your password?' })).getAttribute('href')).toBe('/forgot-password')
    expect(await screen.findByText('No account? Ask a project owner for an invitation link.')).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Create one' })).toBeNull()
    closed.unmount()
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: true, email_on: false } })
    renderAt('/sign-in')
    expect((await screen.findByRole('link', { name: 'Create one' })).getAttribute('href')).toBe('/sign-up')  // the twin
  })

  it('answers one message for every email', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'POST /api/reset-requests': undefined })
    renderAt('/forgot-password')
    await user.type(await screen.findByLabelText("Your account's email"), 'nobody@example.com')
    await user.click(screen.getByRole('button', { name: 'Request link' }))
    expect(await screen.findByText(/If this email has an account, the admin sends you a link within 24 hours/)).toBeTruthy()
    expect(bodyOf(fetch, 'POST /api/reset-requests')).toEqual({ email: 'nobody@example.com' })
    expect(screen.getByRole('link', { name: 'Sign-in page' })).toBeTruthy()
  })

  it('says a link comes by email when email is on', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: true },
      'POST /api/reset-requests': undefined })
    renderAt('/forgot-password')
    expect(await screen.findByText('A link comes to this address if it has an account.')).toBeTruthy()
    await user.type(screen.getByLabelText("Your account's email"), 'sara@example.com')
    await user.click(screen.getByRole('button', { name: 'Request link' }))
    expect(await screen.findByText('Check your email.')).toBeTruthy()
    expect(screen.getByText(/check the junk folder, or ask again/)).toBeTruthy()
  })

  it('keeps the admin\'s words, without "yet", when email is off', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'POST /api/reset-requests': undefined })
    renderAt('/forgot-password')
    expect((await screen.findByText(/who sends you the link by hand/)).textContent).not.toContain('yet')
    await user.type(screen.getByLabelText("Your account's email"), 'sara@example.com')
    await user.click(screen.getByRole('button', { name: 'Request link' }))
    expect(await screen.findByText('Your request is in.')).toBeTruthy()
  })

  it('a reset link sets a new password typed twice, and signs the person in', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'GET /api/reset-links/{link}': { email: 'sara@example.com', expires_at: SEEN },
      'POST /api/reset-links/{link}': member, 'GET /api/me/projects': NO_PROJECTS })
    renderAt('/reset/T0KEN')
    expect(await screen.findByText('sara@example.com')).toBeTruthy()
    await user.type(screen.getByLabelText('New password'), 'one password')
    await user.type(screen.getByLabelText('Confirm the password'), 'another one')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByRole('alert').textContent).toBe('The two passwords do not match')
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual([])
    await user.clear(screen.getByLabelText('Confirm the password'))
    await user.type(screen.getByLabelText('Confirm the password'), 'one password')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByText('home')).toBeTruthy()
    expect(bodyOf(fetch, 'POST /api/reset-links/T0KEN')).toEqual({ password: 'one password' })
  })

  it('a link that no longer works says so, and leads to the sign-in', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/reset-links/{link}': refusal(410, 'RESET_LINK_INVALID', 'This link no longer works') })
    renderAt('/reset/OLD')
    expect(await screen.findByText('This link no longer works.')).toBeTruthy()
    expect(screen.queryByLabelText('New password')).toBeNull()
    expect(screen.getByRole('link', { name: 'Sign-in page' }).getAttribute('href')).toBe('/sign-in')
  })

  it('offers a new link on a dead link when email is on', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/reset-links/{link}': refusal(410, 'RESET_LINK_INVALID', 'This link no longer works',
      { hours: 24, by_email: true }) })
    renderAt('/reset/OLD')
    expect(await screen.findByText(/Ask for a new link, it comes to your email/)).toBeTruthy()
    expect(screen.getByRole('link', { name: 'New link' }).getAttribute('href')).toBe('/forgot-password')
  })

  it('sends the person to the admin on a dead link when email is off', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/reset-links/{link}': refusal(410, 'RESET_LINK_INVALID', 'This link no longer works',
      { hours: 24, by_email: false }) })
    renderAt('/reset/OLD')
    expect(await screen.findByText(/Ask the admin for a new one/)).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'New link' })).toBeNull()
  })

  it('offers a new link when the link dies between the read and the save', async () => {
    const user = userEvent.setup()
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/reset-links/{link}': { email: 'sara@example.com', expires_at: SEEN },
      'POST /api/reset-links/{link}': refusal(410, 'RESET_LINK_INVALID', 'This link no longer works', { hours: 24, by_email: true }) })
    renderAt('/reset/T0KEN')
    await user.type(await screen.findByLabelText('New password'), 'one password')
    await user.type(screen.getByLabelText('Confirm the password'), 'one password')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect((await screen.findByRole('link', { name: 'New link' })).getAttribute('href')).toBe('/forgot-password')
  })
})

describe('a sign-up link', () => {
  it('creates an account with no project while sign-up is closed, and opens "My projects"', async () => {
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false },
      'GET /api/sign-up-links/{link}': { created_by_name: 'Omar', expires_at: SEEN }, 'POST /api/sign-up-links/{link}': member })
    renderAt('/sign-up/T0KEN')
    expect(await screen.findByText(/Omar sent you this link/)).toBeTruthy()
    await user.type(screen.getByLabelText('Name'), 'Sara')
    await user.type(screen.getByLabelText('Email'), 'sara@example.com')
    await user.type(screen.getByLabelText('Password'), 'one password')
    await user.type(screen.getByLabelText('Confirm the password'), 'one password')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText('my projects')).toBeTruthy()
    expect(bodyOf(fetch, 'POST /api/sign-up-links/T0KEN')).toEqual({ name: 'Sara', email: 'sara@example.com', password: 'one password' })
    expect(sent(fetch)).not.toContain('POST /api/sign-up')
  })

  it('a link that no longer works says so, and leads to the sign-in', async () => {
    stubFetch({ 'GET /api/me': NOBODY,
      'GET /api/sign-up-links/{link}': refusal(410, 'SIGN_UP_LINK_INVALID', 'This sign-up link was used') })
    renderAt('/sign-up/OLD')
    expect(await screen.findByText('This link no longer works.')).toBeTruthy()
    expect(screen.getByText(/Ask the admin for a new one/)).toBeTruthy()
    expect(screen.queryByLabelText('Name')).toBeNull()
    expect(screen.getByRole('link', { name: 'Sign-in page' }).getAttribute('href')).toBe('/sign-in')
  })
})

describe('open sign-up', () => {
  it('while sign-up is closed, the page leads to the sign-in', async () => {
    stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: false, email_on: false } })
    renderAt('/sign-up')
    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
    expect(screen.queryByLabelText('Name')).toBeNull()
  })

  it('while it is open, creates an account and opens "My projects"', async () => {
    // the twin: the same page once the admin opened sign-up
    const user = userEvent.setup()
    const fetch = stubFetch({ 'GET /api/me': NOBODY, 'GET /api/first-run': { state: 'done', open_sign_up: true, email_on: false }, 'POST /api/sign-up': member })
    renderAt('/sign-up')
    await user.type(await screen.findByLabelText('Name'), 'Sara')
    await user.type(screen.getByLabelText('Email'), 'sara@example.com')
    await user.type(screen.getByLabelText('Password'), 'one password')
    await user.type(screen.getByLabelText('Confirm the password'), 'one password')
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText('my projects')).toBeTruthy()
    expect(bodyOf(fetch, 'POST /api/sign-up')).toEqual({ name: 'Sara', email: 'sara@example.com', password: 'one password' })
  })
})
