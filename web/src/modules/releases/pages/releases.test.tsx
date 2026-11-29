// releases.test.tsx: the releases' page, as design-system.md § 9.1 draws it: rounds and releases on one page,
// the list in one card and the release or the round chosen in the other, every form in place. The rounds' page and the
// release's page that came before it are gone, and their tests moved here, each against the card.
import { act, cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ReleaseRedirect, RoundsRedirect } from '../../../components/ReleaseRedirects'
import type { Bootstrap, Release, ReleasePage, Round } from '../../../lib/types'
import { boot, brief, counts, refusal, settle, type StubCall, type StubRoutes } from '../../../test/fixtures'
import { openAt, type OpenedPage } from '../../../test/openAt'
import { ReleasesPage } from './ReleasesPage'

/** A release of the read: open, made by Omar, with no date, no round and no verdict, unless the test says otherwise. */
const release = (id: number, name: string, over: Partial<Release> = {}): Release => ({
  id, name, status: 'open', target_date: null, released_at: null, released_by: null, created: { at: '2026-10-12T10:00:00+00:00', by: 'Omar', agent: false },
  round_count: 0, verdict: null, ...over,
})

/** A round of the read: running, in no environment, 4 of 10 checked, with the actions a starter has, unless the test says otherwise. */
const round = (id: number, over: Partial<Round> = {}): Round => ({
  ...boot.round_in_view!, id, number: id, title: `Round ${id}`, status: 'running', build: '2.4.0-rc2', release: null, environment: null,
  counts: counts({ total: 10, tested: 4, passed: 4 }), allowed_actions: ['add_round_language', 'set_round_release', 'update_round', 'close_round'], held: [], ...over,
})

/** A release's page: nothing found, nothing carried, no verdict, and the blockers an owner reads. */
const page = (rel: Release, over: Partial<ReleasePage> = {}): ReleasePage => ({
  release: rel, verdict: null, dropped_verdict: null, dropped_by_round: null, release_blockers: ['not_ready'],
  environments: [], open_tickets: [], carried_tickets: [], ...over,
})

/** The releases' read: the releases and rounds always, and the page of the release the card names. */
const read = (releases: Release[], rounds: Round[], pages: ReleasePage[] = []) => ({ url }: StubCall) => {
  const named = /^rel:(\d+)$/.exec(url.searchParams.get('card') ?? '')
  // "No release" comes as its own page of rounds, as the server sends it
  const none = rounds.filter((r) => r.release === null)
  return {
    releases, rounds: rounds.filter((r) => r.release !== null), no_release: { rounds: none, total: none.length, offset: 0 },
    newest_round_number: rounds.length ? Math.max(...rounds.map((r) => r.number)) : null,
    release_page: named ? pages.find((p) => p.release.id === Number(named[1])) ?? null : null,
  }
}

/** The frame of a project with two environments and two product languages. */
const framed: Bootstrap = {
  ...boot,
  environments: [{ id: 1, name: 'Windows 10' }, { id: 2, name: 'Windows 11' }],
  product_languages: [{ id: 1, name: 'العربية' }, { id: 2, name: 'English' }],
  tree: [
    { id: 1, parent_id: null, title: 'المستخدمون', icon: null, code_prefix: 'USR', is_active: true, depth: 0, child_count: 1, counts: counts() },
    { id: 2, parent_id: 1, title: 'الدخول', icon: null, code_prefix: null, is_active: true, depth: 1, child_count: 0, counts: counts() },
    { id: 3, parent_id: null, title: 'المبيعات', icon: null, code_prefix: 'SAL', is_active: true, depth: 0, child_count: 0, counts: counts() },
  ],
}

/** A frame of a developer, who may start, close or change nothing here. */
const developer: Bootstrap = { ...framed, my_roles: ['developer'], allowed_commands: [] }

/** Print where the test stands, to read the address. */
function Where() {
  const { pathname, search } = useLocation()
  return <output data-testid="where">{pathname + search}</output>
}

/** Open the page at `path`, with the routes given on top of the frame. */
function renderAt(path: string, routes: StubRoutes, frame: Bootstrap = framed) {
  return openAt(path, {
    round: <div>the overview</div>, roundSections: <div>the sections</div>, roundReport: <div>the report</div>, ticket: <div>the ticket</div>,
    releases: <ReleasesPage />, rounds: <RoundsRedirect />, release: <ReleaseRedirect />,
  }, { 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame, ...routes }, <Where />)
}

/** Return the calls of a method the page sent beside the frame's reads, as "METHOD path". */
const sent = (opened: OpenedPage, method: string) => opened.calls().filter((call) => call.startsWith(`${method} `))


/** The card on the right; the whole page until it is drawn, for the first query that waits for it. */
const card = () => (document.querySelector('.releases-card') ?? document.body) as HTMLElement
const where = () => screen.getByTestId('where').textContent

/** The list's line of a release (by its name) or of a round (by its environment or its number), once the list is drawn. */
const lineOf = (text: string) => waitFor(() => {
  const found = screen.getAllByRole('treeitem').find((l) => l.querySelector('.grow > bdi')?.textContent === text || l.querySelector('.releases-num')?.textContent === text)
  if (!found) throw new Error(`no line for ${text}`)
  return found
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  localStorage.clear()
})

const REL_24 = release(1, '2.4', { round_count: 3, target_date: '2026-10-30' })
const REL_232 = release(2, '2.3.2', { status: 'released', released_at: '2026-10-17T09:00:00+00:00', released_by: 'Omar', round_count: 1, verdict: { verdict: 'ready', reason: null, given: { at: '2026-10-17T08:00:00Z', by: 'Omar', agent: false } } })
const REL_25 = release(3, '2.5')

describe('the list', () => {
  it("words the list's count of one round in the singular", async () => {
    renderAt('/p/demo/releases', { 'GET /api/p/{slug}/releases': read([], [round(1)]) })
    expect(await screen.findByText('0 open · 0 released · 1 round, 1 running')).toBeTruthy()
  })

  it('lists the open releases with their rounds, then no release, then the released folded', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_232, REL_25], [
        round(5, { environment: { id: 3, name: 'Android 14' } }),
        round(4, { status: 'closed', release: { id: 2, name: '2.3.2' }, environment: { id: 2, name: 'Windows 11' }, closed_at: '2026-10-17T10:00:00+00:00' }),
        round(3, { release: { id: 1, name: '2.4' }, environment: { id: 2, name: 'Windows 11' } }),
        round(2, { release: { id: 1, name: '2.4' }, environment: { id: 1, name: 'Windows 10' } }),
      ]),
    })
    await screen.findByText('Releases and their rounds')
    const lines = () => screen.getAllByRole('treeitem').map((l) => `${l.getAttribute('aria-level')} ${l.querySelector('.grow > bdi')?.textContent}`)
    // the newest open release first, its rounds under it; "No release" with its rounds; the released one folded, with no round shown
    expect(lines()).toEqual(['1 2.5', '1 2.4', '2 Windows 11', '2 Windows 10', '1 No release', '2 Android 14', '1 2.3.2'])
    // the rounds are counted from the releases' own counts and "No release"'s total: 3 of 2.4, 1 of 2.3.2, 1 of none
    expect(screen.getByText('2 open · 1 released · 5 rounds, 3 running')).toBeTruthy()
    // a click on the fold opens the released release, and its closed round shows when it closed
    await user.click(within(await lineOf('2.3.2')).getByRole('button', { name: 'Open' }))
    expect(lines().at(-1)).toBe('2 Windows 11')
    expect(screen.getByText(/closed 17 Oct 2026/)).toBeTruthy()
  })

  it('a line sets the card in the address and lights it', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/releases', { 'GET /api/p/{slug}/releases': read([REL_24], [round(3, { release: { id: 1, name: '2.4' }, environment: { id: 2, name: 'Windows 11' } })], [page(REL_24)]) })
    await user.click(await lineOf('Windows 11'))
    expect(where()).toBe('/p/demo/releases?card=rnd%3A3')
    expect((await lineOf('Windows 11')).getAttribute('aria-selected')).toBe('true')
    expect(await within(card()).findByRole('heading', { name: 'Round 3' })).toBeTruthy()
    await user.click(await lineOf('2.4'))
    expect(await within(card()).findByRole('heading', { name: 'Release 2.4' })).toBeTruthy()
  })

  it('asks to choose when no card is named', async () => {
    renderAt('/p/demo/releases', { 'GET /api/p/{slug}/releases': read([REL_24], []) })
    expect(await screen.findByText('Choose a release or a round')).toBeTruthy()
  })
})

describe('a release\'s card', () => {
  it('shows a release\'s carried tickets under its own', async () => {
    const user = userEvent.setup()
    const own = brief({ code: 'BUG-004', title: 'Charged twice' })
    const carried = [{ ticket: brief({ code: 'ENH-002', kind: 'enhancement', title: 'Cashier name cut' }), release: '2.3.2' }]
    renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_232], [], [page(REL_24, { open_tickets: [own], carried_tickets: carried }), page(REL_232, { open_tickets: [], carried_tickets: [] })]),
    })
    await user.click(await within(card()).findByRole('button', { name: /Open tickets found in it/ }))
    const heading = within(card()).getByRole('button', { name: /Open from released releases/ })
    await user.click(heading)
    expect(within(card()).getByText('BUG-004')).toBeTruthy()
    expect(heading.textContent).toContain('1')
    const row = within(card()).getByText('ENH-002').closest('a') as HTMLElement
    expect(row.textContent).toMatch(/found in ⁨?2\.3\.2/)
    // the carried ticket comes after the heading, and the own ticket before it
    expect(heading.compareDocumentPosition(within(card()).getByText('BUG-004')) & Node.DOCUMENT_POSITION_PRECEDING).toBeTruthy()
    expect(row.getAttribute('href')).toBe('/p/demo/tickets/ENH-002')
  })

  it("draws the tickets as the list's line: the kind, the code, the title, the status", async () => {
    /** The row's parts the eye gets. */
    const drawn = (row: Element) => [...row.children].filter((x) => !x.classList.contains('sr-only'))
    const user = userEvent.setup()
    const own = brief({ code: 'BUG-004', title: 'Charged twice' })
    const carried = [{ ticket: brief({ code: 'ENH-002', kind: 'enhancement', title: 'Cashier name cut' }), release: '2.3.2' }]
    renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_232], [], [page(REL_24, { open_tickets: [own], carried_tickets: carried }), page(REL_232, { open_tickets: [], carried_tickets: [] })]),
    })
    await user.click(await within(card()).findByRole('button', { name: /Open tickets found in it/ }))
    await user.click(within(card()).getByRole('button', { name: /Open from released releases/ }))
    const rows = Array.from(card().querySelectorAll('.releases-ticket'))
    expect(rows).toHaveLength(2)
    for (const row of rows) {
      // the four columns: a kind's words are drawn for no eye
      expect(drawn(row)).toHaveLength(4)
      expect(drawn(row)[1].textContent).toMatch(/^[A-Z]+-\d+$/)
      expect(drawn(row)[3].classList.contains('badge')).toBe(true)
    }
    // the kind comes first, its icon said by the kind's words
    expect(rows.map((row) => row.querySelector('i + .sr-only')?.textContent)).toEqual(['Bug', 'Enhancement'])
    expect(drawn(rows[1])[2].textContent).toMatch(/found in ⁨?2\.3\.2/)
  })

  it('folds the two ticket lists, folded when the card opens; an empty list has nothing to fold', async () => {
    const user = userEvent.setup()
    const own = brief({ code: 'BUG-004', title: 'Charged twice' })
    const carried = [{ ticket: brief({ code: 'ENH-002', kind: 'enhancement', title: 'Cashier name cut' }), release: '2.3.2' }]
    renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_232], [], [page(REL_24, { open_tickets: [own], carried_tickets: carried }), page(REL_232, { open_tickets: [], carried_tickets: [] })]),
    })
    const found = await within(card()).findByRole('button', { name: /Open tickets found in it/ })
    const released = within(card()).getByRole('button', { name: /Open from released releases/ })
    expect([found, released].map((b) => b.getAttribute('aria-expanded'))).toEqual(['false', 'false'])
    expect(card().querySelectorAll('.releases-ticket')).toHaveLength(0)
    await user.click(found)
    expect(found.getAttribute('aria-expanded')).toBe('true')
    expect(within(card()).getByText('BUG-004')).toBeTruthy()
    expect(within(card()).queryByText('ENH-002')).toBeNull()
    await user.click(found)
    expect(card().querySelectorAll('.releases-ticket')).toHaveLength(0)
    cleanup()
    renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_232], [], [page(REL_24, { open_tickets: [], carried_tickets: [] }), page(REL_232, { open_tickets: [], carried_tickets: [] })]),
    })
    expect(await within(card()).findByText('No open ticket was found in its rounds.')).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: /Open tickets found in it/ })).toBeNull()
  })

  it('a released release carries none, and says when it was released', async () => {
    renderAt('/p/demo/releases?card=rel%3A2', { 'GET /api/p/{slug}/releases': read([REL_24, REL_232], [], [page(REL_232, { release_blockers: [] })]) })
    await within(card()).findByRole('heading', { name: 'Release 2.3.2' })
    expect(within(card()).queryByText('Open from released releases')).toBeNull()
    expect(within(card()).getByText(/Released 17 Oct 2026 by Omar/)).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: /verdict|released/i })).toBeNull()
    expect(within(card()).queryByRole('button', { name: 'Edit' })).toBeNull()
  })

  it('shows the latest round of each environment, or invites to start rounds in a release with none', async () => {
    const user = userEvent.setup()
    const latest = round(3, { release: { id: 1, name: '2.4' }, environment: { id: 2, name: 'Windows 11' }, counts: counts({ total: 24, tested: 7, passed: 7 }) })
    renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_25], [latest], [
        page(REL_24, { environments: [{ environment: 'Windows 11', latest, rounds: 2, not_checked: 17 }, { environment: 'Windows 10', latest: null, rounds: 0, not_checked: null }] }), page(REL_25),
      ]),
    })
    await screen.findByRole('heading', { name: 'Release 2.4' })
    const row = within(card().querySelector('table')!).getByText('Windows 11').closest('tr') as HTMLElement
    expect(within(row).getByText('of 2 rounds')).toBeTruthy()
    expect(within(row).getByText('2.4.0-rc2')).toBeTruthy()
    expect(within(row).getByText('7 / 24')).toBeTruthy()
    expect(within(row).getByRole('link', { name: 'Report' }).getAttribute('href')).toBe('/p/demo/rounds/3/report')
    expect(within(within(card().querySelector('table')!).getByText('Windows 10').closest('tr') as HTMLElement).getByText('Not checked yet')).toBeTruthy()
    // the round in the row is a link to its card
    await user.click(within(row).getByRole('button', { name: /3\s*Running/ }))
    expect(where()).toBe('/p/demo/releases?card=rnd%3A3')
  })

  it('a release with no round says so and starts rounds in it', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/releases?card=rel%3A3', { 'GET /api/p/{slug}/releases': read([REL_24, REL_25], [], [page(REL_25)]) })
    expect(await within(card()).findByText('No rounds in 2.5 yet')).toBeTruthy()
    await user.click(within(card()).getByRole('link', { name: 'Start rounds in 2.5' }))
    expect(where()).toBe('/p/demo/releases?card=rel%3A3&form=start&release=3')
  })

  /** Release 2.4's page: Windows 11 with 3 unchecked and 2 failed, Windows 10 complete with 1 failed, no environment untaken. */
  const covered = () => {
    const w11 = round(3, { release: { id: 1, name: '2.4' }, environment: { id: 2, name: 'Windows 11' }, counts: counts({ total: 10, tested: 7, passed: 5, failed: 2 }) })
    const w10 = round(2, { release: { id: 1, name: '2.4' }, environment: { id: 1, name: 'Windows 10' }, counts: counts({ total: 10, tested: 10, passed: 9, failed: 1 }) })
    return read([REL_24], [w11, w10], [page(REL_24, {
      environments: [
        { environment: 'Windows 11', latest: w11, rounds: 1, not_checked: 3 },
        { environment: 'Windows 10', latest: w10, rounds: 1, not_checked: 0 },
        { environment: null, latest: null, rounds: 0, not_checked: null },
      ],
      open_tickets: [brief({ code: 'BUG-001', severity: 'blocker' }), brief({ code: 'BUG-002', severity: 'major' }), brief({ code: 'BUG-003', severity: 'major' })],
    })])
  }

  it("a release's card shows the four tiles", async () => {
    renderAt('/p/demo/releases?card=rel%3A1', { 'GET /api/p/{slug}/releases': covered() })
    await within(card()).findByRole('heading', { name: 'Release 2.4' })
    const tiles = [...card().querySelectorAll('.release-tile')].map((tile) => tile.textContent)
    // 3 left unchecked by the latest rounds of 2 environments, 3 failed in them, and the release's own blocker and majors
    expect(tiles).toEqual(['Not checked3 In 2 environments', 'Failed3 Latest rounds', 'Blocker1 Open tickets', 'Major2 Open tickets'])
    expect([...card().querySelectorAll('.release-tile b')].map((b) => b.className))
      .toEqual(['tone-text t-warning', 'tone-text t-danger', 'tone-text t-danger', 'tone-text t-warning'])
  })

  it('a tile takes its colour only above 0', async () => {
    renderAt('/p/demo/releases?card=rel%3A1', { 'GET /api/p/{slug}/releases': read([REL_24], [], [page(REL_24, { environments: [
      { environment: 'Windows 10', latest: round(2, { release: { id: 1, name: '2.4' }, counts: counts({ total: 10, tested: 10, passed: 10 }) }), rounds: 1, not_checked: 0 },
    ] })]) })
    await within(card()).findByRole('heading', { name: 'Release 2.4' })
    // a colour for what decides; a 0 decides nothing, so no tile is coloured
    expect([...card().querySelectorAll('.release-tile b')].map((b) => b.className)).toEqual(['', '', '', ''])
  })

  it('coverage says Complete, N not checked, and Not checked yet', async () => {
    renderAt('/p/demo/releases?card=rel%3A1', { 'GET /api/p/{slug}/releases': covered() })
    await within(card()).findByRole('heading', { name: 'Coverage per environment' })
    const lines = [...card().querySelectorAll('.release-env')].map((line) => line.textContent)
    expect(lines).toEqual(['Windows 11Not checked: 3', 'Windows 10Complete', 'No environmentNot checked yet'])
  })

  it('a release with no round shows neither', async () => {
    renderAt('/p/demo/releases?card=rel%3A3', { 'GET /api/p/{slug}/releases': read([REL_24, REL_25], [], [page(REL_25)]) })
    await within(card()).findByText('No rounds in 2.5 yet')
    expect(card().querySelector('.release-tiles')).toBeNull()
    expect(within(card()).queryByText('Coverage per environment')).toBeNull()
  })

  it('corrects an open release in place, and a taken name shows the server\'s message', async () => {
    const user = userEvent.setup()
    const taken = refusal(409, 'RELEASE_NAME_TAKEN', 'The project already has the release "2.3"')
    let answer: unknown = taken
    const fetched = renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24], [], [page(REL_24)]),
      'PATCH /api/p/{slug}/releases/{release_id}': () => answer as Release,
    })
    await user.click(await within(card()).findByRole('button', { name: 'Edit' }))
    const name = within(card()).getByLabelText('Release name') as HTMLInputElement
    expect(name.value).toBe('2.4')
    expect((within(card()).getByLabelText('Target date') as HTMLInputElement).value).toBe('2026-10-30')
    await user.clear(name)
    await user.type(name, '2.3')
    await user.click(within(card()).getByRole('button', { name: 'Save' }))
    expect(await within(card()).findByText('The project already has the release "2.3"')).toBeTruthy()
    expect(where()).toContain('form=editrel')
    answer = release(1, '2.4.1', { target_date: '2026-10-30' })
    await user.clear(name)
    await user.type(name, '2.4.1')
    await user.click(within(card()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(where()).not.toContain('form='))
    const patches = fetched.sent('PATCH /api/p/{slug}/releases/{release_id}').filter(({ url }) => url.pathname === '/api/p/demo/releases/1')
    // the first save was refused, the second went through
    expect(patches.map(({ body }) => body)).toEqual([{ name: '2.3', target_date: '2026-10-30' }, { name: '2.4.1', target_date: '2026-10-30' }])
  })

  it('a new release is made in the card, with no date when none is typed', async () => {
    const user = userEvent.setup()
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': read([REL_24], []),
      'POST /api/p/{slug}/releases': release(9, '2.6'),
    })
    await user.click(await screen.findByRole('button', { name: 'New release' }))
    expect(where()).toBe('/p/demo/releases?form=newrel')
    const save = within(card()).getByRole('button', { name: 'Save' }) as HTMLButtonElement
    expect(save.disabled).toBe(true)
    expect((within(card()).getByLabelText('Release name') as HTMLInputElement).maxLength).toBe(40)
    await user.type(within(card()).getByLabelText('Release name'), ' 2.6 ')
    await user.click(save)
    await waitFor(() => expect(where()).toBe('/p/demo/releases?card=rel%3A9'))
    expect(fetched.sent('POST /api/p/{slug}/releases', '/api/p/demo/releases').map(({ body }) => body)).toEqual([{ name: '2.6', target_date: null }])
  })

  it("a form's head reads \"Cancel\" then its main act at the end", async () => {
    const acts = () => Array.from(card().querySelectorAll('.lc-rh button')).map((b) => b.textContent?.trim())
    const routes = {
      'GET /api/p/{slug}/releases': read([REL_24, REL_25, REL_232], [round(3)], [page(REL_24)]),
    }
    renderAt('/p/demo/releases?form=newrel', routes)
    await within(card()).findByLabelText('Release name')
    expect(acts()).toEqual(['Cancel', 'Save'])
    cleanup()
    renderAt('/p/demo/releases?form=start', routes)
    await within(card()).findByRole('button', { name: 'Start' })
    expect(acts()).toEqual(['Cancel', 'Start'])
    cleanup()
    renderAt('/p/demo/releases?card=rel%3A1&form=editrel', routes)
    await within(card()).findByLabelText('Release name')
    expect(acts()).toEqual(['Cancel', 'Save'])
  })

  it('Esc and Cancel leave a form', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/releases?card=rel%3A1&form=editrel', { 'GET /api/p/{slug}/releases': read([REL_24], [], [page(REL_24)]) })
    await within(card()).findByLabelText('Release name')
    await user.keyboard('{Escape}')
    await waitFor(() => expect(where()).toBe('/p/demo/releases?card=rel%3A1'))
    await user.click(await within(card()).findByRole('button', { name: 'Edit' }))
    await user.click(within(card()).getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(where()).toBe('/p/demo/releases?card=rel%3A1'))
  })
})

describe('the verdict and "released"', () => {
  it('gives a verdict and marks released in place', async () => {
    const user = userEvent.setup()
    const closed = round(3, { status: 'closed', release: { id: 1, name: '2.4' }, closed_at: '2026-10-16T10:00:00+00:00' })
    let current = page(REL_24)
    const given = { at: '2026-10-14T09:00:00Z', by: 'Omar', agent: false }
    const fetched = renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': ({ url }) => ({ releases: [current.release], rounds: [closed], no_release: { rounds: [], total: 0, offset: 0 }, newest_round_number: 3, release_page: url.searchParams.get('card') === 'rel:1' ? current : null }),
      'POST /api/p/{slug}/releases/{release_id}/verdict': ({ body }) => {
        const said = body as { verdict: 'ready' | 'not_ready'; reason: string | null }
        current = { ...current, verdict: { verdict: said.verdict, reason: said.reason, given }, release_blockers: said.verdict === 'ready' ? [] : ['not_ready'] }
        return current
      },
      'POST /api/p/{slug}/releases/{release_id}/release': () => {
        current = { ...current, release: { ...REL_24, status: 'released', released_at: '2026-10-14T10:00:00Z', released_by: 'Omar' }, release_blockers: [] }
        return current
      },
    })
    await screen.findByRole('heading', { name: 'Release 2.4' });
    // no verdict yet: "released" is off, with its reason under it
    const released = await within(card()).findByRole('button', { name: 'Mark it released' }) as HTMLButtonElement
    expect(released.disabled).toBe(true)
    expect(within(card()).getByText('Not marked released before: no "Ready" verdict.')).toBeTruthy()
    expect(within(card()).getByText(/No verdict yet/)).toBeTruthy()

    await user.click(within(card()).getByRole('button', { name: 'Give the verdict' }))
    await user.click(within(card()).getByRole('radio', { name: 'Not ready' }))
    // "not ready" needs its reason before it can be sent
    const save = within(card()).getByRole('button', { name: 'Save' }) as HTMLButtonElement
    expect(save.disabled).toBe(true)
    await user.type(within(card()).getByRole('textbox'), 'Checkout crashes')
    await user.click(save)
    expect(await within(card()).findByText(/Not ready: Checkout crashes · given by Omar/)).toBeTruthy()
    expect(fetched.sent('POST /api/p/{slug}/releases/{release_id}/verdict')[0].body).toEqual({ verdict: 'not_ready', reason: 'Checkout crashes' })
    expect(((await within(card()).findByRole('button', { name: 'Mark it released' })) as HTMLButtonElement).disabled).toBe(true)

    // the twin: "ready" lifts the blocker, and "released" asks before it is sent
    await user.click(within(card()).getByRole('button', { name: 'Change the verdict' }))
    await user.click(within(card()).getByRole('radio', { name: 'Ready' }))
    await user.click(within(card()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect((within(card()).getByRole('button', { name: 'Mark it released' }) as HTMLButtonElement).disabled).toBe(false))
    await user.click(within(card()).getByRole('button', { name: 'Mark it released' }))
    expect(within(card()).getByText(/Mark ⁨?2\.4⁩? released\?/)).toBeTruthy()
    expect(sent(fetched, 'POST')).not.toContain('POST /api/p/demo/releases/1/release')
    await user.click(within(card()).getByRole('button', { name: 'Yes, released' }))
    expect(await within(card()).findByText(/Released 14 Oct 2026 by Omar/)).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: 'Mark it released' })).toBeNull()
  })

  it('names the running rounds that stop "released"', async () => {
    renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24], [round(3, { release: { id: 1, name: '2.4' } }), round(2, { release: { id: 1, name: '2.4' } })],
        [page(REL_24, { release_blockers: ['round_running', 'not_ready'] })]),
    })
    expect(await within(card()).findByText('Not marked released before: 2 rounds running: 2 and 3 and no "Ready" verdict.')).toBeTruthy()
  })

  it('a dropped verdict says which round dropped it, and a member who cannot give one reads that it is the owner\'s', async () => {
    const dropped = { verdict: 'ready' as const, reason: null, given: { at: '2026-10-14T09:00:00Z', by: 'Omar', agent: false } }
    renderAt('/p/demo/releases?card=rel%3A1', {
      'GET /api/p/{slug}/releases': read([REL_24], [], [page(REL_24, { dropped_verdict: dropped, dropped_by_round: 4 })]),
    }, developer)
    expect(await within(card()).findByText(/no longer counts: round 4 started after it/)).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: 'Give the verdict' })).toBeNull()
    expect(within(card()).queryByRole('button', { name: 'Mark it released' })).toBeNull()
    expect(within(card()).queryByRole('button', { name: 'Edit' })).toBeNull()
    expect(within(card()).getByText("The verdict and releasing are the owner's.")).toBeTruthy()
  })
})

describe('a round\'s card', () => {
  const inRelease = { id: 1, name: '2.4' }

  it('shows its facts, its progress and who holds what, with the way to its sections', async () => {
    const user = userEvent.setup()
    const held = [{ person_id: 8, name: 'Omar Khatib', count: 2 }, { person_id: null, name: null, count: 1 }]
    const fetched = renderAt('/p/demo/releases?card=rnd%3A3', {
      'GET /api/p/{slug}/releases': read([REL_24], [
        round(3, { release: inRelease, environment: { id: 2, name: 'Windows 11' }, held, started_by: 'Sara Najjar', product_languages: [{ id: 1, name: 'العربية' }], counts: counts({ total: 24, tested: 16, passed: 11, failed: 4, noted: 1, partial: 2 }) }),
      ]),
      'POST /api/p/{slug}/rounds/{round_id}/enter': round(3),
    })
    const head = (await within(card()).findByRole('heading', { name: 'Round 3' })).parentElement as HTMLElement
    expect(within(head).getByText('Running')).toBeTruthy()
    expect(within(card()).getByRole('link', { name: '2.4' }).getAttribute('href')).toBe('/p/demo/releases?card=rel%3A1')
    for (const [label, value] of [['Environment', 'Windows 11'], ['Build', '2.4.0-rc2'], ['Scope', 'Whole tree'], ['Product languages', 'العربية']]) {
      expect(within(card()).getByText(label).nextElementSibling?.textContent).toBe(value)
    }
    expect(within(card()).getByText('Started by').nextElementSibling?.textContent).toMatch(/^Sara Najjar · /)
    expect(within(card()).getByText('16 / 24 · pass 11 · fail 4 · note 1 · partial 2')).toBeTruthy()
    const held_ = within(card()).getByText('With whom').nextElementSibling as HTMLElement
    expect(held_.textContent).toContain('Omar Khatib2')
    expect(held_.textContent).toContain('Pool1')
    // any round's sections open by its id: a round not in view is not entered first (the round in view is round 1)
    const sections = within(held_).getByRole('link', { name: 'Its parts' })
    expect(sections.getAttribute('href')).toBe('/p/demo/rounds/3/sections')
    await user.click(sections)
    expect(await screen.findByText('the sections')).toBeTruthy()
    expect(sent(fetched, 'POST')).not.toContain('POST /api/p/demo/rounds/3/enter')
  })

  it('enters the round, or says that the person is in it', async () => {
    const user = userEvent.setup()
    const fetched = renderAt('/p/demo/releases?card=rnd%3A3', {
      'GET /api/p/{slug}/releases': read([REL_24], [round(3), round(1)]),
      'POST /api/p/{slug}/rounds/{round_id}/enter': round(3),
    })
    await user.click(await within(card()).findByRole('button', { name: 'Enter it' }))
    expect(sent(fetched, 'POST')).toEqual(['POST /api/p/demo/rounds/3/enter'])
    // the twin: the round in view says so and offers no entering
    cleanup()
    renderAt('/p/demo/releases?card=rnd%3A1', { 'GET /api/p/{slug}/releases': read([REL_24], [round(1)]) })
    expect(await within(card()).findByText('You are in it', { selector: '.badge' })).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: 'Enter it' })).toBeNull()
  })

  it('closes a round in place with what it leaves', async () => {
    const user = userEvent.setup()
    const running = round(2, { counts: counts({ total: 10, tested: 4, blocked: 2 }), partial_codes: ['USR-001', 'USR-007'] })
    const fetched = renderAt('/p/demo/releases?card=rnd%3A2', {
      'GET /api/p/{slug}/releases': read([REL_24], [running]),
      'POST /api/p/{slug}/rounds/{round_id}/close': round(2, { status: 'closed' }),
    })
    await user.click(await within(card()).findByRole('button', { name: 'Close it' }))
    expect(where()).toBe('/p/demo/releases?card=rnd%3A2&form=close')
    expect(within(card()).getByText('Close round 2')).toBeTruthy()
    expect(within(card()).getByText('It leaves:')).toBeTruthy()
    expect(within(card()).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['4 not checked', '2 blocked', '2 partial: USR-001, USR-007'])
    expect(sent(fetched, 'POST')).toEqual([])
    await user.click(within(card()).getByRole('button', { name: 'Close it' }))
    await waitFor(() => expect(sent(fetched, 'POST')).toEqual(['POST /api/p/demo/rounds/2/close']))
    await waitFor(() => expect(where()).toBe('/p/demo/releases?card=rnd%3A2'))
  })

  it('a round that leaves nothing says so, and Cancel sends nothing', async () => {
    const user = userEvent.setup()
    const fetched = renderAt('/p/demo/releases?card=rnd%3A2&form=close', {
      'GET /api/p/{slug}/releases': read([REL_24], [round(2, { counts: counts({ total: 5, tested: 5 }) })]),
    })
    expect(await within(card()).findByText('It leaves nothing: every check has a result.')).toBeTruthy()
    await user.click(within(card()).getByRole('button', { name: 'Cancel' }))
    expect(sent(fetched, 'POST')).toEqual([])
    expect(where()).toBe('/p/demo/releases?card=rnd%3A2')
  })

  it('a person who may not close it reads who may, and a closed round offers no close', async () => {
    renderAt('/p/demo/releases?card=rnd%3A2', { 'GET /api/p/{slug}/releases': read([REL_24], [round(2, { allowed_actions: [], started_by: 'Sara Najjar' })]) })
    expect(await within(card()).findByText('Its starter Sara Najjar or an owner closes it')).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: 'Close it' })).toBeNull()
    cleanup()
    renderAt('/p/demo/releases?card=rnd%3A2', { 'GET /api/p/{slug}/releases': read([REL_24], [round(2, { status: 'closed', closed_at: '2026-10-17T10:00:00+00:00' })]) })
    expect(await within(card()).findByText(/Closed: no result is recorded in it/)).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: 'Close it' })).toBeNull()
    expect(within(card()).getByRole('link', { name: 'Report' }).getAttribute('href')).toBe('/p/demo/rounds/2/report')
  })

  it('corrects a running round release, name and build in place', async () => {
    const user = userEvent.setup()
    const fetched = renderAt('/p/demo/releases?card=rnd%3A2', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_25, REL_232], [round(2, { release: { id: 1, name: '2.4' }, name: 'old name' })]),
      'PATCH /api/p/{slug}/rounds/{round_id}': round(2, { release: { id: 3, name: '2.5' }, name: 'new name', build: '2.5.0' }),
    })
    await user.click(await within(card()).findByRole('button', { name: 'More' }))
    await user.click(screen.getByRole('menuitem', { name: 'Edit...' }))
    expect(where()).toContain('form=edit')
    // the form starts with what the round has
    expect((within(card()).getByLabelText('Build') as HTMLInputElement).value).toBe('2.4.0-rc2')
    expect((within(card()).getByLabelText('Name (optional)') as HTMLInputElement).value).toBe('old name')
    await user.click(within(card()).getByRole('button', { name: /Release$/ }))
    // only the open releases are offered
    expect(screen.queryByRole('option', { name: '2.3.2' })).toBeNull()
    await user.click(screen.getByRole('option', { name: '2.5' }))
    await user.clear(within(card()).getByLabelText('Build'))
    await user.type(within(card()).getByLabelText('Build'), '2.5.0')
    await user.clear(within(card()).getByLabelText('Name (optional)'))
    await user.type(within(card()).getByLabelText('Name (optional)'), 'new name')
    await user.click(within(card()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(fetched.sent('PATCH /api/p/{slug}/rounds/{round_id}', '/api/p/demo/rounds/2').map(({ body }) => body)).toEqual([{ release_id: 3, name: 'new name', build: '2.5.0' }]))
    await waitFor(() => expect(where()).toBe('/p/demo/releases?card=rnd%3A2'))
  })

  it('a build another running round checks is refused in the form, which stays open', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/releases?card=rnd%3A2&form=edit', {
      'GET /api/p/{slug}/releases': read([REL_24], [round(2)]),
      'PATCH /api/p/{slug}/rounds/{round_id}': refusal(409, 'ROUND_OVERLAPS', 'Round 3 already checks build "1.0" in no environment with checks of this scope: enter it', { number: 3 }),
    })
    await user.click(await within(card()).findByRole('button', { name: 'Save' }))
    expect(await within(card()).findByRole('alert')).toBeTruthy()
    expect(where()).toContain('form=edit')
  })

  it('adds a product language after the counts before and after', async () => {
    const user = userEvent.setup()
    const arabic = { id: 1, name: 'العربية' }
    const fetched = renderAt('/p/demo/releases?card=rnd%3A2&form=lang', {
      'GET /api/p/{slug}/releases': read([REL_24], [round(2, { product_languages: [arabic] })]),
      'GET /api/p/{slug}/rounds/{round_id}/product-languages/{product_language_id}/preview': {
        before: counts({ total: 2, tested: 2, partial: 0 }), after: counts({ total: 2, tested: 2, partial: 2 }) },
      'POST /api/p/{slug}/rounds/{round_id}/product-languages': round(2, { product_languages: [arabic, { id: 2, name: 'English' }] }),
    })
    // only the language the round lacks is offered
    const chips = await within(card()).findByRole('button', { name: 'English' })
    expect(within(card()).queryByRole('button', { name: 'العربية' })).toBeNull()
    await user.click(chips)
    expect(await within(card()).findByText('Checked: 2 → 2')).toBeTruthy()
    expect(within(card()).getByText('Partial: 0 → 2')).toBeTruthy()
    expect(within(card()).getByText('Checks in the round: 2 → 2')).toBeTruthy()
    await user.click(within(card()).getByRole('button', { name: 'Add' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds/{round_id}/product-languages', '/api/p/demo/rounds/2/product-languages').map(({ body }) => body)).toEqual([{ product_language_id: 2 }]))
  })

  it('offers no language to add when the round has them all', async () => {
    const user = userEvent.setup()
    const both = [{ id: 1, name: 'العربية' }, { id: 2, name: 'English' }]
    renderAt('/p/demo/releases?card=rnd%3A2', { 'GET /api/p/{slug}/releases': read([REL_24], [round(2, { product_languages: both })]) })
    await user.click(await within(card()).findByRole('button', { name: 'More' }))
    expect(screen.getByRole('menuitem', { name: 'Edit...' })).toBeTruthy()
    expect(screen.queryByRole('menuitem', { name: 'Add a product language' })).toBeNull()
  })
})

describe('starting rounds', () => {
  it('starts rounds in place, the newest open release chosen, an environment added on the fly', async () => {
    const user = userEvent.setup()
    let environments = framed.environments
    // the counts carry no environments: the shell's reload brings the one added
    const { my_projects, round_in_view, round_menu, tree, open_ticket_count, open_by_kind } = framed
    const started = [round(7, { release: { id: 3, name: '2.5' } }), round(8, { release: { id: 3, name: '2.5' } })]
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/bootstrap': () => ({ ...framed, environments }), 'GET /api/p/{slug}/counts': { my_projects, round_in_view, round_menu, tree, open_ticket_count, open_by_kind },
      'GET /api/p/{slug}/releases': read([REL_24, REL_25, REL_232], [round(3)]),
      'POST /api/p/{slug}/environments': () => {
        environments = [...environments, { id: 3, name: 'iPad' }]
        return { id: 3, name: 'iPad', is_active: true, round_count: 0 }
      },
      'POST /api/p/{slug}/rounds': started,
    })
    await user.click(await screen.findByRole('button', { name: 'Start rounds' }))
    expect(where()).toBe('/p/demo/releases?form=start')
    // the newest open release, 2.5, is chosen; the released one is no choice
    const form = card()
    expect(within(form).getByRole('button', { name: /Release$/ }).textContent).toContain('2.5')
    await user.click(within(form).getByRole('button', { name: /Release$/ }))
    expect(screen.queryByRole('option', { name: '2.3.2' })).toBeNull()
    await user.keyboard('{Escape}')
    await user.type(within(form).getByRole('textbox', { name: 'Build' }), '563605aa')
    await user.click(within(form).getByRole('checkbox', { name: 'Windows 11' }))
    // "+ Environment" adds one to the project and ticks it; a name the project has is ticked, not added twice
    await user.click(within(form).getByRole('button', { name: 'Environment' }))
    await user.type(within(form).getByRole('textbox', { name: "New environment's name" }), 'iPad{Enter}')
    expect((await within(form).findByRole('checkbox', { name: 'iPad' }) as HTMLInputElement).checked).toBe(true)
    expect(fetched.sent('POST /api/p/{slug}/environments', '/api/p/demo/environments').map(({ body }) => body)).toEqual([{ name: 'iPad' }])
    await user.click(within(form).getByRole('button', { name: 'Environment' }))
    await user.type(within(form).getByRole('textbox', { name: "New environment's name" }), 'windows 10{Enter}')
    expect((within(form).getByRole('checkbox', { name: 'Windows 10' }) as HTMLInputElement).checked).toBe(true)
    expect(sent(fetched, 'POST')).toEqual(['POST /api/p/demo/environments'])
    expect(within(form).getByText('3 rounds will start, one for each environment')).toBeTruthy()

    await user.click(within(form).getByRole('button', { name: 'Start' }))
    await waitFor(() => expect(where()).toBe('/p/demo/releases?card=rnd%3A7'))
    expect(fetched.sent('POST /api/p/{slug}/rounds', '/api/p/demo/rounds').map(({ body }) => body)).toEqual([{
      name: null, build: '563605aa', note: null, release_id: 3, environment_ids: [2, 3, 1], scope: { kind: 'tree', node_ids: [], check_codes: [] },
    }])
  })

  it('starts one round with no environment when the project has none, and the form shows no environments', async () => {
    const user = userEvent.setup()
    const fetched = renderAt('/p/demo/releases?form=start', {
      'GET /api/p/{slug}/releases': read([REL_24], []), 'POST /api/p/{slug}/rounds': [round(2)],
    }, { ...framed, environments: [] })
    const form = await screen.findByRole('textbox', { name: 'Build' }).then(() => card())
    expect(within(form).queryByText('Environments')).toBeNull()
    expect(within(form).getByText('One round will start')).toBeTruthy()
    await user.click(within(form).getByRole('button', { name: 'Start' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds', '/api/p/demo/rounds').map(({ body }) => body)).toMatchObject([{ environment_ids: [], build: null, release_id: 1 }]))
  })

  it('the scope "sections and branches" sends the ids picked, and "picked checks" the codes', async () => {
    const user = userEvent.setup()
    const hit = { code: 'USR-001', element: 'كلمة المرور', first_action: 'اكتب', crumbs: [{ id: 1, title: 'المستخدمون' }] }
    const fetched = renderAt('/p/demo/releases?form=start', {
      'GET /api/p/{slug}/releases': read([REL_24], []), 'POST /api/p/{slug}/rounds': [round(2)],
      'GET /api/p/{slug}/search': { checks: [hit], tickets: [] },
    }, { ...framed, environments: [] })
    const form = await screen.findByRole('textbox', { name: 'Build' }).then(() => card())
    // the whole tree is the default and draws no picker
    expect(within(form).queryByRole('checkbox')).toBeNull()
    await user.click(within(form).getByRole('radio', { name: 'Sections and branches' }))
    expect((within(form).getByRole('button', { name: 'Start' }) as HTMLButtonElement).disabled).toBe(true)
    await user.click(within(form).getByRole('checkbox', { name: /المبيعات/ }))
    await user.click(within(form).getByRole('checkbox', { name: /الدخول/ }))
    await user.click(within(form).getByRole('button', { name: 'Start' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds', '/api/p/demo/rounds').map(({ body }) => (body as { scope: unknown }).scope)).toEqual([{ kind: 'nodes', node_ids: [3, 2], check_codes: [] }]))
  })

  it('picked checks join as chips above the results, and Enter in the search does not start the rounds', async () => {
    const user = userEvent.setup()
    const hit = { code: 'USR-001', element: 'كلمة المرور', first_action: 'اكتب', crumbs: [{ id: 1, title: 'المستخدمون' }] }
    const fetched = renderAt('/p/demo/releases?form=start', {
      'GET /api/p/{slug}/releases': read([REL_24], []), 'POST /api/p/{slug}/rounds': [round(2)],
      'GET /api/p/{slug}/search': { checks: [hit], tickets: [] },
    }, { ...framed, environments: [] })
    const form = await screen.findByRole('textbox', { name: 'Build' }).then(() => card())
    await user.click(within(form).getByRole('radio', { name: 'Checks I pick' }))
    await user.type(within(form).getByRole('textbox', { name: 'Checks found' }), 'USR{Enter}')
    expect(sent(fetched, 'POST')).toEqual([])
    await user.click(await within(form).findByRole('button', { name: /USR-001/ }))
    expect(within(form).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['USR-001'])
    await user.click(within(form).getByRole('button', { name: 'Start' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/rounds', '/api/p/demo/rounds').map(({ body }) => (body as { scope: unknown }).scope)).toEqual([{ kind: 'list', node_ids: [], check_codes: ['USR-001'] }]))
  })

  it('says a verdict that the rounds would drop', async () => {
    const withVerdict = release(1, '2.4', { verdict: { verdict: 'ready', reason: null, given: { at: '2026-10-14T09:00:00Z', by: 'Omar', agent: false } } })
    renderAt('/p/demo/releases?form=start', { 'GET /api/p/{slug}/releases': read([withVerdict], []) })
    expect(await screen.findByText(/Starting it drops release ⁨?2\.4⁩?'s verdict\./)).toBeTruthy()
  })

  it('refuses a duplicate in the form with the way into the running round', async () => {
    const user = userEvent.setup()
    const message = 'Round 3 already checks build "2.4.0-rc2" in Windows 11 with checks of this scope: enter it'
    const fetched = renderAt('/p/demo/releases?form=start', {
      'GET /api/p/{slug}/releases': read([REL_24], [round(3)]),
      'POST /api/p/{slug}/rounds': refusal(409, 'ROUND_OVERLAPS', message, { number: 3, build: '2.4.0-rc2', environment: 'Windows 11', round_id: 3 }),
      'POST /api/p/{slug}/rounds/{round_id}/enter': round(3),
    })
    const form = await screen.findByRole('textbox', { name: 'Build' }).then(() => card())
    await user.click(within(form).getByRole('checkbox', { name: 'Windows 11' }))
    await user.click(within(form).getByRole('button', { name: 'Start' }))
    const warning = await within(form).findByRole('alert')
    expect(warning.textContent?.replace(/[⁨⁩]/g, '')).toContain('Round 3 checks Windows 11 on build 2.4.0-rc2 now, and its scope overlaps this one.')
    // the way into the running round enters it and closes the form
    await user.click(within(warning).getByRole('button', { name: 'Enter round 3' }))
    await waitFor(() => expect(where()).toBe('/p/demo/releases'))
    expect(sent(fetched, 'POST')).toContain('POST /api/p/demo/rounds/3/enter')
  })

  // the twin of the one above: a refusal that is no overlap has no way in
  it('any other refusal shows its message and no button', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/releases?form=start', {
      'GET /api/p/{slug}/releases': read([REL_24], []),
      'POST /api/p/{slug}/rounds': refusal(422, 'ROUND_ENVIRONMENT_REQUIRED', 'Choose at least one environment'),
    })
    const form = await screen.findByRole('textbox', { name: 'Build' }).then(() => card())
    await user.click(within(form).getByRole('button', { name: 'Start' }))
    const note = await within(form).findByRole('alert')
    expect(note.textContent).toBe('Choose at least one environment')
    expect(within(note).queryByRole('button')).toBeNull()
  })

  it('the bar\'s "Start rounds" and the address of the old rounds page open the form', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/rounds?new=1', { 'GET /api/p/{slug}/releases': read([REL_24], []) }, { ...framed, round_in_view: null, round_menu: { running: [], last_closed: null } })
    expect(await screen.findByRole('textbox', { name: 'Build' })).toBeTruthy()
    expect(where()).toBe('/p/demo/releases?form=start')
    await user.keyboard('{Escape}')
    await waitFor(() => expect(where()).toBe('/p/demo/releases'))
  })
})

describe('the right click', () => {
  it('offers the same round on a new build, with its release, environment and sections, the build empty', async () => {
    const user = userEvent.setup()
    const rounds = [round(3, { release: { id: 1, name: '2.4' }, environment: { id: 2, name: 'Windows 11' }, scope: 'nodes', scope_node_ids: [3], build: '2.4.0-rc2' })]
    renderAt('/p/demo/releases', { 'GET /api/p/{slug}/releases': read([REL_24, REL_25], rounds) })
    fireEvent.contextMenu(await lineOf('Windows 11'))
    await user.click(screen.getByRole('menuitem', { name: 'The same round on a new build' }))
    expect(where()).toBe('/p/demo/releases?form=start&release=1&environment=2&scope=nodes&nodes=3')
    const form = card()
    expect(within(form).getByRole('button', { name: /Release$/ }).textContent).toContain('2.4')
    expect((within(form).getByRole('checkbox', { name: 'Windows 11' }) as HTMLInputElement).checked).toBe(true)
    expect((within(form).getByRole('checkbox', { name: 'Windows 10' }) as HTMLInputElement).checked).toBe(false)
    expect(within(form).getByRole('radio', { name: 'Sections and branches' }).getAttribute('aria-checked')).toBe('true')
    expect((within(form).getByRole('checkbox', { name: /المبيعات/ }) as HTMLInputElement).checked).toBe(true)
    expect((within(form).getByRole('textbox', { name: 'Build' }) as HTMLInputElement).value).toBe('')
  })

  it('offers a hotfix on a released release, with the next name filled in', async () => {
    const user = userEvent.setup()
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_232], []), 'POST /api/p/{slug}/releases': release(9, '2.3.3'),
    })
    fireEvent.contextMenu(await lineOf('2.3.2'))
    await user.click(screen.getByRole('menuitem', { name: 'Hotfix: release 2.3.3' }))
    expect((within(card()).getByLabelText('Release name') as HTMLInputElement).value).toBe('2.3.3')
    await user.click(within(card()).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(fetched.sent('POST /api/p/{slug}/releases', '/api/p/demo/releases').map(({ body }) => body)).toEqual([{ name: '2.3.3', target_date: null }]))
    // the twin: an open release offers no hotfix
    fireEvent.contextMenu(await lineOf('2.4'))
    expect(screen.queryByRole('menuitem', { name: /Hotfix/ })).toBeNull()
    await settle()
  })

  it('offers an open release its card\'s acts, and the card says what stops "released"', async () => {
    const ready = release(1, '2.4', { verdict: { verdict: 'ready', reason: null, given: { at: '2026-10-14T09:00:00Z', by: 'Omar', agent: false } } })
    renderAt('/p/demo/releases', { 'GET /api/p/{slug}/releases': read([ready, REL_25], [round(3, { release: { id: 1, name: '2.4' } })]) })
    fireEvent.contextMenu(await lineOf('2.5'))
    expect(screen.getAllByRole('menuitem').map((m) => m.textContent)).toEqual(['Start rounds in 2.5', 'Give the verdict', 'Mark it released', 'Edit'])
  })

  it('shows what stops "released" in the card, not the question, when the menu\'s act is chosen', async () => {
    const ready = release(1, '2.4', { verdict: { verdict: 'ready', reason: null, given: { at: '2026-10-14T09:00:00Z', by: 'Omar', agent: false } } })
    renderAt('/p/demo/releases?card=rel%3A1&form=release', {
      'GET /api/p/{slug}/releases': read([ready], [round(3, { release: { id: 1, name: '2.4' } })], [page(ready, { release_blockers: ['round_running'] })]),
    })
    const markReleased = await within(card()).findByRole('button', { name: 'Mark it released' }) as HTMLButtonElement
    expect(markReleased.disabled).toBe(true)
    expect(within(card()).queryByRole('button', { name: 'Cancel' })).toBeNull()
  })

  it('draws a round\'s title in the page\'s direction, each part isolated, so a name in the other language keeps its place', async () => {
    renderAt('/p/demo/releases?card=rnd%3A3', {
      'GET /api/p/{slug}/releases': read([REL_24], [round(3, { title: '2.6 · Windows 10 · أبواب وفروع (1)' })]),
    })
    const title = await waitFor(() => {
      const found = card().querySelector('.releases-title')
      if (!found) throw new Error('no title')
      return found as HTMLElement
    })
    expect(title.hasAttribute('dir')).toBe(false)
    expect([...title.querySelectorAll('bdi')].map((b) => b.textContent)).toEqual(['2.6', 'Windows 10', 'أبواب وفروع (1)'])
  })

  it('offers a round its card\'s acts', async () => {
    renderAt('/p/demo/releases', { 'GET /api/p/{slug}/releases': read([REL_24], [round(3, { release: { id: 1, name: '2.4' } }), round(1)]) })
    fireEvent.contextMenu(await lineOf('3'))
    expect(screen.getAllByRole('menuitem').map((m) => m.textContent)).toEqual([
      'Enter it', 'Report', "Round parts", 'The same round on a new build', 'Edit...', 'Add a product language', 'Close it',
    ])
  })

  it("opens a running round's sections, not a closed round's", async () => {
    renderAt('/p/demo/releases', { 'GET /api/p/{slug}/releases': read([REL_24], [round(3, { release: { id: 1, name: '2.4' } }), round(2, { status: 'closed' })]) })
    fireEvent.contextMenu(await lineOf('2'))
    expect(screen.getAllByRole('menuitem').map((m) => m.textContent)).not.toContain("Round parts")
    fireEvent.keyDown(document, { key: 'Escape' })
    fireEvent.contextMenu(await lineOf('3'))
    fireEvent.click(screen.getByRole('menuitem', { name: "Round parts" }))
    expect(await screen.findByText('the sections')).toBeTruthy()
  })
})

describe('lifting a round', () => {
  // the stand-in's document has no layout, so no element is under a point: each test says what is
  beforeEach(() => { Object.defineProperty(document, 'elementFromPoint', { configurable: true, writable: true, value: () => null }) })

  /** Press the line, hold it, move over `over` and let go there; the stand-in for what is under the pointer is `over`. */
  async function drag(line: HTMLElement, over: HTMLElement | null, holdMs = 350) {
    vi.spyOn(document, 'elementFromPoint').mockReturnValue(over)
    fireEvent.pointerDown(line, { button: 0, isPrimary: true, clientX: 50, clientY: 50 })
    await act(() => new Promise((r) => setTimeout(r, holdMs)))
    fireEvent.pointerMove(window, { clientX: 60, clientY: 90 })
    return () => fireEvent.pointerUp(window, { clientX: 60, clientY: 90 })
  }
  const running = (id: number, rel: Release | null, over: Partial<Round> = {}) => round(id, { release: rel && { id: rel.id, name: rel.name }, environment: { id: 2, name: `Env ${id}` }, ...over })

  it('lifts a round after a hold and drops it on another open release', async () => {
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_25, REL_232], [running(3, REL_24)]),
      'PATCH /api/p/{slug}/rounds/{round_id}/release': round(3, { release: { id: 3, name: '2.5' } }),
    })
    const target = (await lineOf('2.5')).closest('[data-drop]') as HTMLElement
    const drop = await drag(await lineOf('3'), target)
    // while it is held: the line is dim, the place under it is lit, and the released release takes nothing
    await waitFor(() => expect(document.querySelector('.releases-row.lifted')).not.toBeNull())
    expect(target.className).toContain('target')
    expect((await lineOf('2.3.2')).closest('[data-drop]')!.className).not.toContain('takes')
    expect(document.querySelector('.releases-ghost')?.textContent).toContain('Env 3')
    expect(sent(fetched, 'PATCH')).toEqual([])
    drop()
    await waitFor(() => expect(fetched.sent('PATCH /api/p/{slug}/rounds/{round_id}/release', '/api/p/demo/rounds/3/release').map(({ body }) => body)).toEqual([{ release_id: 3 }]))
    // the click that ends a drop chooses no card
    expect(where()).toBe('/p/demo/releases')
    await waitFor(() => expect(document.querySelector('.releases-ghost')).toBeNull())
  })

  it('drops on "No release" even when no round is in it, and never on the own release', async () => {
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': read([REL_24], [running(3, REL_24)]),
      'PATCH /api/p/{slug}/rounds/{round_id}/release': round(3),
    })
    const own = (await lineOf('2.4')).closest('[data-drop]') as HTMLElement
    const first = await drag(await lineOf('3'), own)
    await waitFor(() => expect(document.querySelector('.releases-ghost')).not.toBeNull())
    // no place is lit under its own release; letting go there sends nothing
    expect(own.className).not.toContain('target')
    first()
    await waitFor(() => expect(document.querySelector('.releases-ghost')).toBeNull())
    expect(sent(fetched, 'PATCH')).toEqual([])
    // the twin: "No release" appears while a round is lifted, and takes it
    const second = await drag(await lineOf('3'), null)
    const none = (await screen.findByText('No release')).closest('[data-drop]') as HTMLElement
    vi.mocked(document.elementFromPoint).mockReturnValue(none)
    fireEvent.pointerMove(window, { clientX: 70, clientY: 120 })
    second()
    await waitFor(() => expect(fetched.sent('PATCH /api/p/{slug}/rounds/{round_id}/release', '/api/p/demo/rounds/3/release').map(({ body }) => body)).toEqual([{ release_id: null }]))
  })

  it('a short press is a click, Esc puts the round back, and a round that may not move is not lifted', async () => {
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': read([REL_24, REL_25], [running(3, REL_24), running(4, REL_24, { allowed_actions: [] }), running(2, REL_24, { status: 'closed', allowed_actions: [] })]),
      'PATCH /api/p/{slug}/rounds/{round_id}/release': round(3),
    })
    const target = (await lineOf('2.5')).closest('[data-drop]') as HTMLElement
    // a press let go at once chooses the card, as a click does
    const line = await lineOf('3')
    fireEvent.pointerDown(line, { button: 0, isPrimary: true, clientX: 5, clientY: 5 })
    fireEvent.pointerUp(window)
    await userEvent.setup().click(line)
    expect(where()).toBe('/p/demo/releases?card=rnd%3A3')
    // Esc while held drops nothing
    const drop = await drag(await lineOf('3'), target)
    await waitFor(() => expect(document.querySelector('.releases-ghost')).not.toBeNull())
    fireEvent.keyDown(window, { key: 'Escape' })
    await waitFor(() => expect(document.querySelector('.releases-ghost')).toBeNull())
    drop()
    // a round the person may not move, and a closed one, stay where they are
    for (const n of ['4', '2']) {
      await drag(await lineOf(n), target)
      expect(document.querySelector('.releases-ghost')).toBeNull()
      fireEvent.pointerUp(window)
    }
    expect(sent(fetched, 'PATCH')).toEqual([])
  })
})

describe('who may do what', () => {
  it('a developer reads the page and sees none of the buttons that start, create or change', async () => {
    renderAt('/p/demo/releases?card=rel%3A1', { 'GET /api/p/{slug}/releases': read([REL_24], [round(3, { release: { id: 1, name: '2.4' }, allowed_actions: [] })], [page(REL_24)]) }, developer)
    await within(card()).findByRole('heading', { name: 'Release 2.4' })
    for (const name of ['Start rounds', 'New release', 'Edit', 'Give the verdict', 'Mark it released']) {
      expect(screen.queryByRole('button', { name })).toBeNull()
    }
    expect(screen.getAllByText('2.4').length).toBeGreaterThan(0)
  })
})

describe('the old addresses', () => {
  it('lands the old rounds and release addresses here', async () => {
    renderAt('/p/demo/releases/7', { 'GET /api/p/{slug}/releases': read([REL_24], []) })
    await waitFor(() => expect(where()).toBe('/p/demo/releases?card=rel%3A7'))
    cleanup()
    renderAt('/p/demo/rounds', { 'GET /api/p/{slug}/releases': read([REL_24], []) })
    await waitFor(() => expect(where()).toBe('/p/demo/releases'))
  })
})

// the page's read carries the rounds that show open; the rest are read by the act that shows them
describe('the rounds read a page at a time', () => {
  const closedNone = (n: number) => round(n, { status: 'closed', closed_at: '2026-10-10T10:00:00+00:00', environment: { id: 1, name: `Env ${n}` } })
  const pageOf = (rounds: Round[], total: number, offset: number) => ({ rounds, total, offset })

  it('"More" under "No release" reads its next rounds and hides at its end', async () => {
    const user = userEvent.setup()
    const first = Array.from({ length: 10 }, (_, i) => closedNone(12 - i))
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': () => ({ releases: [], rounds: [], no_release: pageOf(first, 12, 0), newest_round_number: 12, release_page: null }),
      'GET /api/p/{slug}/releases/rounds': () => pageOf([closedNone(2), closedNone(1)], 12, 10),
    })
    await lineOf('Env 3')
    expect(screen.queryByText('Env 2')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'More rounds' }))
    expect(await lineOf('Env 1')).toBeTruthy()
    expect(sent(fetched, 'GET')).toContain('GET /api/p/demo/releases/rounds?offset=10')
    expect(screen.queryByRole('button', { name: 'More rounds' })).toBeNull()
  })

  it('opening a released release reads its rounds', async () => {
    const user = userEvent.setup()
    const fetched = renderAt('/p/demo/releases', {
      'GET /api/p/{slug}/releases': read([REL_232], []),
      'GET /api/p/{slug}/releases/rounds': () => pageOf([round(4, { status: 'closed', release: { id: 2, name: '2.3.2' }, environment: { id: 2, name: 'Windows 11' }, closed_at: '2026-10-17T10:00:00+00:00' })], 1, 0),
    })
    expect(sent(fetched, 'GET').filter((c) => c.includes('/releases/rounds'))).toEqual([])
    await user.click(within(await lineOf('2.3.2')).getByRole('button', { name: 'Open' }))
    expect(await lineOf('Windows 11')).toBeTruthy()
    expect(sent(fetched, 'GET')).toContain('GET /api/p/demo/releases/rounds?release_id=2&offset=0')
  })

  it('a link to a round of a released release opens it', async () => {
    const old = round(4, { status: 'closed', release: { id: 2, name: '2.3.2' }, environment: { id: 2, name: 'Windows 11' }, closed_at: '2026-10-17T10:00:00+00:00' })
    // the server carries the round of the card chosen, though its release is folded
    renderAt('/p/demo/releases?card=rnd%3A4', { 'GET /api/p/{slug}/releases': read([REL_232], [old]) })
    expect(await within(card()).findByRole('heading', { name: 'Round 4' })).toBeTruthy()
    expect((await lineOf('Windows 11')).getAttribute('aria-selected')).toBe('true')
  })
})
