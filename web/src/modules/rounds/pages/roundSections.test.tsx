// roundSections.test.tsx: the page "Round N's parts": each section and branch of any
// round, by its address, on a page of the full width: who holds them, and the buttons of what the person has in each row:
// "Assign" for the round's starter or an owner, "Take" when the pool holds checks, "Give back" for what is the person's.
// Each opens its form under its row; taking and giving back move the checks their form lists.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Bootstrap, SectionRow, Round, RoundSections } from '../../../lib/types'
import { boot, counts, findToast, refusal, tasks, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { RoundSectionsInViewPage, RoundSectionsPage } from './RoundSectionsPage'

/** The frame of a tester (id 7, the person signed in) with a colleague, in round 1 as the round in view, allowed to take. */
const frame: Bootstrap = {
  ...boot,
  allowed_commands: [...boot.allowed_commands, 'take_part', 'give_back_part'],
  people: [
    ...boot.people,
    { id: 7, key: 'human-7', name: 'سارة النجار', kind: 'human', roles: ['tester'], away: false, assignable_to: ['test'] },
    { id: 8, key: 'human-8', name: 'Omar Khatib', kind: 'human', roles: ['tester'], away: false, assignable_to: ['test'] },
  ],
}

/** A section or branch of the round, with its holders. */
const row = (id: number, title: string, depth: number, over: Partial<SectionRow> = {}): SectionRow => ({
  node: { id, title }, depth, checks: 3, left: 3, holders: [], pool: 0, mine: 0, ...over,
})

/** Sales holds a pool check and one of the person's; Payment, under it, is all the person's and finished. */
const SECTIONS: RoundSections = {
  round: { id: 1, number: 1, title: 'Round 1', build: null, environment: null },
  started_by_id: 8, started_by: 'Omar Khatib',
  holders: [{ person_id: 8, name: 'Omar Khatib', count: 1 }, { person_id: 7, name: 'سارة النجار', count: 2 }, { person_id: null, name: null, count: 1 }],
  rows: [
    row(1, 'Sales', 0, {
      holders: [{ person_id: 8, name: 'Omar Khatib', count: 1 }, { person_id: 7, name: 'سارة النجار', count: 1 }, { person_id: null, name: null, count: 1 }],
      pool: 1, mine: 1,
    }),
    row(2, 'Payment', 1, { checks: 1, left: 0, holders: [{ person_id: 7, name: 'سارة النجار', count: 1 }] }),
  ],
  allowed_actions: [],
}

/**
 * Open the page at an address (round 1's sections, the round in view's, by default), with the round in view running, the person
 * signed in a tester, and these sections.
 */
function renderSections(sections: RoundSections = SECTIONS, frameOver: Partial<Bootstrap> = {}, routes: StubRoutes = {}, address = '/p/demo/rounds/1/sections') {
  return openAt(address, {
    roundSections: <RoundSectionsPage />, roundSectionsInView: <RoundSectionsInViewPage />, nodes: <div>the checks</div>, node: <div>the section</div>, releases: <div>the releases</div>,
  }, {
    'GET /api/me/tasks': tasks,
    'GET /api/me/projects': { projects: [], last_project: null, invitations: [] }, 'GET /api/me/invitations': [],
    'GET /api/p/{slug}/bootstrap': { ...frame, ...frameOver }, 'GET /api/p/{slug}/counts': { ...frame, ...frameOver },
    'GET /api/p/{slug}/rounds/{round_id}/sections': sections,
    // the take and give back forms read their checks on the click
    'GET /api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks': ({ url }) => (url.searchParams.get('held') === 'pool'
      ? [{ code: 'SAL-008', branch: 'Payment' }] : [{ code: 'SAL-011', branch: 'Payment' }]),
    'POST /api/p/{slug}/rounds/{round_id}/parts/take': boot.round_in_view!,
    'POST /api/p/{slug}/rounds/{round_id}/parts/give-back': boot.round_in_view!,
    'POST /api/p/{slug}/rounds/{round_id}/parts/assign': boot.round_in_view!,
    ...routes,
  })
}

/** Return the rows of the table, and a form open under one of them, in order. */
const tableOrder = () => [...document.querySelectorAll('.sections-table tbody tr')].map((tr) => (tr.classList.contains('after-row') ? 'form' : 'row'))

/** Return the row of the table that holds this name. */
const rowOf = async (name: string) => (await screen.findByText(name, { selector: 'td b' })).closest('tr') as HTMLElement
// the acts of a row: its fold is no act
const buttons = (tr: HTMLElement) => within(tr).queryAllByRole('button').filter((b) => !b.classList.contains('sections-fold')).map((b) => b.textContent)
/** Return the forms open under the rows: the chips' group is no form. */
const forms = () => screen.queryAllByRole('group').filter((g) => !g.classList.contains('sections-chips'))


afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe("the page \"Round N's parts\"", () => {
  it("opens any round's sections by its address, at the full width", async () => {
    const other: RoundSections = { ...SECTIONS, round: { id: 2, number: 2, title: 'Round 2', build: '2.4', environment: 'Windows 11' } }
    const fetched = renderSections(other, {}, {}, '/p/demo/rounds/2/sections')
    // the round in view is round 1, and round 2's sections are read by its id
    expect(await screen.findByText("Round 2's parts")).toBeTruthy()
    expect(fetched.calls().includes('GET /api/p/demo/rounds/2/sections')).toBe(true)
    expect(document.querySelector('.shell-page')?.classList.contains('full')).toBe(true)
    expect(document.querySelector('.page-head .sub')?.textContent?.replace(/[⁦-⁩]/g, '')).toBe('build 2.4 · Windows 11 · started by Omar Khatib')
    // a section's page is the round in view's: the rows of another round lead nowhere
    expect(screen.queryByRole('link', { name: 'Sales' })).toBeNull()
    // the way back leads to the round's card, its fallback
    expect(screen.getByRole('button', { name: /Releases/ })).toBeTruthy()
  })

  it('lists each section and branch with who holds it, and the buttons of what the person has in it', async () => {
    renderSections()
    await screen.findByText("Round 1's parts")
    // the chips: All, the person as "Mine", the pool, then the people, each with its count
    const chips = [...document.querySelectorAll('.sections-chips .scope-btn')].map((c) => c.textContent)
    expect(chips).toEqual(['All4', 'Mine2', 'Pool1', 'Omar Khatib1'])
    // Sales: the pool holds one and the person holds one; Payment holds nothing to take or give back
    expect(buttons(await rowOf('Sales'))).toEqual(['Take 1', 'Give back 1'])
    expect(buttons(await rowOf('Payment'))).toEqual([])
    expect(within(await rowOf('Sales')).getByText('Mine', { selector: 'b' }).className).toContain('t-info')
    expect(within(await rowOf('Payment')).getByText('Done')).toBeTruthy()
    // the round in view's rows lead to their page in the round
    expect(within(await rowOf('Sales')).getByRole('link', { name: 'Sales' }).getAttribute('href')).toBe('/p/demo/nodes/1')
  })

  it('a chip shows the lines its holder holds, and All the whole tree', async () => {
    const user = userEvent.setup()
    renderSections()
    await rowOf('Sales')
    const shown = () => [...document.querySelectorAll('.sections-table tbody td b')].map((b) => b.textContent).filter((x) => x === 'Sales' || x === 'Payment')
    const chip = (name: RegExp) => screen.getByRole('button', { name })
    await user.click(chip(/Omar Khatib/))
    expect(chip(/Omar Khatib/).getAttribute('aria-pressed')).toBe('true')
    expect(shown()).toEqual(['Sales'])
    await user.click(chip(/^Pool/))
    expect(shown()).toEqual(['Sales'])
    await user.click(chip(/^Mine/))
    expect(shown()).toEqual(['Sales', 'Payment'])
    await user.click(chip(/^All/))
    expect(shown()).toEqual(['Sales', 'Payment'])
    expect(chip(/^All/).getAttribute('aria-pressed')).toBe('true')
  })

  it('a section folds its branches', async () => {
    const user = userEvent.setup()
    renderSections()
    await rowOf('Payment')
    await user.click(screen.getByRole('button', { name: 'Fold Sales' }))
    expect(screen.queryByText('Payment', { selector: 'td b' })).toBeNull()
    expect(within(await rowOf('Sales')).getByText('1 branch')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Unfold Sales' }))
    expect(await rowOf('Payment')).toBeTruthy()
    // a filter shows its lines flat: no fold
    await user.click(screen.getByRole('button', { name: /^Mine/ }))
    expect(screen.queryByRole('button', { name: 'Fold Sales' })).toBeNull()
  })

  it("a section's line is shaded, a branch's is not", async () => {
    renderSections()
    expect((await rowOf('Sales')).classList.contains('sections-sec')).toBe(true)
    expect((await rowOf('Payment')).classList.contains('sections-sec')).toBe(false)
  })

  it('the acts are framed and told apart by their icon', async () => {
    renderSections()
    const sales = await rowOf('Sales')
    expect(within(sales).getByRole('button', { name: 'Take 1' }).classList).toContain('act-take')
    expect(within(sales).getByRole('button', { name: 'Take 1' }).classList).toContain('act')
    const back = within(sales).getByRole('button', { name: 'Give back 1' })
    expect(back.classList).toContain('act-back')
    expect(back.classList).not.toContain('ghost')
  })

  it('a long list is paged', async () => {
    const user = userEvent.setup()
    const rows = Array.from({ length: 11 }, (_, i) => row(100 + i, `S${i}`, 0))
    renderSections({ ...SECTIONS, rows })
    await rowOf('S0')
    expect(document.querySelectorAll('.sections-table tbody tr')).toHaveLength(10)
    expect(screen.getByText('1–10 of 11')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    expect(document.querySelectorAll('.sections-table tbody tr')).toHaveLength(1)
    expect(await rowOf('S10')).toBeTruthy()
  })

  it("opens the round in view's sections from the old address", async () => {
    const fetched = renderSections(SECTIONS, {}, {}, '/p/demo/doors')
    expect(await screen.findByText("Round 1's parts")).toBeTruthy()
    expect(fetched.calls().includes('GET /api/p/demo/rounds/1/sections')).toBe(true)
  })

  // the twin of the line above: the round's starter or an owner is offered "Assign" in every row
  it('offers "Assign" in every row to whoever the round offers it to', async () => {
    renderSections({ ...SECTIONS, allowed_actions: ['assign_part'] })
    await screen.findByText('Sales')
    expect(buttons(await rowOf('Sales'))).toEqual(['Assign', 'Take 1', 'Give back 1'])
    expect(buttons(await rowOf('Payment'))).toEqual(['Assign'])
  })

  it("takes the pool's checks in place after listing them", async () => {
    const user = userEvent.setup()
    const fetched = renderSections()
    await user.click(within(await rowOf('Sales')).getByRole('button', { name: 'Take 1' }))
    // the form stands under the row, and no dialog opens
    const form = await screen.findByRole('group', { name: /Take from the section “Sales” · round 1/ })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(tableOrder()).toEqual(['row', 'form', 'row'])
    expect((await rowOf('Sales')).nextElementSibling).toBe(form.closest('tr'))
    expect(within(form).getByText('SAL-008')).toBeTruthy()
    expect(within(form).getByText(/the branch “Payment”/)).toBeTruthy()
    expect(within(form).getByText('1 check in the pool here')).toBeTruthy()
    // only the checks the form listed move, and nothing is sent before "Take them"
    expect(fetched.calls().some((call) => call.startsWith('POST '))).toBe(false)
    await user.click(within(form).getByRole('button', { name: 'Take them' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/take', '/api/p/demo/rounds/1/parts/take').map(({ body }) => body)).toEqual([{ check_codes: ['SAL-008'] }]))
    // the write reloads the page's read, and the form closes
    await waitFor(() => expect(fetched.calls().filter((call) => call === 'GET /api/p/demo/rounds/1/sections')).toHaveLength(2))
    expect(screen.queryByRole('group', { name: /Take from/ })).toBeNull()
  })

  it('the take form lists the checks it read on the click', async () => {
    const user = userEvent.setup()
    const fetched = renderSections(SECTIONS, {}, {
      'GET /api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks': [{ code: 'SAL-020', branch: 'Payment' }, { code: 'SAL-021', branch: 'Payment' }],
    })
    const reads = () => fetched.sent('GET /api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks').filter(({ url }) => url.pathname === '/api/p/demo/rounds/1/sections/1/checks')
    const take = within(await rowOf('Sales')).getByRole('button', { name: 'Take 1' })
    expect(reads()).toHaveLength(0)
    await user.click(take)
    const form = await screen.findByRole('group', { name: /Take from the section “Sales”/ })
    expect(reads().map(({ url }) => url.pathname + url.search)).toEqual(['/api/p/demo/rounds/1/sections/1/checks?held=pool'])
    expect(within(form).getByText('SAL-020')).toBeTruthy()
    expect(within(form).getByText('SAL-021')).toBeTruthy()
  })

  it('says why when the take form cannot read its checks, and opens no form', async () => {
    const user = userEvent.setup()
    renderSections(SECTIONS, {}, {
      'GET /api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks': refusal(409, 'ROUND_NONE_RUNNING', 'The round was closed'),
    })
    await user.click(within(await rowOf('Sales')).getByRole('button', { name: 'Take 1' }))
    expect(await findToast(/The round was closed/)).toBeTruthy()
    expect(screen.queryByRole('group', { name: /Take from/ })).toBeNull()
  })

  it('gives back with a written reason, in place', async () => {
    const user = userEvent.setup()
    const fetched = renderSections()
    await user.click(within(await rowOf('Sales')).getByRole('button', { name: 'Give back 1' }))
    const form = await screen.findByRole('group', { name: /Give back the section “Sales” · round 1/ })
    expect(tableOrder()).toEqual(['row', 'form', 'row'])
    expect(within(form).getByText(/It goes back to Omar Khatib, the round's starter/)).toBeTruthy()
    const send = within(form).getByRole('button', { name: 'Give back' }) as HTMLButtonElement
    expect(send.disabled).toBe(true)
    await user.type(within(form).getByLabelText('The reason'), 'not my area')
    expect(send.disabled).toBe(false)
    await user.click(send)
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/give-back', '/api/p/demo/rounds/1/parts/give-back').map(({ body }) => body)).toEqual([{ check_codes: ['SAL-011'], reason: 'not my area' }]))
  })

  it('the starter gives back to no one', async () => {
    renderSections({ ...SECTIONS, started_by_id: 7, started_by: 'سارة النجار' })
    await screen.findByText('Sales')
    // the person holds a check in Sales, and still has no "Give back": the round is theirs
    expect(buttons(await rowOf('Sales'))).toEqual(['Take 1'])
  })

  it('assigns a branch in place under its row', async () => {
    const user = userEvent.setup()
    const fetched = renderSections({ ...SECTIONS, allowed_actions: ['assign_part'] })
    await user.click(within(await rowOf('Payment')).getByRole('button', { name: 'Assign' }))
    const form = await screen.findByRole('group', { name: /Assign the branch “Payment” · round 1/ })
    expect(tableOrder()).toEqual(['row', 'row', 'form'])
    // the testers alone, the person last as "You"; the first is picked, and the pool is no assignee
    expect(within(form).getAllByRole('radio').map((r) => (r as HTMLInputElement).checked)).toEqual([true, false, false])
    expect(within(form).queryByText('Pool')).toBeNull()
    expect(within(form).getAllByText('You')).toHaveLength(1)
    await user.click(within(form).getByRole('radio', { name: /Omar Khatib/ }))
    await user.click(within(form).getByRole('button', { name: 'Assign' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/assign', '/api/p/demo/rounds/1/parts/assign').map(({ body }) => body)).toEqual([{ node_id: 2, person_id: 8 }]))
  })

  it('offers no search to a small team, and filters a long list of testers by what is typed', async () => {
    const user = userEvent.setup()
    // three testers: no search box
    renderSections({ ...SECTIONS, allowed_actions: ['assign_part'] })
    await user.click(within(await rowOf('Payment')).getByRole('button', { name: 'Assign' }))
    expect(within(await screen.findByRole('group', { name: /Assign the branch/ })).queryByRole('searchbox')).toBeNull()
    cleanup()
    // nine testers: a search box, and the person picked is never one that the filter hides
    const crowd = ['Layla', 'Hani', 'Dina', 'Samir', 'Noor', 'Rami'].map((name, i) => (
      { id: 20 + i, key: `human-${20 + i}`, name: `${name} Qasem`, kind: 'human' as const, roles: ['tester' as const], away: false, assignable_to: ['test' as const] }))
    const fetched = renderSections({ ...SECTIONS, allowed_actions: ['assign_part'] }, { people: [...frame.people, ...crowd] })
    await user.click(within(await rowOf('Payment')).getByRole('button', { name: 'Assign' }))
    const form = await screen.findByRole('group', { name: /Assign the branch/ })
    expect(within(form).getAllByRole('radio')).toHaveLength(9)
    await user.type(within(form).getByRole('searchbox', { name: 'Search a tester' }), 'sam')
    expect(within(form).getAllByRole('radio').map((r) => r.closest('label')?.textContent)).toEqual([expect.stringContaining('Samir Qasem')])
    // the first tester was picked before the filter hid them: the one left is picked now
    await user.click(within(form).getByRole('button', { name: 'Assign' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/assign', '/api/p/demo/rounds/1/parts/assign').map(({ body }) => body)).toEqual([{ node_id: 2, person_id: 23 }]))
  })

  it('says so when no tester matches, and assigns nobody', async () => {
    const user = userEvent.setup()
    const crowd = ['Layla', 'Hani', 'Dina', 'Samir', 'Noor', 'Rami'].map((name, i) => (
      { id: 20 + i, key: `human-${20 + i}`, name: `${name} Qasem`, kind: 'human' as const, roles: ['tester' as const], away: false, assignable_to: ['test' as const] }))
    renderSections({ ...SECTIONS, allowed_actions: ['assign_part'] }, { people: [...frame.people, ...crowd] })
    await user.click(within(await rowOf('Payment')).getByRole('button', { name: 'Assign' }))
    const form = await screen.findByRole('group', { name: /Assign the branch/ })
    await user.type(within(form).getByRole('searchbox'), 'zzz')
    expect(within(form).getByText('No tester\'s name holds “zzz”')).toBeTruthy()
    expect((within(form).getByRole('button', { name: 'Assign' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it("warns only of what is taken from other people's queues", async () => {
    const user = userEvent.setup()
    // Sales: 3 with no result, 1 in the pool and 1 the person's own, so 1 is in another's queue; the second row has none
    const rows = [SECTIONS.rows[0], row(3, 'Refunds', 1, { checks: 4, left: 4, pool: 1, mine: 3 })]
    renderSections({ ...SECTIONS, rows, allowed_actions: ['assign_part'] })
    await user.click(within(await rowOf('Sales')).getByRole('button', { name: 'Assign' }))
    expect(await screen.findByText('3 checks · 3 with no result · 1 of them are in other people\'s queues and move from them to whom you pick.')).toBeTruthy()
    await user.click(within(await rowOf('Refunds')).getByRole('button', { name: 'Assign' }))
    // nothing of it is a colleague's: the warning and its zero are not drawn
    expect(await screen.findByText('4 checks · 4 with no result, and all of them go to whom you pick.')).toBeTruthy()
    expect(screen.queryByText(/other people's queues/)).toBeNull()
  })

  it('opens one form at a time, and Esc closes it without leaving the page', async () => {
    const user = userEvent.setup()
    renderSections({ ...SECTIONS, allowed_actions: ['assign_part'] })
    await user.click(within(await rowOf('Sales')).getByRole('button', { name: 'Take 1' }))
    await screen.findByRole('group', { name: /Take from/ })
    await user.click(within(await rowOf('Payment')).getByRole('button', { name: 'Assign' }))
    expect(screen.queryByRole('group', { name: /Take from/ })).toBeNull()
    expect(forms()).toHaveLength(1)
    await user.keyboard('{Escape}')
    expect(forms()).toHaveLength(0)
    // the page stays: the way back was not taken
    expect(screen.getByText("Round 1's parts")).toBeTruthy()
    expect(screen.queryByText('the releases')).toBeNull()
  })

  it("leaves Esc to a menu open on the page: the form stays until the menu is closed", async () => {
    const user = userEvent.setup()
    renderSections()
    await user.click(within(await rowOf('Sales')).getByRole('button', { name: 'Take 1' }))
    await screen.findByRole('group', { name: /Take from/ })
    // a menu of the frame is open (the bar's menus close on their own Esc)
    const menu = document.createElement('div')
    menu.setAttribute('role', 'menu')
    document.body.append(menu)
    await user.keyboard('{Escape}')
    expect(screen.getByRole('group', { name: /Take from/ })).toBeTruthy()
    menu.remove()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('group', { name: /Take from/ })).toBeNull()
  })

  it('with no round entered, lists the running rounds to enter', async () => {
    const user = userEvent.setup()
    const running: Round = { ...boot.round_in_view!, id: 2, number: 2, title: 'Round 2', build: '2.4', started_by: 'Omar Khatib', counts: counts({ total: 23 }) }
    // the running rounds are the frame's rounds' menu
    const row = { ...boot.round_menu.running[0], id: 2, number: 2, title: 'Round 2', build: '2.4', started_by: 'Omar Khatib', counts: counts({ total: 23 }) }
    const fetched = renderSections(SECTIONS, { round_in_view: null, round_menu: { running: [row], last_closed: null } }, { 'POST /api/p/{slug}/rounds/{round_id}/enter': running }, '/p/demo/doors')
    expect(await screen.findByText(/You entered no round yet/)).toBeTruthy()
    const table = (await screen.findByText('Round 2', { selector: 'td bdi' })).closest('tr') as HTMLElement
    expect(within(table).getByText('Omar Khatib')).toBeTruthy()
    expect(within(table).getByText('23')).toBeTruthy()
    await user.click(within(table).getByRole('button', { name: 'Enter' }))
    await waitFor(() => expect(fetched.calls().includes('POST /api/p/demo/rounds/2/enter')).toBe(true))
  })
})
