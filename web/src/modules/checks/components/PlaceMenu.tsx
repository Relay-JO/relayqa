/**
 * The "⋯" menu of a section's or branch's page (docs/design-system.md § 9.2): a new branch (or a sub-branch under a
 * branch; none under a sub-branch), edit (in the library's panel), assign it, pick checks to assign, and a foot note
 * with who created the place and when, and its last edit. Disabling is the library's alone (08f).
 */
import { useCallback, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { fmtDateTime } from '../../../lib/format'
import { libraryPath } from '../../../lib/library'
import { useProject } from '../../../lib/ProjectContext'
import { useDismiss } from '../../../lib/useDismiss'
import type { NodeDetail } from '../../../lib/types'
import { Icon } from '../../../components/Icon'
import { useLayout } from '../../../components/Layout'

/**
 * Draw the menu of a place.
 *
 * @param assign - the person may assign in the round in view: the two items for it show, and these are what they do.
 */
export function PlaceMenu({ node, assign }: {
  node: NodeDetail
  assign: { onAssign: () => void; onPick: () => void } | null
}) {
  const { t, lang } = useLanguage()
  const { openNodeModal } = useLayout()
  const { slug } = useProject()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  const isSection = node.parent_id === null
  // the tree is three levels deep: a sub-branch takes no branch under it
  const canBranch = node.crumbs.length < 3

  /** Run an item's act and close the menu. */
  const choose = (act: () => void) => () => { close(); act() }

  return (
    <span className="place-more" ref={box}>
      <button type="button" className="btn" aria-label={t('open.more')} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name="ti-dots" />
      </button>
      {open && (
        <div className="place-menu" role="menu">
          {canBranch && (
            <button type="button" role="menuitem" onClick={choose(() => openNodeModal({ kind: 'create', parentId: node.id }))}>
              <Icon name="ti-git-branch" />{t(isSection ? 'node.newBranch' : 'node.subBranchUnder')}
            </button>
          )}
          <button type="button" role="menuitem" onClick={choose(() => navigate(libraryPath(slug, { place: node.id, pre: true, editPlace: true })))}>
            <Icon name="ti-edit" />{t('common.edit')}
          </button>
          {assign && (
            <>
              <button type="button" role="menuitem" onClick={choose(assign.onAssign)}>
                <Icon name="ti-user-share" />{t(isSection ? 'node.assignThisSection' : 'node.assignThisBranch')}
              </button>
              <button type="button" role="menuitem" onClick={choose(assign.onPick)}><Icon name="ti-checkbox" />{t('node.pickToAssign')}</button>
            </>
          )}
          <hr />
          <div className="foot-note">
            {t('meta.created', { at: fmtDateTime(node.created.at, lang), by: node.created.by })}
            {' · '}{node.updated ? t('meta.updated', { at: fmtDateTime(node.updated.at, lang), by: node.updated.by }) : t('node.notEdited')}
          </div>
        </div>
      )}
    </span>
  )
}
