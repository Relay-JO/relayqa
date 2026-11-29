// testRoutes.test.tsx: the helper draws each page at the address the table gives it, and nowhere else.
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Outlet } from 'react-router-dom'
import { afterEach, vi } from 'vitest'

import { LanguageProvider } from '../i18n/language'
import { settle, stubFetch } from './fixtures'
import { ANSWERS } from './pageAnswers'
import { TestRoutes } from './testRoutes'

/** Draw the routes at an address, inside the app's frame, which reads the bell and the project's frame. */
function at(path: string, routes: Parameters<typeof TestRoutes>[0]) {
  stubFetch(ANSWERS)
  return render(<LanguageProvider><MemoryRouter initialEntries={[path]}><TestRoutes {...routes} /></MemoryRouter></LanguageProvider>)
}

afterEach(() => vi.unstubAllGlobals())

describe('TestRoutes', () => {
  it('draws a page outside every project at its address', () => {
    at('/sign-in', { pages: { signIn: <p>sign in</p>, projects: <p>my projects</p> } })
    expect(screen.getByText('sign in')).toBeTruthy()
  })

  it('draws a project page inside the shell, and the first page at the project address', async () => {
    const shell = <div>shell <Outlet /></div>
    at('/p/demo/tickets/BUG-001', { shell, pages: { ticket: <p>a ticket</p>, round: <p>the dashboard</p> } })
    expect(screen.getByText('a ticket')).toBeTruthy()
    expect(screen.getByText(/shell/)).toBeTruthy()
    await settle()
  })

  it('draws a page at both addresses with one element each when the test gives two', async () => {
    const pages = { account: { outside: <p>bare account</p>, project: <p>project account</p> } }
    at('/account', { pages })
    expect(screen.getByText('bare account')).toBeTruthy()
    at('/p/demo/account', { pages })
    expect(screen.getByText('project account')).toBeTruthy()
    await settle()
  })

  it('refuses at compile time a page the table has no row for', () => {
    // @ts-expect-error `nowhere` is not a name in the table of pages
    void (<TestRoutes pages={{ nowhere: <p>x</p> }} />)
  })
})
