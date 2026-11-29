// members.test.tsx: the members' pages — "Members and
// agents" (each row's actions for each reader, another owner's row locked, the roles dialog that also offers the owner role
// and a transfer, the banner for the member it was offered to), the invitation dialog with its two ways, the "Invitations"
// tab, the page a link opens (sign in or a new account, the token leaving the address), "My invitations" in the account,
// and the bell with its 30-second feed.
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { showInBrowser, watchNotifications, POLL_MS } from '../lib/notifications'
import { SessionProvider } from '../lib/SessionContext'
import { readSaved, save } from '../lib/storage'
import type { Agent, Bootstrap, Invitation, InvitationPage, Member, Members, MyInvitation, Notification, Notifications, OwnerGrant, ProjectCommand, Role } from '../lib/types'
import { boot, member, refusal, stubFetch, type StubRoutes } from './fixtures'
import { openAt } from './openAt'
import { TestRoutes } from './testRoutes'
import { AccountPage } from '../modules/identity/pages/AccountPage'
import { AcceptInvitationPage } from '../modules/projects/pages/AcceptInvitationPage'
import { InvitationsPage } from '../modules/projects/pages/InvitationsPage'
import { MembersPage } from '../modules/projects/pages/MembersPage'

const NOBODY = refusal(401, 'SIGN_IN_REQUIRED', 'Sign in first')
const NO_BELL: Notifications = { notifications: [], unread: 0, invitations_waiting: 0 }
const SEEN = '2026-10-11T08:00:00Z'

/** A person of the members' list: the person signed in is id 7. */
const person = (id: number, name: string, roles: Role[], over: Partial<Members['members'][number]> = {}): Members['members'][number] => ({
  id, name, email: `user${id}@example.com`, kind: 'human', owner_id: null, roles, last_active_at: SEEN, suspended: false, away_since: null, holds: { tickets: [], checks: 0 }, allowed_actions: [], assignable_to: [], ...over,
})

/** The members: the person signed in (an owner), another owner, a tester, and the person's agent. */
const MEMBERS: Members = {
  members: [
    person(7, 'سارة', ['owner', 'tester']), person(8, 'Omar', ['owner']), person(9, 'Lina', ['tester']),
    person(10, "Claude (سارة's agent)", ['developer'], { kind: 'agent', owner_id: 7, email: null }),
  ],
  owner_grants: [],
  invitations: [],
}
/** The members as the server answers an owner: what each row offers is that row's `allowed_actions` (id 7 is the person). */
const seenByAnOwner = (members: Members, acts: Record<number, Member['allowed_actions']>): Members =>
  ({ ...members, members: members.members.map((m) => ({ ...m, allowed_actions: acts[m.id] ?? [] })) })
/** What an owner is offered about each of MEMBERS: their own roles and leaving, no act on another owner, every act on the rest. */
const OWNER_ACTS: Record<number, Member['allowed_actions']> = {
  7: ['change_roles', 'leave_project'], 8: [], 9: ['change_roles', 'remove_member', 'set_member_away'], 10: ['change_roles', 'remove_member', 'remove_my_agent'],
}
/** The same project with one owner alone. */
const ALONE: Members = seenByAnOwner(
  { members: [person(7, 'سارة', ['owner', 'tester']), person(9, 'Lina', ['tester'])], owner_grants: [], invitations: [] },
  { 7: ['change_roles'], 9: OWNER_ACTS[9] })

/** The commands the frame allows a person with these roles: the members' acts are an owner's. */
const commandsOf = (roles: Role[]): ProjectCommand[] => [
  ...boot.allowed_commands,
  ...(roles.includes('owner') ? ['invite', 'pending_invitations', 'project_security_log', 'change_roles', 'remove_member', 'set_member_away', 'update_project'] as const : []),
]

const sent = (fn: ReturnType<typeof stubFetch>) => fn.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${url}`)
const bodyOf = (fn: ReturnType<typeof stubFetch>, call: string) =>
  JSON.parse(fn.mock.calls.find(([url, init]) => `${init?.method ?? 'GET'} ${url}` === call)![1]!.body as string)

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
  localStorage.clear()
})

/** Open a members' page in the frame, as a person with these roles. */
function renderMembers(page: 'members' | 'invitations', roles: Role[], routes: StubRoutes = {}) {
  const framed: Bootstrap = { ...boot, my_roles: roles, allowed_commands: commandsOf(roles) }
  return openAt(`/p/demo/${page}`, {
    members: <MembersPage />, invitations: <InvitationsPage />, projectSecurityLog: <div>log</div>,
    projects: <div>my projects</div>,
  }, {
    'GET /api/me/invitations': [],
    'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed,
    'GET /api/p/{slug}/members': roles.includes('owner') ? seenByAnOwner(MEMBERS, OWNER_ACTS) : MEMBERS,
    ...routes,
  })
}

/** Return the row of the table that holds this name. */
const rowOf = (name: string | RegExp) => screen.getByText(name).closest('tr') as HTMLElement
const buttons = (row: HTMLElement) => within(row).queryAllByRole('button').map((b) => b.textContent)

describe('"Members and agents"', () => {
  it('gives an owner each row its actions, locks another owner, and shows each person with their email', async () => {
    renderMembers('members', ['owner', 'tester'])
    await screen.findByText('Lina')
    expect(buttons(rowOf('Lina'))).toEqual(['Away', 'Roles', 'Remove'])
    expect(within(rowOf('Lina')).getByText('user9@example.com')).toBeTruthy()
    // another owner's roles are that owner's alone: no button, and the reason in words
    expect(buttons(rowOf('Omar'))).toEqual([])
    expect(within(rowOf('Omar')).getByText(/only they change their roles/)).toBeTruthy()
    // the person's own row: their roles, and leaving, since another owner remains
    expect(buttons(rowOf('سارة'))).toEqual(['Roles', 'Leave'])
    // the agent is a robot with its owner's name and no email; the line's fill says it is an agent
    expect(rowOf(/Claude/).className).toContain('agent-row')
    expect(buttons(rowOf(/Claude/))).toEqual(['Roles', 'Remove'])
    // the tabs, with their counts
    expect(screen.getByRole('link', { name: /Members\s*4/ })).toBeTruthy()
    expect(screen.getByRole('link', { name: /Invitations/ })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Invite person' })).toBeTruthy()
  })

  it("shows each member's state, and an owner sets away a member with what they hold", async () => {
    const user = userEvent.setup()
    const team: Members = seenByAnOwner({
      members: [
        person(7, 'سارة', ['owner', 'tester']),
        person(9, 'Lina', ['tester'], { away_since: '2026-10-14T08:00:00Z' }),
        person(11, 'Ahmad', ['developer'], { holds: { tickets: ['BUG-002'], checks: 2 } }),
        person(10, "Claude (سارة's agent)", ['developer'], { kind: 'agent', owner_id: 7, email: null }),
      ],
      owner_grants: [],
      invitations: [],
    }, { 7: OWNER_ACTS[7], 9: ['change_roles', 'remove_member'], 11: OWNER_ACTS[9], 10: OWNER_ACTS[10] })
    const framed: Bootstrap = { ...boot, my_roles: ['owner', 'tester'], allowed_commands: commandsOf(['owner', 'tester']) }
    const opened = renderMembers('members', ['owner', 'tester'], {
      'GET /api/p/{slug}/members': team, 'POST /api/p/{slug}/members/{person_id}/away': undefined,
      'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed,
    })
    await screen.findByText('Lina')
    // the state is a dot on the avatar; the words of since when stand under the email of one away, and available has none
    expect(rowOf('Lina').querySelector('.who-avatar.with-state.away')).toBeTruthy()
    expect(within(rowOf('Lina')).getByText('Away since 14 Oct').className).toBe('who-away')
    expect(rowOf('Ahmad').querySelector('.who-avatar.with-state:not(.away)')).toBeTruthy()
    expect(within(rowOf('Ahmad')).queryByText('Available')).toBeNull()
    // an agent has no state yet; an away member, the person themself and an agent cannot be set away
    expect(rowOf(/Claude/).querySelector('.with-state')).toBeNull()
    expect(buttons(rowOf('Lina'))).not.toContain('Away')
    expect(buttons(rowOf('سارة'))).not.toContain('Away')
    expect(buttons(rowOf(/Claude/))).not.toContain('Away')
    await user.click(within(rowOf('Ahmad')).getByRole('button', { name: 'Away' }))
    const dialog = screen.getByRole('dialog', { name: 'Set Ahmad away' })
    expect(within(dialog).getByText('2 checks · BUG-002')).toBeTruthy()
    await user.click(within(dialog).getByRole('button', { name: 'Set them away' }))
    expect(opened.calls()).toContain('POST /api/p/demo/members/11/away')
  })

  it("draws an agent's row under its owner's, indented with the child mark, in the agent's fill", async () => {
    // the server answers each user, then their agents: the page keeps its order
    const tree: Members = { ...MEMBERS, members: [MEMBERS.members[0], MEMBERS.members[3], MEMBERS.members[1], MEMBERS.members[2]] }
    renderMembers('members', ['owner'], { 'GET /api/p/{slug}/members': tree })
    const agent = (await screen.findByText('Claude')).closest('tr') as HTMLElement
    const rows = [...document.querySelectorAll('tbody tr')]
    expect(rows.indexOf(agent)).toBe(rows.indexOf(rowOf('سارة')) + 1)
    expect(agent.querySelector('.sections-place .ti-corner-down-left')).toBeTruthy()
    expect(rowOf('Omar').querySelector('.sections-place')).toBeNull()
    expect(rowOf('Omar').className).not.toContain('agent-row')
    expect(agent.className).toContain('agent-row')
  })

  it("says in the frame's head what the list holds, with no column head", async () => {
    renderMembers('members', ['owner'])
    await screen.findByText('Lina')
    expect(screen.getByRole('region', { name: 'Members' }).querySelector('.list-frame-head')!.textContent).toBe('Members3 people · 1 agent · 2 owners')
    expect(screen.queryAllByRole('columnheader')).toEqual([])
  })

  it('lets the only owner change their roles but not leave', async () => {
    renderMembers('members', ['owner', 'tester'], { 'GET /api/p/{slug}/members': ALONE })
    await screen.findByText('Lina')
    expect(buttons(rowOf('سارة'))).toEqual(['Roles'])
  })

  it('shows a tester no invitation tab and none of the owner actions, but lets them add their agent', async () => {
    renderMembers('members', ['tester'])
    await screen.findByText('Lina')
    expect(screen.queryByRole('button', { name: 'Invite person' })).toBeNull()
    expect(screen.queryByRole('link', { name: /Invitations/ })).toBeNull()
    expect(buttons(rowOf('Lina'))).toEqual([])
    expect(buttons(rowOf('Omar'))).toEqual([])
    expect(screen.getByRole('button', { name: 'Add agent' })).toBeTruthy()
  })

  // The dialog's agent is picked in the tool's dropdown (design-system.md § 5.1), and the write carries the agent picked.
  // Mutation: send `agents[0].id` whatever was picked; the body names the first agent and the test fails.
  it("adds the agent picked in the dropdown, with the roles ticked", async () => {
    const user = userEvent.setup()
    const agent = (id: number, name: string): Agent => ({
      id, name, display_name: `${name} (Lina's agent)`, drafts_on: false, last_used_at: null, projects: [],
      token_ending: null, token_issued_at: null, token_revoked_at: null,
    })
    const opened = renderMembers('members', ['tester'], {
      'GET /api/me/agents': [agent(21, 'Claude'), agent(22, 'Scout')], 'POST /api/p/{slug}/agents': undefined })
    await screen.findByText('Lina')
    await user.click(screen.getByRole('button', { name: 'Add agent' }))
    const dialog = screen.getByRole('dialog')
    await user.click(await within(dialog).findByRole('button', { name: /Agent/ }))
    await user.click(screen.getByRole('option', { name: "Scout (Lina's agent)" }))
    await user.click(within(dialog).getByLabelText(/^Tester/))
    await user.click(within(dialog).getByRole('button', { name: 'Add' }))
    await waitFor(() => expect(opened.sent('POST /api/p/{slug}/agents', '/api/p/demo/agents')[0].body).toEqual({ agent_id: 22, roles: ['tester'] }))
  })

  // Who may invite is the frame's `allowed_commands`, not the owner role: the page never compares a role.
  // Mutation: put `boot.my_roles.includes('owner')` back in `useMembers` and `MembersHead`; the first read fails.
  it("reads the invitations' button and tab from the frame's commands, whatever the roles", async () => {
    const asked = { my_roles: ['tester'] as Role[], allowed_commands: [...boot.allowed_commands, 'invite', 'pending_invitations'] as ProjectCommand[] }
    const framed: Bootstrap = { ...boot, ...asked }
    renderMembers('members', ['tester'], { 'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed })
    await screen.findByText('Lina')
    expect(screen.getByRole('button', { name: 'Invite person' })).toBeTruthy()
    expect(screen.getByRole('link', { name: /Invitations/ })).toBeTruthy()
    cleanup()
    // the twin: an owner whose frame allows neither has neither
    const bare: Bootstrap = { ...boot, my_roles: ['owner', 'tester'], allowed_commands: boot.allowed_commands }
    renderMembers('members', ['owner', 'tester'], { 'GET /api/p/{slug}/bootstrap': bare, 'GET /api/p/{slug}/counts': bare })
    await screen.findByText('Lina')
    expect(screen.queryByRole('button', { name: 'Invite person' })).toBeNull()
    expect(screen.queryByRole('link', { name: /Invitations/ })).toBeNull()
  })

  // A member who is no owner removes their own agent from its row, at once; the row says so in `allowed_actions`.
  it("removes a member's own agent from its row at once, with no dialog", async () => {
    const user = userEvent.setup()
    const mine: Members = {
      ...MEMBERS, members: MEMBERS.members.map((m) => (m.id === 10 ? { ...m, owner_id: 9, allowed_actions: ['remove_my_agent'] } : m)),
    }
    const opened = renderMembers('members', ['tester'], { 'GET /api/p/{slug}/members': mine, 'DELETE /api/p/{slug}/agents/{agent_id}': undefined })
    await screen.findByText('Lina')
    await user.click(within(rowOf(/Claude/)).getByRole('button', { name: 'Remove' }))
    await waitFor(() => expect(opened.calls()).toContain('DELETE /api/p/demo/agents/10'))
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('says an email has no account, offers the link in the same dialog, and shows the link once', async () => {
    const user = userEvent.setup()
    const opened = renderMembers('members', ['owner'], {
      'POST /api/p/{slug}/invitations': refusal(404, 'NO_SUCH_ACCOUNT', 'No account has the email nobody@example.com'),
      'POST /api/p/{slug}/invitations/link': {
        invitation: { id: 4, kind: 'link', roles: ['tester'], invited_name: null, invited_email: null, created_by_name: 'Sara',
          created_at: SEEN, expires_at: '2026-10-18T08:00:00Z', state: 'waiting' }, token: 'tok123' },
    })
    await user.click(await screen.findByRole('button', { name: 'Invite person' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText("Their account's email"), 'nobody@example.com')
    await user.click(within(dialog).getByRole('button', { name: 'Invite' }))
    const alert = await within(dialog).findByRole('alert')
    expect(alert.textContent).toBe('No account has this email. Create an invitation link so they create their account from it.')
    expect(opened.sent('POST /api/p/{slug}/invitations', '/api/p/demo/invitations')[0].body).toEqual({ email: 'nobody@example.com', roles: ['tester'] })
    // the link in the message leads to the other way of the same dialog
    await user.click(within(alert).getByText('Create an invitation link'))
    await user.click(within(dialog).getByRole('button', { name: 'Create link' }))
    const link = await screen.findByText(/\/invite\/tok123$/)
    expect(link.textContent).toMatch(/^https?:\/\/.*\/invite\/tok123$/)
    expect(screen.getByRole('dialog', { name: 'The invitation link is ready' }).textContent).toMatch(/will not be shown again/)
    expect(opened.sent('POST /api/p/{slug}/invitations/link', '/api/p/demo/invitations/link')[0].body).toEqual({ roles: ['tester'] })
  })

  // the email field takes the focus on its own (`autoFocus`), which would pull an arrow's pick out of the row
  it("keeps the focus on the invitation's tab through the arrows, and gives it to the email field after a click", async () => {
    const user = userEvent.setup()
    renderMembers('members', ['owner'])
    await user.click(await screen.findByRole('button', { name: 'Invite person' }))
    const field = () => screen.getByLabelText("Their account's email")
    expect(document.activeElement).toBe(field())
    const [account, link] = screen.getAllByRole('tab')
    await user.tab({ shift: true })
    expect(document.activeElement).toBe(account)
    await user.keyboard('{ArrowRight}')
    expect(document.activeElement).toBe(link)
    await user.keyboard('{ArrowLeft}')
    expect(field()).toBeTruthy()
    expect(document.activeElement).toBe(account)
    await user.click(link)
    await user.click(account)
    expect(document.activeElement).toBe(field())
  })

  it('offers the owner role from the roles dialog: a plain offer, or a transfer when its box is ticked', async () => {
    const user = userEvent.setup()
    const grant: OwnerGrant = { id: 3, person_id: 9, person_name: 'Lina', granted_by_id: 7, granted_by_name: 'سارة', drop_mine: true,
      created_at: SEEN, expires_at: '2026-10-14T08:00:00Z' }
    const opened = renderMembers('members', ['owner', 'tester'], {
      'PUT /api/p/{slug}/members/{person_id}/roles': undefined, 'POST /api/p/{slug}/members/{person_id}/owner-grants': grant })
    await screen.findByText('Lina')
    await user.click(within(rowOf('Lina')).getByRole('button', { name: 'Roles' }))
    let dialog = screen.getByRole('dialog', { name: "Lina's roles" })
    expect(within(dialog).queryByLabelText(/Drop my owner role/)).toBeNull()  // the box belongs to the Owner card, once ticked
    await user.click(within(dialog).getByLabelText(/^Owner/))
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.sent('POST /api/p/{slug}/members/{person_id}/owner-grants', '/api/p/demo/members/9/owner-grants')[0].body).toEqual({ drop_mine: false }))
    expect(opened.sent('PUT /api/p/{slug}/members/{person_id}/roles', '/api/p/demo/members/9/roles')[0].body).toEqual({ roles: ['tester'] })
    // the same, as a transfer: its warning, and its own button
    opened.fetch.mockClear()
    await user.click(await within(rowOf('Lina')).findByRole('button', { name: 'Roles' }))
    dialog = screen.getByRole('dialog', { name: "Lina's roles" })
    await user.click(within(dialog).getByLabelText(/^Owner/))
    await user.click(within(dialog).getByLabelText(/Drop my owner role/))
    expect(within(dialog).getByText('A transfer of ownership.')).toBeTruthy()
    await user.click(within(dialog).getByRole('button', { name: 'Transfer' }))
    await waitFor(() => expect(opened.sent('POST /api/p/{slug}/members/{person_id}/owner-grants', '/api/p/demo/members/9/owner-grants')[0].body).toEqual({ drop_mine: true }))
  })

  it('sends the whole set of roles a member is to hold, and offers no owner role with it', async () => {
    const user = userEvent.setup()
    const opened = renderMembers('members', ['owner'], { 'PUT /api/p/{slug}/members/{person_id}/roles': undefined })
    await screen.findByText('Lina')
    await user.click(within(rowOf('Lina')).getByRole('button', { name: 'Roles' }))
    await user.click(within(screen.getByRole('dialog')).getByLabelText(/^Developer/))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.sent('PUT /api/p/{slug}/members/{person_id}/roles', '/api/p/demo/members/9/roles')[0].body).toEqual({ roles: ['tester', 'developer'] }))
    expect(opened.calls().filter((call) => call.includes('owner-grants'))).toEqual([])
  })

  it('refuses at once what would leave the project with no owner', async () => {
    const user = userEvent.setup()
    renderMembers('members', ['owner', 'tester'], { 'GET /api/p/{slug}/members': ALONE })
    await screen.findByText('Lina')
    await user.click(within(rowOf('سارة')).getByRole('button', { name: 'Roles' }))
    const dialog = screen.getByRole('dialog', { name: 'Your roles' })
    expect(within(dialog).getByRole('button', { name: 'Save' }).hasAttribute('disabled')).toBe(false)
    await user.click(within(dialog).getByLabelText(/^Owner/))
    expect(within(dialog).getByRole('alert').textContent).toMatch(/You are the only owner/)
    expect(within(dialog).getByRole('button', { name: 'Save' }).hasAttribute('disabled')).toBe(true)
  })

  it('shows the member an owner offer as a banner with "Accept" and "Decline"', async () => {
    const user = userEvent.setup()
    const offer: OwnerGrant = { id: 3, person_id: 7, person_name: 'سارة', granted_by_id: 8, granted_by_name: 'Omar', drop_mine: false,
      created_at: SEEN, expires_at: '2026-10-14T08:00:00Z' }
    const opened = renderMembers('members', ['tester'], {
      'GET /api/p/{slug}/members': { ...MEMBERS, owner_grants: [offer] }, 'POST /api/me/owner-grants/{grant_id}/accept': { project_slug: 'demo' } })
    expect(await screen.findByText('Omar granted you the owner role')).toBeTruthy()
    expect(within(rowOf('سارة')).getByText('Owner · waiting for acceptance')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Accept' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/me/owner-grants/3/accept'))
  })

  it('leaves the project after a confirmation and shows the person their projects', async () => {
    const user = userEvent.setup()
    const opened = renderMembers('members', ['owner'], { 'POST /api/p/{slug}/leave': undefined })
    await screen.findByText('Lina')
    await user.click(within(rowOf('سارة')).getByRole('button', { name: 'Leave' }))
    expect(opened.calls()).not.toContain('POST /api/p/demo/leave')  // the button of the row only asks
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Leave project' }))
    expect(await screen.findByText('my projects')).toBeTruthy()
  })
})

describe('a project whose developers have no repo', () => {
  const LINE = /This project has developers and names no repo/
  /** The frame of a person with these roles, in a project with this repo. */
  const frame = (roles: Role[], repo: string | null) => ({ ...boot, my_roles: roles, allowed_commands: commandsOf(roles), project: { ...boot.project, repo_url: repo } })

  it("an owner is told the project's developers have no repo", async () => {
    renderMembers('members', ['owner', 'tester'])
    expect(await screen.findByText(LINE)).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Add it in the settings' }).getAttribute('href')).toBe('/p/demo/settings?tab=repo')
  })

  it('says nothing once the project has a repo_url', async () => {
    renderMembers('members', ['owner', 'tester'], { 'GET /api/p/{slug}/bootstrap': frame(['owner', 'tester'], 'https://github.com/example/shop'), 'GET /api/p/{slug}/counts': frame(['owner', 'tester'], 'https://github.com/example/shop') })
    await screen.findByText('Lina')
    expect(screen.queryByText(LINE)).toBeNull()
  })

  it('says nothing when no member holds developer', async () => {
    renderMembers('members', ['owner', 'tester'], { 'GET /api/p/{slug}/members': ALONE })
    await screen.findByText('Lina')
    expect(screen.queryByText(LINE)).toBeNull()
  })

  it('says nothing to a member who is no owner', async () => {
    renderMembers('members', ['tester'])
    await screen.findByText('Lina')
    expect(screen.queryByText(LINE)).toBeNull()
  })
})

describe('the "Invitations" tab', () => {
  const waiting: Invitation[] = [
    { id: 1, kind: 'account', roles: ['tester'], invited_name: 'Yusuf', invited_email: 'yusuf@example.com', created_by_name: 'سارة',
      created_at: SEEN, expires_at: '2099-10-17T08:00:00Z', state: 'waiting' },
    { id: 2, kind: 'link', roles: ['tester', 'developer'], invited_name: null, invited_email: null, created_by_name: 'سارة',
      created_at: SEEN, expires_at: '2099-10-11T08:00:00Z', state: 'waiting' },
  ]

  it('lists a person in their account and a link not yet used, and cancels one', async () => {
    const user = userEvent.setup()
    const opened = renderMembers('invitations', ['owner'], { 'GET /api/p/{slug}/members': { ...MEMBERS, invitations: waiting }, 'POST /api/p/{slug}/invitations/{invitation_id}/cancel': undefined })
    expect(await screen.findByText('yusuf@example.com')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Invitations' }).querySelector('.list-frame-head')!.textContent).toBe('Invitations2 invitations')
    expect(within(rowOf('Yusuf')).getByText('In their account · waiting for acceptance')).toBeTruthy()
    expect(within(rowOf('Invitation link')).getByText('Not used yet')).toBeTruthy()
    await user.click(within(rowOf('Yusuf')).getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(opened.calls()).toContain('POST /api/p/demo/invitations/1/cancel'))
  })

  it('says when none waits, and offers both ways in', async () => {
    renderMembers('invitations', ['owner'])
    expect(await screen.findByText('No pending invitations')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Invite person' })).toBeTruthy()
  })
})

describe('the invitation by email', () => {
  const byEmail: Invitation = { id: 6, kind: 'email', roles: ['tester'], invited_name: null, invited_email: 'sara@example.com',
    created_by_name: 'سارة', created_at: SEEN, expires_at: '2099-10-17T08:00:00Z', state: 'waiting' }
  const emailOn = { 'GET /api/me': { ...member, email_on: true } }

  it('invites any address by email when email is on', async () => {
    const user = userEvent.setup()
    const opened = renderMembers('members', ['owner'], { ...emailOn, 'POST /api/p/{slug}/invitations': byEmail })
    await user.click(await screen.findByRole('button', { name: 'Invite person' }))
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getAllByRole('tab').map((tab) => tab.textContent)).toEqual(['By email', 'A link to copy'])
    await user.type(within(dialog).getByLabelText('Their email'), 'sara@example.com')
    await user.click(within(dialog).getByRole('button', { name: 'Invite' }))
    expect(await screen.findByText('Invitation sent to sara@example.com')).toBeTruthy()
    expect(opened.sent('POST /api/p/{slug}/invitations', '/api/p/demo/invitations')[0].body).toEqual({ email: 'sara@example.com', roles: ['tester'] })
  })

  it("keeps today's dialog when email is off", async () => {
    const user = userEvent.setup()
    renderMembers('members', ['owner'], {
      'POST /api/p/{slug}/invitations': refusal(404, 'NO_SUCH_ACCOUNT', 'No account has the email nobody@example.com'),
    })
    await user.click(await screen.findByRole('button', { name: 'Invite person' }))
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getAllByRole('tab').map((tab) => tab.textContent)).toEqual(['Has an account', 'No account: a link'])
    await user.type(within(dialog).getByLabelText("Their account's email"), 'nobody@example.com')
    await user.click(within(dialog).getByRole('button', { name: 'Invite' }))
    expect(within(await within(dialog).findByRole('alert')).getByText('Create an invitation link')).toBeTruthy()
  })

  it('says how long to wait past 30 invitations an hour', async () => {
    const user = userEvent.setup()
    const words = '30 invitations were sent by email in the last hour. Try again in 50 minutes, or send a link to copy'
    renderMembers('members', ['owner'], {
      ...emailOn, 'POST /api/p/{slug}/invitations': refusal(429, 'INVITATION_EMAIL_LIMIT_REACHED', words),
    })
    await user.click(await screen.findByRole('button', { name: 'Invite person' }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Their email'), 'late@example.com')
    await user.click(within(dialog).getByRole('button', { name: 'Invite' }))
    expect(await within(dialog).findByText(words)).toBeTruthy()
    await user.click(within(dialog).getByRole('tab', { name: 'A link to copy' }))
    expect(within(dialog).getByRole('button', { name: 'Create link' })).toBeTruthy()
  })

  it('lists an invitation by email by its address', async () => {
    renderMembers('invitations', ['owner'], { 'GET /api/p/{slug}/members': { ...MEMBERS, invitations: [byEmail] } })
    expect(await screen.findByText('sara@example.com')).toBeTruthy()
    expect(within(rowOf('sara@example.com')).getByText('Sent by email · waiting for acceptance')).toBeTruthy()
  })
})

describe('the page an invitation link opens', () => {
  const page: InvitationPage = { project_name: 'تجربة', project_slug: 'demo', roles: ['tester', 'developer'], invited_by_name: 'Sara',
    expires_at: '2099-10-18T08:00:00Z' }

  function renderLink(routes: StubRoutes) {
    const fetch = stubFetch({ 'GET /api/invitations/{link}': page, ...routes })
    render(
      <LanguageProvider><MemoryRouter initialEntries={['/invite/abc']}>
        <SessionProvider>
          <TestRoutes pages={{
            inviteByLink: <AcceptInvitationPage />, round: <div>the project</div>, signIn: <div>sign in</div>,
          }} />
        </SessionProvider>
      </MemoryRouter></LanguageProvider>,
    )
    return fetch
  }

  it('shows who invites, to what, with which roles, and replaces the address so the token leaves the history', async () => {
    renderLink({ 'GET /api/me': NOBODY })
    expect(await screen.findByText('An invitation to a project')).toBeTruthy()
    expect(screen.getByText('invites you to')).toBeTruthy()
    expect(screen.getByText('تجربة')).toBeTruthy()
    expect(screen.getByText('Tester')).toBeTruthy()
    expect(screen.getByText('Developer')).toBeTruthy()
    expect(window.location.pathname).toBe('/invite')
  })

  it('lets a person with an account sign in on the page and join, with no address that carries the link', async () => {
    const user = userEvent.setup()
    const fetch = renderLink({ 'GET /api/me': NOBODY, 'POST /api/sign-in': member, 'POST /api/invitations/{link}/accept': { project_slug: 'demo' } })
    await screen.findByText('An invitation to a project')
    await user.type(screen.getByLabelText('Email'), 'sara@example.com')
    await user.type(screen.getByLabelText('Password'), 'one password')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByText('the project')).toBeTruthy()
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual(['POST /api/sign-in', 'POST /api/invitations/abc/accept'])
  })

  it('creates an account from the link, with the two passwords, and opens the project', async () => {
    const user = userEvent.setup()
    const fetch = renderLink({ 'GET /api/me': NOBODY, 'POST /api/invitations/{link}/account': member })
    await user.click(await screen.findByRole('tab', { name: 'New account' }))
    await user.type(screen.getByLabelText('Name'), 'Sara')
    await user.type(screen.getByLabelText('Email'), 'sara@example.com')
    await user.type(screen.getByLabelText('Password'), 'one password')
    await user.type(screen.getByLabelText('Confirm the password'), 'another one')
    await user.click(screen.getByRole('button', { name: 'Join project' }))
    expect(screen.getByRole('alert').textContent).toBe('The two passwords do not match')
    expect(sent(fetch).filter((call) => call.startsWith('POST'))).toEqual([])
    await user.clear(screen.getByLabelText('Confirm the password'))
    await user.type(screen.getByLabelText('Confirm the password'), 'one password')
    await user.click(screen.getByRole('button', { name: 'Join project' }))
    expect(await screen.findByText('the project')).toBeTruthy()
    expect(bodyOf(fetch, 'POST /api/invitations/abc/account')).toEqual({ name: 'Sara', email: 'sara@example.com', password: 'one password' })
  })

  it('lets a person signed in join with the account they are in', async () => {
    const user = userEvent.setup()
    const fetch = renderLink({ 'GET /api/me': member, 'POST /api/invitations/{link}/accept': { project_slug: 'demo' } })
    expect(await screen.findByText('You will join with this account')).toBeTruthy()
    expect(screen.getByText('sara@example.com')).toBeTruthy()
    expect(screen.queryByLabelText('Password')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Join project' }))
    expect(await screen.findByText('the project')).toBeTruthy()
    expect(sent(fetch)).toContain('POST /api/invitations/abc/accept')
  })

  it('says a link that was used, cancelled or expired is no more, in one message', async () => {
    renderLink({ 'GET /api/me': NOBODY, 'GET /api/invitations/{link}': refusal(410, 'INVITATION_INVALID', 'gone') })
    expect((await screen.findByRole('alert')).textContent).toMatch(/This invitation no longer works\./)
    expect(screen.queryByLabelText('Password')).toBeNull()
  })
})

describe('"My invitations" in the account', () => {
  const waiting: MyInvitation = { id: 5, project_slug: 'demo', project_name: 'تجربة', roles: ['tester'], invited_by_name: 'Sara',
    created_at: SEEN, expires_at: '2099-10-18T08:00:00Z' }

  function renderInvitations(routes: StubRoutes) {
    const fetch = stubFetch({ 'GET /api/me': member, 'GET /api/me/notifications': NO_BELL, ...routes })
    render(
      <LanguageProvider><MemoryRouter initialEntries={['/account/invitations']}>
        <SessionProvider>
          <TestRoutes pages={{
            accountInvitations: <AccountPage tab="invitations" />, round: <div>the project</div>,
          }} />
        </SessionProvider>
      </MemoryRouter></LanguageProvider>,
    )
    return fetch
  }

  it('is a tab with the count of what waits, and accepts an invitation by opening its project', async () => {
    const user = userEvent.setup()
    // the tab's count is the bell's
    const fetch = renderInvitations({ 'GET /api/me/invitations': [waiting], 'GET /api/me/notifications': { ...NO_BELL, invitations_waiting: 1 },
      'POST /api/me/invitations/{invitation_id}/accept': { project_slug: 'demo' } })
    expect(await screen.findByText('تجربة')).toBeTruthy()
    expect(screen.getByRole('link', { name: /My invitations\s*1/ })).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'My invitations' })).getAllByRole('button').map((b) => b.textContent)).toEqual(['Decline', 'Accept'])
    await user.click(screen.getByRole('button', { name: 'Accept' }))
    expect(await screen.findByText('the project')).toBeTruthy()
    expect(sent(fetch)).toContain('POST /api/me/invitations/5/accept')
    // the card at the head of "My account" counts the projects: the session is read again
    await waitFor(() => expect(sent(fetch).filter((call) => call === 'GET /api/me')).toHaveLength(2))
  })

  it("declines an invitation, and the tab's count follows the list", async () => {
    const user = userEvent.setup()
    let declined = false
    const fetch = renderInvitations({
      'GET /api/me/invitations': () => (declined ? [] : [waiting]),
      'GET /api/me/notifications': () => ({ ...NO_BELL, invitations_waiting: declined ? 0 : 1 }),
      'POST /api/me/invitations/{invitation_id}/decline': () => { declined = true },
    })
    expect(await screen.findByRole('link', { name: /My invitations\s*1/ })).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Decline' }))
    expect(await screen.findByText('No invitation waits for you')).toBeTruthy()
    // the tab's count is the bell's: the decline makes the bell stale, so the count goes with the row
    expect(within(screen.getByRole('navigation', { name: 'My account' })).getByRole('link', { name: 'My invitations' })).toBeTruthy()
    expect(sent(fetch)).toContain('POST /api/me/invitations/5/decline')
  })

  it('says when no invitation waits', async () => {
    renderInvitations({ 'GET /api/me/invitations': [] })
    expect(await screen.findByText('No invitation waits for you')).toBeTruthy()
  })
})

describe('the bell', () => {
  const line: Notification = { id: 11, kind: 'invitation', project_slug: 'demo', project_name: 'تجربة', done_by_name: 'Sara', done_by_kind: 'human', subject_id: 5, subject_name: null,
    needs_answer: true, roles: ['tester', 'developer'], transfer: false, facts: null, ticket_title: null, urgent: false, waits_for_reply: false, important: false, created_at: SEEN, read_at: null }

  /** Make the document visible or hidden: jsdom's own `hidden` cannot be set. */
  function showing(visible: boolean) {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => !visible })
    document.dispatchEvent(new Event('visibilitychange'))
  }

  it('counts the unread lines, says who did what in which project, and answers an invitation in place', async () => {
    const user = userEvent.setup()
    showing(true)
    const fetch = stubFetch({
      'GET /api/me': member, 'GET /api/me/notifications': { notifications: [line], unread: 1, invitations_waiting: 0 },
      'POST /api/me/invitations/{invitation_id}/accept': { project_slug: 'demo' },
    })
    render(
      <LanguageProvider><MemoryRouter>
        <SessionProvider><TestRoutes pages={{ root: <p>the page</p>, round: <div>the project</div> }} /></SessionProvider>
      </MemoryRouter></LanguageProvider>,
    )
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText('Sara')).toBeTruthy()
    expect(within(menu).getByText('invites you to the project')).toBeTruthy()
    expect(within(menu).getByText('تجربة', { selector: 'b' })).toBeTruthy()
    expect(menu.querySelector('.bell-meta')?.textContent).toContain('تجربة·')  // its project and its age under it
    expect(within(menu).getByText('Tester')).toBeTruthy()
    await user.click(within(menu).getByRole('button', { name: 'Accept' }))
    expect(await screen.findByText('the project')).toBeTruthy()
    expect(sent(fetch)).toContain('POST /api/me/invitations/5/accept')
  })

  // Mutation: in Bell.tsx, draw the transfer note on `false` instead of `line.transfer`; this test fails.
  it('says under an owner grant that is a transfer that the granter drops their role', async () => {
    const user = userEvent.setup()
    showing(true)
    stubFetch({ 'GET /api/me': member, 'GET /api/me/notifications': { notifications: [{ ...line, id: 12, kind: 'owner_grant', roles: [], transfer: true }], unread: 1, invitations_waiting: 0 } })
    render(
      <LanguageProvider><MemoryRouter>
        <SessionProvider><TestRoutes pages={{ root: <p>the page</p> }} /></SessionProvider>
      </MemoryRouter></LanguageProvider>,
    )
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    expect(within(screen.getByRole('menu')).getByText('They drop their own owner role when you accept.')).toBeTruthy()
  })

  it('asks every 30 seconds, stops while the tab is hidden, and asks at once when it shows again', async () => {
    vi.useFakeTimers()
    showing(true)
    const fetch = stubFetch({ 'GET /api/me/notifications': NO_BELL })
    const heard = vi.fn()
    const stop = watchNotifications(heard)
    const asked = () => fetch.mock.calls.length
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    expect(asked()).toBe(1)  // the first look
    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS) })
    expect(asked()).toBe(2)
    showing(false)
    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS * 4) })
    expect(asked()).toBe(2)  // a hidden tab asks nothing
    showing(true)
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    expect(asked()).toBe(3)  // and the first look at it asks at once
    stop()
    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS * 2) })
    expect(asked()).toBe(3)
    expect(heard).toHaveBeenCalledTimes(3)
  })

  it("keeps asking while hidden when the browser notifies, and stops when it does not", async () => {
    vi.useFakeTimers()
    showing(false)
    const fetch = stubFetch({ 'GET /api/me/notifications': NO_BELL })
    const asked = () => fetch.mock.calls.length
    const stop = watchNotifications(vi.fn(), { whileHidden: () => true })
    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS * 2) })
    expect(asked()).toBe(3)  // a hidden tab asks at once and at each interval
    stop()
    const stopped = watchNotifications(vi.fn(), { whileHidden: () => false })
    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS * 4) })
    expect(asked()).toBe(3)  // the twin: nothing allowed, so a hidden tab asks nothing
    stopped()
  })
})

describe("the bell's pools lines", () => {
  const pools = (kind: Notification['kind'], facts: Partial<NonNullable<Notification['facts']>> | null, id = 21): Notification => ({
    id, kind, project_slug: 'demo', project_name: 'Payments', done_by_name: 'Omar Khatib', done_by_kind: 'human', subject_id: null, subject_name: null,
    needs_answer: false, roles: [], transfer: false, ticket_title: null, urgent: false, waits_for_reply: false, important: false, created_at: SEEN, read_at: null,
    facts: facts === null ? null : { checks: null, place: null, round: null, round_id: null, node_id: null, batch_id: null, code: null, what: null, why: null, reason: null, tickets: null, since: null, excerpt: null, attachments: null, ...facts },
  })

  /** Show the document as visible or hidden: jsdom's own `hidden` cannot be set. */
  function showing(visible: boolean) {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => !visible })
    document.dispatchEvent(new Event('visibilitychange'))
  }

  /** Match a line's words whole, though its link word (a code, a place) is an element of its own. */
  const said = (text: string) => (_: string, el: Element | null) => el?.classList.contains('sec') === true && el.textContent === text

  /** Draw the bell with these answers in turn, the last one repeating. */
  function renderBell(...answers: Notifications[]) {
    let next = 0
    const fetch = stubFetch({ 'GET /api/me': { ...member, lang: readSaved('lang') === 'ar' ? 'ar' : 'en' }, 'GET /api/me/notifications': () => answers[Math.min(next++, answers.length - 1)] })
    render(
      <LanguageProvider><MemoryRouter>
        <SessionProvider><TestRoutes pages={{ root: <p>the page</p> }} /></SessionProvider>
      </MemoryRouter></LanguageProvider>,
    )
    return fetch
  }

  /** The system's notifications the page built, as [title, options]. */
  function stubNotification(permission: NotificationPermission) {
    const built: [string, NotificationOptions | undefined][] = []
    class Stand {
      static permission = permission
      onclick: (() => void) | null = null
      close = vi.fn()
      constructor(title: string, options?: NotificationOptions) { built.push([title, options]) }
    }
    vi.stubGlobal('Notification', Stand)
    return built
  }

  it('words the pools lines, a count beside what it counts', async () => {
    const user = userEvent.setup()
    showing(true)
    renderBell({ unread: 1, invitations_waiting: 0, notifications: [pools('parts_assigned', { checks: 10, place: 'Payment', round: 2 })] })
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText('Omar Khatib')).toBeTruthy()
    expect(within(menu).getByText(said('assigned you 10 checks of “Payment” · round 2'))).toBeTruthy()
    expect(within(menu).getByText('Payments')).toBeTruthy()
  })

  it("words an agent's stall, the robot before its name, and names its project", async () => {
    const user = userEvent.setup()
    showing(true)
    const stalled = { ...pools('agent_stalled', { code: 'BUG-004', since: SEEN }), done_by_name: "Claude (Laith's agent)" }
    renderBell({ unread: 1, invitations_waiting: 0, notifications: [stalled] })
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText("Claude (Laith's agent)").closest('.who')?.querySelector('.agent-mark')).toBeTruthy()
    expect(within(menu).getByText(said('has not acted on BUG-004 for a day'))).toBeTruthy()
    expect(within(menu).getByText('Payments')).toBeTruthy()
  })

  it("draws the robot before an agent that paused a ticket, though the line is not an agent's by its kind", async () => {
    const user = userEvent.setup()
    showing(true)
    const paused = { ...pools('ticket_paused', { code: 'BUG-001', reason: 'Waiting for the owner' }), done_by_name: 'Claude', done_by_kind: 'agent' as const }
    const resumed = { ...pools('ticket_resumed', { code: 'BUG-001' }, 22), done_by_name: 'Ahmad' }
    renderBell({ unread: 2, invitations_waiting: 0, notifications: [paused, resumed] })
    await user.click(await screen.findByRole('button', { name: 'Notifications (2)' }))
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText('Claude').closest('.who')?.querySelector('.agent-mark')).toBeTruthy()
    expect(within(menu).getByText(said('paused BUG-001'))).toBeTruthy()
    expect(within(menu).getByText('The reason: Waiting for the owner')).toBeTruthy()
    expect(within(menu).getByText('Ahmad').closest('.who')?.querySelector('.agent-mark')).toBeNull()
    expect(within(menu).getByText(said('resumed BUG-001'))).toBeTruthy()
  })

  it("words a ticket's lines, a ready one glued to the name of who did it", async () => {
    const user = userEvent.setup()
    showing(true)
    const comment = { ...pools('ticket_comment', { code: 'BUG-043', excerpt: 'Still there' }), done_by_name: 'Karim Nasser' }
    const ready = { ...pools('ticket_ready', { code: 'BUG-118' }, 22), done_by_name: 'Hala Mansour' }
    renderBell({ unread: 2, invitations_waiting: 0, notifications: [comment, ready] })
    await user.click(await screen.findByRole('button', { name: 'Notifications (2)' }))
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText(said('commented on BUG-043')).parentElement?.textContent).toMatch(/^Karim Nasser commented on BUG-043/)
    expect(within(menu).getByText(said(': BUG-118 ready for retest')).parentElement?.textContent).toMatch(/^Hala Mansour: BUG-118 ready for retest/)
  })

  it("words a count in the language's own form", async () => {
    const user = userEvent.setup()
    save('lang', 'ar')
    showing(true)
    renderBell({ unread: 1, invitations_waiting: 0, notifications: [pools('parts_assigned', { checks: 10, place: 'الدفع', round: 2 })] })
    await user.click(await screen.findByRole('button', { name: /التنبيهات/ }))
    expect(within(screen.getByRole('menu')).getByText(said('أسند إليك 10 فحوص من «الدفع» · الجولة 2'))).toBeTruthy()
  })

  it('shows a reason under a line given back', async () => {
    const user = userEvent.setup()
    showing(true)
    renderBell({ unread: 1, invitations_waiting: 0, notifications: [pools('ticket_given_back', { code: 'BUG-007', reason: 'Not my area' })] })
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText(said('gave back BUG-007 to your pool'))).toBeTruthy()
    expect(within(menu).getByText('The reason: Not my area')).toBeTruthy()
  })

  it('words a line that carries no facts, with no reason and no crash', async () => {
    const user = userEvent.setup()
    showing(true)
    renderBell({ unread: 1, invitations_waiting: 0, notifications: [pools('set_away', null)] })
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    expect(within(screen.getByRole('menu')).getByText('set you away in')).toBeTruthy()
  })

  it('copies a new line to the browser while the tab is hidden', async () => {
    vi.useFakeTimers()
    const built = stubNotification('granted')
    showing(false)
    renderBell(NO_BELL, { unread: 1, invitations_waiting: 0, notifications: [pools('parts_assigned', { checks: 10, place: 'Payment', round: 2 })] })
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    expect(built).toEqual([])  // the first look is not a new line
    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS) })
    expect(built).toEqual([['RelayQA · Payments', { body: 'Omar Khatib assigned you 10 checks of “Payment” · round 2', tag: '21' }]])
  })

  it('does not notify while the tab shows', async () => {
    vi.useFakeTimers()
    const built = stubNotification('granted')
    showing(true)
    renderBell(NO_BELL, { unread: 1, invitations_waiting: 0, notifications: [pools('parts_assigned', { checks: 10, place: 'Payment', round: 2 })] })
    await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS) })
    expect(built).toEqual([])
  })

  it('shows a line in the browser only when it is allowed and the tab is hidden', () => {
    const built = stubNotification('default')
    showing(false)
    showInBrowser('RelayQA', 'a line', '1')
    expect(built).toEqual([])  // not allowed
    stubNotification('granted')
    showing(true)
    showInBrowser('RelayQA', 'a line', '1')
    expect(built).toEqual([])  // the tab shows
    const allowed = stubNotification('granted')
    showing(false)
    showInBrowser('RelayQA', 'a line', '1')
    expect(allowed).toEqual([['RelayQA', { body: 'a line', tag: '1' }]])  // the twin
  })

  it("joins a ticket's comments of one day into one row, which opens the ticket and reads them all", async () => {
    const user = userEvent.setup()
    showing(true)
    const comment = (id: number) => pools('ticket_comment', { code: 'BUG-1', excerpt: `comment ${id}` }, id)
    const lines = [comment(34), comment(33), comment(32), comment(31), pools('mentioned', { code: 'BUG-1' }, 30),
      { ...pools('invitation', null, 29), needs_answer: true, subject_id: 5 }]
    const fetch = stubFetch({ 'GET /api/me': member, 'GET /api/me/notifications': { unread: 6, invitations_waiting: 0, notifications: lines },
      'POST /api/me/notifications/read': { unread: 2, invitations_waiting: 0, notifications: lines.slice(4) } })
    render(
      <LanguageProvider><MemoryRouter>
        <SessionProvider><TestRoutes pages={{ root: <p>the page</p>, ticket: <p>the ticket</p> }} /></SessionProvider>
      </MemoryRouter></LanguageProvider>,
    )
    await user.click(await screen.findByRole('button', { name: 'Notifications (3)' }))
    const menu = screen.getByRole('menu')
    expect(within(menu).getByText(said('comments on BUG-1'))).toBeTruthy()
    expect(within(menu).getAllByRole('menuitem')).toHaveLength(2)  // the joined row and the mention; the invitation is no button
    expect(within(menu).getByRole('button', { name: 'Accept' })).toBeTruthy()
    await user.click(within(menu).getByText(said('comments on BUG-1')))
    expect(await screen.findByText('the ticket')).toBeTruthy()
    expect(bodyOf(fetch, 'POST /api/me/notifications/read')).toEqual({ ids: [34, 33, 32, 31] })
  })

  /** Draw the bell over these lines, with the pages a line can open; the line read leaves the bell empty. */
  function renderOpening(lines: Notification[]) {
    const fetch = stubFetch({ 'GET /api/me': member, 'GET /api/me/notifications': { unread: lines.length, invitations_waiting: 0, notifications: lines },
      'POST /api/me/notifications/read': { unread: 0, invitations_waiting: 0, notifications: [] },
      'POST /api/p/{slug}/rounds/{round_id}/enter': boot.round_in_view! })
    render(
      <LanguageProvider><MemoryRouter>
        <SessionProvider><TestRoutes pages={{ root: <p>the page</p>, node: <p>the section</p>, tasks: <p>my tasks</p> }} /></SessionProvider>
      </MemoryRouter></LanguageProvider>,
    )
    return fetch
  }

  it("a section's line enters its round and opens the section's page", async () => {
    const user = userEvent.setup()
    showing(true)
    const fetch = renderOpening([pools('parts_assigned', { checks: 3, place: 'Payment', round: 2, round_id: 20, node_id: 5 })])
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    await user.click(within(screen.getByRole('menu')).getByRole('menuitem'))
    expect(await screen.findByText('the section')).toBeTruthy()
    const sent = fetch.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${url}`)
    expect(sent).toContain('POST /api/p/demo/rounds/20/enter')
    expect(sent.indexOf('POST /api/me/notifications/read')).toBeLessThan(sent.indexOf('POST /api/p/demo/rounds/20/enter'))
  })

  it('a line of set away opens My tasks in the project', async () => {
    const user = userEvent.setup()
    showing(true)
    renderOpening([pools('set_away', null)])
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    await user.click(within(screen.getByRole('menu')).getByRole('menuitem'))
    expect(await screen.findByText('my tasks')).toBeTruthy()
  })

  it("the bell's line shows its project and its age", async () => {
    const user = userEvent.setup()
    showing(true)
    renderBell({ unread: 1, invitations_waiting: 0, notifications: [pools('ticket_closed', { code: 'BUG-9' })] })
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    const meta = screen.getByRole('menu').querySelector('.bell-meta')!
    expect(within(meta as HTMLElement).getByText('Payments')).toBeTruthy()
    expect(meta.querySelector('bdi')?.textContent).toMatch(/ago|days|hours|minutes/)
  })

  it('a line that needs an answer opens nothing', async () => {
    const user = userEvent.setup()
    showing(true)
    renderOpening([{ ...pools('invitation', null), needs_answer: true, subject_id: 5 }])
    await user.click(await screen.findByRole('button', { name: 'Notifications (1)' }))
    expect(within(screen.getByRole('menu')).queryByRole('menuitem')).toBeNull()
  })
})
