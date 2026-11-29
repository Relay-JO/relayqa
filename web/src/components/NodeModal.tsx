/**
 * One form to add a main section, a branch or a sub-branch.
 *
 * A section and a branch are rows in one table, told apart only by the parent: with no parent the code prefix is asked
 * for; under a parent the root's inherited prefix is shown. A branch or a sub-branch takes its parent from the section and
 * its top branches alone, since a sub-branch is the last level (docs/design-system.md § 9.1). Saving a new node opens
 * it in the library. A node is edited in place, in its prerequisites' panel (`PrerequisitesPanel`).
 */
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { notify } from '../lib/notify'
import { useProject, useWriterName } from '../lib/ProjectContext'
import { useCommand } from '../lib/useCommand'
import type { NodeDetail, TreeNode } from '../lib/types'
import { Icon } from './Icon'
import { RefusalNote } from './RefusalNote'
import { Select } from './Select'
import { libraryPath } from '../lib/library'

/** What the node dialog adds: a node under a parent, or a section when the parent is null. */
export type NodeModalMode = { kind: 'create'; parentId: number | null }

/** Return a node's root in the tree, or undefined. */
function rootOf(tree: TreeNode[], id: number | null): TreeNode | undefined {
  let current = tree.find((n) => n.id === id)
  while (current?.parent_id) current = tree.find((n) => n.id === current!.parent_id)
  return current
}

/** The node dialog, for adding. */
export function NodeModal({ mode, onClose, onSaved }: { mode: NodeModalMode; onClose: () => void; onSaved: (n: NodeDetail) => void }) {
  const { api, boot } = useProject()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [parentId, setParentId] = useState<number | null>(mode.parentId)
  const [title, setTitle] = useState('')
  const [prefix, setPrefix] = useState('')
  const [description, setDescription] = useState('')
  const [position, setPosition] = useState<string>('last')
  const { execute, sending, refusal } = useCommand()

  // a new branch or sub-branch goes under the section or one of its top branches: a sub-branch is the last level
  const section = rootOf(boot.tree, parentId)
  const parents = useMemo(
    () => (section ? boot.tree.filter((n) => n.id === section.id || (n.parent_id === section.id && n.depth === 1)) : []),
    [boot.tree, section],
  )
  const siblings = useMemo(() => boot.tree.filter((n) => n.parent_id === parentId), [boot.tree, parentId])
  const parent = boot.tree.find((n) => n.id === parentId)
  const inheritedPrefix = rootOf(boot.tree, parentId)?.code_prefix
  const writer = useWriterName()

  /** Send the create, then open the node in the library. */
  async function save() {
    const pos = position === 'first' || position === 'last' ? position : Number(position)
    await execute(() => api.createNode({ parent_id: parentId, title, description: description || null, code_prefix: parentId ? null : prefix, position: pos }), (saved) => {
      onSaved(saved)
      notify.success(t('toast.nodeSaved', { title: saved.title }))
      navigate(libraryPath(boot.project.slug, { place: saved.id }))
    })
  }

  const heading = !parent ? t('node.newSection') : parent.depth === 0 ? t('node.newBranch') : t('node.subBranchNew')
  const sub = parent ? t('node.childOf', { title: parent.title }) : t('node.topSub')
  const shownPrefix = prefix || 'REC'
  return (
    <div className="modal-back open" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-label={heading}>
        <h3>{heading}</h3>
        <p className="sub small m0">{sub}</p>
        {parentId !== null && (
          <>
            <span className="field-label">{t('node.parent')}</span>
            <Select label={t('node.parent')} value={String(parentId)} onChange={(v) => setParentId(Number(v))}
              options={parents.map((n) => ({ value: String(n.id), label: n.title, depth: n.depth }))} />
            <div className="hint-line">{t('node.parentHint')}</div>
          </>
        )}
        <div className="row2">
          <div>
            <span className="field-label req">{t('common.name')}</span>
            <input className="field" value={title} onChange={(e) => setTitle(e.target.value)} placeholder={t('node.namePlaceholder')} autoFocus />
          </div>
          {!parentId ? (
            <div>
              <span className="field-label req">{t('node.prefix')}</span>
              <input className="field ltr" value={prefix} onChange={(e) => setPrefix(e.target.value.toUpperCase())} placeholder={t('node.prefixPlaceholder')} maxLength={6} />
              <div className="hint-line">{t('node.prefixHint', { first: `${shownPrefix}-001`, second: `${shownPrefix}-002` })}</div>
            </div>
          ) : (
            <div>
              <span className="field-label">{t('node.prefix')}</span>
              <div className="auto inline">
                {t('node.prefixInherited')}: <span className="code">{inheritedPrefix}</span>
              </div>
            </div>
          )}
        </div>
        <span className="field-label">{t('common.description')}</span>
        <textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t('node.descriptionPlaceholder')} />
        <span className="field-label">{t('node.position')}</span>
        <Select label={t('node.position')} value={position} onChange={setPosition} options={[
          { value: 'last', label: t('node.positionLast') },
          { value: 'first', label: t('node.positionFirst') },
          ...siblings.map((s) => ({ value: String(s.id), label: t('node.positionAfter', { title: s.title }) })),
        ]} />
        <div className="auto"><Icon name="ti-clock" />{t('node.auto', { owner: writer })}</div>
        <RefusalNote box message={refusal?.message} />
        <div className="foot">
          <button className="btn primary" disabled={sending || !title.trim()} onClick={save}><Icon name="ti-device-floppy" />{t('common.save')}</button>
          <button className="btn" onClick={onClose}>{t('common.cancel')}</button>
        </div>
      </div>
    </div>
  )
}
