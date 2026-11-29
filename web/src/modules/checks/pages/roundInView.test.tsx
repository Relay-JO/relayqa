// roundInView.test.tsx: the round in view, as design-system.md § 9.2 draws it. The top bar names the
// round a person works in and enters another from a menu of the running rounds; the check page follows it (its writes
// name the round in view, and a closed round in view takes none); leaving shows the call to choose when several run.
// The stand-in keeps the person's round in view the way the server does, so a page reads what an enter changed.
import { act, cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Bootstrap, Round, RoundMenuRow } from '../../../lib/types'
import { boot, checkDetail, counts, result, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import type { TestPages } from '../../../test/testRoutes'
import { CheckPage } from './CheckPage'
import { NodePage } from './NodePage'

/** A round as the frame carries it: running, over the whole tree, with the title the server gives it. */
const round = (id: number, over: Partial<Round> = {}): Round => ({
  ...boot.round_in_view!, id, number: id, title: `Round ${id}`, counts: counts({ total: 4, tested: id }), ...over,
})

/** The brief of a round, as the top bar's menu lists it. */
const brief = (r: Round): RoundMenuRow => ({ id: r.id, number: r.number, title: r.title, build: r.build, environment: null, release: null, status: r.status === 'closed' ? 'closed' : 'running', counts: r.counts, started_by: r.started_by })

const ROUNDS = [round(1, { build: '1.0' }), round(2, { build: '2.0' }), round(3, { status: 'closed', closed_at: '2026-10-12T10:00:00+00:00' })]

/** The routes of a server that keeps one person's round in view; `entered` starts with the round named, or none. */
function serve(entered: number | null, extra: StubRoutes = {}): StubRoutes {
  let inView = entered
  const frame = (): Bootstrap => {
    const running = ROUNDS.filter((r) => r.status === 'running')
    // none entered with exactly one running: that one; otherwise none
    const viewed = ROUNDS.find((r) => r.id === inView) ?? (running.length === 1 ? running[0] : null)
    return { ...boot, round_in_view: viewed, round_menu: { running: running.map(brief), last_closed: null } }
  }
  return {
    'GET /api/p/{slug}/bootstrap': () => frame(), 'GET /api/p/{slug}/counts': () => frame(),
    'GET /api/p/{slug}/checks/{code}': checkDetail,
    'POST /api/p/{slug}/rounds/{round_id}/enter': ({ url }) => {
      inView = Number(url.pathname.split('/').at(-2))
      return ROUNDS.find((r) => r.id === inView)!
    },
    'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': { result: result({ result: 'pass' }), ticket_changes: [], next_target: null },
    ...extra,
  }
}

/** The pages this file opens. */
const PAGES: TestPages = { check: <CheckPage />, node: <NodePage /> }

/** The top bar's round button, by the name it carries. */
const bar = (name: RegExp | string) => screen.findByRole('link', { name })


afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('the bar and the pages follow the round in view', () => {
  it('the round tab names the round in view, its menu enters another, and the pages follow it', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', PAGES, serve(1))
    expect(await screen.findByRole('heading', { name: 'Your result in round 1' })).toBeTruthy()

    expect(await bar('Round 1')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Your rounds: switch or start one' }))
    const menu = screen.getByRole('menu', { name: 'Your rounds: switch or start one' })
    // the menu lists the running rounds, with their builds
    expect(within(menu).getAllByRole('menuitem').map((i) => i.textContent)).toEqual(
      expect.arrayContaining([expect.stringContaining('1.0'), expect.stringContaining('2.0')]))
    expect(within(menu).queryByText('Round 3')).toBeNull()
    await user.click(within(menu).getByRole('menuitem', { name: /Round 2/ }))

    expect(await screen.findByRole('heading', { name: 'Your result in round 2' })).toBeTruthy()
    expect(opened.calls().includes('POST /api/p/demo/rounds/2/enter')).toBe(true)

    // a write of the check page names the round in view
    await user.click(screen.getByRole('button', { name: /^Pass/ }))
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await vi.waitFor(() => expect(opened.calls().includes('PUT /api/p/demo/rounds/2/results/USR-001')).toBe(true))
  })

  it('a closed round in view shows its page and takes no result', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, serve(3))
    expect(await screen.findByText(/Round 3 is closed/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Pass/ })).toBeNull()
    expect(screen.queryByRole('heading', { name: /Your result in round/ })).toBeNull()
  })

  // each half's refusal is its own; the shell answering after the counts failed clears nothing
  it('a project whose counts fail says so, though its shell answers after them', async () => {
    const opened = openAt('/p/demo/checks/USR-001', PAGES, serve(1))
    const served = opened.fetch.getMockImplementation()!
    opened.fetch.mockImplementation(async (url: string, init?: RequestInit) => {
      if (url.endsWith('/counts')) return new Response(null, { status: 503 })
      if (url.endsWith('/bootstrap')) await new Promise((later) => setTimeout(later, 50))
      return served(url, init)
    })
    await waitFor(() => expect(document.querySelector('.not-there')).not.toBeNull())
    await act(() => new Promise((later) => setTimeout(later, 100)))  // the shell has answered by now
    expect(document.querySelector('.not-there')).not.toBeNull()
  })

  // the positive twin of the test above: the same page, with a running round in view, draws its result buttons
  it('a running round in view draws the result buttons', async () => {
    openAt('/p/demo/checks/USR-001', PAGES, serve(2))
    expect(await screen.findByRole('button', { name: /^Pass/ })).toBeTruthy()
    expect(screen.queryByText(/is closed/)).toBeNull()
  })
})

describe('no round in view', () => {
  it('with several running and none entered, the round tab asks to choose, and the page enters the one chosen', async () => {
    const user = userEvent.setup()
    openAt('/p/demo/checks/USR-001', PAGES, serve(null))
    expect(await bar('Choose a round · 2 running')).toBeTruthy()
    // the page asks which round, and enters the one chosen from its own list
    const choice = await screen.findByRole('group', { name: 'Running rounds' })
    expect(within(choice).getByText(/Several rounds are running/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Pass/ })).toBeNull()
    await user.click(within(choice).getAllByRole('button', { name: 'Enter' })[1])
    expect(await screen.findByRole('heading', { name: 'Your result in round 2' })).toBeTruthy()
  })

  it('with exactly one round running and none entered, that round is in view and the bar has no choice to make', async () => {
    const only = ROUNDS.slice(0, 1)
    const framed: Bootstrap = { ...boot, round_in_view: only[0], round_menu: { running: only.map(brief), last_closed: null } }
    openAt('/p/demo/checks/USR-001', PAGES, {
      'GET /api/p/{slug}/bootstrap': framed, 'GET /api/p/{slug}/counts': framed,
      'GET /api/p/{slug}/checks/{code}': checkDetail,
    })
    expect(await bar('Round 1')).toBeTruthy()
    expect(screen.queryByRole('link', { name: /Choose a round/ })).toBeNull()
  })
})
