// ticketDetails.test.tsx: the card "Details" on the open ticket — who holds the ticket, the line that says why
// the person may not act, one button for each action the server offers in its order, and the form of each action
// drawn in place under the line, never a dialog. The card never works out a role: every test here changes
// `allowed_actions` and the holder, and reads what the card draws.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Bootstrap, TicketDetail } from '../../../lib/types'
import ticketCss from '../../../styles/ticket.css?raw'
import { isolated, tomorrowDay } from '../../../lib/format'
import { boot, settle, ticketDetail, tasks } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { TicketPage } from './TicketPage'

/** The frame: a developer, a second developer who is away, a tester, a second tester who is away, the person, and an agent. */
const frame: Bootstrap = {
  ...boot,
  people: [
    { id: 3, key: 'human-3', name: 'Ahmad Salim', kind: 'human', roles: ['developer'], away: false, assignable_to: ['fix'] },
    { id: 4, key: 'human-4', name: 'Bilal Haddad', kind: 'human', roles: ['developer'], away: true, assignable_to: ['fix'] },
    { id: 5, key: 'human-5', name: 'Nour Aziz', kind: 'human', roles: ['tester'], away: false, assignable_to: ['test'] },
    { id: 6, key: 'human-6', name: 'Rami Said', kind: 'human', roles: ['tester'], away: true, assignable_to: ['test'] },
    { id: 7, key: 'human-7', name: 'سارة النجار', kind: 'human', roles: ['owner', 'tester', 'developer'], away: false, assignable_to: ['fix', 'test'] },
    // suspended: they hold both roles, and the server says no work can be assigned them
    { id: 8, key: 'human-8', name: 'Gone Suspended', kind: 'human', roles: ['developer', 'tester'], away: false, assignable_to: [] },
    { id: 9, key: 'agent-9', name: 'Claude', kind: 'agent', roles: ['developer', 'tester'], away: false, assignable_to: [] },
  ],
}

type Held = NonNullable<TicketDetail['held_by']>
/** A ticket's "Held by" with the fields the stub leaves out. */
const held = (over: Partial<Held>): Held => ({ name: null, pool_of: null, you: false, away: false, ...over })

/** Open the ticket page for the person (id 7) with this ticket, in a project with this repo; the action answers the same ticket. */
function renderTicket(over: Partial<TicketDetail>, repo: string | null = null) {
  const ticket: TicketDetail = { ...ticketDetail, status: 'new', allowed_actions: ['comment'], ...over }
  const framed: Bootstrap = { ...frame, project: { ...frame.project, repo_url: repo } }
  return openAt('/p/demo/tickets/BUG-001', { ticket: <TicketPage /> }, {
    'GET /api/me/tasks': tasks,
    'GET /api/me/projects': { projects: [], last_project: null, invitations: [] }, 'GET /api/me/invitations': [],
    'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed,
    'GET /api/p/{slug}/tickets/{code}': ticket,
    'POST /api/p/{slug}/tickets/{code}/actions': ticket,
  })
}

/** Return the card "Details", once the page has drawn it. */
async function card() {
  return within((await screen.findByRole('heading', { name: /Details/ })).closest('.card') as HTMLElement)
}

/** Return the actions at the end of the card's line. */
async function acts() {
  return within((await card()).getByRole('button', { name: /Details/ }).closest('.card')!.querySelector('.ticket-acts') as HTMLElement)
}

/** Open the card, which opens folded unless the person left it open. */
async function openDetails() {
  const details = await card()
  const fold = details.getByRole('button', { name: /Details/ })
  if (fold.getAttribute('aria-expanded') === 'false') await userEvent.click(fold)
  return details
}

/** Return the body the last action was sent with. */
const sent = (fetched: ReturnType<typeof renderTicket>) => fetched.sent('POST /api/p/{slug}/tickets/{code}/actions').at(-1)!.body

afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('the card Details on the ticket page', () => {
  it('folds the details into one line with only the rows no other place shows', async () => {
    renderTicket({ severity: 'major', commit_ref: 'a1b2c3d', held_by: held({ name: 'Ahmad Salim' }) })
    const details = await card()
    const fold = details.getByRole('button', { name: /Details/ })
    expect(fold.getAttribute('aria-expanded')).toBe('false')
    // who holds it, then the values of the rows that have one: nothing for the others, and no dash
    expect(fold.textContent).toBe('DetailsHeld by Ahmad Salim · severity Major · commit a1b2c3d')
    await userEvent.click(fold)
    expect(fold.getAttribute('aria-expanded')).toBe('true')
    expect(details.getAllByText(/^(Held by|Severity|Commit|Close note|Duplicate of|Duplicated by|Arose from|Gave rise to|From the same check)$/).map((k) => k.textContent))
      .toEqual(['Held by', 'Severity', 'Commit'])
    expect(details.queryByText('—')).toBeNull()
  })

  it("says the agent works on it after the holder, folded and open", async () => {
    renderTicket({ held_by: held({ name: 'سارة النجار', you: true }), taken_by: 'Claude', taken_by_acted_at: new Date().toISOString() })
    const details = await card()
    const fold = details.getByRole('button', { name: /Details/ })
    expect(fold.textContent).toBe('DetailsHeld by You · Claude is working on it · last act today')
    expect(fold.querySelector('.taken .ti-robot')).toBeTruthy()
    await userEvent.click(fold)
    const row = details.getByText('You').parentElement!
    expect(row.querySelector('.taken')?.textContent).toBe('Claude is working on it · last act today')
    cleanup()
    renderTicket({ held_by: held({ name: 'سارة النجار', you: true }) })  // the twin: the person took it themself
    expect((await card()).getByRole('button', { name: /Details/ }).querySelector('.taken')).toBeNull()
  })

  it('says in the past that the agent worked on a reopened ticket', async () => {
    renderTicket({ status: 'reopened', held_by: held({ name: 'سارة النجار', you: true }), taken_by: 'Claude', taken_by_acted_at: new Date().toISOString() })
    expect((await card()).getByRole('button', { name: /Details/ }).textContent).toBe('DetailsHeld by You · Claude worked on it')
  })

  it("a commit opens in the project's repo", async () => {
    renderTicket({ commit_ref: 'a1b2c3d' }, 'https://github.com/example/shop/')
    const details = await openDetails()
    expect(details.getByRole('link', { name: 'a1b2c3d' }).getAttribute('href')).toBe('https://github.com/example/shop/commit/a1b2c3d')
  })

  it('a commit is text when the project names no repo', async () => {
    renderTicket({ commit_ref: 'a1b2c3d' })
    const details = await openDetails()
    expect(details.getByText('a1b2c3d')).toBeTruthy()
    expect(details.queryByRole('link', { name: 'a1b2c3d' })).toBeNull()
  })

  it('keeps the fold the person chose', async () => {
    renderTicket({ held_by: held({ name: 'Ahmad Salim' }) })
    await openDetails()
    cleanup()
    renderTicket({ held_by: held({ name: 'Ahmad Salim' }) })
    expect((await card()).getByRole('button', { name: /Details/ }).getAttribute('aria-expanded')).toBe('true')
  })

  it('keeps the actions whole below the line when they do not fit', async () => {
    renderTicket({ allowed_actions: ['comment', 'close', 'assign', 'start_fix', 'take'], held_by: held({ pool_of: 'Sara Najjar' }) })
    const line = (await card()).getByRole('button', { name: /Details/ }).closest('.ticket-line')!
    // the line wraps its parts, the actions are its last part, and the summary is never cut with an ellipsis
    expect(ticketCss).toMatch(/\.ticket-line \{[^}]*flex-wrap: wrap/)
    expect(ticketCss).not.toMatch(/\.ticket-sum \{[^}]*text-overflow/)
    expect([...line.children].map((part) => part.className)).toEqual(['ticket-fold', 'ticket-acts'])
  })

  it('draws one button per action the ticket offers, in the order of round 9', async () => {
    renderTicket({ allowed_actions: ['comment', 'close', 'assign', 'start_fix', 'take'], held_by: held({ pool_of: 'Sara Najjar' }) })
    expect((await acts()).getAllByRole('button').map((b) => b.textContent)).toEqual(['Take it', 'Start work', 'Assign', 'Close'])
  })

  it('draws no button of the work for an action the ticket does not offer', async () => {
    renderTicket({ allowed_actions: ['comment'], held_by: held({ name: 'Ahmad Salim' }) })
    expect((await acts()).queryAllByRole('button')).toEqual([])
  })

  it('names the holder, You in blue, an away holder, or the pool', async () => {
    renderTicket({ held_by: held({ name: 'سارة النجار', you: true }) })
    expect((await openDetails()).getByText('You').className).toContain('t-info')
    cleanup()
    renderTicket({ held_by: held({ name: 'Ahmad Salim', away: true }) })
    const away = (await openDetails()).getByText('Ahmad Salim').parentElement!
    // the away mark is one component, in the neutral tone wherever a holder is named
    expect(within(away).getByText('Away').className).toContain('t-neutral')
    expect(within(away).getByText(/Away: it waits for them/)).toBeTruthy()
    cleanup()
    renderTicket({ held_by: held({ pool_of: 'Sara Najjar' }) })
    expect((await openDetails()).getByText("Sara Najjar's pool")).toBeTruthy()
    cleanup()
    renderTicket({ status: 'closed', held_by: null })
    expect((await openDetails()).getByText('no one: closed')).toBeTruthy()
  })

  it('says why the person may not act', async () => {
    renderTicket({ allowed_actions: ['comment'], held_by: held({ name: 'Ahmad Salim' }) })
    expect((await card()).getByText(/In Ahmad Salim's queue/)).toBeTruthy()
    cleanup()
    // the fix's holder of a ticket that needs info
    renderTicket({ status: 'needs_info', assignee_id: 7, allowed_actions: ['comment'], held_by: held({ name: 'Nour Aziz' }) })
    expect((await card()).getByText(/It waits for the answer/)).toBeTruthy()
    cleanup()
    // the twin: a person who may act reads no such line
    renderTicket({ allowed_actions: ['comment', 'take'], held_by: held({ name: 'Ahmad Salim', away: true }) })
    expect((await acts()).getByRole('button', { name: 'Take it' })).toBeTruthy()
    expect(screen.queryByText(/queue/)).toBeNull()
  })

  it('keeps the reply being written when a button of the card acts', async () => {
    renderTicket({ allowed_actions: ['comment', 'take'], held_by: held({ name: 'Ahmad Salim', away: true }) })
    const user = userEvent.setup()
    const reply = await screen.findByPlaceholderText(/Write your reply/)
    await user.type(reply, 'a draft')
    await user.click((await acts()).getByRole('button', { name: 'Take it' }))
    await vi.waitFor(() => expect(screen.queryByText(/queue/)).toBeNull())
    expect((reply as HTMLTextAreaElement).value).toBe('a draft')
  })

  it('asks the opener for info with a question, before or during the work', async () => {
    const fetched = renderTicket({ status: 'in_progress', allowed_actions: ['comment', 'request_info', 'ready_for_retest'], held_by: held({ name: 'سارة النجار', you: true }) })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Request info' }))
    const form = within(screen.getByRole('group', { name: 'Request info on this ticket' }))
    const ask = form.getByRole('button', { name: 'Request info' }) as HTMLButtonElement
    expect(ask.disabled).toBe(true)
    await user.type(form.getByLabelText('Your question'), 'which build?')
    await user.click(ask)
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Request info on this ticket' })).toBeNull())
    expect(sent(fetched)).toMatchObject({ action: 'request_info', body: 'which build?' })
  })

  it('still says whose queue holds the ticket when the only button is the request for info', async () => {
    renderTicket({ allowed_actions: ['comment', 'request_info'], held_by: held({ name: 'Ahmad Salim' }) })
    expect((await card()).getByText(/In Ahmad Salim's queue/)).toBeTruthy()
  })

  it('reads back with you on a reopened ticket', async () => {
    renderTicket({ status: 'reopened', allowed_actions: ['comment', 'start_fix', 'give_back'], held_by: held({ name: 'سارة النجار', you: true }) })
    expect((await card()).getByText('Back with you: you last marked it ready')).toBeTruthy()
  })

  it('asks the commit before ready for retest', async () => {
    const fetched = renderTicket({ status: 'in_progress', allowed_actions: ['comment', 'ready_for_retest', 'give_back'], held_by: held({ name: 'سارة النجار', you: true }) })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Ready for retest' }))
    const form = within(screen.getByRole('group', { name: 'Ready for retest' }))
    const send = form.getByRole('button', { name: 'Ready for retest' }) as HTMLButtonElement
    expect(send.disabled).toBe(true)
    await user.type(form.getByLabelText('Commit'), 'abc')
    expect(send.disabled).toBe(false)
    await user.click(send)
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Ready for retest' })).toBeNull())
    expect(sent(fetched)).toMatchObject({ action: 'ready_for_retest', commit_ref: 'abc' })
  })

  it('opens a give back in place and waits for its reason', async () => {
    const fetched = renderTicket({ status: 'in_progress', allowed_actions: ['comment', 'close', 'give_back'], held_by: held({ name: 'سارة النجار', you: true }) })
    const user = userEvent.setup()
    const reply = (await screen.findByRole('button', { name: 'Send reply' })).parentElement!
    // the reply's row holds the reply alone: the work is in the card
    expect(within(reply).queryByRole('button', { name: 'Close' })).toBeNull()
    expect(within(reply).getAllByRole('button').map((b) => b.textContent)).toEqual(['Send reply'])
    await user.click((await acts()).getByRole('button', { name: 'Give back' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    const form = within(screen.getByRole('group', { name: 'Give back this ticket' }))
    const give = form.getByRole('button', { name: 'Give back' }) as HTMLButtonElement
    expect(give.disabled).toBe(true)
    await user.type(form.getByLabelText('The reason'), 'blocked by the API')
    await user.click(give)
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Give back this ticket' })).toBeNull())
    expect(sent(fetched)).toEqual({ action: 'give_back', body: 'blocked by the API', attachment_ids: [] })
  })

  it('draws the pause line with its three texts and offers Resume before Ready, and no line for an unpaused ticket', async () => {
    // Proven by mutation: drop the `ticket.pause &&` condition in TicketHead; the second render has no pause and this goes red.
    const pause = { at: new Date().toISOString(), by: 'Claude', by_kind: 'agent' as const, reason: 'Waiting for the owner', reached: 'Step 2' }
    renderTicket({ status: 'in_progress', pause, allowed_actions: ['comment', 'resume', 'ready_for_retest'], held_by: held({ name: 'سارة النجار', you: true }) })
    const line = await waitFor(() => {
      const found = document.querySelector('.pause-line')
      expect(found).toBeTruthy()
      return found as HTMLElement
    })
    expect(line.textContent).toContain('Paused · today · Claude')
    expect(line.textContent).toContain('Waiting for the owner')
    expect(line.textContent).toContain(`Where it reached: ${isolated('Step 2')}`)
    expect(line.querySelector('.agent-mark')).toBeTruthy()
    const buttons = (await acts()).getAllByRole('button').filter((b) => ['Resume', 'Ready for retest', 'Pause'].includes(b.textContent ?? ''))
    expect(buttons.map((b) => b.textContent)).toEqual(['Resume', 'Ready for retest'])
    expect(buttons[0].className).toContain('primary')
    expect(buttons[1].className).not.toContain('primary')
    await settle()
    cleanup()
    renderTicket({ status: 'in_progress', pause: null, allowed_actions: ['comment', 'ready_for_retest', 'pause'], held_by: held({ name: 'سارة النجار', you: true }) })
    const actions = await acts()
    expect(document.querySelector('.pause-line')).toBeNull()
    expect(actions.getByRole('button', { name: 'Ready for retest' }).className).toContain('primary')
    await settle()
  })

  it('sends the reason and where it reached, and stays disabled while either is empty', async () => {
    const fetched = renderTicket({ status: 'in_progress', allowed_actions: ['comment', 'ready_for_retest', 'pause'], held_by: held({ name: 'سارة النجار', you: true }) })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Pause' }))
    const form = within(screen.getByRole('group', { name: 'Pause the work' }))
    const pause = form.getByRole('button', { name: 'Pause' }) as HTMLButtonElement
    expect(pause.disabled).toBe(true)
    await user.type(form.getByLabelText('The reason'), 'Waiting for the owner')
    expect(pause.disabled).toBe(true)
    await user.type(form.getByLabelText('Where you reached'), 'Step 2')
    expect(pause.disabled).toBe(false)
    await user.click(pause)
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Pause the work' })).toBeNull())
    expect(sent(fetched)).toEqual({ action: 'pause', body: 'Waiting for the owner', reached: 'Step 2', attachment_ids: [] })
  })

  it('says why the holder may not act while their agent works, and stops saying it once the ticket is paused', async () => {
    // the buttons are gone because the server did not offer them; the line is the only word of why
    const working = { status: 'in_progress' as const, assignee_id: 7, taken_by: 'Claude', agent_at_work: 'Claude', allowed_actions: ['comment', 'pause'] as TicketDetail['allowed_actions'], held_by: held({ name: 'سارة النجار', you: true }) }
    renderTicket(working)
    const details = await openDetails()
    expect(details.getByText('Claude is working on it. Pause it to give it back, assign, close or defer it.')).toBeTruthy()
    cleanup()
    renderTicket({ ...working, pause: { at: new Date().toISOString(), by: 'سارة النجار', by_kind: 'human', reason: 'x', reached: 'y' }, agent_at_work: null, allowed_actions: ['comment', 'resume'] })
    const paused = await openDetails()
    expect(paused.queryByText(/is working on it/)).toBeNull()
  })

  it('closes the form on Cancel and on Esc, and stays on the page', async () => {
    renderTicket({ status: 'in_progress', allowed_actions: ['comment', 'give_back'], held_by: held({ name: 'سارة النجار', you: true }) })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Give back' }))
    await user.click(within(screen.getByRole('group', { name: 'Give back this ticket' })).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('group', { name: 'Give back this ticket' })).toBeNull()
    await user.click((await acts()).getByRole('button', { name: 'Give back' }))
    expect(screen.getByRole('group', { name: 'Give back this ticket' })).toBeTruthy()
    // with no field in focus, Esc would take the shell back to the list: the form takes the key first
    ;(document.activeElement as HTMLElement).blur()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('group', { name: 'Give back this ticket' })).toBeNull()
    // Esc closed the form; it did not also take the person off the page
    expect(screen.getByRole('heading', { name: /Details/ })).toBeTruthy()
  })

  it('defers with a reason asked in its form', async () => {
    const fetched = renderTicket({ kind: 'enhancement', allowed_actions: ['comment', 'close', 'defer'], held_by: held({ pool_of: 'Sara Najjar' }) })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Defer' }))
    const form = within(screen.getByRole('group', { name: 'Defer this ticket' }))
    expect((form.getByRole('button', { name: 'Defer' }) as HTMLButtonElement).disabled).toBe(true)
    await user.type(form.getByLabelText('The reason'), 'next quarter')
    await user.click(form.getByRole('button', { name: 'Defer' }))
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Defer this ticket' })).toBeNull())
    expect(sent(fetched)).toMatchObject({ action: 'defer', body: 'next quarter' })
  })

  it('defers until a release picked from the open ones', async () => {
    const fetched = renderTicket({ kind: 'enhancement', allowed_actions: ['comment', 'defer'], held_by: held({ pool_of: 'Sara Najjar' }),
      return_releases: [{ id: 7, name: '2.6' }, { id: 5, name: '2.5' }] })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Defer' }))
    const form = within(screen.getByRole('group', { name: 'Defer this ticket' }))
    expect(form.getByRole('radio', { name: 'No return point' }).getAttribute('aria-checked')).toBe('true')
    await user.click(form.getByRole('radio', { name: 'Until a release' }))
    await user.click(form.getByRole('button', { name: /Until a release/ }))
    await user.click(screen.getByRole('option', { name: '2.5' }))
    await user.type(form.getByLabelText('The reason'), 'next quarter')
    await user.click(form.getByRole('button', { name: 'Defer' }))
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Defer this ticket' })).toBeNull())
    expect(sent(fetched)).toEqual({ action: 'defer', body: 'next quarter', return_release_id: 5, attachment_ids: [] })
  })

  it('defers with no return point, sending neither field', async () => {
    const fetched = renderTicket({ kind: 'enhancement', allowed_actions: ['comment', 'defer'], held_by: held({ pool_of: 'Sara Najjar' }),
      return_releases: [{ id: 7, name: '2.6' }] })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Defer' }))
    const form = within(screen.getByRole('group', { name: 'Defer this ticket' }))
    await user.type(form.getByLabelText('The reason'), 'later')
    await user.click(form.getByRole('button', { name: 'Defer' }))
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: 'Defer this ticket' })).toBeNull())
    expect(sent(fetched)).toEqual({ action: 'defer', body: 'later', attachment_ids: [] })
  })

  it('offers no release to come back with when the project has no open release', async () => {
    renderTicket({ kind: 'enhancement', allowed_actions: ['comment', 'defer'], held_by: held({ pool_of: 'Sara Najjar' }), return_releases: [] })
    await userEvent.click((await acts()).getByRole('button', { name: 'Defer' }))
    const form = within(screen.getByRole('group', { name: 'Defer this ticket' }))
    expect(form.getAllByRole('radio').map((r) => r.textContent)).toEqual(['No return point', 'Until a date'])
  })

  it('offers no day before tomorrow to come back on', async () => {
    renderTicket({ kind: 'enhancement', allowed_actions: ['comment', 'defer'], held_by: held({ pool_of: 'Sara Najjar' }) })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Defer' }))
    const form = within(screen.getByRole('group', { name: 'Defer this ticket' }))
    await user.click(form.getByRole('radio', { name: 'Until a date' }))
    expect(form.getByLabelText('Until a date').getAttribute('min')).toBe(tomorrowDay())
  })

  it('says a deferred ticket comes back with its release', async () => {
    renderTicket({ kind: 'enhancement', status: 'deferred', return_release: '2.5' })
    expect((await card()).getByRole('button', { name: /Details/ }).textContent).toBe('DetailsHeld by no one: deferred until 2.5')
  })

  it('assigns the retest to a tester, each named available or away', async () => {
    const fetched = renderTicket({ status: 'awaiting_retest', retest_build: '2.4.1', allowed_actions: ['comment', 'assign'], held_by: held({ name: 'Nour Aziz' }) })
    const user = userEvent.setup()
    await user.click((await acts()).getByRole('button', { name: 'Assign the retest' }))
    const form = within(screen.getByRole('group', { name: "Assign BUG-001's retest" }))
    const people = form.getAllByRole('checkbox').map((c) => c.closest('label')!.textContent)
    // the testers alone, the person last, no developer and no agent
    expect(people).toEqual([
      'Nour Azizavailable',
      'Rami SaidAway: it waits for them, or someone else takes it',
      'Youسارة النجار · available',
    ])
    const assign = form.getByRole('button', { name: 'Assign' }) as HTMLButtonElement
    expect(assign.disabled).toBe(true)
    await user.click(form.getByRole('checkbox', { name: /Nour Aziz/ }))
    await user.click(assign)
    await vi.waitFor(() => expect(screen.queryByRole('group', { name: "Assign BUG-001's retest" })).toBeNull())
    expect(sent(fetched)).toMatchObject({ action: 'assign', assignee_id: 5 })
  })

  it('assigns the fix to a developer', async () => {
    renderTicket({ allowed_actions: ['comment', 'assign'], held_by: held({ pool_of: 'Sara Najjar' }) })
    await userEvent.click((await acts()).getByRole('button', { name: 'Assign' }))
    const form = within(screen.getByRole('group', { name: "Assign BUG-001's fix" }))
    expect(form.getAllByRole('checkbox').map((c) => c.closest('label')!.querySelector('b')!.textContent)).toEqual(['Ahmad Salim', 'Bilal Haddad', 'You'])
  })

  // The list is the server's: `assignable_to` of the frame's people, and the person a retest bars from judging.
  // Mutation: filter by `p.roles.includes(role)` in `AssignChoices` again; the suspended person is listed.
  it('leaves out a suspended person, and the tester a retest bars from judging', async () => {
    renderTicket({ allowed_actions: ['comment', 'assign'], held_by: held({ pool_of: 'Sara Najjar' }) })
    await userEvent.click((await acts()).getByRole('button', { name: 'Assign' }))
    const fix = within(screen.getByRole('group', { name: "Assign BUG-001's fix" }))
    expect(fix.queryByRole('checkbox', { name: /Gone Suspended/ })).toBeNull()
    cleanup()
    renderTicket({ status: 'awaiting_retest', retest_build: '2.4.1', barred_from_judging: 5, allowed_actions: ['comment', 'assign'], held_by: held({ name: 'Rami Said' }) })
    await userEvent.click((await acts()).getByRole('button', { name: 'Assign the retest' }))
    const retest = within(screen.getByRole('group', { name: "Assign BUG-001's retest" }))
    expect(retest.getAllByRole('checkbox').map((c) => c.closest('label')!.querySelector('b')!.textContent)).toEqual(['Rami Said', 'You'])
  })

  it('a joined ticket names its steps and asks one verdict', async () => {
    renderTicket({ status: 'awaiting_retest', retest_build: '2.4.1', step_no: 3, joined_steps: [5], allowed_actions: ['comment', 'fixed', 'not_fixed'], held_by: held({ name: 'سارة النجار', you: true }) })
    const verdict = await card()
    expect(verdict.getByText(/steps 3 and 5 of USR-001, where it was found/)).toBeTruthy()
    expect(verdict.getByText(/^One verdict for the ticket: “Not fixed” if any of its steps is still bad/)).toBeTruthy()
  })

  it('names the step of the check in the verdict', async () => {
    renderTicket({ status: 'awaiting_retest', retest_build: '2.4.1', step_no: 3, allowed_actions: ['comment', 'fixed', 'not_fixed'], held_by: held({ name: 'سارة النجار', you: true }) })
    expect((await card()).getByText(/step 3 of USR-001, where it was found/)).toBeTruthy()
  })
})
