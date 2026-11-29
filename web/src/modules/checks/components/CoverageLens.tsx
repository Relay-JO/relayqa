/**
 * The coverage lens of the library (docs/design-system.md § 9.1): every place by the 12 check types.
 *
 * An empty cell is a type never written for that place, which is a question and not always a mistake. A number opens its
 * place with that type's checks lit; the "+" of an empty cell writes one there. A type the whole project never wrote is
 * dimmed and struck in red.
 *
 * It is a grid with the table's roles, not an HTML table: the matrix has rotated heads, a foot and a heading row per section,
 * none of which `DataTable` (text columns) draws, and `tableGuard.test.ts` leaves the HTML table to it.
 */
import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { CHECK_TYPE_LOOK } from '../lib/checkTypes'
import { joinNames } from '../../../lib/format'
import { libraryPath } from '../../../lib/library'
import { useProject } from '../../../lib/ProjectContext'
import type { CheckTypeCode, Library, LibraryNode } from '../../../lib/types'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'

/** Draw the lens over the library's coverage. */
export function CoverageLens({ data }: { data: Library }) {
  const { boot, label, nameOf } = useProject()
  const { t, lang } = useLanguage()
  const types = boot.lookups.check_types.map(({ code }) => code as CheckTypeCode)
  const name = (type: CheckTypeCode) => nameOf(label('check_types', type)) ?? type
  const count = (id: number, type: CheckTypeCode) => data.coverage[id]?.[type] ?? 0
  const column = (type: CheckTypeCode) => data.nodes.reduce((n, node) => n + count(node.id, type), 0)
  const never = types.filter((type) => column(type) === 0)
  const total = data.nodes.reduce((n, node) => n + node.checks, 0)

  return (
    <>
      <div className="cv-lead">
        <Icon name="ti-bulb" />
        <span>
          {t('library.coverageLead')}
          {never.length > 0 && <> <b>{t('library.coverageNone', { types: joinNames(never.map(name), lang) })}</b></>}
        </span>
      </div>
      <div className="cv-wrap">
        <div className="cv" role="table" aria-label={t('library.coverage')} style={{ '--n': types.length } as CSSProperties}>
          <div className="cv-row" role="row">
            <span role="columnheader" />
            {types.map((type) => (
              <span key={type} role="columnheader" className={`cv-h ty-${CHECK_TYPE_LOOK[type].family} ${column(type) ? '' : 'none'}`}>
                <Icon name={CHECK_TYPE_LOOK[type].icon} /><span>{name(type)}</span>
              </span>
            ))}
            <span role="columnheader" className="cv-h">{t('library.all')}</span>
          </div>
          {data.nodes.map((node) => <Place key={node.id} node={node} types={types} count={count} name={name} />)}
          <div className="cv-row cv-foot" role="row">
            <span role="rowheader" className="cv-b">{t('library.project')}</span>
            {types.map((type) => <span key={type} role="cell" className={column(type) ? '' : 'none'}>{column(type) || '—'}</span>)}
            <span role="cell" className="cv-t">{total}</span>
          </div>
        </div>
      </div>
    </>
  )
}

/**
 * One place of the lens: a section heads its group, and its own checks, when it has any, stand on a root line "…" with the
 * section's name as the hint; then each branch and sub-branch under it.
 */
function Place({ node, types, count, name }: {
  node: LibraryNode
  types: CheckTypeCode[]
  count: (id: number, type: CheckTypeCode) => number
  name: (type: CheckTypeCode) => string
}) {
  const { slug } = useProject()
  const { t } = useLanguage()
  return (
    <>
      {node.depth === 0 && <div className="cv-row" role="row"><span role="rowheader" className="cv-section">{node.title}</span></div>}
      {(node.depth > 0 || node.checks > 0) && (
        <div className={`cv-row ${node.depth === 2 ? 'sub' : ''}`} role="row">
          <span role="rowheader" className="cv-b">
            {node.depth === 0
              ? <Hint text={t('library.ownRow', { section: node.title })}><span><Icon name="ti-folder-root" />…</span></Hint>
              : <>{node.depth === 2 && <Icon name="ti-corner-down-left" />}{node.title}</>}
          </span>
          {types.map((type) => {
            const n = count(node.id, type)
            return (
              <span key={type} role="cell">
                {n > 0
                  ? <Link className={`cv-n ty-${CHECK_TYPE_LOOK[type].family}`} to={libraryPath(slug, { place: node.id, type })}>{n}</Link>
                  : (
                    <Link className="cv-gap" aria-label={t('library.writeIn', { type: name(type), place: node.title })}
                      to={libraryPath(slug, { place: node.id, isNew: true, type })}><Icon name="ti-plus" /></Link>
                  )}
              </span>
            )
          })}
          <span role="cell" className="cv-t">{node.checks}</span>
        </div>
      )}
    </>
  )
}
