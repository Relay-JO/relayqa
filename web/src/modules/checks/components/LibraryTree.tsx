/**
 * The library's tree (docs/design-system.md § 9.1): the project's root, each section, its branches indented under it and their
 * sub-branches under them, with one "+" that adds where the person is.
 *
 * A line is a tree act: arrows walk the lines, "›" folds and opens, Enter chooses. A guide line goes down from each parent
 * along its direct children. The checks' count on a line is its whole subtree's.
 */
import { useRef, type KeyboardEvent } from 'react'

import { useLanguage } from '../../../i18n/language'
import { sectionOf, openByDefault, topBranchOf, treeOf, type Folds, type TreeLine } from '../../../lib/library'
import type { LibraryNode } from '../../../lib/types'
import { ActionMenu } from '../../../components/ActionMenu'
import { Icon } from '../../../components/Icon'
import type { LineHandlers, LineMenu } from '../../../components/PopupMenu'
import { PrerequisiteBadge } from '../../../components/PrerequisiteBadge'

/** The icon of a node by its depth: a section, a branch, a sub-branch. */
const ICON = ['ti-folder', 'ti-git-branch', 'ti-corner-down-left'] as const

/**
 * Draw the tree.
 *
 * @param place - the node chosen, or null for the root.
 * @param folds - what the person opened or folded; a line they never touched is open under the chosen section.
 * @param onChoose - the choice of a node (null: the root).
 * @param onFold - the fold or the opening of a node.
 * @param onAdd - the choice to add under a node (null: a new section); the page opens its dialog.
 * @param onPre - the blue mark's click: open the prerequisites of a node (null: the project's).
 * @param rootPrerequisites - the project's own prerequisites, which the root line marks.
 * @param menuOf - the right click's menu of a node (null: the root).
 */
export function LibraryTree({ nodes, place, folds, onChoose, onFold, onAdd, onPre, rootPrerequisites, menuOf, bind }: {
  nodes: LibraryNode[]
  place: number | null
  folds: Folds
  onChoose: (id: number | null) => void
  onFold: (id: number, open: boolean) => void
  onAdd: (parentId: number | null) => void
  onPre: (id: number | null) => void
  rootPrerequisites: number
  menuOf: (node: LibraryNode | null) => LineMenu
  bind: (build: () => LineMenu) => LineHandlers
}) {
  const { t, tn } = useLanguage()
  const list = useRef<HTMLDivElement>(null)
  const sections = treeOf(nodes)
  const total = sections.reduce((n, section) => n + section.total, 0)
  const chosen = place === null ? undefined : nodes.find((n) => n.id === place)
  const section = chosen && sectionOf(nodes, chosen.id)
  const top = chosen && topBranchOf(nodes, chosen.id)

  const isOpen = (id: number) => folds[id] ?? openByDefault(nodes, place, id)
  // the one line the Tab key reaches is the chosen one; when a fold hides it, the root stands in
  const byId = new Map(nodes.map((n) => [n.id, n]))
  let hidden = false
  for (let up = chosen?.parent_id ?? null; up !== null; up = byId.get(up)?.parent_id ?? null) hidden ||= !isOpen(up)

  /** Walk the lines with the arrows: up and down between the visible lines, and open, fold or climb with the sides. */
  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    const line = (e.target as HTMLElement).closest<HTMLElement>('[role=treeitem]')
    if (!line || e.target !== line) return
    const lines = [...(list.current?.querySelectorAll<HTMLElement>('[role=treeitem]') ?? [])]
    const at = lines.indexOf(line)
    const id = Number(line.dataset.node)
    const opens = getComputedStyle(line).direction === 'rtl' ? 'ArrowLeft' : 'ArrowRight'
    if (e.key === 'ArrowDown') lines[Math.min(at + 1, lines.length - 1)]?.focus()
    else if (e.key === 'ArrowUp') lines[Math.max(at - 1, 0)]?.focus()
    else if (e.key === 'Home') lines[0]?.focus()
    else if (e.key === 'End') lines.at(-1)?.focus()
    else if (e.key === 'Enter' || e.key === ' ') onChoose(id || null)
    else if (e.key === opens && line.hasAttribute('aria-expanded')) {
      if (line.getAttribute('aria-expanded') === 'false') onFold(id, true)
      else lines[at + 1]?.focus()
    } else if (e.key === (opens === 'ArrowRight' ? 'ArrowLeft' : 'ArrowRight')) {
      if (line.getAttribute('aria-expanded') === 'true') onFold(id, false)
      else lines.slice(0, at).reverse().find((l) => Number(l.getAttribute('aria-level')) < Number(line.getAttribute('aria-level')))?.focus()
    } else return
    e.preventDefault()
  }

  /** Draw a node's line and, when it is open, its children on their guide line. */
  const draw = ({ node, kids, total: count }: TreeLine) => {
    const open = isOpen(node.id)
    const on = place === node.id
    return (
      <div className="lt-node" key={node.id}>
        <Line id={node.id} level={node.depth + 2} on={on} tab={on && !hidden} icon={ICON[Math.min(node.depth, 2)]} name={node.title} off={!node.is_active}
          open={kids.length > 0 ? open : undefined} count={count} prerequisites={node.prerequisites}
          onPre={() => onPre(node.id)} onChoose={() => onChoose(node.id)} onFold={() => onFold(node.id, !open)} handlers={bind(() => menuOf(node))} />
        {open && kids.length > 0 && <div className="lt-kids" role="group">{kids.map(draw)}</div>}
      </div>
    )
  }

  return (
    <div className="library-pane-body">
      <div className="library-ph">
        <span className="grow">
          <b>{t('library.sections')}</b>
          <small>{t('library.sectionsLine', { sections: tn('count.sections', sections.length), checks: tn('count.checks', total) })}</small>
        </span>
        <ActionMenu icon="ti-plus" label={t('library.addMenu')} acts={[
          { icon: 'ti-folder-plus', label: t('library.addSection'), onSelect: () => onAdd(null) },
          ...(section ? [{ icon: 'ti-git-branch', label: t('library.addBranch', { section: section.title }), onSelect: () => onAdd(section.id) }] : []),
          ...(top ? [{ icon: 'ti-corner-down-left', label: t('library.addSubBranch', { branch: top.title }), onSelect: () => onAdd(top.id) }] : []),
        ]} />
      </div>
      <div className="library-list" role="tree" aria-label={t('library.treeLabel')} ref={list} onKeyDown={onKeyDown}>
        <Line id={0} level={1} on={place === null} tab={place === null || hidden} root icon="ti-folder-root" name="..." count={total}
          prerequisites={rootPrerequisites} onPre={() => onPre(null)} onChoose={() => onChoose(null)} handlers={bind(() => menuOf(null))} />
        {sections.map(draw)}
      </div>
    </div>
  )
}

/**
 * One line of the tree.
 *
 * @param open - true or false for a line with children (it can fold), undefined for a line with none.
 * @param count - the checks of its subtree.
 * @param handlers - the right click's and the keyboard's, from `useContextMenu().bind`.
 */
function Line({ id, level, on, tab, root, icon, name, off, open, count, prerequisites, onPre, onChoose, onFold, handlers }: {
  id: number
  level: number
  on: boolean
  root?: boolean
  icon: string
  name: string
  off?: boolean
  open?: boolean
  count: number
  prerequisites?: number
  onPre: () => void
  onChoose: () => void
  onFold?: () => void
  handlers: LineHandlers
  tab: boolean
}) {
  const { t } = useLanguage()
  return (
    <div className={`lc-line lt ${root ? 'lt-root' : ''} ${on ? 'on' : ''} ${off ? 'off' : ''}`} role="treeitem" data-node={id}
      aria-level={level} aria-selected={on} aria-expanded={open} aria-label={root ? t('library.rootSub') : undefined} tabIndex={tab ? 0 : -1} onClick={onChoose} {...handlers}>
      {open === undefined
        ? <span className="lt-fold" />
        : (
          <button type="button" tabIndex={-1} className={`lt-fold ${open ? 'open' : ''}`} aria-label={open ? t('tree.fold') : t('tree.unfold')}
            onClick={(e) => { e.stopPropagation(); onFold?.() }}>
            <Icon name="ti-chevron-left" />
          </button>
        )}
      <Icon name={icon} />
      <span className="grow">{name}</span>
      {prerequisites ? <PrerequisiteBadge count={prerequisites} onOpen={onPre} /> : null}
      <small>{count}</small>
    </div>
  )
}
