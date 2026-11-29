/**
 * The checks' column of the library (docs/design-system.md § 9.1): the place chosen, its buttons, the strip of the 12 check
 * types and the checks it holds.
 *
 * The strip shows what was never written: a written type is lit in its family's colour with its count, a missing one is
 * dimmed and dashed. Each check is a line with its code, its type's icon, its title and a dot for each mark.
 */
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { CHECK_TYPE_LOOK } from '../lib/checkTypes'
import { fmtShort } from '../../../lib/format'
import { libraryPath, type LibraryView } from '../../../lib/library'
import { useProject } from '../../../lib/ProjectContext'
import type { Library, LibraryCheck, LibraryNode } from '../../../lib/types'
import { ActionMenu } from '../../../components/ActionMenu'
import { Icon } from '../../../components/Icon'
import type { LineHandlers, LineMenu, MenuAct } from '../../../components/PopupMenu'
import { Hint } from '../../../components/Hint'
import { TypeStrip } from './TypeStrip'
import { TypeIcon } from './TypeMark'

/**
 * Draw the column.
 *
 * @param place - the node chosen, or null for the root.
 * @param parent - the node above the place, for the line under a sub-branch's title.
 * @param loading - the read of this place has not come back yet.
 * @param chosen - the code of the check open in the other card.
 * @param placeMenu - what the "⋯" offers for this place.
 * @param pre - the place's prerequisites are open in the other card; the blue button is pressed.
 * @param onPre - the blue button's click: open the place's prerequisites, or close them.
 * @param onType - a written type's click: it lights its checks, or unlights them when it is lit (null).
 * @param onNewBranch - the "+ Branch" of a section with nothing in it.
 * @param menuOf - the right click's menu of a check.
 */
export function PlaceChecks({ data, place, parent, view, loading, chosen, hasBranches, placeMenu, pre, onPre, onType, onNewBranch, menuOf, bind }: {
  data: Library
  place: LibraryNode | null
  parent: LibraryNode | null
  view: LibraryView
  loading: boolean
  chosen: string | null
  hasBranches: boolean
  placeMenu: MenuAct[]
  pre: boolean
  onPre: () => void
  onType: (type: string | null) => void
  onNewBranch: () => void
  menuOf: (code: string) => LineMenu
  bind: (build: () => LineMenu) => LineHandlers
}) {
  const { slug, boot, label, nameOf } = useProject()
  const { t, tn } = useLanguage()
  const checks = loading ? [] : data.checks
  const counts = place ? data.coverage[place.id] ?? {} : {}
  const lit = view.type ? nameOf(label('check_types', view.type)) : undefined
  const section = place?.depth === 0
  // a section with no check of its own has no strip: its checks live in its branches
  const strip = place !== null && (place.depth > 0 || checks.length > 0)
  const newCheck = place ? libraryPath(slug, { place: place.id, isNew: true }) : ''
  const sub = place === null ? t('library.rootSub')
    : section ? `${t('library.ownChecks', { checks: tn('count.checks', checks.length) })} · ${place.code_prefix ?? ''}`
      : t('library.placeLine', { checks: tn('count.checks', checks.length), where: parent?.title ?? '' })

  return (
    <div className="library-pane-body">
      <div className="library-ph">
        <span className="grow">
          <b>{place?.title ?? boot.project.name}</b>
          <small>{sub}{lit && ` · ${t('library.lit', { type: lit })}`}</small>
        </span>
        {place && (
          <>
            <Link className="btn sm" to={newCheck}><Icon name="ti-plus" />{t('library.check')}</Link>
            <Hint text={t('pre.panelTitle', { place: place.title })}>
              <button type="button" className={`icon-btn sm pre-btn ${pre ? 'on' : ''}`} aria-pressed={pre}
                aria-label={t('pre.panelTitle', { place: place.title })} onClick={onPre}>
                <Icon name="ti-list-check" />{place.prerequisites > 0 && <b>{place.prerequisites}</b>}
              </button>
            </Hint>
            <ActionMenu icon="ti-dots" label={t('library.placeMenu')} acts={placeMenu} />
          </>
        )}
      </div>
      {strip && (
        <TypeStrip counts={counts} chosen={view.type} onChoose={onType} label={t('library.typesIn', { place: place.title })}
          gapTo={(type) => libraryPath(slug, { place: place.id, isNew: true, type })} />
      )}
      <div className="library-list library-checks">
        {loading && <div className="loading">{t('common.loading')}</div>}
        {checks.map((check) => (
          <CheckLine key={check.code} check={check} on={check.code === chosen} lit={view.type === check.check_type}
            to={libraryPath(slug, { ...view, place: place!.id, check: check.code, edit: false, isNew: false, pre: false, addPre: false, editPlace: false })} handlers={bind(() => menuOf(check.code))} />
        ))}
        {!loading && checks.length === 0 && (
          <Empty place={place} hasBranches={hasBranches} newCheck={newCheck} onNewBranch={onNewBranch} />
        )}
      </div>
    </div>
  )
}

/** One check of the column: its code, its type's icon, its title with a scenario's steps under it, and its marks' dots in one cell. */
function CheckLine({ check, on, lit, to, handlers }: {
  check: LibraryCheck
  on: boolean
  lit: boolean
  to: string
  handlers: LineHandlers
}) {
  const { t, lang } = useLanguage()
  const { family } = CHECK_TYPE_LOOK[check.check_type]
  const words = (mark: LibraryCheck['marks'][number]) => mark === 'edited'
    ? t('library.mark.edited', { when: fmtShort(check.written_at, lang), n: check.version })
    : t(`library.mark.${mark}`)
  return (
    <Link to={to} className={`lc-line chk ${lit ? `hl hl-${family}` : ''} ${on ? 'on' : ''} ${check.is_active ? '' : 'off'}`}
      aria-current={on ? 'true' : undefined} {...handlers}>
      <span className="code">{check.code}</span>
      <TypeIcon type={check.check_type} />
      <span className="grow">
        {check.element}
        {check.check_kind === 'scenario' && <small>{t('library.steps', { n: check.steps })}</small>}
      </span>
      <span className="lc-dots">
        {check.marks.map((mark) => <Hint key={mark} text={words(mark)}><span className={`lc-dot ${mark}`} role="img" aria-label={words(mark)} /></Hint>)}
      </span>
    </Link>
  )
}

/** What the column says when the place holds no check: the root, a section with or without branches, a branch. */
function Empty({ place, hasBranches, newCheck, onNewBranch }: {
  place: LibraryNode | null
  hasBranches: boolean
  newCheck: string
  onNewBranch: () => void
}) {
  const { t } = useLanguage()
  if (place === null) {
    return <EmptyLine icon="ti-folder-root" heading={t('library.rootNone')} line={t('library.rootLine')} />
  }
  if (place.depth > 0) {
    return (
      <EmptyLine icon="ti-checklist" heading={t('library.noChecks')}>
        <Link className="btn sm" to={newCheck}><Icon name="ti-plus" />{t('library.check')}</Link>
      </EmptyLine>
    )
  }
  if (hasBranches) {
    return <EmptyLine icon="ti-git-branch" heading={t('library.sectionChecksIn', { section: place.title })} line={t('library.pickBranch')} />
  }
  return (
    <EmptyLine icon="ti-git-branch" heading={t('library.emptySection', { section: place.title })} line={t('library.emptySectionLine')}>
      <button type="button" className="btn sm" onClick={onNewBranch}><Icon name="ti-plus" />{t('library.branch')}</button>
    </EmptyLine>
  )
}

/** An empty state of the column: an icon, a title, a line and, when there is one, the act that changes it. */
function EmptyLine({ icon, heading, line, children }: { icon: string; heading: string; line?: string; children?: ReactNode }) {
  return (
    <div className="lc-empty">
      <Icon name={icon} /><b>{heading}</b>{line && <span>{line}</span>}{children}
    </div>
  )
}
