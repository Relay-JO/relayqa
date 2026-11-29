/**
 * The routes of a test: each page named in `pages` at its address from the table of pages (`lib/pages.ts`), drawn with
 * the element the test gives it, inside the app's frame (`AppShell`) as the app draws it. A page inside a project is a
 * child of `/p/:slug`, which draws `shell` (the test's `<Layout />`, which waits for the project's frame) and only the
 * page itself when the test gives none.
 *
 * A page the table has no row for is a type error, and an address is never written in a test's route table.
 */
import { isValidElement, type ReactElement } from 'react'
import { Outlet, Route, Routes } from 'react-router-dom'

import { AppShell } from '../components/Layout'
import { inShell, patternsOf, type PageId } from '../lib/pages'

/** What a test draws a page with: one element for both of its addresses, or one for each. */
export type TestPage = ReactElement | { outside?: ReactElement; project?: ReactElement }

/** The pages of a test, by name, each drawn with the element the test gives it. */
export type TestPages = Partial<Record<PageId, TestPage>>

/** Return the element a test gives one address of a page, or undefined when it gives none. */
function elementAt(page: TestPage, where: 'outside' | 'project'): ReactElement | undefined {
  return isValidElement(page) ? page : page[where]
}

/** Draw the routes of a test, in the app's shape: the frame (`AppShell`) around every page `inShell`. */
export function TestRoutes({ pages, shell }: { pages: TestPages; shell?: ReactElement }) {
  const ids = Object.keys(pages) as PageId[]
  /** The test's pages outside every project, inside the frame or outside it. */
  const outside = (framed: boolean) => ids.flatMap((id) => {
    const { outside: path } = patternsOf(id)
    const element = path === null || inShell(id) !== framed ? undefined : elementAt(pages[id]!, 'outside')
    return element ? [<Route key={id} path={path as string} element={element} />] : []
  })
  return (
    <Routes>
      {outside(false)}
      <Route element={<AppShell />}>
        {outside(true)}
        <Route path="/p/:slug" element={shell ?? <Outlet />}>
          {ids.flatMap((id) => {
            const { project } = patternsOf(id)
            const element = project === null ? undefined : elementAt(pages[id]!, 'project')
            if (!element) return []
            return [project === ''
              ? <Route key={id} index element={element} />
              : <Route key={id} path={project as string} element={element} />]
          })}
        </Route>
      </Route>
    </Routes>
  )
}
