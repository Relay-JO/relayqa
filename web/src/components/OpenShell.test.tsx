// OpenShell.test.tsx: the shell of the open check and ticket (docs/design-system.md §§ 9.3, 5.3). A list page links into a page drawn in the shell by an OpenLink; the way back returns to the list with the
// item ringed, Esc goes back unless the focus is in a field, the pinned bar shows once the head has left the view, and
// the foot is the last thing in the column.
import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { useHere, useWayBack, type Origin } from '../lib/wayBack'
import { settle, stubFetch } from '../test/fixtures'
import { ANSWERS } from '../test/pageAnswers'
import { TestRoutes } from '../test/testRoutes'
import { OpenLink } from './OpenLink'
import { OpenShell } from './OpenShell'

/** The list page: it says where it stands and links into the check; it shows what the way back handed it. */
function ListPage() {
  const here = useHere('My tasks', 'ti-inbox')
  const state = useLocation().state as { was?: string } | null
  return (
    <div>
      <span>list page</span>
      <span data-testid="was">{state?.was ?? 'none'}</span>
      <OpenLink to={pathOf('check', { slug: 'demo', code: 'SAL-007' })} here={here}>open SAL-007</OpenLink>
    </div>
  )
}

const ROUND: Origin = { to: '/p/demo', label: 'Round 2', icon: 'ti-layout-grid', scroll: 0 }

/** The open page: the shell around a head, a field in the body and a foot. */
function CheckPage() {
  const back = useWayBack(ROUND, 'SAL-007')
  return (
    <OpenShell back={back} strip={<span>strip</span>} pin={<span>pinned</span>} head={<h1>SAL-007</h1>}
      foot={<button type="button">Save</button>} moveKey="SAL-007" direction="none">
      <input aria-label="note" />
    </OpenShell>
  )
}

/** Draw the list and the check, starting on the list or on the check as a reload would. */
function renderAt(path: string) {
  stubFetch(ANSWERS)
  return render(
    <LanguageProvider><MemoryRouter initialEntries={[path]}>
      <TestRoutes pages={{ tasks: <ListPage />, check: <CheckPage /> }} />
    </MemoryRouter></LanguageProvider>,
  )
}

/** An IntersectionObserver that jsdom lacks: the test calls the callback of the last one made. */
let report: (entry: Partial<IntersectionObserverEntry>) => void

beforeEach(() => {
  vi.stubGlobal('IntersectionObserver', class {
    constructor(callback: IntersectionObserverCallback) {
      report = (entry) => callback([entry as IntersectionObserverEntry], this as unknown as IntersectionObserver)
    }
    observe() {}
    disconnect() {}
  })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('the open page shell', () => {
  it('names the page it was opened from and returns there with the item ringed', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/tasks')
    await user.click(screen.getByText('open SAL-007'))
    const back = screen.getByRole('button', { name: 'Back to My tasks' })
    expect(back.textContent).toBe('My tasks')
    await user.click(back)
    expect(screen.getByText('list page')).toBeTruthy()
    expect(screen.getByTestId('was').textContent).toBe('SAL-007')
  })

  it('falls back to the page default when the page was opened with no link, as a reload is', async () => {
    renderAt(pathOf('check', { slug: 'demo', code: 'SAL-007' }))
    expect(screen.getByRole('button', { name: 'Back to Round 2' })).toBeTruthy()
    await settle()
  })

  it('goes back on Esc, but not while the focus is in a field', async () => {
    const user = userEvent.setup()
    renderAt('/p/demo/tasks')
    await user.click(screen.getByText('open SAL-007'))
    // in the field, Esc leaves the field and stays on the page
    const field = screen.getByLabelText('note')
    await user.click(field)
    await user.keyboard('{Escape}')
    expect(document.activeElement).not.toBe(field)
    expect(screen.queryByText('list page')).toBeNull()
    // the second Esc, with the focus out of the field, goes back
    await user.keyboard('{Escape}')
    expect(screen.getByText('list page')).toBeTruthy()
  })

  it('does not go back on Esc while a menu is open on the page', async () => {
    const user = userEvent.setup()
    renderAt(pathOf('check', { slug: 'demo', code: 'SAL-007' }))
    const menu = document.body.appendChild(document.createElement('div'))
    menu.setAttribute('role', 'menu')
    await user.keyboard('{Escape}')
    expect(screen.getByRole('heading', { name: 'SAL-007' })).toBeTruthy()
    menu.remove()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('heading', { name: 'SAL-007' })).toBeNull()
  })

  it('shows the pinned bar once the head leaves the view', async () => {
    renderAt(pathOf('check', { slug: 'demo', code: 'SAL-007' }))
    const bar = () => document.querySelector('.open-pin-bar')!
    expect(bar().hasAttribute('inert')).toBe(true)
    // the sentinel below the window's bottom: the head is not gone, it is just tall
    act(() => report({ isIntersecting: false, boundingClientRect: { top: 900 } as DOMRectReadOnly, rootBounds: { top: 0 } as DOMRectReadOnly }))
    expect(bar().hasAttribute('inert')).toBe(true)
    // the sentinel above the strip's line: the head has scrolled away under it
    act(() => report({ isIntersecting: false, boundingClientRect: { top: -5 } as DOMRectReadOnly, rootBounds: { top: 0 } as DOMRectReadOnly }))
    expect(bar().hasAttribute('inert')).toBe(false)
    expect(document.querySelector('.open-pin')!.classList.contains('show')).toBe(true)
    // back in view
    act(() => report({ isIntersecting: true, boundingClientRect: { top: 40 } as DOMRectReadOnly, rootBounds: { top: 0 } as DOMRectReadOnly }))
    expect(bar().hasAttribute('inert')).toBe(true)
    await settle()
  })

  it('keeps the foot after the body, at the bottom', async () => {
    renderAt(pathOf('check', { slug: 'demo', code: 'SAL-007' }))
    const column = document.querySelector('.open-focus')!
    expect(column.lastElementChild!.classList.contains('open-foot')).toBe(true)
    expect(column.lastElementChild!.textContent).toBe('Save')
    expect(column.querySelector('.open-body')).toBeTruthy()
    await settle()
  })
})
