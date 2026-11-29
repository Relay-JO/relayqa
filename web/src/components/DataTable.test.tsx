// DataTable.test.tsx: a row that leads to a page carries a real link in its named column, a click elsewhere on the row
// follows it, and another link inside the row keeps its own job. Every cell carries its
// column's name, which the list form of a phone's width shows before it.
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, MemoryRouter } from 'react-router-dom'
import { afterEach, vi } from 'vitest'

import { LanguageProvider, LANGS, translate } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { settle, stubFetch } from '../test/fixtures'
import { ANSWERS } from '../test/pageAnswers'
import { TestRoutes } from '../test/testRoutes'
import { DataTable } from './DataTable'

interface Row { code: string; title: string; other: string }
const rows: Row[] = [{ code: 'USR-001', title: 'Password', other: 'BUG-001' }]

afterEach(() => vi.unstubAllGlobals())

/** Render the table at the project's first page, with the two pages its links lead to, inside the app's frame. */
function renderTable() {
  stubFetch(ANSWERS)
  render(
    <LanguageProvider><MemoryRouter initialEntries={['/p/demo']}>
      <TestRoutes pages={{
        round: <DataTable rows={rows} rowKey={(r) => r.code} link={{ to: (r) => pathOf('check', { slug: 'demo', code: r.code }), column: 'code' }} columns={[
          { key: 'code', header: 'Code', kind: 'code', cell: (r) => <span className="code">{r.code}</span> },
          { key: 'title', header: 'Title', kind: 'text', cell: (r) => r.title },
          { key: 'other', header: 'Ticket', kind: 'code', cell: (r) => <Link className="code" to={pathOf('ticket', { slug: 'demo', code: r.other })}>{r.other}</Link> },
        ]} />,
        check: <p>check page</p>, ticket: <p>ticket page</p>,
      }} />
    </MemoryRouter></LanguageProvider>,
  )
}

describe('DataTable as a list of rows', () => {
  // at a phone's width table.css writes each cell's column name before it, from data-column
  it.each(LANGS)('every cell carries its column\'s name, in "%s"', (lang) => {
    const name = translate(lang, 'common.name')
    const description = translate(lang, 'common.description')
    render(
      <MemoryRouter>
        <DataTable rows={rows} rowKey={(r) => r.code} columns={[
          { key: 'title', header: name, kind: 'text', cell: (r) => r.title },
          { key: 'code', header: description, kind: 'code', cell: (r) => r.code },
          { key: 'actions', header: '', kind: 'auto', cell: () => <button type="button">x</button> },
        ]} />
      </MemoryRouter>,
    )
    const cells = [...document.querySelectorAll('tbody td')].map((td) => td.getAttribute('data-column'))
    expect(name).not.toBe(description)
    // a column with no header (a row's buttons) has no name to carry
    expect(cells).toEqual([name, description, null])
  })
})

describe('DataTable row link', () => {
  it('draws the link in its column, so the keyboard reaches it', async () => {
    renderTable()
    expect(screen.getByRole('link', { name: 'USR-001' }).getAttribute('href')).toBe('/p/demo/checks/USR-001')
    await settle()
  })

  it('a click elsewhere on the row follows the row link', async () => {
    renderTable()
    await userEvent.click(screen.getByText('Password'))
    expect(screen.getByText('check page')).toBeTruthy()
  })

  it('another link inside the row keeps its own job', async () => {
    renderTable()
    await userEvent.click(screen.getByRole('link', { name: 'BUG-001' }))
    expect(screen.getByText('ticket page')).toBeTruthy()
  })
})
