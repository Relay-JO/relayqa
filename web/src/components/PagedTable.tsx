import type { ReactNode } from 'react'

import { DataTable, type Column } from './DataTable'
import { Empty } from './Layout'
import { Pager } from './Pager'
import { pageOf, ROOT_SIZES, type Paging } from '../lib/paging'

/** One tab's list: its table on the page shown, the pager under it, or "None." (design-system.md § 9.4). */
export function PagedTable<R>({ rows, paging, onPaging, empty, className, ...table }: {
  rows: R[]
  paging: Paging
  onPaging: (paging: Paging) => void
  empty: string
  rowKey: (row: R) => string | number
  columns: Column<R>[]
  /** A class beside the list's own. */
  className?: string
  rowClass?: (row: R) => string
  /** A full-width row placed under a row (a form opened in place). */
  after?: (row: R, index: number) => ReactNode
}) {
  if (rows.length === 0) return <Empty>{empty}</Empty>
  const { from, to } = pageOf(rows.length, paging)
  return (
    <>
      <DataTable className={`report-list ${className ?? ''}`} rows={rows.slice(from, to)} {...table} />
      <Pager total={rows.length} paging={paging} sizes={ROOT_SIZES} onChange={onPaging} />
    </>
  )
}
