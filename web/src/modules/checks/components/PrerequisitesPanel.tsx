/**
 * The prerequisites' panel of the library (docs/design-system.md § 9.1): the check's card shows a place's own
 * prerequisites, written here, and what it inherits, read only.
 *
 * The place's own box holds its path, its words and counts, and its own prerequisites: add, edit and disable in place, and
 * no delete. "Edit" turns the place's name and description into fields where they stand, its position into a small select
 * on the counts' line, and leaves the prefix as words. The project is a place too: its panel (the root line) holds the
 * prerequisites every section inherits. Below the card's 760px the box and the notes stand in one column; wider, the inherited
 * and the notes take a column of their own.
 */
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { libraryPath } from '../../../lib/library'
import { notify } from '../../../lib/notify'
import { useProject } from '../../../lib/ProjectContext'
import type { LibraryNode, PlacePanel, Prerequisite, PrerequisiteGroup } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { Icon } from '../../../components/Icon'
import { RefusalNote } from '../../../components/RefusalNote'
import { Select } from '../../../components/Select'

/** Stands where a message puts the place's name or link: the message is cut here, and the name goes between the halves. */
const PLACE = ''

/** The three fields of a prerequisite, as text. */
interface Draft { title: string; location: string; reason: string }

/** A prerequisite as its fields: empty for a new one. */
const draftOf = (p: Prerequisite | null): Draft => ({ title: p?.title ?? '', location: p?.location ?? '', reason: p?.reason ?? '' })

/**
 * Draw the panel.
 *
 * @param panel - the place with its prerequisites, from the library's read.
 * @param nodes - the library's tree, for the places beside this one.
 * @param adding - the add fields are asked open by the address.
 * @param editing - the place's name and description are fields.
 * @param onEditing - the person starts or ends editing the place; ending is saving or cancelling.
 * @param onAdded - the add fields closed: the address no longer asks them open.
 * @param onClose - the person is done: back to the check (the "Close" button at the head's far end).
 */
export function PrerequisitesPanel({ panel, nodes, adding, editing, onEditing, onAdded, onClose }: {
  panel: PlacePanel
  nodes: LibraryNode[]
  adding: boolean
  editing: boolean
  onEditing: (editing: boolean) => void
  onAdded: () => void
  onClose: () => void
}) {
  const { api, slug, boot } = useProject()
  const { t } = useLanguage()
  const { execute, sending, refusal, setRefusal } = useCommand()
  const node = panel.node
  const name = node?.title ?? boot.project.name
  const own = panel.groups.find((g) => g.own)?.prerequisites ?? []
  const inherited = panel.groups.filter((g) => !g.own)
  const [title, setTitle] = useState(name)
  const [description, setDescription] = useState(panel.description ?? '')
  const [position, setPosition] = useState('')
  // the form that is open: a prerequisite's id, 'new', or none; the address can ask the add fields open
  const [form, setForm] = useState<number | 'new' | null>(adding ? 'new' : null)
  const [wasEditing, setWasEditing] = useState(editing)
  const [wasAdding, setWasAdding] = useState(adding)
  if (wasEditing !== editing) {
    setWasEditing(editing)
    if (editing) { setTitle(name); setDescription(panel.description ?? ''); setPosition(''); setRefusal(null) }
  }
  if (wasAdding !== adding) {
    setWasAdding(adding)
    if (adding) setForm('new')
  }

  const closeForm = () => { setForm(null); setRefusal(null); if (adding) onAdded() }
  const cancelEdit = () => { setRefusal(null); onEditing(false) }
  // Esc ends what is open, one thing at a time: the place's fields, a prerequisite's, then the panel; a menu or a dialog that took it first keeps it
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented || document.querySelector('[role=dialog]')) return
      if (editing) cancelEdit()
      else if (form !== null) closeForm()
      else onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  })

  const savePlace = () => {
    if (!node) return
    const pos = position === '' ? undefined : position === 'first' || position === 'last' ? position : Number(position)
    void execute(() => api.updateNode(node.id, { title, description, ...(pos !== undefined ? { position: pos } : {}) }), (saved) => {
      notify.success(t('toast.nodeSaved', { title: saved.title }))
      onEditing(false)
    })
  }
  const save = (existing: Prerequisite | null, draft: Draft) => {
    const body = { title: draft.title, location: draft.location.trim() || null, reason: draft.reason.trim() || null }
    void execute(() => existing ? api.updatePrerequisite(existing.id, body) : node ? api.addPrerequisite(node.id, body) : api.addRootPrerequisite(body), () => {
      notify.success(existing ? t('pre.saved', { title: body.title }) : t('pre.added', { title: body.title, n: panel.checks }))
      closeForm()
    })
  }
  const toggle = (p: Prerequisite) => void execute(() => api.setPrerequisiteActive(p.id, !p.is_active), () => {
    notify.success(t(p.is_active ? 'pre.disabled' : 'pre.enabled', { title: p.title }))
  })

  const [before, after = ''] = t('pre.panelTitle', { place: PLACE }).split(PLACE)
  const siblings = node ? nodes.filter((n) => n.parent_id === node.parent_id && n.id !== node.id) : []
  return (
    <div className="place-panel">
      <div className="place-panel-head">
        <Icon name="ti-list-check" />
        <h2 className="grow">
          {before}
          {editing
            ? <input className="fx place-panel-name" value={title} aria-label={t('common.name')} placeholder={t('common.name')} autoComplete="off"
                onChange={(e) => setTitle(e.target.value)} />
            : <bdi>{name}</bdi>}
          {after}
        </h2>
        {node && !editing && <button type="button" className="btn sm" onClick={() => onEditing(true)}><Icon name="ti-edit" />{t('library.editPlace')}</button>}
        {editing && (
          <>
            <button type="button" className="btn sm primary" disabled={sending || !title.trim()} onClick={savePlace}>
              <Icon name="ti-device-floppy" />{t('common.save')}
            </button>
            <button type="button" className="btn sm" onClick={cancelEdit}>{t('common.cancel')}</button>
          </>
        )}
        <button type="button" className="btn sm" onClick={onClose}>{t('common.close')}</button>
      </div>
      <div className="place-panel-body">
        <section className="place-panel-own" aria-label={name}>
          <p className="library-path">{node ? panel.crumbs.map((c) => c.title).join(' › ') : t('pre.rootPath')}</p>
          {node && (editing
            ? <textarea className="fx fx-box place-panel-desc" rows={1} value={description} aria-label={t('common.description')}
                placeholder={t('node.descriptionPlaceholder')} onChange={(e) => setDescription(e.target.value)} />
            : panel.description && <p className="place-panel-desc">{panel.description}</p>)}
          <p className="place-panel-facts">
            {t('pre.counts', { checks: panel.checks, branches: panel.branches })}
            {node && <>{' · '}{t('node.prefix')} <span className="code">{node.code_prefix}</span></>}
            {editing && (
              <>
                <span className="muted small">{t('node.prefixFixed')}</span>
                <span className="place-panel-pos">
                  <span className="muted small">{t('node.position')}</span>
                  <Select label={t('node.position')} value={position} onChange={setPosition} compact options={[
                    { value: '', label: t('node.positionKeep') },
                    { value: 'last', label: t('node.positionLast') },
                    { value: 'first', label: t('node.positionFirst') },
                    ...siblings.map((s) => ({ value: String(s.id), label: t('node.positionAfter', { title: s.title }) })),
                  ]} />
                </span>
              </>
            )}
          </p>
          {/* a refusal shows where the act that met it is: the place's fields, a prerequisite's form, or, with none open, here (a disable) */}
          {(editing || form === null) && <RefusalNote box message={refusal?.message} />}
          {own.length === 0 && form !== 'new' && <p className="muted place-panel-none">{t('pre.none')}</p>}
          {own.map((p, i) => form === p.id
            ? <PrerequisiteForm key={p.id} initial={p} sending={sending} refusal={refusal?.message} onSave={(d) => save(p, d)} onCancel={closeForm} />
            : (
              <div key={p.id} className={`place-panel-row ${p.is_active ? '' : 'off'}`}>
                <span className="place-panel-n">{i + 1}</span>
                <div className="grow"><b>{p.title}</b><small>{[p.location, p.reason].filter(Boolean).join(' · ')}</small></div>
                <span className="place-panel-acts">
                  {p.is_active && <button type="button" className="btn sm ghost" onClick={() => setForm(p.id)}><Icon name="ti-edit" />{t('common.edit')}</button>}
                  <button type="button" className="btn sm ghost" disabled={sending} onClick={() => toggle(p)}>
                    <Icon name={p.is_active ? 'ti-archive' : 'ti-archive-off'} />{t(p.is_active ? 'common.disable' : 'common.enable')}
                  </button>
                </span>
              </div>
            ))}
          {form === 'new'
            ? <PrerequisiteForm initial={null} sending={sending} refusal={refusal?.message} onSave={(d) => save(null, d)} onCancel={closeForm} />
            : <button type="button" className="btn sm place-panel-add" onClick={() => setForm('new')}><Icon name="ti-plus" />{t('pre.add')}</button>}
        </section>
        <aside className="place-panel-side">
          {inherited.length > 0 && (
            <section aria-label={t('pre.inheritedTitle')}>
              <h3><Icon name="ti-arrow-down-right" />{t('pre.inheritedTitle')}</h3>
              {inherited.map((g) => <InheritedGroup key={g.place?.id ?? 'project'} group={g} slug={slug} name={boot.project.name} />)}
            </section>
          )}
          <p className="lb-notes"><Icon name="ti-info-circle" /><span>{t('pre.noteWhat')}</span></p>
          <p className="lb-notes"><Icon name="ti-info-circle" /><span>{t('pre.noteNoDelete')}</span></p>
        </aside>
      </div>
    </div>
  )
}

/**
 * The three fields of a prerequisite, open where it stands or at the end of the list: what is prepared (required), where and
 * why. Enter in a field saves.
 */
function PrerequisiteForm({ initial, sending, refusal, onSave, onCancel }: {
  initial: Prerequisite | null
  sending: boolean
  refusal: string | undefined
  onSave: (draft: Draft) => void
  onCancel: () => void
}) {
  const { t } = useLanguage()
  const [draft, setDraft] = useState(draftOf(initial))
  const ready = draft.title.trim() !== '' && !sending
  const field = (key: keyof Draft, label: string, required = false) => (
    <label>
      <span className={`field-label ${required ? 'req' : ''}`}>{label}</span>
      <input className="field" value={draft[key]} autoComplete="off" autoFocus={key === 'title'}
        onChange={(e) => setDraft({ ...draft, [key]: e.target.value })}
        onKeyDown={(e) => { if (e.key === 'Enter' && !e.nativeEvent.isComposing && ready) { e.preventDefault(); onSave(draft) } }} />
    </label>
  )
  return (
    <div className="place-panel-form">
      {field('title', t('pre.what'), true)}
      <div className="row2">{field('location', t('pre.where'))}{field('reason', t('pre.why'))}</div>
      <RefusalNote box message={refusal} />
      <div className="place-panel-form-acts">
        <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
        <button type="button" className="btn sm primary" disabled={!ready} onClick={() => onSave(draft)}><Icon name="ti-device-floppy" />{t('common.save')}</button>
      </div>
    </div>
  )
}

/**
 * What one place above gives this one: "from Sales", a link that opens that place's panel, how many checks it reaches, and
 * its prerequisites, read only. The project is named by its name.
 */
function InheritedGroup({ group, slug, name }: { group: PrerequisiteGroup; slug: string; name: string }) {
  const { t } = useLanguage()
  const [before, after = ''] = t('pre.inheritedFrom', { place: PLACE }).split(PLACE)
  return (
    <div className="place-panel-from">
      <div className="place-panel-from-head">
        <span>{before}<Link to={libraryPath(slug, { place: group.place?.id ?? null, pre: true })}><bdi>{group.place?.title ?? name}</bdi></Link>{after}</span>
        <small className="muted">{t('pre.reaches', { n: group.reaches })}</small>
      </div>
      {group.prerequisites.map((p) => (
        <div key={p.id} className={`place-panel-row ro ${p.is_active ? '' : 'off'}`}>
          <Icon name="ti-lock" />
          <div className="grow"><b>{p.title}</b><small>{[p.location, p.reason].filter(Boolean).join(' · ')}</small></div>
        </div>
      ))}
    </div>
  )
}
