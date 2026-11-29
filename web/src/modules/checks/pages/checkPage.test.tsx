// checkPage.test.tsx: the check page and the product languages: one button names the language
// checked in, and its menu lists each language with its result; the form, the title and the earlier results
// are the picked language's; a result is saved for it. With one language there is no button, and with none the page is
// as it was.
import { act, cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { markStale } from '../../../lib/stale'
import { readSaved, save } from '../../../lib/storage'
import type { CheckDetail, MapSection, MapTile, Result, TilePage } from '../../../lib/types'
import { boot, checkDetail, counts, findToast, refusal, result, type StubRoutes } from '../../../test/fixtures'
import { openAt, type OpenedPage } from '../../../test/openAt'
import { CheckPage } from './CheckPage'

const ARABIC = { id: 1, name: 'العربية' }
const ENGLISH = { id: 2, name: 'English' }

/** A result in a product language. */
const inLanguage = (language: { id: number; name: string }, over: Partial<Result> = {}): Result =>
  result({ product_language: language, ...over })

/** The check page for a check with these languages. */
function renderCheck(over: Partial<CheckDetail>, bootOver: Partial<typeof boot> = {}) {
  return openAt('/p/demo/checks/USR-001', { check: <CheckPage />, node: <div>section page</div>, round: <div>round page</div> }, {
    'GET /api/p/{slug}/bootstrap': { ...boot, ...bootOver }, 'GET /api/p/{slug}/counts': { ...boot, ...bootOver },
    'GET /api/p/{slug}/checks/{code}': { ...checkDetail, ...over },
    'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': {
      result: result({ result: 'pass' }), ticket_changes: [], next_target: null,
    },
  })
}

/** Arabic done (a fail with a note), English not yet. */
const ARABIC_FAILED: Partial<CheckDetail> = {
  current_result: inLanguage(ARABIC, { result: 'fail', severity: 'major', note: 'the Arabic note' }),
  product_languages: [
    { product_language: ARABIC, result: inLanguage(ARABIC, { result: 'fail', severity: 'major', note: 'the Arabic note' }) },
    { product_language: ENGLISH, result: null },
  ],
}

/** Return the language button of the page's body; the pinned bar draws another before it. */
async function languageButton(): Promise<HTMLElement> {
  return (await screen.findAllByRole('button', { name: /^Checking in/ })).at(-1)!
}

/** Open the language menu and pick a language by its name. */
async function pickLanguage(user: ReturnType<typeof userEvent.setup>, name: string) {
  await user.click(await languageButton())
  await user.click(screen.getByRole('menuitemradio', { name: new RegExp(`^${name}`) }))
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('the check page in several product languages', () => {
  it('the language button lists each language with its result and opens on the first left', async () => {
    renderCheck(ARABIC_FAILED)
    const user = userEvent.setup()
    // opens on English, the first with no result: the button names it, its form is empty, and the card's title names it
    expect((await languageButton()).textContent).toBe('Checking in EnglishNot checked')
    await user.click(await languageButton())
    const menu = screen.getByRole('menu', { name: 'The language you check in' })
    const [arabic, english] = within(menu).getAllByRole('menuitemradio')
    expect(arabic.textContent).toBe('العربيةFail')
    expect(english.textContent).toBe('EnglishNot checked')
    expect(english.getAttribute('aria-checked')).toBe('true')
    expect(within(menu).getByText("1 of 2 recorded. The steps and the result are the picked language's; each language has its own.")).toBeTruthy()
    await user.click(english)
    expect(await screen.findByRole('heading', { name: 'Your result in round 1 · English' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Fail' }).getAttribute('aria-pressed')).toBe('false')
    expect(screen.getByText('The steps and the result here are the picked language’s. Each language has its own result.')).toBeTruthy()
    expect(screen.getByText(/is the worst of its languages\. 1 recorded and 1 left/)).toBeTruthy()

    // picking Arabic sets the form from the Arabic result
    await pickLanguage(user, 'العربية')
    expect(screen.getByRole('heading', { name: 'Your result in round 1 · العربية' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Fail' }).getAttribute('aria-pressed')).toBe('true')
    expect((screen.getByRole('textbox', { name: 'Your note' }) as HTMLTextAreaElement).value).toBe('the Arabic note')
  })

  it('asks for the kind of a note in the language the server says it opens a ticket in', async () => {
    renderCheck({
      ...ARABIC_FAILED,
      new_ticket_at: [
        { product_language_id: ARABIC.id, without_step: false, steps: [] },
        { product_language_id: ENGLISH.id, without_step: true, steps: [1] },
      ],
    })
    const user = userEvent.setup()
    // the page opens on English, the language left: a note there opens a new ticket
    await user.click(await screen.findByRole('button', { name: /Note/ }))
    expect(screen.getByRole('group', { name: 'Ticket kind' })).toBeTruthy()
    // in Arabic an open ticket already covers it
    await pickLanguage(user, 'العربية')
    await user.click(screen.getByRole('button', { name: /Note/ }))
    expect(screen.queryByRole('group', { name: 'Ticket kind' })).toBeNull()
  })

  it('opens on the first language when every one has a result, and says nothing is left', async () => {
    renderCheck({
      product_languages: [
        { product_language: ARABIC, result: inLanguage(ARABIC, { note: 'ar' }) },
        { product_language: ENGLISH, result: inLanguage(ENGLISH, { note: 'en' }) },
      ],
    })
    expect((await languageButton()).textContent).toBe('Checking in العربيةPass')
    expect((screen.getByRole('textbox', { name: 'Your note' }) as HTMLTextAreaElement).value).toBe('ar')
    expect(screen.queryByText(/is the worst of its languages/)).toBeNull()
  })

  it('a result is saved for the language picked', async () => {
    const opened = renderCheck(ARABIC_FAILED)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: /Pass/ }))
    // with no check left, one button saves and goes back where the check was opened from: the round with no stack
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await screen.findByText('round page')
    const put = opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0]
    expect(put.body).toMatchObject({ result: 'pass', product_language_id: 2 })
  })

  it('the earlier results shown are the picked language’s', async () => {
    const english = inLanguage(ENGLISH, { note: 'the English try', tested: { at: '2026-10-06T10:20:00+00:00', by: 'a', agent: false } })
    const arabic = inLanguage(ARABIC, { note: 'the Arabic try', tested: { at: '2026-10-06T10:10:00+00:00', by: 'b', agent: false } })
    renderCheck({ ...ARABIC_FAILED, earlier_results: [english, arabic] })
    const card = (await screen.findByRole('heading', { name: /Earlier in round 1/ })).closest('.card') as HTMLElement
    expect(card.textContent).toContain('the English try')
    expect(card.textContent).not.toContain('the Arabic try')
    await pickLanguage(userEvent.setup(), 'العربية')
    const arabicCard = (await screen.findByRole('heading', { name: /Earlier in round 1/ })).closest('.card') as HTMLElement
    expect(arabicCard.textContent).toContain('the Arabic try')
    expect(arabicCard.textContent).not.toContain('the English try')
  })

  it('a check with one language shows no language button and names it in the title', async () => {
    renderCheck({
      languages: 'some', product_language_ids: [1],
      product_languages: [{ product_language: ARABIC, result: null }],
    })
    expect(await screen.findByRole('heading', { name: 'Your result in round 1 · العربية' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Checking in/ })).toBeNull()
    expect(screen.getByText('Its languages: العربية alone')).toBeTruthy()
  })

  it('a check with one language and the rule “all” says so', async () => {
    renderCheck({ languages: 'all', product_languages: [{ product_language: ARABIC, result: null }] })
    expect(await screen.findByText('Its languages: every product language')).toBeTruthy()
  })

  // the positive twin of the above: with no language the page is as it was
  it('a project with no product language draws no language button and the old title', async () => {
    renderCheck({})
    expect(await screen.findByRole('heading', { name: 'Your result in round 1' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Checking in/ })).toBeNull()
    expect(screen.queryByText(/Its languages:/)).toBeNull()
  })
})

describe("a check that takes none of the round's languages", () => {
  it("a check that takes none of the round's languages says so and shows no result form", async () => {
    renderCheck({ in_scope: false, not_in_round_languages: true })
    expect(await screen.findByText("This check takes none of round 1's languages, so no result is recorded for it here. Add one of its languages to the round from the rounds page.")).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Pass/ })).toBeNull()
    expect(screen.queryByText(/not in the scope of round/)).toBeNull()
  })
})

describe('a check under a disabled section or branch', () => {
  // 08d (2026-10-31). Mutation: in useResultForm, drop `c.place_is_live &&` from `recording`; this test fails on Pass.
  it('says its section or branch is disabled and shows no result form', async () => {
    renderCheck({ place_is_live: false })
    expect(await screen.findByText('Its section or branch is disabled — enable it in the library to record a result.')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Pass/ })).toBeNull()
    expect(screen.queryByText(/only a tester/i)).toBeNull()
  })
})

describe("a check in a colleague's queue", () => {
  it("names the holder in place of the form when the check is in a colleague's queue", async () => {
    renderCheck({ allowed_actions: [], holder_id: 7 },
      { people: [...boot.people, { id: 7, key: 'sara', name: 'سارة', kind: 'human', roles: ['tester'], away: false, assignable_to: ['test'] }] })
    expect(await screen.findByText(/In سارة's queue: they record it/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Fail/ })).toBeNull()
  })
})

describe('"save and next" with the rest in the queues of colleagues', () => {
  it("with no check of the person's left, says whose queue holds the rest", async () => {
    const user = userEvent.setup()
    const opened = renderCheck({ held_elsewhere: [{ name: 'Omar Khatib', codes: ['USR-002'] }] })
    expect(await screen.findByText("No check of yours is left in this branch: USR-002 in Omar Khatib's queue.")).toBeTruthy()
    // the first button is "Save", for there is no next check to save and go to
    expect(screen.queryByRole('button', { name: /Save and exit/ })).toBeNull()
    await user.click(screen.getByRole('button', { name: /^Fail/ }))
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(opened.calls().some((call) => call.startsWith('PUT ') && call.endsWith('/results/USR-001'))).toBe(true)
  })

  // the twin: with no one holding the rest, the line is the ordinary one and the button "Save and exit"
  it('with nothing held elsewhere, keeps "Save and exit"', async () => {
    renderCheck({})
    expect(await screen.findByRole('button', { name: /Save and exit/ })).toBeTruthy()
    expect(screen.queryByText(/No check of yours is left/)).toBeNull()
  })
})

// ── the open check: the strip, the way back, the keys, the language button, the prerequisites, the foot ──

/** Where My tasks stands, as the link into a check carries it. */
const FROM_TASKS = { from: [{ to: '/p/demo/tasks', label: 'My tasks', icon: 'ti-inbox', scroll: 0 }] }

/** The page the way back lands on, saying which check it rings. */
function Landed({ name }: { name: string }) {
  const state = useLocation().state as { was?: string } | null
  return <div>{name} · was {state?.was ?? 'none'}</div>
}

/** A tile of the strip. */
const tile = (code: string, over: Partial<MapTile> = {}): MapTile => ({
  code, title: `the element of ${code}`, result: null, partial: false, in_round: true, mine: true, pool: false, dot: null, ...over,
})

/**
 * The round's places: a section whose branch holds USR-001 (failed), USR-002 and USR-003 (out of the round), and a
 * sub-branch holding USR-004 and USR-005 (in the pool); then a section holding INV-001 as its own check. All but
 * USR-004 and USR-005 are mine. The places carry no tiles: the stand-in answers a branch's tiles from `TILES`.
 */
const STRIP: MapSection[] = [{
  id: 1, title: 'المستخدمون', is_active: true, counts: counts(), branch_count: 1, open_bugs: 0, in_round: 4, in_scope: 4, mine: 2, pool: 2, total: 5, prerequisites: null,
  rows: [
    { id: 2, title: 'مستخدمو المحطة', depth: 1, own: false, is_active: true, counts: counts({ total: 2, tested: 1 }), in_round: 2, in_scope: 2, mine: 2, pool: 0, total: 3, prerequisites: null },
    { id: 3, title: 'الطابعة', depth: 2, own: false, is_active: true, counts: counts({ total: 2 }), in_round: 2, in_scope: 2, mine: 0, pool: 2, total: 2, prerequisites: null },
  ],
}, {
  id: 4, title: 'الفواتير', is_active: true, counts: counts(), branch_count: 0, open_bugs: 0, in_round: 1, in_scope: 1, mine: 1, pool: 0, total: 1, prerequisites: null,
  rows: [{ id: 4, title: 'الفواتير', depth: 1, own: true, is_active: true, counts: counts({ total: 1 }), in_round: 1, in_scope: 1, mine: 1, pool: 0, total: 1, prerequisites: null }],
}]

/** Each branch's tiles, in order. */
const TILES: Record<number, MapTile[]> = {
  2: [tile('USR-001', { result: 'fail' }), tile('USR-002'), tile('USR-003', { in_round: false, mine: false })],
  3: [tile('USR-004', { mine: false, pool: true }), tile('USR-005', { mine: false, pool: true })],
  4: [tile('INV-001')],
}

/** Return the branch a check stands in. */
const nodeOf = (code: string) => Number(Object.entries(TILES).find(([, tiles]) => tiles.some((t) => t.code === code))?.[0] ?? 2)

/**
 * Answer a read of a branch's tiles as the server does: the scope's, from the offset, or the window holding `at`, centred;
 * for a check of the branch the scope leaves out, the window holding the place it would take, and how many stand before it.
 */
function tilesOf(node: number, scope: string | null, offset: number, limit: number, at: string | null = null, centred = false): TilePage {
  const all = TILES[node] ?? []
  const kept = all.filter((t) => (scope === 'mine' ? t.mine && t.in_round : scope === 'pool' ? t.pool
    : scope === 'round' ? t.in_round : true))
  const spot = all.findIndex((t) => t.code === at)
  const before = spot >= 0 && !kept.includes(all[spot]) ? kept.filter((t) => all.indexOf(t) < spot).length : null
  const index = before ?? kept.findIndex((t) => t.code === at)
  const from = index < 0 ? offset : centred ? Math.max(0, index - Math.floor(limit / 2)) : Math.floor(index / limit) * limit
  return { node_id: node, total: kept.length, offset: from, before, tiles: kept.slice(from, from + limit) }
}

/** Return the reads of a branch's tiles the page sent, as their queries. */
const tileReads = (opened: OpenedPage) => opened.sent('GET /api/p/{slug}/nodes/{node_id}/tiles')
  .map(({ url }) => Object.fromEntries(url.searchParams))

/** Return the reads of the check the page sent. */
const checkReads = (opened: OpenedPage) => opened.calls().filter((call) => call.includes('/checks/'))

/** A scenario of two steps, where a note opens no ticket of its own. */
const SCENARIO: Partial<CheckDetail> = {
  check_kind: 'scenario',
  current: { ...checkDetail.current, steps: [{ step_no: 1, action: 'افتح', expected: 'تفتح' }, { step_no: 2, action: 'اضغط', expected: 'تعمل' }] },
  new_ticket_at: [{ product_language_id: null, without_step: false, steps: [] }],
}

/** Open the open check, opened with the router's state given; each code answers its own check, `over` read at each answer. */
function renderOpen(over: Partial<CheckDetail> | (() => Partial<CheckDetail>), state: object | null = FROM_TASKS, at = 'USR-001',
  routes: StubRoutes = {}) {
  return openAt({ pathname: `/p/demo/checks/${at}`, state }, { check: <CheckPage />, tasks: <Landed name="tasks" />, round: <Landed name="round" /> }, {
    'GET /api/p/{slug}/checks/{code}': ({ url }) => {
      const code = url.pathname.split('/').at(-1)!
      const node = nodeOf(code)
      return {
        ...checkDetail, strip: STRIP, strip_line: tilesOf(node, url.searchParams.get('scope'), 0, 100, code, true),
        round_counts: counts({ total: 2, tested: 1 }), ...(typeof over === 'function' ? over() : over), code, node_id: node,
        position: (TILES[node] ?? []).findIndex((t) => t.code === code) + 1, siblings_total: (TILES[node] ?? []).length,
        prev_code: { 'USR-002': 'USR-001', 'USR-003': 'USR-002' }[code] ?? null, next_code: { 'USR-001': 'USR-002', 'USR-003': 'USR-004' }[code] ?? null,
      }
    },
    'GET /api/p/{slug}/nodes/{node_id}/tiles': ({ url }) => {
      const get = (key: string) => url.searchParams.get(key)
      return tilesOf(Number(url.pathname.split('/').at(-2)), get('scope'), Number(get('offset') ?? 0), Number(get('limit') ?? 100), get('at'))
    },
    'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': { result: result({ result: 'pass' }), ticket_changes: [], next_target: null },
    'PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}': undefined,
    ...routes,
  })
}

/** Return the save the page sent, or undefined. */
const sentSave = (opened: OpenedPage) => opened.sent('PUT /api/p/{slug}/rounds/{round_id}/results/{code}')[0] as { body: Record<string, unknown> } | undefined

describe('the open check', () => {
  it('names the place it was opened from and goes back there on Esc', async () => {
    renderOpen({})
    expect(await screen.findByRole('button', { name: 'Back to My tasks' })).toBeTruthy()
    await userEvent.setup().keyboard('{Escape}')
    expect(await screen.findByText('tasks · was USR-001')).toBeTruthy()
  })

  it("draws the round's strip with this check ringed", async () => {
    renderOpen({})
    const here = await screen.findByRole('link', { name: /^USR-001 · / })
    expect(here.className).toContain('here')
    expect(here.className).toContain('t-')  // its result's tone: it failed
    expect(screen.getByRole('link', { name: /^USR-002 · / }).className).not.toContain('here')
  })

  it('moves to the next check from the strip and keeps the way back', async () => {
    renderOpen({})
    const user = userEvent.setup()
    await user.click(await screen.findByRole('link', { name: /^USR-002 · / }))
    expect(await screen.findByRole('heading', { name: /^USR-002 · / })).toBeTruthy()
    expect(screen.getByRole('link', { name: /^USR-002 · / }).className).toContain('here')
    // the stack stayed: the way back still leads to My tasks, not to USR-001
    await user.click(screen.getByRole('button', { name: 'Back to My tasks' }))
    expect(await screen.findByText('tasks · was USR-002')).toBeTruthy()
  })

  // opened with no place to go back to (an address typed, a reload), a move by a tile made the
  // check just left the way back; the way back is a page the check was opened from, never a check
  it('moves between checks without making a check the way back, opened with no place to return to', async () => {
    renderOpen({}, null)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('link', { name: /^USR-002 · / }))
    expect(await screen.findByRole('heading', { name: /^USR-002 · / })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Back to Round 1' })).toBeTruthy()
  })

  it('records the open step with the number keys and saves with Enter', async () => {
    const opened = renderOpen(SCENARIO)
    const user = userEvent.setup()
    const first = await screen.findByRole('region', { name: 'Step 1' })
    await user.keyboard('3')
    expect(within(first).getByRole('button', { name: 'Note' }).getAttribute('aria-pressed')).toBe('true')
    // a note opens the step's own note field; Esc leaves it, and Enter saves
    await user.keyboard('{Escape}{Enter}')
    await screen.findByText('tasks · was USR-001')
    expect(sentSave(opened)!.body).toMatchObject({ result: 'note', steps: [{ step_no: 1, result: 'note' }] })
  })

  // the review of 2026-10-19: Enter on the focused way back saved the result before leaving
  it('leaves Enter to a focused link or button outside the form', async () => {
    const opened = renderOpen({})
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Pass' }))
    screen.getByRole('button', { name: 'Back to My tasks' }).focus()
    await user.keyboard('{Enter}')
    expect(await screen.findByText('tasks · was USR-001')).toBeTruthy()
    expect(sentSave(opened)).toBeUndefined()
  })

  // the icon is a character of the icon font: hidden, so the button is named by the result's word alone
  it('names a result button by its result alone, its icon silent', async () => {
    renderOpen({})
    const pass = await screen.findByRole('button', { name: 'Pass' })
    expect([...pass.querySelectorAll('i')].map((i) => i.getAttribute('aria-hidden'))).toEqual(['true'])
  })

  // the twin: a result button just pressed keeps the focus, and Enter saves from it
  it('saves with Enter from the result button just pressed', async () => {
    const opened = renderOpen({})
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Pass' }))
    await user.keyboard('{Enter}')
    expect(await screen.findByText('tasks · was USR-001')).toBeTruthy()
    expect(sentSave(opened)!.body).toMatchObject({ result: 'pass' })
  })

  it('does not take the keys while typing a note', async () => {
    const opened = renderOpen(SCENARIO)
    const user = userEvent.setup()
    const first = await screen.findByRole('region', { name: 'Step 1' })
    await user.click(screen.getByRole('textbox', { name: 'Your note' }))
    await user.keyboard('3{Enter}')
    expect((screen.getByRole('textbox', { name: 'Your note' }) as HTMLTextAreaElement).value).toBe('3\n')
    expect(within(first).getByRole('button', { name: 'Note' }).getAttribute('aria-pressed')).toBe('false')
    expect(sentSave(opened)).toBeUndefined()
    // the twin: out of the field, the same key records the step
    await user.keyboard('{Escape}3')
    expect(within(first).getByRole('button', { name: 'Note' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('lists the languages with their results and switches', async () => {
    renderOpen(ARABIC_FAILED)
    const user = userEvent.setup()
    expect((await languageButton()).textContent).toBe('Checking in EnglishNot checked')
    await user.click(await languageButton())
    expect(screen.getAllByRole('menuitemradio').map((option) => [option.textContent, option.getAttribute('aria-checked')]))
      .toEqual([['العربيةFail', 'false'], ['EnglishNot checked', 'true']])
    await user.click(screen.getByRole('menuitemradio', { name: /^العربية/ }))
    expect(screen.queryByRole('menu')).toBeNull()
    expect((await languageButton()).textContent).toBe('Checking in العربيةFail')
    expect(screen.getByRole('heading', { name: 'Your result in round 1 · العربية' })).toBeTruthy()
  })

  it('folds the prerequisites when all are ready, and opens them when one is not', async () => {
    const prerequisite = (id: number, title: string, ticked: boolean) => ({ id, title, location: null, reason: null, is_active: true, ticked })
    const groups = (ticked: boolean) => [
      { place: { id: 2, title: 'مستخدمو المحطة' }, own: true, reaches: 1, prerequisites: [prerequisite(1, 'a card', ticked)] },
      { place: { id: 1, title: 'المستخدمون' }, own: false, reaches: 1, prerequisites: [prerequisite(2, 'an account', true)] },
    ]
    renderOpen({ prerequisites: groups(true) })
    expect(await screen.findByText('Prerequisites ready · 2')).toBeTruthy()
    expect(screen.queryByRole('checkbox', { name: 'a card' })).toBeNull()
    cleanup()
    vi.unstubAllGlobals()
    renderOpen({ prerequisites: groups(false) })
    expect(await screen.findByText('Prerequisites: 1 of 2 ready')).toBeTruthy()
    expect(screen.getByRole('checkbox', { name: 'a card' }).getAttribute('aria-checked')).toBe('false')
    expect(screen.getByRole('checkbox', { name: 'an account' }).getAttribute('aria-checked')).toBe('true')
  })

  // the review of 2026-10-19: no test failed when a tick stopped reloading the check page (stale.ts)
  it('a tick of a prerequisite on the check page shows at once', async () => {
    let ticked = false
    const groups = () => [{ place: { id: 2, title: 'مستخدمو المحطة' }, own: true, reaches: 1,
      prerequisites: [{ id: 1, title: 'a card', location: null, reason: null, is_active: true, ticked }] }]
    renderOpen(() => ({ prerequisites: groups() }))
    const box = await screen.findByRole('checkbox', { name: 'a card' })
    ticked = true  // what the server holds after the tick
    await userEvent.setup().click(box)
    expect(await screen.findByText('Prerequisites ready · 1')).toBeTruthy()
  })

  it('saves once and returns where it came from when nothing is left', async () => {
    const opened = renderOpen({})
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Pass' }))
    // one button: no "back to" beside it, for "exit" goes back
    expect(screen.queryByRole('button', { name: /Save and back to/ })).toBeNull()
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    expect(await screen.findByText('tasks · was USR-001')).toBeTruthy()
    expect(opened.calls().filter((call) => call.startsWith('PUT '))).toHaveLength(1)
    expect(await findToast(/^Saved USR-001 · Pass/)).toBeTruthy()
  })

  // a save reloads the frame's counts alone; without them the bar's count stays where it was
  it("a saved result moves the bar's My tasks count", async () => {
    let waiting = 2
    openAt({ pathname: '/p/demo/checks/USR-001', state: FROM_TASKS }, { check: <CheckPage />, tasks: <Landed name="tasks" /> }, {
      'GET /api/p/{slug}/counts': () => ({ ...boot, my_projects: [{ ...boot.my_projects[0], waiting }] }),
      'GET /api/p/{slug}/checks/{code}': { ...checkDetail, strip: STRIP, round_counts: counts({ total: 2, tested: 1 }) },
      'PUT /api/p/{slug}/rounds/{round_id}/results/{code}': () => {
        waiting = 1
        return { result: result({ result: 'pass' }), ticket_changes: [], next_target: null }
      },
    })
    const user = userEvent.setup()
    const count = () => screen.getByRole('banner').querySelector('a[href="/p/demo/tasks"] .n')?.textContent
    await user.click(await screen.findByRole('button', { name: 'Pass' }))
    expect(count()).toBe('2')
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await screen.findByText('tasks · was USR-001')
    await waitFor(() => expect(count()).toBe('1'))
  })
})

// ── joined steps: a bad step joins the ticket of an earlier bad step of the same save ──

/** A scenario of five steps, where steps 3 and 5 failed and step 4 passed, each step opening its own ticket. */
const FIVE_STEPS: Partial<CheckDetail> = {
  check_kind: 'scenario',
  current: { ...checkDetail.current, steps: [1, 2, 3, 4, 5].map((n) => ({ step_no: n, action: `step ${n}`, expected: `done ${n}` })) },
  new_ticket_at: [{ product_language_id: null, without_step: true, steps: [1, 2, 3, 4, 5] }],
  current_result: result({ result: 'fail', steps: [
    { step_no: 1, result: 'pass', note: null }, { step_no: 2, result: 'pass', note: null },
    { step_no: 3, result: 'fail', note: 'the total stays' }, { step_no: 4, result: 'pass', note: null },
    { step_no: 5, result: 'fail', note: 'no receipt' }] }),
}

/** Join step 5 to step 3 from step 5's head. */
async function joinFiveToThree(user: ReturnType<typeof userEvent.setup>) {
  const five = await screen.findByRole('region', { name: 'Step 5' })
  await user.click(within(five).getByRole('button', { name: 'New ticket' }))
  await user.click(screen.getByRole('menuitem', { name: 'Step 3: the total stays' }))
}

describe('a step joins an earlier step’s ticket', () => {
  it("a failed step's head offers the earlier failed steps, each with its note", async () => {
    renderOpen(FIVE_STEPS)
    const user = userEvent.setup()
    const five = await screen.findByRole('region', { name: 'Step 5' })
    // step 3 has no earlier failed step: no link
    expect(within(screen.getByRole('region', { name: 'Step 3' })).queryByRole('button', { name: 'New ticket' })).toBeNull()
    await user.click(within(five).getByRole('button', { name: 'New ticket' }))
    const menu = screen.getByRole('menu', { name: 'Same cause as:' })
    expect(within(menu).getAllByRole('menuitem').map((i) => i.textContent)).toEqual(['Step 3: the total stays'])
  })

  it('a joined step asks no severity and sends with_step', async () => {
    const opened = renderOpen(FIVE_STEPS)
    const user = userEvent.setup()
    await joinFiveToThree(user)
    expect(within(screen.getByRole('region', { name: 'Step 5' })).getByText('Same cause as step 3')).toBeTruthy()
    const three = screen.getByRole('region', { name: 'Step 3' })
    expect(within(three).getByText('With step 5')).toBeTruthy()
    await user.click(within(three).getByRole('button', { name: /Step 3/ }))
    await user.click(within(three).getByRole('button', { name: 'Major' }))
    await user.click(screen.getAllByRole('button', { name: /^Save/ })[0])
    await screen.findByText('tasks · was USR-001')
    const steps = sentSave(opened)!.body.steps as { step_no: number }[]
    expect(steps.find((s: { step_no: number }) => s.step_no === 5)).toMatchObject({ with_step: 3, severity: null, ticket_kind: null })
    expect(steps.find((s: { step_no: number }) => s.step_no === 3)).toMatchObject({ with_step: null, severity: 'major' })
  })

  it('splitting a joined step asks its severity again', async () => {
    renderOpen(FIVE_STEPS)
    const user = userEvent.setup()
    await joinFiveToThree(user)
    const five = screen.getByRole('region', { name: 'Step 5' })
    await user.click(within(five).getByRole('button', { name: /Step 5/ }))
    expect(within(five).queryByRole('group', { name: /severity/i })).toBeNull()
    await user.click(within(five).getByRole('button', { name: 'Split it into a new ticket' }))
    expect(within(five).getByRole('group', { name: /severity/i })).toBeTruthy()
    expect(within(five).getByRole('button', { name: 'New ticket' })).toBeTruthy()
  })

  it('the result card says what the save opens', async () => {
    renderOpen(FIVE_STEPS)
    const user = userEvent.setup()
    expect(await screen.findByText(/Saving opens 2 tickets: step 3 in a bug, step 5 in a bug\./)).toBeTruthy()
    await joinFiveToThree(user)
    expect(screen.getByText(/Saving opens 1 ticket: steps 3 and 5 in one bug\./)).toBeTruthy()
  })
})

// a check is taken by a press, as a ticket is; its page offers "Take it", "Give back" and
// "Assign" beside who holds it, and the result form opens once the check is the person's

/** The take's route, answering the round; or a refusal. */
const TAKE = 'POST /api/p/{slug}/rounds/{round_id}/parts/take'
/** The requests that took the check. */
const takes = (opened: OpenedPage) => opened.sent('POST /api/p/{slug}/rounds/{round_id}/parts/take')
/** A check of the pool, as a tester who may also assign reads it. */
const IN_POOL: Partial<CheckDetail> = { current_result: null, holder_id: null, allowed_actions: ['take_part', 'assign_part'] }
/** A check in the person's queue. */
const MINE: Partial<CheckDetail> = { current_result: null, holder_id: 1, allowed_actions: ['record_result', 'give_back_part'] }

describe("a check's acts beside who holds it", () => {
  // Mutation: drop the note's first branch (`check.takeToRecord`) in ResultCard; this fails.
  it('a check of the pool offers Take it, and no result form', async () => {
    renderOpen(IN_POOL)
    expect(await screen.findByRole('button', { name: 'Take it' })).toBeTruthy()
    expect(screen.getAllByText('In the pool').length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: 'Assign' })).toBeTruthy()
    expect(screen.getByText('Take the check to record its result.')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Pass' })).toBeNull()
  })

  it('Take it sends one take, and the form opens', async () => {
    let taken = false
    const opened = renderOpen(() => (taken ? MINE : IN_POOL), FROM_TASKS, 'USR-001', {
      [TAKE]: () => { taken = true; return boot.round_in_view! },
    })
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Take it' }))
    expect(await screen.findByRole('button', { name: 'Pass' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Give back' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Take it' })).toBeNull()
    expect(takes(opened)).toHaveLength(1)
    expect(JSON.stringify(takes(opened)[0].body)).toBe('{"check_code":"USR-001"}')
  })

  it('a refused take says why, under the facts', async () => {
    renderOpen(IN_POOL, FROM_TASKS, 'USR-001', {
      [TAKE]: () => refusal(409, 'HELD_BY_ANOTHER', "This is in سارة's queue while they are available", { name: 'سارة' }),
    })
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Take it' }))
    expect(await screen.findByText(/in سارة's queue/)).toBeTruthy()
  })

  // the head stays mounted from one check to the next, and kept the take's refusal. Mutation:
  // drop `setRefusal(null)` from CheckHead's effect on `c.code`; the refusal is still shown on USR-002.
  it("a refused take is not said on the next check", async () => {
    const opened = renderOpen(IN_POOL, FROM_TASKS, 'USR-001', {
      [TAKE]: () => refusal(409, 'HELD_BY_ANOTHER', "This is in سارة's queue while they are available", { name: 'سارة' }),
    })
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Take it' }))
    expect(await screen.findByText(/in سارة's queue/)).toBeTruthy()
    await user.click(screen.getAllByRole('link', { name: 'Next' }).at(-1)!)
    await waitFor(() => expect(checkReads(opened).some((call) => call.includes('/checks/USR-002'))).toBe(true))
    await waitFor(() => expect(screen.queryByText(/in سارة's queue/)).toBeNull())
  })

  // Mutation: AssignForm shows `parts.assignText` whatever its summary; this fails.
  it('Assign opens the testers, with the one-check text', async () => {
    renderOpen(IN_POOL)
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Assign' }))
    const form = await screen.findByRole('group', { name: 'Assign USR-001 · round 1' })
    expect(within(form).getByText('It goes to the queue of the tester you pick. What has a result stays as it is.')).toBeTruthy()
    expect(form.querySelector('.hint-line')).toBeNull()
  })

  it('Give back asks a reason', async () => {
    renderOpen(MINE)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Give back' }))
    const form = await screen.findByRole('group', { name: 'Give back USR-001 · round 1' })
    const submit = within(form).getByRole('button', { name: 'Give back' }) as HTMLButtonElement
    expect(submit.disabled).toBe(true)
    await user.type(within(form).getByLabelText('The reason'), 'not mine')
    expect(submit.disabled).toBe(false)
  })

  // the twin of the take: a check already the person's is recorded on with no take. Mutation: CheckActs draws
  // "Take it" whatever `allowed_actions` holds; the first assert fails.
  it('a pick on your own check sends no take', async () => {
    const opened = renderOpen(MINE)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Pass' }))
    expect(screen.queryByRole('button', { name: 'Take it' })).toBeNull()
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await screen.findByText('tasks · was USR-001')
    expect(takes(opened)).toHaveLength(0)
    expect(opened.calls().filter((call) => call.startsWith('PUT '))).toHaveLength(1)
  })
})

// the severity line shows for "fail" and "note" alone, and a note offers "major" and "minor"

/** Return the names of the severity buttons drawn. */
const severityButtons = () => ['Blocker', 'Major', 'Minor'].filter((name) => screen.queryByRole('button', { name }))

describe('a severity for a fail or a note alone', () => {
  it('no result, or a pass, asks no severity', async () => {
    renderOpen(MINE)
    const pass = await screen.findByRole('button', { name: 'Pass' })
    expect(screen.queryByText('Severity')).toBeNull()
    await userEvent.setup().click(pass)
    expect(screen.queryByText('Severity')).toBeNull()
  })

  it('a fail offers three severities, a note two', async () => {
    renderOpen(MINE)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Fail' }))
    expect(severityButtons()).toEqual(['Blocker', 'Major', 'Minor'])
    await user.click(screen.getByRole('button', { name: 'Note' }))
    expect(severityButtons()).toEqual(['Major', 'Minor'])
  })

  it('a blocker picked on a fail is dropped by a note', async () => {
    renderOpen(MINE)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Fail' }))
    await user.click(screen.getByRole('button', { name: 'Blocker' }))
    await user.click(screen.getByRole('button', { name: 'Note' }))
    const pressed = () => severityButtons().filter((name) => screen.getByRole('button', { name }).getAttribute('aria-pressed') === 'true')
    expect(pressed()).toEqual([])
    // back on "fail", the blocker is not picked again: the note emptied it, not only hid it
    await user.click(screen.getByRole('button', { name: 'Fail' }))
    expect(pressed()).toEqual([])
  })

  it('a pass sends no severity', async () => {
    const opened = renderOpen(MINE)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Fail' }))
    await user.click(screen.getByRole('button', { name: 'Major' }))
    await user.click(screen.getByRole('button', { name: 'Pass' }))
    await user.click(screen.getByRole('button', { name: /Save and exit/ }))
    await screen.findByText('tasks · was USR-001')
    expect(sentSave(opened)!.body.severity).toBeNull()
  })

  // the reset on a pick empties a severity too; this old row is saved with no pick, so the save's rule is alone
  it('an old pass that carries a severity is saved again with none', async () => {
    const opened = renderOpen({ ...MINE, current_result: result({ result: 'pass', severity: 'major' }) })
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: /Save and exit/ }))
    await screen.findByText('tasks · was USR-001')
    expect(sentSave(opened)!.body).toMatchObject({ result: 'pass', severity: null })
  })

  // the UI once offered "blocker" on a note: such a row, saved again, asks its severity anew and never sends it
  it('an old note with a blocker asks its severity again', async () => {
    const opened = renderOpen({ ...MINE, current_result: result({ result: 'note', severity: 'blocker', note: 'x' }) })
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Enhancement' }))
    const save = () => screen.getByRole('button', { name: /Save and exit/ }) as HTMLButtonElement
    expect(save().disabled).toBe(true)
    await user.click(screen.getByRole('button', { name: 'Major' }))
    await user.click(save())
    await screen.findByText('tasks · was USR-001')
    expect(sentSave(opened)!.body.severity).toBe('major')
  })

  it("a step's note offers two severities", async () => {
    renderOpen(FIVE_STEPS)
    const user = userEvent.setup()
    const one = await screen.findByRole('region', { name: 'Step 1' })
    await user.click(within(one).getByRole('button', { name: /Step 1/ }))
    await user.click(within(one).getByRole('button', { name: 'Note' }))
    const group = within(one).getByRole('group', { name: 'The severity of the ticket step 1 opens' })
    expect(within(group).getAllByRole('button').map((b) => b.textContent)).toEqual(['Major', 'Minor'])
  })
})

// ── the strip is one line of the open check's branch with a search ──

/** Return where the head's move of this name leads, or null when it is off or read on the click. */
const moveTo = (name: 'Previous' | 'Next') => screen.queryAllByRole('link', { name }).at(-1)?.getAttribute('href') ?? null

/** Return the strip's search field. */
const searchField = () => screen.getByRole('searchbox', { name: 'Search the checks' }) as HTMLInputElement

/** Return the strip's line. */
const stripLine = () => document.querySelector('.check-strip-line') as HTMLElement

/** Return the middles of the strip's frames of moves: the check pair's place alone, the branch's « and » having none. */
const pairs = () => [...document.querySelectorAll('.open-strip .strip-pair > span:not(.hint-anchor)')].map((span) => span.textContent)

/** Return the strip's move of this name: a link, or a button read on the click or off. */
const stripMove = (name: string) => {
  const strip = within(document.querySelector('.open-strip') as HTMLElement)
  return strip.queryByRole('link', { name }) ?? strip.getByRole('button', { name })
}

/** Hover an element and return the tool's tooltip over it, then leave it. */
async function hintOf(user: ReturnType<typeof userEvent.setup>, el: HTMLElement): Promise<string> {
  const anchor = el.closest('.hint-anchor') as HTMLElement
  await user.hover(anchor)
  const text = (await screen.findByRole('tooltip', { hidden: true })).textContent ?? ''
  await user.unhover(anchor)
  return text
}

/** Give every element these sizes and this scroll, as a browser lays the line out; restored after each test. */
function layOut(sizes: { clientWidth: number; scrollWidth: number }, scrollLeft: () => number) {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(sizes.clientWidth)
  vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockReturnValue(sizes.scrollWidth)
  vi.spyOn(HTMLElement.prototype, 'scrollLeft', 'get').mockImplementation(scrollLeft)
}

/** A window of a branch of `total` checks, BIG-001 on, from the offset. */
const bigWindow = (offset: number, count: number, total: number): TilePage => ({
  node_id: 2, total, offset, before: null, tiles: Array.from({ length: count }, (_, i) => tile(`BIG-${String(offset + i + 1).padStart(3, '0')}`)),
})

describe("the open check's strip", () => {
  afterEach(() => { vi.restoreAllMocks() })

  it("holds the check's branch from the page's one answer, its moves before it", async () => {
    // Mutation: make the line read its branch as it opens though the answer holds it; this goes red. And draw a check
    // the round does not hold (USR-003); this goes red too.
    const opened = renderOpen({})
    await screen.findByRole('link', { name: /^USR-001 · / })
    expect(screen.getByRole('link', { name: /^USR-002 · / })).toBeTruthy()
    for (const code of ['USR-003', 'USR-004']) expect(screen.queryByRole('link', { name: new RegExp(`^${code} · `) })).toBeNull()
    expect([...stripLine().querySelectorAll('.check-strip-section > b')].map((b) => b.textContent)).toEqual(['المستخدمون'])
    expect([...stripLine().querySelectorAll('.check-strip-group > small')].map((s) => s.textContent)).toEqual(['مستخدمو المحطة'])
    expect(document.querySelector('.strip-chip')).toBeNull()
    expect(pairs()).toEqual(['1 of 3'])
    expect([...document.querySelectorAll('.open-strip .strip-moves :is(a, button)')].map((x) => x.getAttribute('aria-label')))
      .toEqual(["The round's sections", 'Previous branch', 'Previous', 'Next', 'Next branch'])
    expect(tileReads(opened)).toEqual([])
  })

  it('moves the switch without reading the check, the line reading its own window', async () => {
    // Mutation: key the check's load by the switch; this goes red.
    const opened = renderOpen({})
    const user = userEvent.setup()
    await screen.findByRole('link', { name: /^USR-002 · / })
    const reads = checkReads(opened).length
    await user.click(screen.getByRole('radio', { name: /^Mine/ }))
    await waitFor(() => expect(tileReads(opened)).toHaveLength(1))
    expect(await screen.findByRole('link', { name: /^USR-002 · / })).toBeTruthy()
    expect(checkReads(opened)).toHaveLength(reads)
    expect(tileReads(opened)).toEqual([{ scope: 'mine', offset: '0', limit: '100', at: 'USR-001' }])
    expect(readSaved('scope.demo')).toBe('mine')
  })

  // the line was emptied the moment the switch moved, and the strip shrank until the answer landed
  it('keeps the line drawn while the switch reads the new scope', async () => {
    // Mutation: empty the line's tiles on the switch; this goes red.
    const opened = renderOpen({})
    const user = userEvent.setup()
    await screen.findByRole('link', { name: /^USR-002 · / })
    let land: (answer: Response) => void = () => {}
    opened.fetch.mockImplementationOnce(() => new Promise<Response>((resolve) => { land = resolve }))
    await user.click(screen.getByRole('radio', { name: /^Mine/ }))
    await waitFor(() => expect(tileReads(opened)).toHaveLength(1))
    expect(screen.getByRole('link', { name: /^USR-002 · / })).toBeTruthy()
    land(new Response(JSON.stringify(tilesOf(2, 'mine', 0, 100, 'USR-001')), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    expect(await screen.findByRole('link', { name: /^USR-002 · / })).toBeTruthy()
  })

  // under Mine, a check the person does not hold moved along all its
  // branch's checks, so Mine led to checks that were not theirs
  it("under Mine, a check that is not yours stays open, and its moves lead to yours around it", async () => {
    // Mutation: leave the moves to the server's neighbours for a check the scope leaves out; this goes red.
    renderOpen({}, FROM_TASKS, 'USR-003')
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-003 · / })
    expect(within(document.querySelector('.strip-moves') as HTMLElement).getByText('3')).toBeTruthy()
    await user.click(screen.getByRole('radio', { name: /^Mine/ }))
    expect(await screen.findByText('not in Mine')).toBeTruthy()
    expect(screen.getByRole('heading', { name: /^USR-003 · / })).toBeTruthy()
    // USR-001 and USR-002 are the person's, before it; after it, none in its branch: the next is the next branch's
    expect(moveTo('Previous')).toBe('/p/demo/checks/USR-002')
    await user.click(stripMove('Next'))
    expect(await screen.findByRole('heading', { name: /^INV-001 · / })).toBeTruthy()
  })

  it("while the switch's answer is on its way, the strip speaks of the line it still draws", async () => {
    // Mutation: name the switch's new scope in "not in …", or move in it, before its line lands; this goes red.
    save('scope.demo', 'mine')
    const opened = renderOpen({}, FROM_TASKS, 'USR-003')
    const user = userEvent.setup()
    expect(await screen.findByText('not in Mine')).toBeTruthy()
    opened.fetch.mockImplementationOnce(() => new Promise<Response>(() => {}))
    await user.click(screen.getByRole('radio', { name: /^All/ }))
    await waitFor(() => expect(tileReads(opened)).toHaveLength(1))
    expect(screen.getByText('not in Mine')).toBeTruthy()
    expect(screen.queryByText('not in All')).toBeNull()
    // and its moves stay Mine's: past the branch, the next is Mine's next branch, not All's
    await user.click(stripMove('Next'))
    expect(await screen.findByRole('heading', { name: /^INV-001 · / })).toBeTruthy()
  })

  it('under All, a check the line does not hold keeps the position the server gives', async () => {
    // Mutation: drop "not under All" from where the check stands; this goes red ("not in All" for a check the line
    // leaves out, such as one no longer active).
    renderOpen({ strip_line: { node_id: 2, total: 3, offset: 0, before: 3, tiles: TILES[2] } }, FROM_TASKS, 'USR-009')
    await screen.findByRole('heading', { name: /^USR-009 · / })
    expect(screen.queryByText('not in All')).toBeNull()
    expect(document.querySelector('.strip-moves')!.textContent).toContain('0 of 3')
  })

  it('a write that takes the open check out of Mine reads again where it stands', async () => {
    // Mutation: drop the line's read of where the check stands after a reload; this goes red.
    save('scope.demo', 'mine')
    let given = false
    const opened = renderOpen(() => ({ prerequisites: [{ place: { id: 2, title: 'مستخدمو المحطة' }, own: true, reaches: 1,
      prerequisites: [{ id: 1, title: 'a card', location: null, reason: null, is_active: true, ticked: given }] }] }), FROM_TASKS, 'USR-002', {
      'GET /api/p/{slug}/nodes/{node_id}/tiles': ({ url }) => {
        const get = (key: string) => url.searchParams.get(key)
        // once given back, Mine holds USR-001 alone in the branch
        const page = tilesOf(2, 'mine', Number(get('offset') ?? 0), Number(get('limit') ?? 100), get('at'))
        if (!given) return page
        const kept = page.tiles.filter((tile) => tile.code !== 'USR-002')
        return { ...page, total: 1, tiles: kept, before: get('at') === 'USR-002' ? 1 : null }
      },
    })
    const box = await screen.findByRole('checkbox', { name: 'a card' })
    await waitFor(() => expect(document.querySelector('.strip-moves')!.textContent).toContain('2 of 2'))
    given = true
    await userEvent.setup().click(box)
    expect(await screen.findByText('not in Mine')).toBeTruthy()
    expect(moveTo('Previous')).toBe('/p/demo/checks/USR-001')
    expect(tileReads(opened).at(-1)).toEqual({ scope: 'mine', offset: '0', limit: '100', at: 'USR-002' })
  })

  it('the position counts the checks of the scope', async () => {
    // Mutation: draw the server's position whatever the scope; this goes red.
    save('scope.demo', 'mine')
    renderOpen({}, FROM_TASKS, 'USR-002')
    await screen.findByRole('heading', { name: /^USR-002 · / })
    // the server counts the branch's three; Mine holds two of them, and USR-002 is the second
    await waitFor(() => expect(document.querySelector('.strip-moves')!.textContent).toContain('2 of 2'))
  })

  it('the head and the pinned bar keep no previous or next', async () => {
    // Mutation 3: make `OpenActs` keep previous and next; this goes red.
    renderOpen({})
    await screen.findByRole('heading', { name: /^USR-001 · / })
    for (const box of ['.check-head', '.open-pin-bar']) {
      const place = within(document.querySelector(box) as HTMLElement)
      for (const name of ['Previous', 'Next']) {
        expect(place.queryByRole('link', { name })).toBeNull()
        expect(place.queryByRole('button', { name })).toBeNull()
      }
    }
    expect(stripMove('Previous')).toBeTruthy()
    expect(stripMove('Next')).toBeTruthy()
  })

  it('the next branch opens its first check, the way back kept', async () => {
    const opened = renderOpen({})
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-001 · / })
    await user.click(stripMove('Next branch'))
    expect(await screen.findByRole('heading', { name: /^USR-004 · / })).toBeTruthy()
    expect(tileReads(opened)).toEqual([{ scope: 'round', offset: '0', limit: '1' }])
    expect(screen.getByRole('button', { name: 'Back to My tasks' })).toBeTruthy()
  })

  it('the previous branch opens its first check, not its last', async () => {
    // Mutation 1: make the previous branch read its last check; this goes red.
    renderOpen({}, FROM_TASKS, 'INV-001')
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^INV-001 · / })
    await user.click(stripMove('Previous branch'))
    expect(await screen.findByRole('heading', { name: /^USR-004 · / })).toBeTruthy()
  })

  it('a move says where it leads', async () => {
    // Mutation 2: make the branches beside keep to the open check's section; this goes red.
    renderOpen({})
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-001 · / })
    expect(await hintOf(user, stripMove('Next'))).toBe('Next: USR-002 · the element of USR-002')
    expect(await hintOf(user, stripMove('Previous'))).toBe('No check before this one')
    expect(await hintOf(user, stripMove('Next branch'))).toBe('Next branch: مستخدمو المحطة › الطابعة (2)')
    cleanup()
    renderOpen({}, FROM_TASKS, 'INV-001')
    await screen.findByRole('heading', { name: /^INV-001 · / })
    expect(await hintOf(user, stripMove('Previous branch'))).toBe('Previous section: المستخدمون › مستخدمو المحطة › الطابعة (2)')
    expect(await hintOf(user, stripMove('Previous'))).toBe('Previous: the last check of المستخدمون › مستخدمو المحطة › الطابعة')
    expect((stripMove('Next branch') as HTMLButtonElement).disabled).toBe(true)
    expect(await hintOf(user, stripMove('Next branch'))).toBe('No branch after this one')
  })

  it("under Mine, a branch with none of yours keeps the line's height and names it", async () => {
    // Mutation 5: make the empty line drop the group's label; this goes red. And draw every tile of the branch under
    // Mine; red too.
    save('scope.demo', 'mine')
    renderOpen({}, FROM_TASKS, 'USR-004')
    const user = userEvent.setup()
    expect(await screen.findByText('None of yours in this branch.')).toBeTruthy()
    expect(screen.queryByRole('link', { name: /^USR-004 · / })).toBeNull()
    expect(stripLine().querySelector('.check-strip-row .check-strip-none')).toBeTruthy()
    expect([...stripLine().querySelectorAll('.check-strip-group > small')].map((s) => s.textContent)).toEqual(['مستخدمو المحطة › الطابعة'])
    expect(await hintOf(user, stripMove('Next branch'))).toBe('Next section: الفواتير (1)')
  })

  it("the next check at a branch's last check goes to the next branch's first", async () => {
    const opened = renderOpen({}, FROM_TASKS, 'USR-002')
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-002 · / })
    // USR-003 is out of the round: USR-002 is the last check of its branch the moves walk
    expect(moveTo('Next')).toBeNull()
    await user.click(stripMove('Next'))
    expect(await screen.findByRole('heading', { name: /^USR-004 · / })).toBeTruthy()
    expect(tileReads(opened)).toEqual([{ scope: 'round', offset: '0', limit: '1' }])
    // the stack stayed: the way back still leads to My tasks
    expect(screen.getByRole('button', { name: 'Back to My tasks' })).toBeTruthy()
  })

  // the review of 14b: under All the branch's read held the checks the round leaves out, and the move opened USR-003
  it("the previous check at a branch's first opens the last the round holds in the branch before", async () => {
    // Mutation: read the branch before under All, as the line does; this goes red.
    const opened = renderOpen({}, FROM_TASKS, 'USR-004')
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-004 · / })
    await user.click(stripMove('Previous'))
    expect(await screen.findByRole('heading', { name: /^USR-002 · / })).toBeTruthy()
    expect(tileReads(opened)).toEqual([{ scope: 'round', offset: '1', limit: '1' }])
  })

  it('the search takes its width while focused or holding text, and gives it back', async () => {
    // Mutation: drop the class that widens it; this goes red.
    renderOpen({}, FROM_TASKS, 'USR-001', { 'GET /api/p/{slug}/search': { checks: [], tickets: [] } })
    const user = userEvent.setup()
    const find = () => searchField().closest('.strip-find')!
    await screen.findByRole('heading', { name: /^USR-001 · / })
    expect(find().className).not.toContain('on')
    await user.click(searchField())
    expect(find().className).toContain('on')
    await user.type(searchField(), 'USR')
    await user.click(document.body)
    expect(find().className).toContain('on')
    await user.clear(searchField())
    await user.click(document.body)
    expect(find().className).not.toContain('on')
  })

  it("the map lists the round's sections and branches in the scope, and opens a place's first check", async () => {
    // Mutation: list every place, not those the scope keeps; this goes red. And open the place by the line's read
    // under All; red too (the read's scope).
    const opened = renderOpen({})
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-001 · / })
    await user.click(stripMove("The round's sections"))
    const menu = screen.getByRole('menu', { name: "The round's sections" })
    expect(within(menu).getAllByRole('menuitem').map((act) => act.textContent))
      .toEqual(['المستخدمون4', 'مستخدمو المحطة1/2', 'مستخدمو المحطة › الطابعة0/2', 'الفواتير1'])
    // the open check's branch is lit, each branch its bar
    expect(menu.querySelector('.here')?.textContent).toBe('مستخدمو المحطة1/2')
    expect(menu.querySelectorAll('.result-bar')).toHaveLength(2)
    await user.click(within(menu).getByRole('menuitem', { name: /^الفواتير/ }))
    expect(await screen.findByRole('heading', { name: /^INV-001 · / })).toBeTruthy()
    expect(tileReads(opened)).toEqual([{ scope: 'round', offset: '0', limit: '1' }])
    expect(screen.getByRole('button', { name: 'Back to My tasks' })).toBeTruthy()
    // under Mine, a section with none of the person's is not listed
    await user.click(screen.getByRole('radio', { name: /^Mine/ }))
    await user.click(stripMove("The round's sections"))
    expect(within(screen.getByRole('menu')).getAllByRole('menuitem').map((act) => act.textContent))
      .toEqual(['المستخدمون2', 'مستخدمو المحطة2 yours', 'الفواتير1'])
  })

  // past 12 places the map's list is long; a field over it narrows it as the person types
  it("the map's menu takes a search past 12 places, by a section's or a branch's name", async () => {
    // Mutation: draw the field at any length; this goes red. And keep a place the typed words leave out, or ask for
    // the words as one phrase, or step ↑ from the field to the place before the last; red too.
    const more: MapSection = { ...STRIP[1], id: 5, title: 'المخزون', rows: Array.from({ length: 10 }, (_, i) => ({
      ...STRIP[0].rows[0], id: 50 + i, title: `رف ${i + 1}`, depth: 1, own: false })) }
    renderOpen({ strip: [...STRIP, more] })
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-001 · / })
    await user.click(stripMove("The round's sections"))
    const field = within(screen.getByRole('menu')).getByRole('searchbox', { name: 'Find a section or branch' })
    const shown = () => within(screen.getByRole('menu')).getAllByRole('menuitem').map((act) => act.textContent!.replace(/\d+\/\d+|\d+ yours|\d+$/, ''))
    await user.type(field, 'الطابعة')
    expect(shown()).toEqual(['المستخدمون', 'مستخدمو المحطة › الطابعة'])
    // each word anywhere in the place's whole path, in any order: the section's name and the branch's
    await user.clear(field)
    await user.type(field, 'طابعة  المستخدم')
    expect(shown()).toEqual(['المستخدمون', 'مستخدمو المحطة › الطابعة'])
    await user.clear(field)
    await user.type(field, 'المخزون')
    expect(shown()).toHaveLength(11)
    await user.clear(field)
    await user.type(field, 'لا شيء هنا')
    expect(within(screen.getByRole('menu')).getByText('No section or branch matches')).toBeTruthy()
    // the arrows walk from the field into the list, either way: ↑ to its last place, ↓ to its first
    await user.clear(field)
    const acts = () => within(screen.getByRole('menu')).getAllByRole('menuitem')
    await user.keyboard('{ArrowUp}')
    expect(document.activeElement).toBe(acts().at(-1))
    field.focus()
    await user.keyboard('{ArrowDown}')
    expect(document.activeElement).toBe(acts()[0])
    // a round of 3 places takes none
    cleanup()
    renderOpen({})
    await screen.findByRole('heading', { name: /^USR-001 · / })
    await userEvent.setup().click(stripMove("The round's sections"))
    expect(within(screen.getByRole('menu')).queryByRole('searchbox')).toBeNull()
  })

  // on a long round the map's menu closed as it opened, its own scroll taken for the page's
  it("the map's menu stays open while its list scrolls, and closes once the page scrolls", async () => {
    // Mutation: close the tool's menu on any scroll; this goes red.
    renderOpen({})
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: /^USR-001 · / })
    await user.click(stripMove("The round's sections"))
    const menu = screen.getByRole('menu', { name: "The round's sections" })
    await act(async () => { menu.dispatchEvent(new Event('scroll')) })
    expect(screen.getByRole('menu')).toBeTruthy()
    act(() => { document.dispatchEvent(new Event('scroll')) })
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
  })

  it('the switch shows its icon and count, its name on hover', async () => {
    // Mutation 4: make `ScopeButtons` ignore `compact`; this goes red.
    renderOpen({})
    const user = userEvent.setup()
    const mine = await screen.findByRole('radio', { name: 'Mine 3' })
    expect(mine.textContent).not.toContain('Mine')
    expect(await hintOf(user, mine)).toBe('Mine · The checks in your queue')
  })

  it('moves from a check the round leaves out to the check before it in its branch', async () => {
    renderOpen({}, FROM_TASKS, 'USR-003')
    await screen.findByRole('heading', { name: /^USR-003 · / })
    expect(moveTo('Previous')).toBe('/p/demo/checks/USR-002')
  })

  it("the search lists the server's hits and opens one, the way back kept", async () => {
    // Mutation: make the search narrow the line instead of asking the server; this goes red.
    const hit = { code: 'INV-001', element: 'the element of INV-001', first_action: 'open', crumbs: [{ id: 4, title: 'الفواتير' }] }
    const opened = renderOpen({}, FROM_TASKS, 'USR-001', { 'GET /api/p/{slug}/search': { checks: [hit], tickets: [] } })
    const user = userEvent.setup()
    await user.type(await screen.findByRole('searchbox', { name: 'Search the checks' }), 'INV')
    const list = await screen.findByRole('listbox', { name: 'Search the checks' })
    expect(within(list).getAllByRole('option').map((option) => option.textContent)).toEqual(['INV-001the element of INV-001الفواتير'])
    expect(opened.calls().filter((call) => call.includes('/search?q=INV'))).toHaveLength(1)
    await user.click(within(list).getByRole('option'))
    expect(await screen.findByRole('heading', { name: /^INV-001 · / })).toBeTruthy()
    expect(screen.queryByRole('listbox')).toBeNull()
    expect(screen.getByRole('button', { name: 'Back to My tasks' })).toBeTruthy()
  })

  it('keeps the search while the person moves, and drops it once the check closes', async () => {
    renderOpen({}, FROM_TASKS, 'USR-001', { 'GET /api/p/{slug}/search': { checks: [], tickets: [] } })
    const user = userEvent.setup()
    await user.type(await screen.findByRole('searchbox', { name: 'Search the checks' }), 'USR')
    await user.keyboard('{Escape}')
    await user.click(screen.getAllByRole('link', { name: 'Next' }).at(-1)!)
    expect(await screen.findByRole('heading', { name: /^USR-002 · / })).toBeTruthy()
    expect(searchField().value).toBe('USR')
    cleanup()
    renderOpen({})
    expect((await screen.findByRole('searchbox', { name: 'Search the checks' }) as HTMLInputElement).value).toBe('')
  })

  it("opens with the page's one answer on a wide line, and reads past an end once the person scrolls", async () => {
    // Mutation: make the line read on any scroll, armed or not; this goes red.
    layOut({ clientWidth: 4000, scrollWidth: 4100 }, () => 0)
    const opened = renderOpen({ strip_line: bigWindow(100, 100, 500) })
    await screen.findByRole('link', { name: /^BIG-101 · / })
    stripLine().dispatchEvent(new Event('scroll'))
    expect(tileReads(opened)).toEqual([])
    stripLine().dispatchEvent(new WheelEvent('wheel', { deltaX: 10, bubbles: true, cancelable: true }))
    stripLine().dispatchEvent(new Event('scroll'))
    await waitFor(() => expect(tileReads(opened)).toContainEqual({ scope: 'all', offset: '200', limit: '100' }))
    expect(tileReads(opened).filter((read) => read.offset === '200')).toHaveLength(1)
  })

  it("reads nothing past an end that is the branch's own", async () => {
    // Mutation: make the line read past the branch's own end; this goes red.
    layOut({ clientWidth: 4000, scrollWidth: 4100 }, () => 0)
    const opened = renderOpen({ strip_line: bigWindow(0, 100, 100) })
    await screen.findByRole('link', { name: /^BIG-001 · / })
    stripLine().dispatchEvent(new WheelEvent('wheel', { deltaX: 10, bubbles: true, cancelable: true }))
    stripLine().dispatchEvent(new Event('scroll'))
    await new Promise((settle) => setTimeout(settle, 50))
    expect(tileReads(opened)).toEqual([])
  })

  it('reads the window before as the person scrolls to the start, the tiles in view staying where they were', async () => {
    // Mutation: make the line read nothing before its tiles; this goes red. And shift the line by every read that
    // lands while a read before is on its way (the window after, landing first, moved the tiles in view); red too.
    let left = 0
    // a tile stands 10px after the one before it on the line, less the line's scroll
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      const at = [...document.querySelectorAll('.check-strip-line .tile')].indexOf(this)
      return { left: at < 0 ? 0 : at * 10 - left, width: 10 } as DOMRect
    })
    const opened = renderOpen({ strip_line: bigWindow(100, 100, 250) }, FROM_TASKS, 'USR-001', {
      'GET /api/p/{slug}/nodes/{node_id}/tiles': ({ url }) => {
        const offset = Number(url.searchParams.get('offset'))
        return bigWindow(offset, Math.min(Number(url.searchParams.get('limit')), 250 - offset), 250)
      },
    })
    let open = () => {}
    const gate = new Promise<void>((settle) => { open = settle })
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
      if (url.includes('/tiles') && url.includes('offset=0')) await gate  // the window before lands last
      return opened.fetch(url, init)
    })
    await screen.findByRole('link', { name: /^BIG-101 · / })
    // the line 900px wide, its tiles 10px each
    Object.defineProperties(stripLine(), {
      clientWidth: { value: 900 },
      scrollWidth: { get: () => stripLine().querySelectorAll('.tile').length * 10 },
      scrollLeft: { get: () => left, set: (value: number) => { left = value } },
    })
    stripLine().dispatchEvent(new WheelEvent('wheel', { deltaX: 10, bubbles: true, cancelable: true }))
    stripLine().dispatchEvent(new Event('scroll'))
    // the line is short: both its ends are near, and both windows are read
    expect(await screen.findByRole('link', { name: /^BIG-250 · / })).toBeTruthy()
    expect(left).toBe(0)
    open()
    expect(await screen.findByRole('link', { name: /^BIG-001 · / })).toBeTruthy()
    expect(tileReads(opened)).toEqual([{ scope: 'all', offset: '200', limit: '100' }, { scope: 'all', offset: '0', limit: '100' }])
    // BIG-101 stood at the line's start; 100 tiles came before it, and the line moved by their width
    expect(left).toBe(1000)
  })

  // the review of 2026-11-02: no test failed when a write that reloads the check stopped reloading the line
  it("a write that reloads the check reloads the line's tiles", async () => {
    // Mutation: drop the line's useReload; this goes red.
    let ticked = false
    const opened = renderOpen(() => ({ prerequisites: [{ place: { id: 2, title: 'مستخدمو المحطة' }, own: true, reaches: 1,
      prerequisites: [{ id: 1, title: 'a card', location: null, reason: null, is_active: true, ticked }] }] }), FROM_TASKS, 'USR-001', {
      'GET /api/p/{slug}/nodes/{node_id}/tiles': () => ({ node_id: 2, total: 3, offset: 0, before: null,
        tiles: [tile('USR-001', { result: 'fail' }), tile('USR-002', { result: 'pass' }), tile('USR-003', { in_round: false, mine: false })] }),
    })
    const box = await screen.findByRole('checkbox', { name: 'a card' })
    expect(screen.getByRole('link', { name: /^USR-002 · / }).className).toContain('none')
    ticked = true
    await userEvent.setup().click(box)
    await waitFor(() => expect(screen.getByRole('link', { name: /^USR-002 · / }).className).not.toContain('none'))
    expect(tileReads(opened)).toEqual([{ scope: 'all', offset: '0', limit: '3' }])
  })

  // the line hides its scrollbar so its tiles stand on one edge with the switch and the search
  it('scrolls the line sideways by the wheel while it overflows', async () => {
    renderOpen({})
    await screen.findByRole('link', { name: /^USR-001 · / })
    const line = stripLine()
    Object.defineProperties(line, { scrollWidth: { value: 900 }, clientWidth: { value: 300 } })
    const wheel = new WheelEvent('wheel', { deltaY: 120, bubbles: true, cancelable: true })
    line.dispatchEvent(wheel)
    expect(line.scrollLeft).toBe(120)
    expect(wheel.defaultPrevented).toBe(true)
  })

  it('with no round in view the strip holds the check pair alone', async () => {
    // Mutation 6: make `RoundStrip` draw nothing with no sections; this goes red.
    renderOpen({ strip: [], strip_line: null }, FROM_TASKS, 'USR-003')
    await screen.findByRole('heading', { name: /^USR-003 · / })
    expect(screen.queryByRole('radio', { name: /^Mine/ })).toBeNull()
    expect(screen.queryByRole('searchbox')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Next branch' })).toBeNull()
    expect(stripMove('Previous').getAttribute('href')).toBe('/p/demo/checks/USR-002')
    expect(stripMove('Next').getAttribute('href')).toBe('/p/demo/checks/USR-004')
  })
})

// the history carried every round of the project, oldest first; it carries the newest 10, newest
// first, and "More rounds" reads the next ones under them
describe('the history across rounds', () => {
  const row = (n: number) => ({ round_id: n, round_number: n, round_status: 'closed', result: null })

  it('the newest round is first, and "More rounds" adds the older ones under it, then hides', async () => {
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', { check: <CheckPage /> }, {
      'GET /api/p/{slug}/checks/{code}': { ...checkDetail, history: Array.from({ length: 10 }, (_, i) => row(12 - i)), history_total: 12 },
      'GET /api/p/{slug}/checks/{code}/history': { rows: [row(2), row(1)], total: 12, offset: 10 },
    })
    const card = (await screen.findByRole('heading', { name: 'This check across rounds' })).closest('.card') as HTMLElement
    const numbers = () => within(card).getAllByRole('row').slice(1).map((r) => r.querySelector('td')?.textContent)
    expect(numbers()).toEqual(['12', '11', '10', '9', '8', '7', '6', '5', '4', '3'])
    await user.click(within(card).getByRole('button', { name: 'More rounds' }))
    await waitFor(() => expect(numbers().slice(-2)).toEqual(['2', '1']))
    expect(opened.calls()).toContain('GET /api/p/demo/checks/USR-001/history?offset=10')
    expect(within(card).queryByRole('button', { name: 'More rounds' })).toBeNull()
  })

  // a write that reloads the check folded the rounds "More rounds" had read, as the releases
  // page does not; both read them again as far as they had come (`useMoreRounds`)
  it('a write that reloads the check keeps the rounds "More rounds" read', async () => {
    // Mutation: drop the hook's useReload, or start the card again on every fresh page; this goes red.
    const user = userEvent.setup()
    const opened = openAt('/p/demo/checks/USR-001', { check: <CheckPage /> }, {
      'GET /api/p/{slug}/checks/{code}': { ...checkDetail, history: Array.from({ length: 10 }, (_, i) => row(12 - i)), history_total: 12 },
      'GET /api/p/{slug}/checks/{code}/history': { rows: [row(2), row(1)], total: 12, offset: 10 },
    })
    const card = (await screen.findByRole('heading', { name: 'This check across rounds' })).closest('.card') as HTMLElement
    const rows = () => within(card).getAllByRole('row').length - 1
    const historyReads = () => opened.calls().filter((call) => call.includes('/history?')).length
    await user.click(within(card).getByRole('button', { name: 'More rounds' }))
    await waitFor(() => expect(rows()).toBe(12))
    await act(() => markStale('PUT /api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}'))
    await waitFor(() => expect(historyReads()).toBe(2))
    expect(rows()).toBe(12)
  })
})
