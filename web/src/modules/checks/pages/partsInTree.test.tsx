// partsInTree.test.tsx: a round's sections on the section's or branch's page — "Held by" in each check's
// cell, the boxes that pick checks: for the round's starter or an owner to assign, and for a tester, under "Mine" alone, to
// give back what they read; and the forms that open in place, under the head and under the picked bar, in place of a dialog.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { save } from '../../../lib/storage'
import type { Bootstrap, Round } from '../../../lib/types'
import { boot, checkRow, counts, nodeDetail, nodeRoutes, placeRow, tasks, type NodeStub, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import type { TestPages } from '../../../test/testRoutes'
import { NodePage } from './NodePage'

/** The person signed in is id 7; Omar (8) is available, Nour (9) is away. */
const people: Bootstrap['people'] = [
  ...boot.people,
  { id: 7, key: 'human-7', name: 'سارة النجار', kind: 'human', roles: ['tester'], away: false, assignable_to: ['test'] },
  { id: 8, key: 'human-8', name: 'Omar Khatib', kind: 'human', roles: ['tester'], away: false, assignable_to: ['test'] },
  { id: 9, key: 'human-9', name: 'Nour Haddad', kind: 'human', roles: ['tester'], away: true, assignable_to: ['test'] },
]

/** A frame in which the round in view runs, the person may take, and the round offers these actions. */
const frame = (actions: Round['allowed_actions'], over: Partial<Bootstrap> = {}): Bootstrap => ({
  ...boot, people, allowed_commands: [...boot.allowed_commands, 'take_part', 'give_back_part'],
  round_in_view: { ...boot.round_in_view!, allowed_actions: actions }, ...over,
})

/** A branch with four checks: the person's, Omar's, the pool's, and Nour's (away). */
const branch: NodeStub = nodeDetail({
  counts: counts({ total: 4 }), next_check_code: 'USR-005',
  checks: [
    checkRow({ id: 1, code: 'USR-001', holder_id: 7 }), checkRow({ id: 2, code: 'USR-002', holder_id: 8 }),
    checkRow({ id: 3, code: 'USR-003', holder_id: null, allowed_actions: ['take_part'] }),
    // an away holder's check is free to take: its row offers it as the pool's does
    checkRow({ id: 4, code: 'USR-004', holder_id: 9, allowed_actions: ['take_part'] }),
  ],
})

/** Open a page in the frame, the person signed in, with the stand-in answering the routes given. */
function renderAt(path: string, frameOver: Bootstrap, pages: TestPages, routes: StubRoutes = {}) {
  return openAt(path, pages, {
    'GET /api/me/tasks': tasks,
    'GET /api/me/projects': { projects: [], last_project: null, invitations: [] }, 'GET /api/me/invitations': [],
    'GET /api/p/{slug}/bootstrap': frameOver, 'GET /api/p/{slug}/counts': frameOver, ...nodeRoutes(branch, 7),
    'POST /api/p/{slug}/rounds/{round_id}/parts/take': boot.round_in_view!,
    'POST /api/p/{slug}/rounds/{round_id}/parts/assign': boot.round_in_view!,
    'POST /api/p/{slug}/rounds/{round_id}/parts/give-back': boot.round_in_view!,
    ...routes,
  })
}

/** Draw the branch page in the frame. */
const renderNode = (frameOver: Bootstrap, routes: StubRoutes = {}) => renderAt('/p/demo/nodes/1', frameOver, { node: <NodePage /> }, routes)

/** Return the cell of this check code. */
const cellOf = async (code: string) => (await screen.findByText(code, { selector: '.place-cell .code' })).closest('.place-cell') as HTMLElement


afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('"Held by" in a check\'s cell', () => {
  it('shows who holds each check, You in blue, and the pool with Take it', async () => {
    const user = userEvent.setup()
    const fetched = renderNode(frame([]))
    expect((await within(await cellOf('USR-001')).findByText('You', { selector: 'b' })).className).toContain('t-info')
    expect(within(await cellOf('USR-002')).getByText('Omar Khatib')).toBeTruthy()
    // a colleague who is away carries the mark, and one who is available does not
    expect(within(await cellOf('USR-004')).getByText('Away')).toBeTruthy()
    expect(within(await cellOf('USR-002')).queryByText('Away')).toBeNull()
    const pooled = await cellOf('USR-003')
    expect(within(pooled).getByText('In the pool')).toBeTruthy()
    // the pool's check has the button, and so has the away holder's: each from its own row's `allowed_actions`
    expect(screen.getAllByRole('button', { name: 'Take it' })).toHaveLength(2)
    expect(within(await cellOf('USR-004')).getByRole('button', { name: 'Take it' })).toBeTruthy()
    expect(within(await cellOf('USR-002')).queryByRole('button', { name: 'Take it' })).toBeNull()
    await user.click(within(pooled).getByRole('button', { name: 'Take it' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/take', '/api/p/demo/rounds/1/parts/take').map(({ body }) => body)).toEqual([{ check_code: 'USR-003' }]))
  })

  it('shows no holder with no running round, and no Take it for a person who may not take', async () => {
    renderNode({ ...frame([]), round_in_view: null, round_menu: { running: [], last_closed: null } })
    expect((await cellOf('USR-001')).querySelector('.w')?.textContent).toBe('—')
    cleanup()
    // a row that offers no `take_part` draws no button, whatever the frame allows
    renderAt('/p/demo/nodes/1', frame([]), { node: <NodePage /> }, nodeRoutes({ ...branch, checks: branch.checks.map((row) => ({ ...row, allowed_actions: [] })) }, 7))
    await cellOf('USR-003')
    expect(screen.queryByRole('button', { name: 'Take it' })).toBeNull()
  })
})

describe('picking checks', () => {
  it('the starter picks checks and assigns them in place, under the picked bar', async () => {
    const user = userEvent.setup()
    const fetched = renderNode(frame(['assign_part']))
    // no box until the menu turns picking on
    await cellOf('USR-001')
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
    await user.click(screen.getByRole('button', { name: 'More' }))
    await user.click(screen.getByRole('menuitem', { name: 'Pick checks to assign' }))
    expect(screen.getAllByRole('checkbox')).toHaveLength(4)
    await user.click(within(await cellOf('USR-002')).getByRole('checkbox'))
    await user.click(within(await cellOf('USR-003')).getByRole('checkbox'))
    expect(screen.getByText('Picked 2')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Assign the picked' }))
    const form = await screen.findByRole('group', { name: /Assign 2 checks · round 1/ })
    expect(screen.queryByRole('dialog')).toBeNull()
    await user.click(within(form).getByRole('radio', { name: /Omar Khatib/ }))
    await user.click(within(form).getByRole('button', { name: 'Assign' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/assign', '/api/p/demo/rounds/1/parts/assign').map(({ body }) => body)).toEqual([{ check_codes: ['USR-002', 'USR-003'], person_id: 8 }]))
  })

  // The people are the server's: `assignable_to` holds a test. Mutation: filter `AssignForm`'s `testers` by
  // `p.roles.includes('tester')` again (`PartForms.tsx`); the agent and the suspended tester are listed and this test fails.
  it('the assign form lists a human tester, and no agent or suspended tester', async () => {
    const user = userEvent.setup()
    const agent: Bootstrap['people'][number] = { id: 10, key: 'agent-10', name: 'Claude', kind: 'agent', roles: ['tester'], away: false, assignable_to: [] }
    const suspended: Bootstrap['people'][number] = { id: 11, key: 'human-11', name: 'Gone Suspended', kind: 'human', roles: ['tester'], away: false, assignable_to: [] }
    renderNode(frame(['assign_part'], { people: [...people, agent, suspended] }))
    await cellOf('USR-001')
    await user.click(screen.getByRole('button', { name: 'More' }))
    await user.click(screen.getByRole('menuitem', { name: 'Pick checks to assign' }))
    await user.click(within(await cellOf('USR-002')).getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: 'Assign the picked' }))
    const form = await screen.findByRole('group', { name: /Assign 1 check · round 1/ })
    expect(within(form).getByRole('radio', { name: /Omar Khatib/ })).toBeTruthy()
    expect(within(form).queryByRole('radio', { name: /Claude/ })).toBeNull()
    expect(within(form).queryByRole('radio', { name: /Gone Suspended/ })).toBeNull()
  })

  // Mutation: draw the boxes for a tester under every scope (`givingBack` without `scope === 'mine'`); this test fails.
  it('a tester has no boxes under All, and gives back what they read under Mine, in place', async () => {
    const user = userEvent.setup()
    renderNode(frame([]))
    await cellOf('USR-001')
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
    cleanup()
    save('scope.demo', 'mine')
    const fetched = renderNode(frame([]))
    // under "Mine" the person's own check has a box, and the others are not drawn
    await cellOf('USR-001')
    expect(screen.getAllByRole('checkbox')).toHaveLength(1)
    expect(screen.queryByText('USR-002', { selector: '.place-cell .code' })).toBeNull()
    await user.click(within(await cellOf('USR-001')).getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: 'Give back the picked' }))
    const form = await screen.findByRole('group', { name: /Give back 1 check · round 1/ })
    expect(screen.queryByRole('dialog')).toBeNull()
    // the button waits for the reason
    const send = within(form).getByRole('button', { name: 'Give back' }) as HTMLButtonElement
    expect(send.disabled).toBe(true)
    await user.type(within(form).getByLabelText('The reason'), 'not my area')
    expect(send.disabled).toBe(false)
    await user.click(send)
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/give-back', '/api/p/demo/rounds/1/parts/give-back').map(({ body }) => body)).toEqual([{ check_codes: ['USR-001'], reason: 'not my area' }]))
  })

  it("draws the pool's check alone under Pool", async () => {
    save('scope.demo', 'pool')
    renderNode(frame([]))
    await cellOf('USR-003')
    expect([...document.querySelectorAll('.place-cell .code')].map((c) => c.textContent)).toEqual(['USR-003'])
  })

  // Mutation: in BranchTable, draw `places` in place of `kept`; this test fails on the second branch's title.
  it("draws under Mine the branch that holds one of the person's checks, and not the branch that holds none", async () => {
    const twoBranches = nodeDetail({
      counts: counts({ total: 2 }),
      children: [placeRow({ id: 5, title: 'Card' }), placeRow({ id: 6, title: 'Cash' })],
      checks: [checkRow({ id: 1, code: 'USR-001', node_id: 5, holder_id: 7 }), checkRow({ id: 2, code: 'USR-002', node_id: 6, holder_id: 8 })],
    })
    renderNode(frame([]), nodeRoutes(twoBranches, 7))
    // under All both branches are drawn, the first open
    await cellOf('USR-001')
    expect(screen.getByText('Cash')).toBeTruthy()
    cleanup()
    save('scope.demo', 'mine')
    renderNode(frame([]), nodeRoutes(twoBranches, 7))
    await cellOf('USR-001')
    expect(screen.getByText('Card')).toBeTruthy()
    expect(screen.queryByText('Cash')).toBeNull()
  })

  // 08c's review. Mutation: in NodePage, delete the line that says none is the scope's; this test fails.
  it("says none is yours under Mine on a place that holds none of the person's", async () => {
    save('scope.demo', 'mine')
    const others = nodeDetail({ counts: counts({ total: 1 }), checks: [checkRow({ id: 2, code: 'USR-002', holder_id: 8 })] })
    renderNode(frame([]), nodeRoutes(others, 7))
    expect(await screen.findByText("None of the round's checks are yours")).toBeTruthy()
    expect(screen.queryByText('USR-002', { selector: '.place-cell .code' })).toBeNull()
  })

  it('names the place each check given back sits in, one below the page included', async () => {
    const user = userEvent.setup()
    save('scope.demo', 'mine')
    const below = nodeDetail({
      counts: counts({ total: 1 }), children: [placeRow({ id: 5, title: 'Card' })],
      checks: [checkRow({ id: 1, code: 'USR-001', node_id: 5, holder_id: 7 })],
    })
    renderNode(frame([]), nodeRoutes(below, 7))
    await user.click(within(await cellOf('USR-001')).getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: 'Give back the picked' }))
    const form = await screen.findByRole('group', { name: /Give back 1 check/ })
    expect(within(form).getByText(/the branch “Card”/)).toBeTruthy()
  })

  it('assigns this branch in place under the head, for the starter alone', async () => {
    const user = userEvent.setup()
    const fetched = renderNode(frame(['assign_part']))
    await user.click(await screen.findByRole('button', { name: 'More' }))
    await user.click(screen.getByRole('menuitem', { name: 'Assign this section' }))
    const form = await screen.findByRole('group', { name: /Assign the section “المستخدمون” · round 1/ })
    expect(screen.queryByRole('dialog')).toBeNull()
    await user.click(within(form).getByRole('button', { name: 'Assign' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/parts/assign', '/api/p/demo/rounds/1/parts/assign').map(({ body }) => body)).toEqual([{ node_id: 1, person_id: 1 }]))
    cleanup()
    renderNode(frame([]))
    await user.click(await screen.findByRole('button', { name: 'More' }))
    expect(screen.queryByRole('menuitem', { name: /Assign this/ })).toBeNull()
  })
})
