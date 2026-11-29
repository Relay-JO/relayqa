/**
 * The one table of the tool.
 *
 * Each column says what kind of value it holds, and the kind decides how the column behaves, so a long text never
 * squeezes its neighbours or stretches its row:
 *
 * - code · badge · num · date · fit: never wrap, take the width of their content.
 * - text: at least a readable width, cut at two lines, the whole text in a tooltip when it is cut.
 * - long: like text, wider, for notes and titles.
 * - progress: room for a progress bar.
 * - wrap: text meant to be read whole (a reference table): a readable width, never cut.
 * - auto: never wraps, and takes its share of the table's free width by what it holds, as the members' tables do; no column of such a table swallows the rest.
 *
 * A row may open a page: the table takes its link and draws it, as a real link (underlined, reached with the keyboard),
 * in the column named for it. A click anywhere else on the row follows the same link, while another link or a button
 * inside the row keeps its own job. Pages never wire a row click themselves. No page writes `<table>` itself
 * (tableGuard.test.ts).
 *
 * At a phone's width the table is a list of rows (docs/design-system.md § 4.4): every cell carries its column's name in
 * `data-column`, and table.css writes it before the cell. So no page writes a phone layout of its own.
 */
import type { HTMLAttributes, MouseEvent, ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { Hint } from './Hint'

/** A column's kind: it sets the column's alignment and width. */
export type ColumnKind = 'code' | 'badge' | 'num' | 'date' | 'fit' | 'text' | 'long' | 'progress' | 'wrap' | 'auto'

/**
 * One column: its header, its kind, and what a row shows in it.
 *
 * For a text column whose cell is not a plain string, it also carries the text shown in the tooltip.
 */
export interface Column<R> {
  key: string
  header: ReactNode
  kind: ColumnKind
  cell: (row: R) => ReactNode
  hover?: (row: R) => string | null | undefined
}

/** Where a row leads: the page, the navigation state it carries, and the column that holds the link. */
export interface RowLink<R> {
  to: (row: R) => string
  state?: (row: R) => unknown
  column: string
}

/** The column kinds whose cell is cut at two lines. */
const CLAMPED: ColumnKind[] = ['text', 'long']

/** Return a column's name as a cell carries it for the list form; a column whose header is no text has none. */
const columnName = (header: ReactNode) => (typeof header === 'string' && header ? header : undefined)

/** Return whether a click landed on something with its own job (a link, a button, a field). */
const ownClick = (e: MouseEvent) => !!(e.target as HTMLElement).closest('a, button, input, select, textarea, [role="button"]')

/**
 * A table whose columns declare their kind; the kind sets alignment and width.
 *
 * @param link - where a row leads, when it does.
 * @param noHead - hide the head row (a short list).
 * @param before - full-width rows placed before a row (group titles).
 * @param after - a full-width row placed under a row (a form opened in place).
 * @param rowProps - the events or attributes a row of a page's own kind takes (a row that is dropped on).
 */
export function DataTable<R>({ rows, columns, rowKey, link, rowClass, noHead, className, before, after, rowProps }: {
  rows: R[]
  columns: Column<R>[]
  rowKey: (row: R) => string | number
  link?: RowLink<R>
  rowClass?: (row: R) => string
  noHead?: boolean
  className?: string
  before?: (row: R, index: number) => ReactNode
  after?: (row: R, index: number) => ReactNode
  rowProps?: (row: R) => HTMLAttributes<HTMLTableRowElement>
}) {
  const navigate = useNavigate()
  const span = columns.length
  return (
    // a table wider than its card scrolls sideways inside it, never past it
    <div className="table-scroll"><table className={`data-table ${className ?? ''}`}>
      {!noHead && (
        <thead><tr>
          {columns.map((c) => <th key={c.key} className={`col-${c.kind}`}>{c.header}</th>)}
        </tr></thead>
      )}
      <tbody>
        {rows.map((row, i) => {
          const key = rowKey(row)
          const group = before?.(row, i)
          const under = after?.(row, i)
          const to = link?.to(row)
          const state = link?.state?.(row)
          const click = to ? (e: MouseEvent) => { if (!ownClick(e)) navigate(to, { state }) } : undefined
          return [
            group ? <tr key={`group-${key}`} className="group-row"><td colSpan={span}>{group}</td></tr> : null,
            <tr key={key} className={`${click ? 'link' : ''} ${rowClass?.(row) ?? ''}`} onClick={click} {...rowProps?.(row)}>
              {columns.map((c) => {
                const shown = c.cell(row)
                const content = to && c.key === link?.column ? <Link className="row-link" to={to} state={state}>{shown}</Link> : shown
                const name = columnName(c.header)
                if (!CLAMPED.includes(c.kind)) return <td key={c.key} className={`col-${c.kind}`} data-column={name}>{content}</td>
                const hover = c.hover ? c.hover(row) : typeof shown === 'string' ? shown : undefined
                return <td key={c.key} className={`col-${c.kind}`} data-column={name}><Hint text={hover} ifCut block><div className="clamp">{content}</div></Hint></td>
              })}
            </tr>,
            under ? <tr key={`after-${key}`} className="after-row"><td colSpan={span}>{under}</td></tr> : null,
          ]
        })}
      </tbody>
    </table></div>
  )
}

