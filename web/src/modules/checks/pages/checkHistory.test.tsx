// checkHistory.test.tsx: the check page's card of the earlier results of the round in view: under
// the result form, newest first, each folded to its head, the ones past the third behind "more".
import { cleanup, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { CheckDetail, Result } from '../../../lib/types'
import { checkDetail, result } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'
import { CheckPage } from './CheckPage'

/** The check page for a check whose answer carries these earlier results. */
function renderCheck(over: Partial<CheckDetail>) {
  openAt('/p/demo/checks/USR-001', { check: <CheckPage /> }, { 'GET /api/p/{slug}/checks/{code}': { ...checkDetail, ...over } })
}

/** An earlier result saved at a minute of the hour, by a tester. */
const earlier = (minute: number, over: Partial<Result> = {}): Result =>
  result({ tested: { at: `2026-10-06T10:${String(minute).padStart(2, '0')}:00+00:00`, by: `tester-${minute}`, agent: false }, ...over })

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('the earlier results of the round in view', () => {
  it('the earlier results of the round show under the latest, newest first', async () => {
    const newest = earlier(30, { result: 'note', severity: 'major', note: 'second try' })
    const oldest = earlier(10, { result: 'fail', severity: null, note: 'first try' })
    renderCheck({ current_result: earlier(40, { result: 'pass' }), earlier_results: [newest, oldest] })
    const card = (await screen.findByRole('heading', { name: /Earlier in round 1/ })).closest('.card') as HTMLElement
    const heads = within(card).getAllByRole('button')
    expect(heads.map((h) => h.textContent)).toEqual([
      expect.stringContaining('tester-30'), expect.stringContaining('tester-10'),
    ])
    expect(heads[0].textContent).toContain('Note')
    expect(heads[0].textContent).toContain('Major')
    expect(heads[1].textContent).toContain('Fail')
    expect(card.textContent).toContain('second try')
    expect(card.textContent).toContain('first try')
    // the card sits under the result form, in the same column
    const form = screen.getByRole('textbox', { name: 'Your note' }).closest('.card') as HTMLElement
    expect(form.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('a check with one result shows no earlier ones', async () => {
    renderCheck({ current_result: earlier(40, { result: 'pass' }), earlier_results: [] })
    await screen.findByText('اكتب 3 أحرف')
    expect(screen.queryByRole('heading', { name: /Earlier in round/ })).toBeNull()
  })

  it('an earlier result on an older text says the text changed', async () => {
    const current = { ...checkDetail.current, version: 2 }
    renderCheck({
      current, versions: [checkDetail.current, current], current_result: earlier(40, { check_version: 2 }),
      earlier_results: [earlier(30, { check_version: 2 }), earlier(10, { check_version: 1 })],
    })
    const card = (await screen.findByRole('heading', { name: /Earlier in round 1/ })).closest('.card') as HTMLElement
    const [onCurrentText, onOlderText] = within(card).getAllByRole('button').map((h) => h.closest('.ev') as HTMLElement)
    expect(within(onOlderText).getByText('On an earlier text')).toBeTruthy()
    expect(within(onCurrentText).queryByText('On an earlier text')).toBeNull()
  })

  it('shows three and keeps the rest behind "more"', async () => {
    const five = [50, 40, 30, 20, 10].map((m) => earlier(m, { result: 'fail' }))
    renderCheck({ current_result: earlier(55), earlier_results: five })
    const card = (await screen.findByRole('heading', { name: /Earlier in round 1/ })).closest('.card') as HTMLElement
    expect(card.querySelectorAll('.ev')).toHaveLength(3)
    await userEvent.setup().click(within(card).getByRole('button', { name: '2 more' }))
    expect(card.querySelectorAll('.ev')).toHaveLength(5)
    expect(within(card).queryByRole('button', { name: /more$/ })).toBeNull()
  })
})
