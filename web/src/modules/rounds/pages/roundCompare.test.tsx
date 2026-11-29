// roundCompare.test.tsx: the comparison of two rounds (docs/design-system.md § 9.4): a page of the full
// width, a tab for each change, every check read once. The two rounds and the tab live in the address, and the page's
// one read answers for them. The regression opens first with its ticket, and a warning says when the environments differ.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { CompareResult } from '../../../lib/types'
import { brief } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { RoundComparePage } from './RoundComparePage'

/** A round as a link shows it. */
const round = (number: number, over: Partial<CompareResult['round_a']> = {}): CompareResult['round_a'] => ({
  id: number, number, title: `Round ${number}`, build: null, environment: null, ...over,
})

/** The comparison of round 1 with round 2 over one fixed check and one regression with its ticket. */
const COMPARED: CompareResult = {
  round_a: round(1), round_b: round(2), environment_a: null, environment_b: null, same_environment: true,
  rounds: [round(3), round(2), round(1)],
  rows: [
    { code: 'CUS-001', element: 'Search by phone', result_a: 'pass', result_b: 'fail', change: 'regression', ticket: brief({ code: 'BUG-005', title: 'No search' }) },
    { code: 'SAL-016', element: 'Print the receipt', result_a: 'fail', result_b: 'pass', change: 'fixed', ticket: null },
  ],
}

/** Say where the router stands: the address the page's selects write. */
function Where() {
  const { pathname, search } = useLocation()
  return <div data-testid="where">{pathname}{search}</div>
}

/** Open the comparison at `path`, the stand-in answering each read of it by `answer` from the read's query string. */
function renderCompare(path = '/p/demo/rounds/compare?a=1&b=2', answer: (query: string) => CompareResult = () => COMPARED, state?: unknown) {
  const [pathname, search = ''] = path.split('?')
  return openAt({ pathname, search: search && `?${search}`, state }, { roundCompare: <><RoundComparePage /><Where /></> }, {
    'GET /api/p/{slug}/rounds/compare': ({ url }) => answer(url.search),
  })
}

/** Return the comparison reads the page has sent, by their query string. */
const compareReads = (fetched: ReturnType<typeof renderCompare>) =>
  fetched.sent('GET /api/p/{slug}/rounds/compare').map(({ url }) => url.search.slice(1))

/** Open the comparison's tab whose name starts with this text, and return its list. */
const tabOf = async (name: string) => {
  await userEvent.click(await screen.findByRole('tab', { name: new RegExp(`^${name}`) }))
  return screen.getByRole('tabpanel')
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('the comparison page', () => {
  it('opens on Regression, its ticket beside it', async () => {
    renderCompare()
    expect(await screen.findByRole('heading', { name: 'Compare two rounds' })).toBeTruthy()
    await screen.findByRole('link', { name: 'CUS-001' })
    expect(screen.getAllByRole('tab').map((x) => x.textContent)).toEqual(['Regression1', 'Fixed1', 'Changed0', 'Second only0', 'First only0', 'Same0'])
    expect(screen.getByRole('tab', { name: /^Regression/ }).getAttribute('aria-selected')).toBe('true')
    const panel = screen.getByRole('tabpanel')
    const rows = Array.from(panel.querySelectorAll('tbody tr')) as HTMLElement[]
    expect(rows).toHaveLength(1)
    expect(within(rows[0]).getByRole('link', { name: 'CUS-001' })).toBeTruthy()
    expect(within(rows[0]).getByRole('link', { name: /BUG-005/ })).toBeTruthy()
    // the change is not a tag above the list: the chosen tab takes the change's tone
    expect(panel.querySelector('.report-sub')).toBeNull()
    expect(screen.getByRole('tab', { name: /^Regression/ }).classList.contains('t-danger')).toBe(true)
    expect(screen.getByRole('tab', { name: /^Fixed/ }).classList.contains('t-success')).toBe(true)
    expect(document.querySelector('.shell-page')!.classList.contains('full')).toBe(true)
  })

  it('a select changes the address, and the page reads once more for it', async () => {
    const user = userEvent.setup()
    const fetched = renderCompare()
    await screen.findByRole('link', { name: 'CUS-001' })
    await user.click(screen.getByRole('button', { name: /First round/ }))
    await user.click(await screen.findByRole('option', { name: /Round 3/ }))
    await waitFor(() => expect(screen.getByTestId('where').textContent).toBe('/p/demo/rounds/compare?a=3&b=2'))
    await waitFor(() => expect(compareReads(fetched)).toEqual(['a=1&b=2&all=true', 'a=3&b=2&all=true']))
  })

  it('a select keeps the tab in the address', async () => {
    const user = userEvent.setup()
    renderCompare('/p/demo/rounds/compare?a=1&b=2&tab=fixed')
    await screen.findByRole('link', { name: 'SAL-016' })
    await user.click(screen.getByRole('button', { name: /First round/ }))
    await user.click(await screen.findByRole('option', { name: /Round 3/ }))
    await waitFor(() => expect(screen.getByTestId('where').textContent).toBe('/p/demo/rounds/compare?a=3&b=2&tab=fixed'))
  })

  it('warns when the two rounds checked different environments', async () => {
    renderCompare('/p/demo/rounds/compare?a=1&b=2', () => ({
      ...COMPARED, environment_a: 'Windows 10', environment_b: 'Windows 11', same_environment: false,
    }))
    expect(await screen.findByText(/The two rounds checked different environments: .*Windows 10.* and .*Windows 11.*\./)).toBeTruthy()
  })

  it('says nothing about environments when they are the same', async () => {
    renderCompare()
    await screen.findByRole('link', { name: 'CUS-001' })
    expect(screen.queryByText(/different environments/)).toBeNull()
  })

  it('the page reads every check once, and Same holds the unchanged', async () => {
    const everything: CompareResult = {
      ...COMPARED, rows: [...COMPARED.rows, { code: 'SAL-001', element: 'Open the till', result_a: 'pass', result_b: 'pass', change: 'same', ticket: null }],
    }
    const fetched = renderCompare('/p/demo/rounds/compare?a=1&b=2', () => everything)
    await screen.findByRole('link', { name: 'CUS-001' })
    const same = within(await tabOf('Same')).getByRole('link', { name: 'SAL-001' }).closest('tr') as HTMLElement
    expect(within(same).getByText('Open the till')).toBeTruthy()
    expect(compareReads(fetched)).toEqual(['a=1&b=2&all=true'])
  })

  it('a check one round alone recorded shows its words and a dash for the round that has no result', async () => {
    renderCompare('/p/demo/rounds/compare?a=1&b=2', () => ({
      ...COMPARED,
      rows: [
        { code: 'SAL-020', element: 'Void a sale', result_a: null, result_b: 'pass', change: 'new', ticket: null },
        { code: 'SAL-021', element: 'Reprint', result_a: 'fail', result_b: null, change: 'gone', ticket: null },
      ],
    }))
    await screen.findByRole('tab', { name: /^Second only/ })
    const added = await tabOf('Second only')
    const addedRow = within(added).getByRole('link', { name: 'SAL-020' }).closest('tr') as HTMLElement
    expect(within(addedRow).getByText('—')).toBeTruthy()
    const dropped = await tabOf('First only')
    expect(within(dropped).getByRole('link', { name: 'SAL-021' })).toBeTruthy()
  })

  it('with no round in the address it names none, and the server picks the pair', async () => {
    const fetched = renderCompare('/p/demo/rounds/compare')
    await screen.findByRole('link', { name: 'CUS-001' }, { timeout: 5000 })
    expect(compareReads(fetched)).toEqual(['all=true'])
  })

  it('the tab stands in the address', async () => {
    const user = userEvent.setup()
    renderCompare('/p/demo/rounds/compare?a=1&b=2&tab=fixed')
    await screen.findByRole('link', { name: 'SAL-016' })
    expect(screen.getByRole('tab', { name: /^Fixed/ }).getAttribute('aria-selected')).toBe('true')
    expect(within(screen.getByRole('tabpanel')).getByRole('link', { name: 'SAL-016' })).toBeTruthy()
    await user.click(screen.getByRole('tab', { name: /^Regression/ }))
    expect(screen.getByTestId('where').textContent).toBe('/p/demo/rounds/compare?a=1&b=2&tab=regression')
  })

  it('a tab chosen keeps the way back', async () => {
    const user = userEvent.setup()
    const from = [{ to: '/p/demo/tickets?kind=bug', label: 'Tickets', icon: 'ti-list-check', scroll: 0 }]
    renderCompare('/p/demo/rounds/compare?a=1&b=2', undefined, { from })
    await screen.findByRole('link', { name: 'CUS-001' })
    await user.click(screen.getByRole('tab', { name: /^Fixed/ }))
    expect(screen.getByRole('button', { name: 'Back to Tickets' })).toBeTruthy()
  })

  it('a long list is paged', async () => {
    const user = userEvent.setup()
    const same = Array.from({ length: 11 }, (_, i) => ({
      code: `SAL-${100 + i}`, element: `Check ${i}`, result_a: 'pass' as const, result_b: 'pass' as const, change: 'same' as const, ticket: null,
    }))
    renderCompare('/p/demo/rounds/compare?a=1&b=2', () => ({ ...COMPARED, rows: same }))
    const panel = await tabOf('Same')
    expect(panel.querySelectorAll('tbody tr')).toHaveLength(10)
    expect(screen.getByText('1–10 of 11')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Page 2' }))
    const second = screen.getByRole('tabpanel')
    expect(second.querySelectorAll('tbody tr')).toHaveLength(1)
    expect(within(second).getByRole('link', { name: 'SAL-110' })).toBeTruthy()
    await user.click(screen.getByRole('tab', { name: /^Regression/ }))
    await tabOf('Same')
    expect(screen.getByText('1–10 of 11')).toBeTruthy()
  })
})
