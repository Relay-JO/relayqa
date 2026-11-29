// library.test.tsx: the library (docs/design-system.md § 9.1). The tree with its folds, a place chosen by
// its address, the strip of the check types, the coverage lens, what the "+" offers, the right click's menu, the server's
// refusal of a fourth level, the old addresses, the check's card: read, edited where its words stand, or written new, and
// the place's prerequisites panel.
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { type To, useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { CheckEditRedirect, CheckNewRedirect } from '../../../components/LibraryRedirects'
import { NodesRedirect } from '../../../components/NodesRedirect'
import type { Bootstrap, Library, LibraryCheck, LibraryNode, Lookup, PlacePanel, Prerequisite, TreeNode } from '../../../lib/types'
import type { OperationKey } from '../../../lib/wire'
import { boot, brief, checkDetail, findToast, nodeDetail, nodePage, pick, refusal, toastsMatching, type StubRoutes } from '../../../test/fixtures'
import { openAt, type OpenedPage } from '../../../test/openAt'
import { LibraryPage } from './LibraryPage'

/** A check type of the catalog, as the frame lists it. */
const type = (code: string, en: string): Lookup => ({ code, label_en: en, label_ar: en, tone: null, prefix: null, kinds: null, rank: null, is_open: null })

/** The tree of the samples: Sales (a section) › Payment › Refund, and Stores (a section) › Stock. */
const NODES: LibraryNode[] = [
  { id: 1, parent_id: null, title: 'Sales', description: null, depth: 0, code_prefix: 'SAL', is_active: true, checks: 1, prerequisites: 2 },
  { id: 2, parent_id: 1, title: 'Payment', description: null, depth: 1, code_prefix: null, is_active: true, checks: 2, prerequisites: 0 },
  { id: 3, parent_id: 2, title: 'Refund', description: null, depth: 2, code_prefix: null, is_active: true, checks: 0, prerequisites: 0 },
  { id: 4, parent_id: null, title: 'Stores', description: null, depth: 0, code_prefix: 'ITM', is_active: true, checks: 0, prerequisites: 0 },
  { id: 5, parent_id: 4, title: 'Stock', description: null, depth: 1, code_prefix: null, is_active: true, checks: 0, prerequisites: 0 },
]

/** The tree as the frame carries it, which the node dialog's parent list reads. */
const TREE: TreeNode[] = NODES.map((n) => ({ ...boot.tree[0], id: n.id, parent_id: n.parent_id, title: n.title, code_prefix: n.code_prefix, depth: n.depth }))

/** The frame of the samples: the tree and four check types, one of them never written. */
const frame: Bootstrap = {
  ...boot, tree: TREE,
  lookups: { ...boot.lookups, check_types: [type('display', 'Display'), type('input', 'Input'), type('boundary', 'Boundary'), type('scenario', 'Scenario')] },
}

const AT = '2026-10-06T10:00:00+00:00'

/** A line of the checks' column. */
const line = (over: Partial<LibraryCheck>): LibraryCheck => ({
  code: 'SAL-001', element: 'Card number', check_type: 'boundary', check_kind: 'field', steps: 1, is_active: true,
  version: 1, written_at: AT, marks: [], ...over,
})

/** The library with this place chosen: Payment holds two checks, Sales one, the others none. */
function libraryAt(place: number | null, check?: string): Library {
  const checks = place === 2
    ? [line({}), line({ code: 'SAL-002', element: 'Refund flow', check_type: 'scenario', check_kind: 'scenario', steps: 3, marks: ['never'] })]
    : place === 1 ? [line({ code: 'SAL-000', element: 'Section check', check_type: 'display' })] : []
  const open = checks.find((c) => c.code === check) ?? checks[0]
  return {
    nodes: NODES, place, checks, coverage: { 1: { display: 1 }, 2: { boundary: 1, scenario: 1 } }, next_code: place ? 'SAL-020' : null, panel: null, drafts: [], root_prerequisites: 0,
    check: open ? { ...checkDetail, code: open.code, current: { ...checkDetail.current, element: open.element, check_type: open.check_type } } : null,
  }
}

/** A prerequisite of the samples. */
const prereq = (id: number, title: string, over: Partial<Prerequisite> = {}): Prerequisite => ({ id, title, location: null, reason: null, is_active: true, ticked: false, ...over })

/**
 * The panel of a place: Payment (2) holds a prerequisite of its own and a disabled one, inherits Sales' and the project's;
 * the root (null) holds the project's. Each group says how many checks it reaches.
 */
function panelOf(place: number | null): PlacePanel {
  const payment = place === 2
  const at = NODES.find((n) => n.id === place)
  const own = payment
    ? { place: { id: 2, title: 'Payment' }, own: true, reaches: 2,
      prerequisites: [prereq(11, 'a test card', { location: 'Settings', reason: 'the payment needs one' }), prereq(12, 'an old setup', { is_active: false })] }
    : null
  const sales = payment ? { place: { id: 1, title: 'Sales' }, own: false, reaches: 3, prerequisites: [prereq(10, 'an open shift')] } : null
  const project = { place: null, own: place === null, reaches: 4, prerequisites: [prereq(9, 'the server runs')] }
  return {
    node: at ? { id: at.id, parent_id: at.parent_id, title: at.title, is_active: true, code_prefix: 'SAL', joined: [] } : null,
    description: payment ? 'The payment screen' : null, crumbs: payment ? [{ id: 1, title: 'Sales' }, { id: 2, title: 'Payment' }] : at ? [{ id: at.id, title: at.title }] : [],
    checks: 2, branches: 1, groups: [own, sales, project].filter((g) => g !== null),
  }
}

/** Show where the router is, so a test can read the address a click led to. */
function Where() {
  const { pathname, search } = useLocation()
  return <output data-testid="where">{pathname + search}</output>
}

/** Open the library at an address (with the state a link carries), inside the frame, the writes answering as the stub says. */
function renderAt(address: To & { state?: unknown } | string, extra: StubRoutes = {}) {
  return openAt(address, {
    library: <LibraryPage />, nodes: <NodesRedirect />, check: <div>a check</div>, checkNew: <CheckNewRedirect />, checkEdit: <CheckEditRedirect />,
  }, {
    'GET /api/p/{slug}/bootstrap': frame, 'GET /api/p/{slug}/counts': frame,
    'GET /api/p/{slug}/library': (call) => {
      const place = call.url.searchParams.get('place')
      return { ...libraryAt(place ? Number(place) : null, call.url.searchParams.get('check') ?? undefined),
        panel: call.url.searchParams.has('pre') ? panelOf(place ? Number(place) : null) : null }
    },
    ...extra,
  }, <Where />)
}

/** Return the lines that say what a save waits on, under their fields, in the page's order. */
const missingLines = () => [...document.querySelectorAll('.lc-read .field-error')].map((l) => l.textContent)

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('the library', () => {
  it('draws the root, the sections, their branches and sub-branches, folding the others', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=2')
    const tree = await screen.findByRole('tree', { name: "The library's tree" })
    // the root, then the chosen section open with its branch and sub-branch, then the other section folded
    expect(within(tree).getAllByRole('treeitem').map((l) => l.getAttribute('aria-level'))).toEqual(['1', '2', '3', '4', '2'])
    expect(within(tree).getByText('Refund')).toBeTruthy()
    expect(within(tree).queryByText('Stock')).toBeNull()
    // the root's line is "..." with the root's words for a screen reader, so no one takes it for a section
    const root = within(tree).getAllByRole('treeitem')[0]
    expect(root.textContent).toContain('...')
    expect(root.getAttribute('aria-label')).toBe("The project's root")
    // a fold opens on a click of its "›", and stays what the person made it
    await user.click(within(within(tree).getByText('Stores').closest('[role=treeitem]') as HTMLElement).getByRole('button', { name: 'Open' }))
    expect(within(tree).getByText('Stock')).toBeTruthy()
  })

  it('chooses a place by its address and lists its checks with their type icons', async () => {
    renderAt('/p/demo/library?place=2')
    const column = (await screen.findByText('Card number', { selector: '.lc-line span' }, { timeout: 5000 })).closest('.library-list') as HTMLElement
    expect(within(column).getByText('SAL-001')).toBeTruthy()
    expect(within(column).getByRole('img', { name: 'Boundary' })).toBeTruthy()
    expect(within(column).getByRole('img', { name: 'Scenario' })).toBeTruthy()
    expect(within(column).getByText('3 steps')).toBeTruthy()
    // the check's card reads the first check of the place
    expect(await screen.findByRole('heading', { name: 'Card number' }, { timeout: 5000 })).toBeTruthy()
    // a mark is a dot with its words, and the place's other section shows other checks
    expect(within(column).getByRole('img', { name: 'Never checked in a round' })).toBeTruthy()
  })

  it("draws each check as the list's line: its code, its type, its title, its marks in one cell", async () => {
    renderAt('/p/demo/library?place=2')
    const column = (await screen.findByText('Card number', { selector: '.lc-line span' }, { timeout: 5000 })).closest('.library-checks') as HTMLElement
    const lines = [...column.querySelectorAll('.lc-line')]
    expect(lines.map((l) => l.children.length)).toEqual([4, 4])
    expect(lines[0].querySelector('.lc-dots')?.querySelectorAll('.lc-dot').length).toBe(0)
    expect(lines[1].querySelector('.lc-dots')?.querySelectorAll('.lc-dot.never').length).toBe(1)
  })

  it("words the head's count of one check in the singular, for a section and for a branch", async () => {
    renderAt('/p/demo/library?place=1')
    expect(await screen.findByText('1 check right under the section · SAL')).toBeTruthy()
    cleanup()
    renderAt('/p/demo/library?place=2', { 'GET /api/p/{slug}/library': { ...libraryAt(2), checks: [line({})] } })
    expect(await screen.findByText('1 check · Sales')).toBeTruthy()
    cleanup()
    renderAt('/p/demo/library?place=2')
    expect(await screen.findByText('2 checks · Sales')).toBeTruthy()
  })

  it("words the library's count of one section in the singular, in the page's line and the tree's head", async () => {
    renderAt('/p/demo/library', { 'GET /api/p/{slug}/library': { ...libraryAt(null), nodes: NODES.slice(0, 3) } })
    expect((await screen.findByText(/· 1 section · /, { selector: '.sub' })).textContent).toBe(`⁨${frame.project.name}⁩ · 1 section · 3 checks`)
    expect(screen.getByText(/^1 section · /, { selector: 'small' })).toBeTruthy()
  })

  it('lights a type\'s checks from the strip, and opens a new check for a missing one', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=2')
    const strip = await screen.findByRole('group', { name: 'Check types in Payment' })
    const written = within(strip).getByRole('button', { name: 'Boundary: 1 checks; click to light them' })
    expect(written.getAttribute('aria-pressed')).toBe('false')
    await user.click(written)
    await waitFor(() => expect(within(strip).getByRole('button', { name: /Boundary/ }).getAttribute('aria-pressed')).toBe('true'))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/library?place=2&type=boundary')
    expect(screen.getByRole('link', { name: /^SAL-001/ }).className).toContain('hl-screen')
    // a type never written here opens a new check of that type
    const missing = within(strip).getByRole('link', { name: 'Display: not written here; click to write one' })
    expect(missing.getAttribute('href')).toBe('/p/demo/library?place=2&type=display&new=1')
  })

  it("draws the type's name in its family's colour in the strip's tooltip", async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=2')
    const strip = await screen.findByRole('group', { name: 'Check types in Payment' })
    await user.hover(within(strip).getByRole('link', { name: 'Display: not written here; click to write one' }))
    await waitFor(() => expect(document.querySelector('.tooltip .ty-name.ty-screen')?.textContent).toBe('Display'))
    expect(document.querySelector('.tooltip')?.textContent).toBe('Display: not written here; click to write one')
  })

  it('opens the coverage and a count opens its branch with the type lit', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=1')
    await user.click(await screen.findByRole('button', { name: 'Coverage' }))
    const table = await screen.findByRole('table', { name: 'Coverage' })
    // a type the whole project never wrote is named in the lead
    expect(screen.getByText('No check in the whole project of type: Input.')).toBeTruthy()
    const payment = within(table).getByText('Payment').closest('[role=row]') as HTMLElement
    await user.click(within(payment).getAllByRole('link', { name: '1' })[0])
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/library?place=2&type=boundary')
    expect(await screen.findByRole('tree')).toBeTruthy()  // the lens is closed: the two cards are back
    // the gap of an empty cell writes a check of that type there
    await user.click(screen.getByRole('button', { name: 'Coverage' }))
    const gaps = within(await screen.findByRole('table', { name: 'Coverage' })).getAllByRole('link', { name: 'Write a Display check in Payment' })
    expect(gaps[0].getAttribute('href')).toBe('/p/demo/library?place=2&type=display&new=1')
  })

  it('offers what can be added where the person is from the "+"', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=2')
    await user.click(await screen.findByRole('button', { name: 'Add to the tree' }))
    expect(screen.getAllByRole('menuitem').map((i) => i.textContent)).toEqual(['New main section', 'Branch in «Sales»', 'Sub-branch under «Payment»'])
    await user.keyboard('{Escape}')
    cleanup()
    // on a section there is no sub-branch to offer; at the root, only a section
    renderAt('/p/demo/library?place=1')
    await user.click(await screen.findByRole('button', { name: 'Add to the tree' }))
    expect(screen.getAllByRole('menuitem').map((i) => i.textContent)).toEqual(['New main section', 'Branch in «Sales»'])
  })

  it('opens the right click\'s menu from the mouse and from Shift+F10, and Esc closes it alone', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=2')
    const branch = (await screen.findByText('Payment', { selector: '.lt .grow' })).closest('[role=treeitem]') as HTMLElement
    fireEvent.contextMenu(branch, { clientX: 40, clientY: 40 })
    const menu = await screen.findByRole('menu', { name: 'Payment' })
    expect(within(menu).getAllByRole('menuitem').map((i) => i.textContent)).toEqual([
      'New check here', 'Sub-branch under «Payment»', 'New prerequisite', 'Its prerequisites', 'Edit', 'Disable'])
    // Esc closes the menu and nothing else: a listener of the page that also reads Esc (a dialog's, the search's) never hears
    // it, and the page and the place chosen stay. Seen red with the menu's `stopPropagation` taken out.
    const heard = vi.fn()
    const spy = (e: KeyboardEvent) => { if (e.key === 'Escape') heard() }
    document.addEventListener('keydown', spy)
    await user.keyboard('{Escape}')
    document.removeEventListener('keydown', spy)
    expect(heard).not.toHaveBeenCalled()
    expect(screen.queryByRole('menu')).toBeNull()
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/library?place=2')
    // the keyboard opens the same menu on the focused line, of a check too
    const check = screen.getByRole('link', { name: /^SAL-001/ })
    check.focus()
    await user.keyboard('{Shift>}{F10}{/Shift}')
    const checkMenu = await screen.findByRole('menu', { name: 'SAL-001' })
    expect(within(checkMenu).getByRole('menuitem', { name: 'Copy its code' })).toBeTruthy()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('menu')).toBeNull()
  })

  it('shows the server\'s refusal of a fourth level in the dialog', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=3', {
      'POST /api/p/{slug}/nodes': refusal(422, 'NODE_TOO_DEEP', 'A sub-branch is the last level: nothing goes under it but checks'),
    })
    // the sub-branch is chosen, so the "+" offers a sub-branch under its branch; the server still decides
    await user.click(await screen.findByRole('button', { name: 'Add to the tree' }))
    await user.click(screen.getByRole('menuitem', { name: 'Sub-branch under «Payment»' }))
    const dialog = await screen.findByRole('dialog', { name: 'New sub-branch' })
    await user.type(dialog.querySelector('input.field') as HTMLElement, 'Deeper')
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(await within(dialog).findByText(/A sub-branch is the last level/)).toBeTruthy()
  })

  it('redirects the old checks page to the library', async () => {
    renderAt('/p/demo/nodes')
    await waitFor(() => expect(screen.getByTestId('where').textContent).toBe('/p/demo/library'))
    expect(await screen.findByRole('heading', { name: 'Library' })).toBeTruthy()
  })
})


describe('the check card, read and edited in place', () => {
  const EDIT = '/p/demo/library?place=2&check=SAL-001'
  /** The body of the first call a test sent to this operation. */
  const sent = (opened: OpenedPage, key: OperationKey) => opened.sent(key)[0].body
  const where = () => screen.getByTestId('where').textContent

  it("turns the check's words into fields where they stand, and Cancel turns them back", async () => {
    const user = userEvent.setup()
    renderAt(EDIT)
    expect(await screen.findByRole('heading', { name: 'Card number' })).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    // the title, the type and kind, and each step's two lines are fields now; the check's code and path stay
    const title = screen.getByRole('textbox', { name: 'Element' }) as HTMLInputElement
    expect(title.value).toBe('Card number')
    expect(where()).toBe(`${EDIT}&edit=1`)
    expect((screen.getByRole('textbox', { name: /^1: What to do/ }) as HTMLTextAreaElement).value).toBe('اكتب 3 أحرف')
    expect(screen.getByRole('radio', { name: 'Field: one step', checked: true })).toBeTruthy()
    expect(document.querySelector('.fx-type')?.textContent).toContain('Boundary')
    expect(screen.getByText('Changing the text saves version 2; the current one keeps its results')).toBeTruthy()
    expect(screen.getByText(/^No delete: "Disable" takes the check out of the next rounds/)).toBeTruthy()
    await user.type(title, ' typed')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    // nothing was saved, the words are back, and the address has no edit
    expect(screen.getByRole('heading', { name: 'Card number' })).toBeTruthy()
    expect(where()).toBe(EDIT)
    // Esc cancels too
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    await user.keyboard('{Escape}')
    expect(screen.getByRole('heading', { name: 'Card number' })).toBeTruthy()
    expect(where()).toBe(EDIT)
  })

  it('editing turns "Edit" into "Cancel" then "Save", "Save" beside "⋯"', async () => {
    const user = userEvent.setup()
    const buttons = () => [...document.querySelectorAll('.lc-buttons button')].map((b) => b.getAttribute('aria-label') ?? b.textContent)
    renderAt(EDIT)
    expect(await screen.findByRole('heading', { name: 'Card number' })).toBeTruthy()
    expect(buttons()).toEqual(['Edit', 'More'])
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    expect(buttons()).toEqual(['Cancel', 'Save', 'More'])
    // a new check has no "⋯", and "Save and add another" stands between
    cleanup()
    renderAt('/p/demo/library?place=2&new=1')
    expect(await screen.findByText('New check')).toBeTruthy()
    expect(buttons()).toEqual(['Cancel', 'Save and add another', 'Save'])
  })

  it("keeps the code's line one line in both modes: the code, then who created it, then the edit's sentence in its place", async () => {
    const user = userEvent.setup()
    const head = () => document.querySelector('.lc-rh')!
    renderAt(EDIT)
    expect(await screen.findByRole('heading', { name: 'Card number' })).toBeTruthy()
    // the buttons stand on the path's line, the note on the code's
    expect(document.querySelector('.lc-top .library-path')).toBeTruthy()
    expect(document.querySelector('.lc-top .lc-buttons')).toBeTruthy()
    expect(head().querySelector('.code')?.textContent).toBe('SAL-001')
    expect(head().textContent).toContain('Created by')
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    expect(head().textContent).toContain('Changing the text saves version 2')
    expect(head().textContent).not.toContain('Created by')
    // a step's remove button is an icon alone: its name is its own
    expect(screen.getByRole('button', { name: 'Delete the step 1' })).toBeTruthy()
  })

  it("names who edited in the edited mark, and says nothing more of the edit in the creation line", async () => {
    renderAt(EDIT, {
      'GET /api/p/{slug}/library': {
        ...libraryAt(2, 'SAL-001'),
        checks: [line({ marks: ['edited'], version: 2 })],
        check: { ...checkDetail, code: 'SAL-001', current: { ...checkDetail.current, version: 2, created: { at: '2026-10-12T09:30:00+00:00', by: 'Omar', agent: false } } },
      },
    })
    expect((await screen.findByText(/^Edited /, { selector: '.lb-mark' })).textContent).toMatch(/^Edited .* by Omar · version 2$/)
    expect(screen.getByText(/^Created by/).textContent).not.toContain('edited')
  })

  it("shows the languages a check is checked in, when reading it", async () => {
    const languages: Bootstrap['product_languages'] = [{ id: 1, name: 'العربية' }, { id: 2, name: 'English' }]
    const withCheck = (over: Partial<typeof checkDetail>) => ({
      'GET /api/p/{slug}/bootstrap': { ...frame, product_languages: languages }, 'GET /api/p/{slug}/counts': { ...frame, product_languages: languages },
      'GET /api/p/{slug}/library': { ...libraryAt(2, 'SAL-001'), check: { ...checkDetail, code: 'SAL-001', ...over } },
    })
    renderAt(EDIT, withCheck({ languages: 'some', product_language_ids: [2] }))
    expect((await screen.findByText(/English/, { selector: '.lc-facts' })).textContent).toContain('English')
    cleanup()
    renderAt(EDIT, withCheck({ languages: 'all' }))
    expect((await screen.findByText(/All languages/, { selector: '.lc-facts' })).textContent).toContain('All languages')
    cleanup()
    // a project with no product language has no field to show
    renderAt(EDIT)
    await waitFor(() => expect(document.querySelector('.lc-facts')).toBeTruthy())
    expect(document.querySelector('.lc-facts')?.textContent).not.toContain('language')
    // a field check says nothing of its kind
    expect(document.querySelector('.lc-facts')?.textContent).not.toContain('Field')
  })

  it('switches between a field check and a scenario, keeping the first step of a field', async () => {
    const user = userEvent.setup()
    renderAt(`${EDIT}&edit=1`)
    await screen.findByRole('textbox', { name: /^1: What to do/ })
    expect(screen.queryByRole('textbox', { name: /^2: What to do/ })).toBeNull()
    // a scenario starts with a second, empty step, and the "+ Step" button
    await user.click(screen.getByRole('radio', { name: 'Scenario: steps' }))
    expect(screen.getByRole('textbox', { name: /^2: What to do/ })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Step' })).toBeTruthy()
    // back to a field: one step, and no button to add another
    await user.click(screen.getByRole('radio', { name: 'Field: one step' }))
    expect(screen.queryByRole('textbox', { name: /^2: What to do/ })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Step' })).toBeNull()
  })

  it('keeps a folded step folded when an earlier step is deleted', async () => {
    const user = userEvent.setup()
    const steps = [1, 2, 3].map((n) => ({ step_no: n, action: `do ${n}`, expected: `see ${n}` }))
    renderAt(`${EDIT}&edit=1`, {
      'GET /api/p/{slug}/library': { ...libraryAt(2, 'SAL-001'), check: { ...checkDetail, code: 'SAL-001', check_kind: 'scenario', current: { ...checkDetail.current, steps } } },
    })
    await user.click(await screen.findByRole('button', { name: /^Step 3/ }))
    await user.click(screen.getByRole('button', { name: 'Delete the step 1' }))
    // the old third step is the second now, and still folded; the first (the old second) is open
    expect(screen.getByRole('button', { name: /^Step 2/ }).getAttribute('aria-expanded')).toBe('false')
    expect(screen.getByRole('button', { name: /^Step 1/ }).getAttribute('aria-expanded')).toBe('true')
    expect((screen.getByRole('textbox', { name: /^1: What to do/ }) as HTMLTextAreaElement).value).toBe('do 2')
  })

  it('lets Enter write a line in an existing check and saves nothing', async () => {
    const user = userEvent.setup()
    const opened = renderAt(`${EDIT}&edit=1`, { 'PATCH /api/p/{slug}/checks/{code}': { ...checkDetail, code: 'SAL-001' } })
    const expected = await screen.findByRole('textbox', { name: /^1: What should happen/ }) as HTMLTextAreaElement
    await user.click(expected)
    await user.keyboard('{Enter}')
    expect(expected.value.endsWith('\n')).toBe(true)
    expect(opened.calls().some((call) => call.startsWith('PATCH '))).toBe(false)
  })

  it('folds a step under its name with a line of what to do, in words and in fields', async () => {
    const user = userEvent.setup()
    renderAt(EDIT)
    const step = await screen.findByRole('button', { name: /^Step 1/ })
    expect(step.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByText('رفض', { selector: '.fx-box' })).toBeTruthy()
    await user.click(step)
    // folded: the boxes go and the name carries what the step does
    expect(step.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByText('رفض', { selector: '.fx-box' })).toBeNull()
    expect(step.textContent).toContain('اكتب 3 أحرف')
    // it stays folded when "Edit" turns the words into fields, and opens on a click
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    expect(screen.queryByRole('textbox', { name: /^1: What to do/ })).toBeNull()
    await user.click(screen.getByRole('button', { name: /^Step 1/ }))
    expect((screen.getByRole('textbox', { name: /^1: What to do/ }) as HTMLTextAreaElement).value).toBe('اكتب 3 أحرف')
  })

  it('requires the reason for a change only when the text changed', async () => {
    const user = userEvent.setup()
    const opened = renderAt(`${EDIT}&edit=1`, { 'PATCH /api/p/{slug}/checks/{code}': { ...checkDetail, code: 'SAL-001' } })
    const title = await screen.findByRole('textbox', { name: 'Element' })
    // the fields stand there from the start, but ask for nothing while the text is as it was
    const label = screen.getByText('Reason for the change')
    const save = screen.getByRole('button', { name: 'Save' })
    expect(label.className).not.toContain('req')
    await user.type(title, ' new')
    expect(label.className).toContain('req')
    // Save with no reason marks it and moves there, and sends nothing
    await user.click(save)
    expect(missingLines()).toEqual(['Choose the reason for the change.'])
    const reason = screen.getByRole('button', { name: /Reason for the change/ })
    expect(document.activeElement).toBe(reason)
    expect(opened.calls().some((call) => call.startsWith('PATCH '))).toBe(false)
    // "Other" asks for its note, marked the same way
    await user.click(reason)
    await user.click(await screen.findByRole('option', { name: 'Other' }))
    await user.click(save)
    const note = screen.getByRole('textbox', { name: 'Note' })
    expect(missingLines()).toEqual(['Write the note.'])
    expect(note.getAttribute('aria-invalid')).toBe('true')
    expect(document.activeElement).toBe(note)
    await user.click(screen.getByRole('button', { name: /Reason for the change/ }))
    await user.click(await screen.findByRole('option', { name: 'Wrong steps' }))
    expect(missingLines()).toEqual([])
    await user.click(save)
    await waitFor(() => expect(where()).toBe(EDIT))  // the card turns back to words, on the same check
    expect(sent(opened, 'PATCH /api/p/{slug}/checks/{code}')).toMatchObject({ element: 'Card number new', change_reason: 'wrong_steps', change_note: null })
  })

  it('saves a text that did not change with no reason', async () => {
    const user = userEvent.setup()
    const opened = renderAt(`${EDIT}&edit=1`, { 'PATCH /api/p/{slug}/checks/{code}': { ...checkDetail, code: 'SAL-001' } })
    await user.click(await screen.findByRole('button', { name: 'Save' }))
    await waitFor(() => expect(where()).toBe(EDIT))
    expect(sent(opened, 'PATCH /api/p/{slug}/checks/{code}')).not.toHaveProperty('change_reason')
  })

  it('keeps Save clickable with a field empty: a click marks the field, says what it needs, moves there and sends nothing', async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/library?place=2&new=1', { 'POST /api/p/{slug}/checks': { ...checkDetail, code: 'SAL-020' } })
    await user.type(await screen.findByRole('textbox', { name: 'Element' }), 'Password')
    await user.type(screen.getByRole('textbox', { name: /^1: What to do/ }), 'Type 3 letters')
    const expected = screen.getByRole('textbox', { name: /^1: What should happen/ })
    // nothing is marked before a save is asked for
    expect(missingLines()).toEqual([])
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(missingLines()).toEqual(['Write what should happen.'])
    expect(expected.getAttribute('aria-invalid')).toBe('true')
    expect(document.activeElement).toBe(expected)
    expect(opened.calls().some((call) => call.startsWith('POST '))).toBe(false)
    // writing it takes the mark away, and Save saves
    await user.type(expected, 'Refused')
    expect(missingLines()).toEqual([])
    expect(expected.getAttribute('aria-invalid')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.calls().filter((call) => call.startsWith('POST '))).toHaveLength(1))
  })

  it('marks every empty field of a new check from "Save and add another" and from Enter, the focus on the first', async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/library?place=2&new=1')
    await user.click(await screen.findByRole('button', { name: 'Save and add another' }))
    expect(missingLines()).toEqual(['Write the element.', 'Write what to do.', 'Write what should happen.'])
    expect(document.activeElement).toBe(screen.getByRole('textbox', { name: 'Element' }))
    // Enter in the last field asks the same, and moves back to the first empty field
    await user.type(screen.getByRole('textbox', { name: 'Element' }), 'Password')
    await user.type(screen.getByRole('textbox', { name: /^1: What should happen/ }), 'Refused{Enter}')
    expect(missingLines()).toEqual(['Write what to do.'])
    expect(document.activeElement).toBe(screen.getByRole('textbox', { name: /^1: What to do/ }))
    expect(opened.calls().some((call) => call.startsWith('POST '))).toBe(false)
  })

  it('starts the next new check with no mark after a save that had marks', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=2&new=1', { 'POST /api/p/{slug}/checks': { ...checkDetail, code: 'SAL-020' } })
    await user.type(await screen.findByRole('textbox', { name: 'Element' }), 'Password')
    await user.type(screen.getByRole('textbox', { name: /^1: What to do/ }), 'Type 3 letters')
    await user.click(screen.getByRole('button', { name: 'Save and add another' }))
    expect(missingLines()).toEqual(['Write what should happen.'])
    await user.type(screen.getByRole('textbox', { name: /^1: What should happen/ }), 'Refused')
    await user.click(screen.getByRole('button', { name: 'Save and add another' }))
    // the next check is empty, and nothing is marked until a save is asked for again
    await waitFor(() => expect((screen.getByRole('textbox', { name: 'Element' }) as HTMLInputElement).value).toBe(''))
    expect(missingLines()).toEqual([])
  })

  it('forgets the marks when the edit is cancelled: emptying a field after Edit marks nothing until Save', async () => {
    const user = userEvent.setup()
    renderAt(`${EDIT}&edit=1`)
    await user.clear(await screen.findByRole('textbox', { name: /^1: What to do/ }))
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(missingLines()).toContain('Write what to do.')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    await user.clear(screen.getByRole('textbox', { name: /^1: What to do/ }))
    expect(missingLines()).toEqual([])
  })

  it('opens a folded step whose field a save waits on', async () => {
    const user = userEvent.setup()
    const steps = [1, 2].map((n) => ({ step_no: n, action: `do ${n}`, expected: `see ${n}` }))
    renderAt(`${EDIT}&edit=1`, {
      'GET /api/p/{slug}/library': { ...libraryAt(2, 'SAL-001'), check: { ...checkDetail, code: 'SAL-001', check_kind: 'scenario', current: { ...checkDetail.current, steps } } },
    })
    await user.clear(await screen.findByRole('textbox', { name: /^2: What should happen/ }))
    await user.click(screen.getByRole('button', { name: /^Step 2/ }))
    expect(screen.queryByRole('textbox', { name: /^2: What should happen/ })).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Save' }))
    // the step opens on its empty field, first in the card's order, before the reason the changed text asks for
    expect(screen.getByRole('button', { name: /^Step 2/ }).getAttribute('aria-expanded')).toBe('true')
    expect(document.activeElement).toBe(screen.getByRole('textbox', { name: /^2: What should happen/ }))
    expect(missingLines()).toEqual(['Write what should happen.', 'Choose the reason for the change.'])
  })

  it('writes a new check in the same card with its code to be, and saves another', async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/library?place=2&new=1&type=boundary', { 'POST /api/p/{slug}/checks': { ...checkDetail, code: 'SAL-020' } })
    expect(await screen.findByText('New check')).toBeTruthy()
    expect(screen.getByText('SAL-020', { selector: '.code' })).toBeTruthy()  // its code on save, peeked
    expect(document.querySelector('.fx-type')?.textContent).toContain('Boundary')  // the type of the address
    await user.type(screen.getByRole('textbox', { name: 'Element' }), 'Card expiry')
    await user.type(screen.getByRole('textbox', { name: /^1: What to do/ }), 'Type 13/99')
    await user.type(screen.getByRole('textbox', { name: /^1: What should happen/ }), 'Refused')
    await user.click(screen.getByRole('button', { name: 'Save and add another' }))
    await waitFor(() => expect((screen.getByRole('textbox', { name: 'Element' }) as HTMLInputElement).value).toBe(''))
    expect(sent(opened, 'POST /api/p/{slug}/checks')).toMatchObject({ node_id: 2, check_type: 'boundary', element: 'Card expiry', related_ticket_code: null })
    expect(where()).toBe('/p/demo/library?place=2&new=1&type=boundary')  // the place and the type stay
    // Enter in the last field saves and opens another
    await user.type(screen.getByRole('textbox', { name: 'Element' }), 'Next')
    await user.type(screen.getByRole('textbox', { name: /^1: What to do/ }), 'Do')
    await user.type(screen.getByRole('textbox', { name: /^1: What should happen/ }), 'Done{Enter}')
    await waitFor(() => expect(opened.calls().filter((call) => call.startsWith('POST '))).toHaveLength(2))
    // "Save" opens the check it made
    await user.type(await screen.findByRole('textbox', { name: 'Element' }), 'Last')
    await user.type(screen.getByRole('textbox', { name: /^1: What to do/ }), 'Do')
    await user.type(screen.getByRole('textbox', { name: /^1: What should happen/ }), 'Done')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(where()).toBe('/p/demo/library?place=2&check=SAL-020'))
  })

  it('says in the toast how many of a saved check joined each round', async () => {
    const user = userEvent.setup()
    renderAt(`${EDIT}&edit=1`, { 'PATCH /api/p/{slug}/checks/{code}': { ...checkDetail, code: 'SAL-001', joined: [{ round: 4, checks: 1 }, { round: 5, checks: 1 }] } })
    await user.click(await screen.findByRole('button', { name: 'Save' }))
    expect(await findToast(/Saved SAL-001/)).toContain('Saved SAL-001 · 1 joined round 4 · 1 joined round 5')
  })

  /** Open a check's menu and press Disable or Enable on it. */
  const toggleFromMenu = async (user: ReturnType<typeof userEvent.setup>) => {
    fireEvent.contextMenu(await screen.findByRole('link', { name: /^SAL-001/ }), { clientX: 40, clientY: 40 })
    await user.click(within(await screen.findByRole('menu', { name: 'SAL-001' })).getByRole('menuitem', { name: 'Disable' }))
  }

  it('says what joined after a toggle', async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/library?place=2', { 'POST /api/p/{slug}/checks/{code}/{state}': { ...checkDetail, code: 'SAL-001', joined: [{ round: 4, checks: 1 }] } })
    await toggleFromMenu(user)
    expect(await findToast(/joined round 4/)).toContain('1 joined round 4')
    expect(opened.calls().some((call) => call.startsWith('POST '))).toBe(true)
  })

  it('toasts nothing after a toggle that nothing joined', async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/library?place=2', { 'POST /api/p/{slug}/checks/{code}/{state}': { ...checkDetail, code: 'SAL-001', joined: [] } })
    await toggleFromMenu(user)
    await waitFor(() => expect(opened.calls().some((call) => call.startsWith('POST '))).toBe(true))
    await waitFor(() => expect(toastsMatching(/./)).toEqual([]))
  })

  it("shows the server's refusal by the save and keeps the card open", async () => {
    const user = userEvent.setup()
    renderAt(`${EDIT}&edit=1`, { 'PATCH /api/p/{slug}/checks/{code}': refusal(422, 'CHECK_INACTIVE', 'The check SAL-001 is disabled; enable it first') })
    await user.click(await screen.findByRole('button', { name: 'Save' }))
    const box = await screen.findByRole('alert')
    expect(box.textContent).toBe('The check SAL-001 is disabled; enable it first')
    expect(screen.getByRole('textbox', { name: 'Element' })).toBeTruthy()
    expect(where()).toBe(`${EDIT}&edit=1`)
  })

  it("returns to the round's check after editing it from there", async () => {
    const user = userEvent.setup()
    const origin = { to: '/p/demo/checks/SAL-001', label: 'SAL-001', icon: 'ti-checkbox', scroll: 0 }
    const from = { pathname: '/p/demo/library', search: '?place=2&check=SAL-001&edit=1', state: { from: [origin] } }
    renderAt(from, { 'PATCH /api/p/{slug}/checks/{code}': { ...checkDetail, code: 'SAL-001' } })
    // the line says where the person came from, and Save, Cancel and Esc return there
    expect(await screen.findByText('You came from SAL-001: Save, Cancel or Esc takes you back to it.')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(where()).toBe('/p/demo/checks/SAL-001'))
    cleanup()
    renderAt(from)
    await user.click(await screen.findByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(where()).toBe('/p/demo/checks/SAL-001'))
    cleanup()
    renderAt(from)
    await screen.findByRole('textbox', { name: 'Element' })
    await user.keyboard('{Escape}')
    await waitFor(() => expect(where()).toBe('/p/demo/checks/SAL-001'))
  })

  it("redirects the old form's addresses into the library", async () => {
    renderAt('/p/demo/checks/SAL-001/edit')
    await waitFor(() => expect(where()).toBe('/p/demo/library?check=SAL-001&edit=1'))
    cleanup()
    renderAt('/p/demo/checks/new?node=2&type=display')
    await waitFor(() => expect(where()).toBe('/p/demo/library?place=2&type=display&new=1'))
    expect(await screen.findByText('New check')).toBeTruthy()
  })
})

describe('the check card and the product languages', () => {
  const NEW = '/p/demo/library?place=2&new=1'
  const LANGUAGES: Bootstrap['product_languages'] = [{ id: 1, name: 'العربية' }, { id: 2, name: 'English' }]
  const withLanguages = (languages: Bootstrap['product_languages']) => ({ 'GET /api/p/{slug}/bootstrap': { ...frame, product_languages: languages }, 'GET /api/p/{slug}/counts': { ...frame, product_languages: languages } })
  /** The body of the first check the test created. */
  const sent = (opened: OpenedPage) => opened.sent('POST /api/p/{slug}/checks')[0].body
  /** Fill the element and the one step of a new field check, and save it. */
  async function fillAndSave(user: ReturnType<typeof userEvent.setup>) {
    await user.type(await screen.findByRole('textbox', { name: 'Element' }), 'Password')
    await user.type(screen.getByRole('textbox', { name: /^1: What to do/ }), 'Type three characters')
    await user.type(screen.getByRole('textbox', { name: /^1: What should happen/ }), 'Refused')
    await user.click(screen.getByRole('button', { name: 'Save' }))
  }

  it('a check is written with no specific language by default, and all sends all and no ids', async () => {
    const user = userEvent.setup()
    const opened = renderAt(NEW, { ...withLanguages(LANGUAGES), 'POST /api/p/{slug}/checks': checkDetail })
    expect(await screen.findByRole('radio', { name: 'No specific language', checked: true })).toBeTruthy()
    expect(screen.getByText('Checked once in a round, whatever the language: one result.')).toBeTruthy()
    await user.click(screen.getByRole('radio', { name: 'All languages' }))
    expect(screen.getByText('Checked in every language of the round: العربية and English today. A language added to the project later joins the rounds that start after it.')).toBeTruthy()
    await fillAndSave(user)
    await waitFor(() => expect(sent(opened)).toMatchObject({ languages: 'all', product_language_ids: [] }))
  })

  it('some languages sends the ids picked, and an edit opens on them', async () => {
    const user = userEvent.setup()
    const opened = renderAt(NEW, { ...withLanguages(LANGUAGES), 'POST /api/p/{slug}/checks': checkDetail })
    await user.click(await screen.findByRole('radio', { name: 'Some languages' }))
    await user.click(screen.getByRole('button', { name: 'English' }))
    expect(screen.getByText('Checked in English alone, in the rounds that have them.')).toBeTruthy()
    await fillAndSave(user)
    await waitFor(() => expect(sent(opened)).toMatchObject({ languages: 'some', product_language_ids: [2] }))
    cleanup()
    renderAt('/p/demo/library?place=2&check=SAL-001&edit=1', {
      ...withLanguages(LANGUAGES),
      'GET /api/p/{slug}/library': { ...libraryAt(2, 'SAL-001'), check: { ...checkDetail, languages: 'some', product_language_ids: [2] } },
    })
    expect(await screen.findByRole('radio', { name: 'Some languages', checked: true })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'English' }).getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByRole('button', { name: 'العربية' }).getAttribute('aria-pressed')).toBe('false')
  })

  it('a project with no product language shows no language field', async () => {
    const user = userEvent.setup()
    const opened = renderAt(NEW, { ...withLanguages([]), 'POST /api/p/{slug}/checks': checkDetail })
    await screen.findByRole('textbox', { name: 'Element' })
    expect(screen.queryByText('Product languages it is checked in')).toBeNull()
    await fillAndSave(user)
    await waitFor(() => expect(sent(opened)).toMatchObject({ languages: 'none', product_language_ids: [] }))
  })

  it('an edit names its related ticket with its title, and the open tickets load when the list opens', async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/library?place=2&check=SAL-001&edit=1', {
      'GET /api/p/{slug}/library': { ...libraryAt(2, 'SAL-001'), check: { ...checkDetail, related_ticket: brief({ code: 'BUG-007', title: 'الدفع يتوقف' }) } },
      'GET /api/p/{slug}/tickets': { rows: [], total: 0, open_count: 0, status_counts: {}, kind_counts: {}, scope_counts: { all: 0, mine: 0, pool: 0 } },
    })
    const related = await screen.findByRole('button', { name: /BUG-007 · الدفع يتوقف/ })
    expect(opened.calls().some((call) => call.includes('/tickets'))).toBe(false)
    await user.click(related)
    await waitFor(() => expect(opened.calls().some((call) => call.includes('/tickets'))).toBe(true))
    // one read of the open tickets of every kind: an enhancement or a feature may be a check's related ticket
    expect(opened.sent('GET /api/p/{slug}/tickets').map(({ url }) => url.search)).toEqual(['?kind=all&status=open'])
  })
})


describe("the place's prerequisites", () => {
  const PRE = '/p/demo/library?place=2&pre=1'
  const where = () => screen.getByTestId('where').textContent
  /** Return the body of the call that sent this method to this path. */
  /** Return the line of a prerequisite in the panel's own box. */
  const rowOf = (title: string) => screen.getByText(title).closest('.place-panel-row') as HTMLElement

  it("opens a place's panel from its blue button, its tree mark and the root", async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/library?place=2')
    // the column's blue button opens it in the check's card, and presses; the × returns to the check
    const button = await screen.findByRole('button', { name: "Payment's prerequisites" })
    expect(button.getAttribute('aria-pressed')).toBe('false')
    await user.click(button)
    expect(await screen.findByRole('heading', { name: "Payment's prerequisites" })).toBeTruthy()
    expect(where()).toBe(PRE)
    expect(screen.getByRole('button', { name: "Payment's prerequisites" }).getAttribute('aria-pressed')).toBe('true')
    expect(document.querySelector('.library-detail.pre')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Close' }))
    expect(where()).toBe('/p/demo/library?place=2')
    expect(await screen.findByRole('heading', { name: 'Card number' })).toBeTruthy()
    // the blue mark on a tree line opens that place's, not the line's checks
    await user.click(screen.getByRole('button', { name: 'Prerequisites: 2' }))
    expect(where()).toBe('/p/demo/library?place=1&pre=1')
    expect(await screen.findByRole('heading', { name: "Sales's prerequisites" }, { timeout: 5000 })).toBeTruthy()
    // choosing the root opens the project's panel, named by the project
    const tree = screen.getByRole('tree', { name: "The library's tree" })
    await user.click(within(tree).getAllByRole('treeitem')[0])
    expect(where()).toBe('/p/demo/library?pre=1')
    const rootHead = (await screen.findByRole('heading', { name: `${boot.project.name}'s prerequisites` })).parentElement as HTMLElement
    // the root has no words of its own to edit: its head holds the × alone
    expect(within(rootHead).queryByRole('button', { name: 'Edit' })).toBeNull()
    expect(within(rootHead).getByRole('button', { name: 'Close' })).toBeTruthy()
  })

  it('draws the add form as the review does: "Cancel" then "Save"', async () => {
    const user = userEvent.setup()
    renderAt(PRE)
    expect(await screen.findByText('a test card')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Prerequisite' }))
    const acts = [...document.querySelectorAll('.place-panel-form-acts button')].map((b) => b.textContent)
    expect(acts).toEqual(['Cancel', 'Save'])
  })

  it('adds, edits and disables a prerequisite in place, with no delete', async () => {
    const user = userEvent.setup()
    const opened = renderAt(PRE, {
      'POST /api/p/{slug}/nodes/{node_id}/prerequisites': prereq(13, 'a new one'),
      'PATCH /api/p/{slug}/prerequisites/{prerequisite_id}': prereq(11, 'a test card, renamed'),
      'POST /api/p/{slug}/prerequisites/{prerequisite_id}/{state}': undefined,
    })
    expect(await screen.findByText('a test card')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /delete|remove/i })).toBeNull()
    // add: "+ Prerequisite" alone opens the three fields at the end of the list; what is required
    await user.click(screen.getByRole('button', { name: 'Prerequisite' }))
    expect((screen.getByRole('button', { name: 'Save' }) as HTMLButtonElement).disabled).toBe(true)
    await user.type(screen.getByRole('textbox', { name: 'What to prepare' }), 'a new one')
    await user.type(screen.getByRole('textbox', { name: 'Where' }), 'Settings')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.sent('POST /api/p/{slug}/nodes/{node_id}/prerequisites', '/api/p/demo/nodes/2/prerequisites')[0].body).toEqual({ title: 'a new one', location: 'Settings', reason: null }))
    expect(await findToast(/Added "a new one"; it shows before 2 checks/)).toBeTruthy()
    // edit: the three fields stand on the line, filled; Cancel leaves it as it was
    await user.click(within(rowOf('a test card')).getByRole('button', { name: 'Edit' }))
    const title = screen.getByRole('textbox', { name: 'What to prepare' }) as HTMLInputElement
    expect(title.value).toBe('a test card')
    expect((screen.getByRole('textbox', { name: 'Why' }) as HTMLInputElement).value).toBe('the payment needs one')
    await user.type(title, ', renamed')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.sent('PATCH /api/p/{slug}/prerequisites/{prerequisite_id}', '/api/p/demo/prerequisites/11')[0].body)
      .toEqual({ title: 'a test card, renamed', location: 'Settings', reason: 'the payment needs one' }))
    // disable and enable: no delete anywhere; a disabled one offers "Enable" and no "Edit"
    expect(within(rowOf('an old setup')).queryByRole('button', { name: 'Edit' })).toBeNull()
    await user.click(within(rowOf('a test card')).getByRole('button', { name: 'Disable' }))
    await waitFor(() => expect(opened.calls().includes('POST /api/p/demo/prerequisites/11/deactivate')).toBe(true))
    await user.click(within(rowOf('an old setup')).getByRole('button', { name: 'Enable' }))
    await waitFor(() => expect(opened.calls().includes('POST /api/p/demo/prerequisites/12/activate')).toBe(true))
  })

  it("shows the server's refusal of a disable, where no form is open", async () => {
    const user = userEvent.setup()
    renderAt(PRE, { 'POST /api/p/{slug}/prerequisites/{prerequisite_id}/{state}': refusal(403, 'PERMISSION_DENIED', 'You may not do this') })
    await user.click(within(await screen.findByText('a test card').then(() => rowOf('a test card'))).getByRole('button', { name: 'Disable' }))
    expect(await screen.findByText('You may not do this')).toBeTruthy()
  })

  it('lists what a place inherits with its place and how many checks it reaches', async () => {
    const user = userEvent.setup()
    renderAt(PRE)
    const inherited = await screen.findByRole('region', { name: 'Inherited' })
    // Sales' own, then the project's, each with a link to its panel and how far it reaches
    const from = within(inherited).getByRole('link', { name: 'Sales' })
    expect(from.getAttribute('href')).toBe('/p/demo/library?place=1&pre=1')
    expect(within(inherited).getByText('reaches 3 checks')).toBeTruthy()
    expect(within(inherited).getByText('an open shift')).toBeTruthy()
    const project = within(inherited).getByRole('link', { name: boot.project.name })
    expect(project.getAttribute('href')).toBe('/p/demo/library?pre=1')
    expect(within(inherited).getByText('reaches 4 checks')).toBeTruthy()
    // read only: an inherited one has no button, and the own box's rows do not list it
    expect(within(inherited).queryByRole('button')).toBeNull()
    expect(within(screen.getByRole('region', { name: 'Payment' })).queryByText('an open shift')).toBeNull()
    await user.click(from)
    expect(where()).toBe('/p/demo/library?place=1&pre=1')
  })

  it("edits a branch's name and description where they stand, the prefix fixed", async () => {
    const user = userEvent.setup()
    const opened = renderAt(PRE, { 'PATCH /api/p/{slug}/nodes/{node_id}': nodePage(nodeDetail({ id: 2, title: 'Payments' })) })
    const head = (await screen.findByRole('heading', { name: "Payment's prerequisites" })).parentElement as HTMLElement
    expect(screen.getByText('The payment screen')).toBeTruthy()
    await user.click(within(head).getByRole('button', { name: 'Edit' }))
    expect(where()).toBe('/p/demo/library?place=2&edit=place&pre=1')
    // the name stands in the title and the description in the box: fields now, the prefix still words
    const name = screen.getByRole('textbox', { name: 'Name' }) as HTMLInputElement
    expect(name.value).toBe('Payment')
    expect((screen.getByRole('textbox', { name: 'Description' }) as HTMLTextAreaElement).value).toBe('The payment screen')
    expect(screen.getByText("fixed: the checks' codes are built on it")).toBeTruthy()
    expect(screen.getByText('SAL', { selector: '.code' })).toBeTruthy()
    // Cancel turns the fields back and sends nothing
    await user.type(name, 's')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(opened.calls().some((call) => call.startsWith('PATCH '))).toBe(false)
    expect(where()).toBe(PRE)
    expect(screen.getByRole('heading', { name: "Payment's prerequisites" })).toBeTruthy()
    // saved: the name, the description and the position go to the node, and a toast says so
    await user.click(within(head).getByRole('button', { name: 'Edit' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 's')
    await pick(user, screen, 'Order among its siblings', 'First')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.sent('PATCH /api/p/{slug}/nodes/{node_id}', '/api/p/demo/nodes/2')[0].body).toEqual({ title: 'Payments', description: 'The payment screen', position: 'first' }))
    expect(await findToast(/Saved "Payments"/)).toBeTruthy()
    await waitFor(() => expect(where()).toBe(PRE))
  })

  it("writes the project's own prerequisite on the root, and opens the add fields from the right click", async () => {
    const user = userEvent.setup()
    const opened = renderAt('/p/demo/library?pre=1', { 'POST /api/p/{slug}/prerequisites': prereq(20, 'the staging server runs') })
    expect(await screen.findByText('the server runs')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Prerequisite' }))
    await user.type(screen.getByRole('textbox', { name: 'What to prepare' }), 'the staging server runs')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(opened.sent('POST /api/p/{slug}/prerequisites', '/api/p/demo/prerequisites')[0].body).toEqual({ title: 'the staging server runs', location: null, reason: null }))
    // the right click's "New prerequisite" on a place opens its panel with the fields open
    cleanup()
    renderAt('/p/demo/library?place=2')
    const branch = (await screen.findByText('Payment', { selector: '.lt .grow' })).closest('[role=treeitem]') as HTMLElement
    fireEvent.contextMenu(branch, { clientX: 40, clientY: 40 })
    await user.click(await screen.findByRole('menuitem', { name: 'New prerequisite' }))
    expect(where()).toBe('/p/demo/library?place=2&pre=new')
    expect(await screen.findByRole('textbox', { name: 'What to prepare' })).toBeTruthy()
  })
})
