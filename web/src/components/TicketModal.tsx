/**
 * The single "new ticket" form for all three kinds.
 *
 * The kind is chosen here and never changes after the save, and the parent is written here once (pre-filled when opened
 * from a ticket's page). The section is optional: none leaves the ticket in no section. Every kind carries a
 * severity, required, and the priority is born from it; every rejection text comes from the server.
 */
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { notify } from '../lib/notify'
import { useProject, useWriterName } from '../lib/ProjectContext'
import { toneClass } from '../lib/tone'
import type { Attachment, TicketKind } from '../lib/types'
import { useCommand } from '../lib/useCommand'
import { useLoad } from '../lib/useLoad'
import { Icon } from './Icon'
import { ImagePaste } from './ImagePaste'
import { KIND_ICON } from './KindMark'
import { RefusalNote } from './RefusalNote'
import { Select } from './Select'
import { pathOf } from '../lib/pages'

/**
 * The "new ticket" dialog.
 *
 * @param kind - the kind to open with; null means nothing is chosen and saving waits for the choice.
 * @param nodeId - the section.
 * @param parentCode - the initial parent.
 */
export function TicketModal({ kind: initialKind, nodeId, parentCode, onClose }: {
  kind: TicketKind | null
  nodeId?: number | null
  parentCode?: string
  onClose: () => void
}) {
  const { api, boot, slug, label, nameOf } = useProject()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [kind, setKind] = useState<TicketKind | null>(initialKind)
  const [title, setTitle] = useState('')
  const [steps, setSteps] = useState('')
  const [node, setNode] = useState<string>(nodeId ? String(nodeId) : '')
  const [parent, setParent] = useState(parentCode ?? '')
  const [severity, setSeverity] = useState<string | null>(null)
  const [body, setBody] = useState('')
  const [images, setImages] = useState<Attachment[]>([])
  const [foundIn, setFoundIn] = useState('')
  const { data: releases } = useLoad('GET /api/p/{slug}/releases/names', { path: { slug } })
  const { execute, sending, refusal } = useCommand()
  const writer = useWriterName()

  /** Create the ticket, then open its page. */
  async function save() {
    if (!kind) return
    await execute(() => api.createTicket({
      kind, title, steps_to_reproduce: kind === 'bug' ? steps.trim() || null : null, node_id: node ? Number(node) : null, parent_code: parent.trim() || null,
      severity, body: body.trim() || null, attachment_ids: images.map((i) => i.id),
      found_in_release_id: kind === 'bug' && foundIn ? Number(foundIn) : null,
    }), (created) => {
      notify.success(t('toast.created', { code: created.code }))
      onClose()
      navigate(pathOf('ticket', { slug, code: created.code }))
    })
  }

  const heading = parentCode ? t('ticket.childTitle', { code: parentCode }) : t('ticket.newTitle')
  return (
    <div className="modal-back open" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal wide" role="dialog" aria-label={heading}>
        <h3>{heading}</h3>
        <p className="sub small m0">{t('ticket.sub')}</p>

        <span className="field-label req">{t('ticket.kind')}</span>
        <div className="seg" role="group" aria-label={t('ticket.kind')}>
          {boot.lookups.ticket_kinds.map((k) => (
            <button key={k.code} className={`btn ${kind === k.code ? `on ${toneClass(k.tone)}` : ''}`} aria-pressed={kind === k.code}
              onClick={() => setKind(k.code as TicketKind)}>
              <Icon name={KIND_ICON[k.code as TicketKind]} />{nameOf(k)}
            </button>
          ))}
        </div>
        <div className="hint-line"><Icon name="ti-lock" /> {t('ticket.kindFixed')}</div>

        <span className="field-label req">{t('ticket.title')}</span>
        <input className="field" aria-label={t('ticket.title')} value={title} onChange={(e) => setTitle(e.target.value)} placeholder={t('ticket.titlePlaceholder')} autoFocus />

        {kind === 'bug' && (
          <>
            <span className="field-label req">{t('ticket.stepsToReproduce')}</span>
            <textarea aria-label={t('ticket.stepsToReproduce')} value={steps} onChange={(e) => setSteps(e.target.value)}
              placeholder={t('ticket.stepsPlaceholder')} />
            <span className="field-label">{t('ticket.foundInRelease')}</span>
            <Select label={t('ticket.foundInRelease')} value={foundIn} onChange={setFoundIn} options={[
              { value: '', label: t('ticket.noRelease') },
              ...(releases ?? []).map((r) => ({ value: String(r.id), label: r.name })),
            ]} />
          </>
        )}

        <div className="row2">
          <div>
            <span className="field-label">{t('ticket.sectionBranch')}</span>
            <Select label={t('ticket.section')} value={node} onChange={setNode} options={[
              { value: '', label: t('ticket.noSection') },
              ...boot.tree.filter((n) => n.is_active).map((n) => ({ value: String(n.id), label: n.title, depth: n.depth })),
            ]} />
          </div>
          <div>
            <span className="field-label">{t('ticket.parent')}</span>
            <input className="field ltr" aria-label={t('ticket.parent')} value={parent} onChange={(e) => setParent(e.target.value.toUpperCase())}
              placeholder={t('ticket.parentPlaceholder')} maxLength={20} />
            <div className="hint-line">{parentCode ? t('ticket.parentFilled') : t('ticket.parentHint')}</div>
          </div>
        </div>

        <span className="field-label req">{t('filters.severity')}</span>
        <div className="seg" role="group" aria-label={t('filters.severity')}>
          {boot.lookups.severities.map((s) => (
            <button key={s.code} className={`btn ${severity === s.code ? 'on t-warning' : ''}`} aria-pressed={severity === s.code}
              onClick={() => setSeverity(severity === s.code ? null : s.code)}>{nameOf(s)}</button>
          ))}
        </div>
        <div className="hint-line">{t('ticket.priorityBorn')}</div>

        <span className="field-label">{t('common.description')}</span>
        <textarea aria-label={t('common.description')} value={body} onChange={(e) => setBody(e.target.value)} placeholder={t('ticket.bodyPlaceholder')} />
        <ImagePaste value={images} onChange={setImages} />

        <div className="auto"><Icon name="ti-clock" />{t('ticket.autoPrefix')} <span className="code">{kind ? label('ticket_kinds', kind)?.prefix : t('ticket.chooseKind')}</span> · {t('ticket.autoRest', { owner: writer })}</div>
        <RefusalNote box message={refusal?.message} />
        <div className="foot">
          <button className="btn primary" disabled={sending || !kind || !title.trim() || !severity || (kind === 'bug' && !steps.trim())} onClick={save}><Icon name="ti-device-floppy" />{t('common.save')}</button>
          <button className="btn" onClick={onClose}>{t('common.cancel')}</button>
        </div>
      </div>
    </div>
  )
}
