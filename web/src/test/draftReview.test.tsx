/** The review page of a batch of drafts (docs/design-system.md § 9.5), through its real route and the server's answers. */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { AppRoutes } from '../components/AppRoutes'
import { ar } from '../i18n/ar'
import { en } from '../i18n/en'
import { LanguageProvider } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { SessionProvider } from '../lib/SessionContext'
import { save } from '../lib/storage'
import type { DraftOut, DraftReview } from '../lib/types'
import { boot, checkDetail, member, refusal, stubFetch } from './fixtures'
import { ANSWERS } from './pageAnswers'

beforeEach(() => {
  // the stand-in lays nothing out, and has no scrolling into view
  Element.prototype.scrollIntoView = vi.fn()
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

const READ = '/api/p/demo/drafts/1'

/** A check type's lookup. */
const type = (code: string, label_en: string) => ({ ...boot.lookups.check_types[0], code, label_en })

/** The project's frame, with the types the page names. */
const frame = { ...boot, lookups: { ...boot.lookups, check_types: [type('display', 'Display'), type('input', 'Input')] } }

/** A waiting draft, numbered. */
const draft = (id: number, over: Partial<DraftOut> = {}): DraftOut => ({
  id, element: `Draft ${id}`, check_type: 'input', check_kind: 'field', steps: [{ action: `Do ${id}`, expected: `See ${id}` }],
  languages: 'none', product_language_ids: [], related_ticket_code: null, ...over,
})

/** The review's answer around these drafts. */
const review = (drafts: DraftOut[], over: Partial<DraftReview> = {}): DraftReview => ({
  batch: { id: 1, place: 'Users', path: ['Settings', 'Users'], node_id: 7, project_name: 'Demo', agent_name: 'Claude', written_at: '2026-11-08T10:40:00+00:00', left: drafts.length },
  drafts, checks: [], next_code: 'SET-057', rounds: [], next_batch: null, ...over,
})

/** Open the page with a server that deletes what is answered and refuses the read once the batch is empty, as the real one does. */
function openPage(start: DraftReview, routes: Parameters<typeof stubFetch>[0] = {}, lang: 'en' | 'ar' = 'en') {
  let waiting = start.drafts
  let checks = start.checks
  const answered = (ids: number[]) => { waiting = waiting.filter((d) => !ids.includes(d.id)) }
  const fetch = stubFetch({
    ...ANSWERS, 'GET /api/me': { ...member, lang }, 'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame,
    'GET /api/p/{slug}/drafts/{batch_id}': () => (waiting.length
      ? { ...start, drafts: waiting, checks, batch: { ...start.batch, left: waiting.length } }
      : refusal(404, 'DRAFT_NOT_FOUND', 'This draft is not waiting for you.')),
    'POST /api/p/{slug}/drafts/accept': ({ body }) => {
      const { ids } = body as { ids: number[] }
      checks = [...checks, ...waiting.filter((d) => ids.includes(d.id)).map((d) => ({ code: `SET-${d.id}`, check_type: d.check_type, element: d.element }))]
      answered(ids)
      return { checks: ids.map((id) => ({ code: `SET-${id}`, node_id: 7, check_kind: 'field', current_version: 1, is_active: true })), joined: [{ round: 4, checks: ids.length }] }
    },
    'POST /api/p/{slug}/drafts/{draft_id}/accept': ({ url }) => {
      const id = Number(url.pathname.split('/').at(-2))
      answered([id])
      return { checks: [{ code: `SET-${id}`, node_id: 7, check_kind: 'field', current_version: 1, is_active: true }], joined: [] }
    },
    'POST /api/p/{slug}/drafts/reject': ({ body }) => { answered((body as { ids: number[] }).ids) },
    ...routes,
  } as Parameters<typeof stubFetch>[0])
  render(<LanguageProvider><MemoryRouter initialEntries={[pathOf('draftReview', { slug: 'demo', batch: '1' })]}>
    <SessionProvider><AppRoutes /></SessionProvider>
  </MemoryRouter></LanguageProvider>)
  return fetch
}

/** Return how many times the path was called with the method. */
const calls = (fetch: ReturnType<typeof stubFetch>, method: string, path: string) =>
  fetch.mock.calls.filter(([url, init]) => (init?.method ?? 'GET') === method && new URL(url, 'http://x').pathname === path)

/** The title of the card beside. */
const cardTitle = () => screen.getByRole('heading', { level: 2 }).textContent

const many = Array.from({ length: 30 }, (_, i) => draft(i + 1))

/** The list of drafts. */
const draftsList = () => document.querySelector('[data-list="drafts"]') as HTMLElement

it.each(['en', 'ar'] as const)('names the waiting place in %s', async (lang) => {
  save('lang', lang)
  openPage(review(many), {}, lang)
  const words = (lang === 'en' ? en : ar)['drafts.title'].replace('{place}', 'Users')
  expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe(words)
})

it('shows the refusal when the batch no longer waits', async () => {
  openPage(review([]))
  expect(await screen.findByText('This draft is not waiting for you.')).toBeTruthy()
})

it('sends its one read on load and draws all 30 drafts', async () => {
  const fetch = openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  expect(draftsList().querySelectorAll('.lc-line')).toHaveLength(30)
  expect(calls(fetch, 'GET', READ)).toHaveLength(1)
  expect(calls(fetch, 'GET', '/api/p/demo/library')).toHaveLength(0)
  expect(fetch.mock.calls.filter(([url]) => /\/checks\//.test(url))).toHaveLength(0)
})

it('keeps the list where it is when the 15th draft is chosen', async () => {
  const user = userEvent.setup()
  openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  const list = draftsList()
  list.scrollTop = 300
  await user.click(screen.getByRole('button', { name: 'Draft 15' }))
  expect(cardTitle()).toBe('Draft 15')
  expect(draftsList()).toBe(list)
  expect(list.scrollTop).toBe(300)
})

it('moves the chosen draft with the arrows, but not while a field has the focus', async () => {
  const user = userEvent.setup()
  openPage(review(many, { checks: [{ code: 'SET-001', check_type: 'input', element: 'Old' }] }))
  await screen.findByRole('heading', { level: 1 })
  expect(cardTitle()).toBe('Draft 1')
  await user.keyboard('{ArrowDown}')
  expect(cardTitle()).toBe('Draft 2')
  await user.keyboard('{ArrowUp}')
  expect(cardTitle()).toBe('Draft 1')
  await user.click(screen.getByRole('button', { name: 'Open' }))
  await user.click(screen.getByRole('textbox', { name: 'Search the checks of Users' }))
  await user.keyboard('{ArrowDown}')
  expect(cardTitle()).toBe('Draft 1')
})

it('accept sends the id, toasts what joined, chooses the next draft and reports the code', async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Draft 15' }))
  await user.click(screen.getByRole('button', { name: 'Accept' }))
  await waitFor(() => expect(cardTitle()).toBe('Draft 16'))
  const [, init] = calls(fetch, 'POST', '/api/p/demo/drafts/accept')[0]
  expect(JSON.parse(init!.body as string)).toEqual({ ids: [15] })
  expect(await screen.findByText('1 accepted, 1 joined round 4')).toBeTruthy()
  const report = document.querySelector('.dr-report') as HTMLElement
  expect(within(report).getByText('SET-15')).toBeTruthy()
  expect(within(report).getByText('Joined round 4: 1')).toBeTruthy()
})

it('chooses the one before when the last draft of the list is answered', async () => {
  const user = userEvent.setup()
  openPage(review([draft(1), draft(2), draft(3)]))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Draft 3' }))
  await user.click(screen.getByRole('button', { name: 'Reject' }))
  await waitFor(() => expect(cardTitle()).toBe('Draft 2'))
})

it('edit, change the element, Save and accept sends the edited text at its place', async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  const title = screen.getByRole('textbox', { name: 'Element' })
  await user.clear(title)
  await user.type(title, 'A better title')
  await user.click(screen.getByRole('button', { name: 'Save and accept' }))
  await waitFor(() => expect(cardTitle()).toBe('Draft 2'))
  const [, init] = calls(fetch, 'POST', '/api/p/demo/drafts/1/accept')[0]
  expect(JSON.parse(init!.body as string)).toMatchObject({ node_id: 7, element: 'A better title', check_type: 'input', steps: [{ action: 'Do 1', expected: 'See 1' }] })
  expect(within(document.querySelector('.dr-report') as HTMLElement).getByText('Edited then accepted')).toBeTruthy()
  expect(await screen.findByText('1 accepted, none joined a round')).toBeTruthy()
})

it('edit, empty the element, Save and accept marks it and accepts nothing', async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  const title = screen.getByRole('textbox', { name: 'Element' })
  await user.clear(title)
  await user.click(screen.getByRole('button', { name: 'Save and accept' }))
  expect(document.querySelector('.lc-read .field-error')?.textContent).toBe('Write the element.')
  expect(document.activeElement).toBe(title)
  expect(calls(fetch, 'POST', '/api/p/demo/drafts/1/accept')).toEqual([])
})

it("reads the places by opening the edit, once, the draft's own first and a disabled one left out", async () => {
  const user = userEvent.setup()
  const node = (id: number, title: string, parent_id: number | null, is_active = true) =>
    ({ id, title, parent_id, is_active, depth: parent_id ? 1 : 0, checks: 0, code_prefix: null, description: null, prerequisites: 0 })
  const fetch = openPage(review(many), {
    'GET /api/p/{slug}/library': { nodes: [node(5, 'Orders', null), node(6, 'Old', null, false), node(8, 'Under old', 6), node(9, 'Cart', 5)], place: null, checks: [], coverage: {}, check: null, next_code: null, panel: null, drafts: [], root_prerequisites: 0 },
  } as Parameters<typeof stubFetch>[0])
  await screen.findByRole('heading', { level: 1 })
  expect(calls(fetch, 'GET', '/api/p/demo/library')).toHaveLength(0)
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  await waitFor(() => expect(calls(fetch, 'GET', '/api/p/demo/library')).toHaveLength(1))
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  expect(calls(fetch, 'GET', '/api/p/demo/library')).toHaveLength(1)
  await user.click(await screen.findByRole('button', { name: /Settings › Users.*Place/ }))
  const names = (await screen.findAllByRole('option')).map((o) => o.textContent)
  expect(names).toEqual(['Settings › Users', 'Orders', 'Orders › Cart'])
})

it('rejecting 3 picked drafts sends them in the list order and strikes 3 lines', async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  for (const n of [5, 2, 9]) await user.click(screen.getByRole('checkbox', { name: `Pick: Draft ${n}` }))
  await user.click(screen.getByRole('button', { name: 'Reject 3' }))
  expect(await screen.findByText('3 rejected and deleted')).toBeTruthy()
  const [, init] = calls(fetch, 'POST', '/api/p/demo/drafts/reject')[0]
  expect(JSON.parse(init!.body as string)).toEqual({ ids: [2, 5, 9] })
  await waitFor(() => expect(document.querySelectorAll('.dr-report .gone')).toHaveLength(3))
})

it('tells a refused answer in a toast and keeps the draft', async () => {
  const user = userEvent.setup()
  openPage(review(many), { 'POST /api/p/{slug}/drafts/accept': refusal(409, 'DRAFT_PLACE_OUT_OF_USE', 'This place is out of use.') } as Parameters<typeof stubFetch>[0])
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Accept' }))
  expect(await screen.findByText('This place is out of use.')).toBeTruthy()
  expect(cardTitle()).toBe('Draft 1')
  expect(document.querySelector('.dr-report .lc-line')).toBeNull()
})

const NEXT = { batch_id: 2, slug: 'shop', place: 'Customers', project_name: 'Shop', agent_name: 'Claude', node_id: 3, drafts: 2, written_at: '2026-11-08T10:40:00+00:00' }

it('the last draft done: Batch done and the next batch links to its project', async () => {
  const user = userEvent.setup()
  openPage(review([draft(1)], { next_batch: NEXT }))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Accept' }))
  expect(await screen.findByRole('heading', { name: 'Batch done' })).toBeTruthy()
  expect(screen.queryByText('This draft is not waiting for you.')).toBeNull()
  expect(screen.getByRole('link', { name: /Customers/ }).getAttribute('href')).toBe(pathOf('draftReview', { slug: 'shop', batch: '2' }))
})

it('the last draft done with no next batch leads to My tasks', async () => {
  const user = userEvent.setup()
  openPage(review([draft(1)]))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Reject' }))
  expect(await screen.findByRole('link', { name: 'To My tasks' })).toBeTruthy()
  expect(screen.getByText('0 accepted, 1 rejected')).toBeTruthy()
})

const OLD = [
  { code: 'SET-001', check_type: 'display', element: 'Shown' },
  { code: 'SET-002', check_type: 'input', element: 'Typed' },
  { code: 'SET-003', check_type: 'input', element: 'Typed again' },
]

/** The checks' card. */
const checksCard = () => screen.getByText('Checks of Users').closest('section') as HTMLElement

it("folds the checks' card, and its head counts the chosen draft's type", async () => {
  openPage(review(many, { checks: OLD }))
  await screen.findByRole('heading', { level: 1 })
  expect(within(checksCard()).getByText('3 · 2 of type Input')).toBeTruthy()
  expect(within(checksCard()).queryByText('SET-001')).toBeNull()
})

it('open, the checks list the chosen type first, and the search and a type filter with no request', async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many, { checks: OLD }))
  await screen.findByRole('heading', { level: 1 })
  await user.click(within(checksCard()).getByRole('button', { name: 'Open' }))
  const codes = () => [...checksCard().querySelectorAll('.lc-line .code')].map((c) => c.textContent)
  expect(within(checksCard()).getByText('Of type Input, like the chosen draft')).toBeTruthy()
  expect(codes()).toEqual(['SET-002', 'SET-003', 'SET-001'])
  const before = fetch.mock.calls.length
  await user.type(within(checksCard()).getByRole('textbox', { name: 'Search the checks of Users' }), 'again')
  expect(codes()).toEqual(['SET-003'])
  await user.clear(within(checksCard()).getByRole('textbox', { name: 'Search the checks of Users' }))
  await user.click(within(within(checksCard()).getByRole('group')).getByRole('button', { name: /Display/ }))
  expect(codes()).toEqual(['SET-001'])
  expect(fetch.mock.calls.length).toBe(before)
})

it('opening an existing check reads it once and offers the way back to the draft', async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many, { checks: OLD }))
  await screen.findByRole('heading', { level: 1 })
  await user.click(within(checksCard()).getByRole('button', { name: 'Open' }))
  await user.click(within(checksCard()).getByText('SET-002'))
  await user.click(await screen.findByRole('button', { name: 'Back to the draft' }))
  expect(cardTitle()).toBe('Draft 1')
  expect(calls(fetch, 'GET', '/api/p/demo/checks/SET-002')).toHaveLength(1)
})

const round = (over: object) => ({ id: 1, number: 4, scope: 'tree', chosen: 0, joins: true, holder_name: null, held_by_me: false, ...over })

it.each([
  ['the whole tree held by another', [round({ holder_name: 'Omar' })], 'When accepted they join round 4, whose scope is the whole tree. Omar holds Users there and is told.'],
  ['nodes held by me', [round({ scope: 'nodes', chosen: 3, held_by_me: true })], 'When accepted they join round 4, whose scope is 3 sections and branches. You hold Users there.'],
  ['no holder', [round({})], 'When accepted they join round 4, whose scope is the whole tree. No one holds Users there yet.'],
  ['hand-picked only', [round({ number: 1, scope: 'list', joins: false })], 'They join no round when accepted: running round 1 has hand-picked checks.'],
] as const)('words the round line: %s', async (_, rounds, words) => {
  openPage(review(many, { rounds: rounds as unknown as DraftReview['rounds'] }))
  await screen.findByRole('heading', { level: 1 })
  expect(document.querySelector('.dr-impact')?.textContent).toBe(words)
})

it('draws no round line with no running round', async () => {
  openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  expect(document.querySelector('.dr-impact')).toBeNull()
})

it("says on the card which rounds it joins, by their numbers", async () => {
  openPage(review(many, { rounds: [round({}), round({ id: 2, number: 5 })] as unknown as DraftReview['rounds'] }))
  await screen.findByRole('heading', { level: 1 })
  expect(document.querySelector('.lc-facts')?.textContent).toContain('joins round 4, 5 when accepted')
})

it('opens the next batch with an empty report', async () => {
  const user = userEvent.setup()
  openPage(review([draft(1), draft(2)], { next_batch: NEXT }))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Accept' }))
  await waitFor(() => expect(document.querySelectorAll('.dr-report .lc-line')).toHaveLength(1))
  await user.click(screen.getByRole('link', { name: /Customers/ }))
  await waitFor(() => expect(document.querySelectorAll('.dr-report .lc-line')).toHaveLength(0))
})

it('keeps an edit open, with its text, when other drafts are answered', async () => {
  const user = userEvent.setup()
  openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  await user.type(screen.getByRole('textbox', { name: 'Element' }), ' typed')
  await user.click(screen.getByRole('checkbox', { name: 'Pick: Draft 5' }))
  await user.click(screen.getByRole('button', { name: 'Reject 1' }))
  await screen.findByText('1 rejected and deleted')
  expect((screen.getByRole('textbox', { name: 'Element' }) as HTMLInputElement).value).toBe('Draft 1 typed')
})

it('chooses the next draft behind an open check, when the chosen one is answered', async () => {
  const user = userEvent.setup()
  openPage(review(many, { checks: OLD }))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Draft 15' }))
  await user.click(within(checksCard()).getByRole('button', { name: 'Open' }))
  await user.click(within(checksCard()).getByText('SET-002'))
  await screen.findByRole('button', { name: 'Back to the draft' })
  await user.click(screen.getByRole('checkbox', { name: 'Pick: Draft 15' }))
  await user.click(screen.getByRole('button', { name: 'Reject 1' }))
  await screen.findByText('1 rejected and deleted')
  await user.click(screen.getByRole('button', { name: 'Back to the draft' }))
  expect(cardTitle()).toBe('Draft 16')
})

it('says the next code only while the draft stays at its place', async () => {
  const user = userEvent.setup()
  const orders = { id: 5, title: 'Orders', parent_id: null, is_active: true, depth: 0, checks: 0, code_prefix: null, description: null, prerequisites: 0 }
  openPage(review(many), {
    'GET /api/p/{slug}/library': { nodes: [orders], place: null, checks: [], coverage: {}, check: null, next_code: null, panel: null, drafts: [], root_prerequisites: 0 },
  } as Parameters<typeof stubFetch>[0])
  await screen.findByRole('heading', { level: 1 })
  const note = () => document.querySelector('.lc-rh')?.textContent
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  expect(note()).toContain('SET-057')
  await user.click(await screen.findByRole('button', { name: /Settings › Users.*Place/ }))
  await user.click(await screen.findByRole('option', { name: 'Orders' }))
  expect(note()).not.toContain('SET-057')
  expect(note()).toContain('written by Claude')
})

it('does not accept a draft by Enter in its last field', async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  await user.click(screen.getByRole('textbox', { name: /1: .*(happen|expected)/i }))
  await user.keyboard('{Enter}')
  expect(calls(fetch, 'POST', '/api/p/demo/drafts/1/accept')).toHaveLength(0)
  expect(screen.getByRole('button', { name: 'Save and accept' })).toBeTruthy()
})

it('does not move the chosen draft by the arrows while it is edited', async () => {
  const user = userEvent.setup()
  openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  screen.getByRole('button', { name: 'Cancel' }).focus()
  await user.keyboard('{ArrowDown}')
  expect((screen.getByRole('textbox', { name: 'Element' }) as HTMLInputElement).value).toBe('Draft 1')
})

it('marks an accepted draft "Accepted now" among the checks', async () => {
  const user = userEvent.setup()
  openPage(review(many, { checks: OLD }))
  await screen.findByRole('heading', { level: 1 })
  await user.click(within(checksCard()).getByRole('button', { name: 'Open' }))
  expect(within(checksCard()).queryByText('Accepted now')).toBeNull()
  await user.click(screen.getByRole('button', { name: 'Accept' }))
  const fresh = await within(checksCard()).findByText('Accepted now')
  expect(fresh.closest('.lc-line')?.querySelector('.code')?.textContent).toBe('SET-1')
})

it("opens an accepted draft's check from the report", async () => {
  const user = userEvent.setup()
  const fetch = openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Accept' }))
  const report = document.querySelector('.dr-report') as HTMLElement
  await user.click(await within(report).findByText('SET-1'))
  expect(await screen.findByRole('button', { name: 'Back to the draft' })).toBeTruthy()
  expect(calls(fetch, 'GET', '/api/p/demo/checks/SET-1')).toHaveLength(1)
})

it('picks every draft by the box in the head, and unpicks them', async () => {
  const user = userEvent.setup()
  openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  const all = screen.getByRole('checkbox', { name: 'Pick all' })
  await user.click(all)
  expect(screen.getByRole('button', { name: 'Reject 30' })).toBeTruthy()
  await user.click(all)
  expect(screen.queryByRole('button', { name: 'Reject 30' })).toBeNull()
})

it("draws a draft's path and a compared check's path with no way out of the page", async () => {
  const user = userEvent.setup()
  const path = () => document.querySelector('.lc-top .library-path') as HTMLElement
  openPage(review(many, { checks: OLD }), {
    'GET /api/p/{slug}/checks/{code}': { ...checkDetail, code: 'SET-002', crumbs: [{ id: 3, title: 'Settings' }, { id: 7, title: 'Users' }] },
  } as Parameters<typeof stubFetch>[0])
  await screen.findByRole('heading', { level: 1 })
  expect(path().textContent).toBe('Settings › Users')
  expect(within(path()).queryByRole('link')).toBeNull()
  await user.click(within(checksCard()).getByRole('button', { name: 'Open' }))
  await user.click(within(checksCard()).getByText('SET-002'))
  await screen.findByRole('button', { name: 'Back to the draft' })
  expect(path().textContent).toBe('Settings › Users')
  expect(within(path()).queryByRole('link')).toBeNull()
})

it("draws the draft's own note in its edit, and none of a new check's lines", async () => {
  const user = userEvent.setup()
  openPage(review(many))
  await screen.findByRole('heading', { level: 1 })
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  expect(screen.getByText(en['drafts.saveNote'].replace('{agent}', 'Claude'))).toBeTruthy()
  expect(screen.queryByText(en['library.enterAddsAnother'])).toBeNull()
})

it('separates the rounds by a comma and a space in Arabic', async () => {
  save('lang', 'ar')
  openPage(review(many, { rounds: [round({}), round({ id: 2, number: 5 })] as unknown as DraftReview['rounds'] }), {}, 'ar')
  await screen.findByRole('heading', { level: 1 })
  expect(document.querySelector('.lc-facts')?.textContent).toContain('4، 5')
})

it('gives each joining round its own line', async () => {
  openPage(review(many, { rounds: [round({}), round({ id: 2, number: 5, holder_name: 'Omar' })] as unknown as DraftReview['rounds'] }))
  await screen.findByRole('heading', { level: 1 })
  expect([...document.querySelectorAll('.dr-impact .dr-round')].map((line) => line.textContent)).toEqual([
    'When accepted they join round 4, whose scope is the whole tree. No one holds Users there yet.',
    'When accepted they join round 5, whose scope is the whole tree. Omar holds Users there and is told.',
  ])
})
