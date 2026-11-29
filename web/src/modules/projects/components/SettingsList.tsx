/**
 * One list of the project settings page, in its frame (docs/design-system.md § 9.5): a list of names in their order,
 * such as the environments or the product languages.
 *
 * Every member reads the list. An owner also adds a name, corrects one, drags one by its handle to another place,
 * disables or enables one, and deletes one that is not kept. The writes arrive as functions, so the card knows nothing
 * of which list it draws; what a write makes stale is read again by the client (stale.ts), and the card only closes
 * what it opened.
 */
import { useRef, useState, type KeyboardEvent, type ReactNode } from 'react'

import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { useCommand } from '../../../lib/useCommand'
import { DataTable, type Column } from '../../../components/DataTable'
import { Dialog } from '../../../components/Dialog'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { ListFrame } from '../../../components/ListFrame'
import { Foot } from '../../../components/MembersHead'
import { RefusalNote } from '../../../components/RefusalNote'

/** What every line of a settings list has. */
export interface NamedRow {
  id: number
  name: string
  is_active: boolean
}

/** The writes of a list, each resolving when the server has answered and refusing with its refusal. */
export interface ListWrites {
  add: (name: string) => Promise<unknown>
  rename: (id: number, name: string) => Promise<unknown>
  /** Put the line before the one named, or at the end when `beforeId` is null. */
  move: (id: number, beforeId: number | null) => Promise<unknown>
  setActive: (id: number, active: boolean) => Promise<unknown>
  remove: (id: number) => Promise<unknown>
}

/** The words and the icons of one list. */
export interface ListCopy {
  icon: string
  emptyIcon: string
  title: MessageKey
  intro: MessageKey
  /** The header of the name's column. */
  column: MessageKey
  /** The label of the button that adds a name. */
  add: MessageKey
  /** The name of the field a new name is typed in. */
  field: MessageKey
  empty: MessageKey
  /** A line under a disabled name's status, where the list says what disabling it does. */
  notOffered?: MessageKey
  /** The reason a name that cannot be deleted is only disabled; the disable button's hint. */
  kept?: MessageKey
}

/** A column beside the name: its header and what a line shows in it. */
export interface ExtraColumn<R> {
  header: string
  cell: (row: R) => ReactNode
}

/** A line of the table: a name of the list, or the line a new name is typed in. */
type Line<R> = { kind: 'row'; row: R } | { kind: 'add' }

/**
 * Return where a dragged line goes when it is dropped on another: before that line when it moves up, after it when it
 * moves down, as the line that takes the other's place. The answer is the id the line goes before, null for the end,
 * and undefined when nothing moves.
 */
function beforeIdOf(rows: NamedRow[], dragged: number, onto: number): number | null | undefined {
  const from = rows.findIndex((row) => row.id === dragged)
  const to = rows.findIndex((row) => row.id === onto)
  if (from < 0 || to < 0 || from === to) return undefined
  return from > to ? rows[to].id : (rows[to + 1]?.id ?? null)
}

/**
 * Draw one card.
 *
 * @param opened - the add field is open at the start, as it is on a project's first visit.
 * @param canDelete - whether the line may be deleted; a line that may not is only disabled.
 * @param holds - what the frame's head says the list holds, from its count and how many are disabled.
 */
export function SettingsList<R extends NamedRow>({ copy, rows, canChange, opened, writes, extra, canDelete, holds }: {
  copy: ListCopy
  rows: R[]
  canChange: boolean
  opened: boolean
  writes: ListWrites
  extra?: ExtraColumn<R>
  canDelete: (row: R) => boolean
  holds: (count: number, disabled: number) => string
}) {
  const { t } = useLanguage()
  const { execute, refusal, setRefusal } = useCommand()
  const [adding, setAdding] = useState(opened)
  const [draft, setDraft] = useState('')
  const [renaming, setRenaming] = useState<{ id: number; name: string } | null>(null)
  const [deleting, setDeleting] = useState<R | null>(null)
  // the line being dragged; a drag carries nothing the page needs to draw, so it is not state
  const dragged = useRef<number | null>(null)

  /** Add the name typed, and keep the field open for the next one. */
  const add = () => { if (draft.trim()) void execute(() => writes.add(draft.trim()), () => setDraft('')) }
  /** Stop correcting a name, and forget the refusal of the correction. */
  const stopRenaming = () => { setRenaming(null); setRefusal(null) }
  /** Close the add field, and forget the refusal of the add. */
  const stopAdding = () => { setAdding(false); setRefusal(null) }
  /** Save the corrected name. */
  const rename = () => { if (renaming?.name.trim()) void execute(() => writes.rename(renaming.id, renaming.name.trim()), () => setRenaming(null)) }
  /** Delete the line the dialog asked about, and close the dialog whatever the answer: a refusal shows in the card. */
  const remove = async (row: R) => {
    await execute(() => writes.remove(row.id))
    setDeleting(null)
  }
  /** Move the dragged line to the place of the one it was dropped on. */
  const drop = (onto: number) => {
    const from = dragged.current
    dragged.current = null
    const before = from === null ? undefined : beforeIdOf(rows, from, onto)
    if (from !== null && before !== undefined) void execute(() => writes.move(from, before))
  }
  /** Return a field's key handler: Enter does, Escape leaves. */
  const keys = (does: () => void, leaves?: () => void) => (e: KeyboardEvent) => {
    if (e.key === 'Enter') { e.preventDefault(); does() }
    if (e.key === 'Escape') leaves?.()
  }

  const lines: Line<R>[] = [...rows.map((row): Line<R> => ({ kind: 'row', row })), ...(adding && canChange ? [{ kind: 'add' } as const] : [])]
  const button = (label: string, className: string, onClick: () => void) => (
    <button type="button" className={`btn sm ${className}`} onClick={onClick}>{label}</button>
  )

  /** The buttons of a line of the list. */
  const actions = (row: R) => {
    if (renaming?.id === row.id) {
      return <div className="row">{button(t('common.cancel'), '', stopRenaming)}{button(t('common.save'), 'primary', rename)}</div>
    }
    const toggle = button(t(row.is_active ? 'common.disable' : 'common.enable'), row.is_active ? 'danger' : '', () => void execute(() => writes.setActive(row.id, !row.is_active)))
    const kept = !canDelete(row)
    return (
      <div className="row">
        {button(t('settings.rename'), '', () => setRenaming({ id: row.id, name: row.name }))}
        {kept && row.is_active && copy.kept ? <Hint text={t(copy.kept)}>{toggle}</Hint> : toggle}
        {!kept && button(t('settings.delete'), 'danger', () => setDeleting(row))}
      </div>
    )
  }

  const columns: Column<Line<R>>[] = [
    ...(canChange ? [{
      key: 'grip', header: '', kind: 'fit' as const,
      cell: (line: Line<R>) => line.kind === 'add' ? <Icon name="ti-plus" className="muted" /> : (
        <Hint text={t('settings.dragHint')}>
          <span className="grip" draggable aria-label={t('settings.dragHint')}
            onDragStart={(e) => { dragged.current = line.row.id; e.dataTransfer?.setData('text/plain', String(line.row.id)) }}>
            <Icon name="ti-grip-vertical" />
          </span>
        </Hint>
      ),
    }] : []),
    {
      key: 'name', header: t(copy.column), kind: 'wrap',
      cell: (line) => {
        if (line.kind === 'add') {
          return <input className="field" aria-label={t(copy.field)} value={draft} autoFocus={!opened}
            onChange={(e) => setDraft(e.target.value)} onKeyDown={keys(add, opened ? undefined : stopAdding)} />
        }
        if (renaming?.id === line.row.id) {
          return <input className="field" aria-label={t('settings.renameField', { name: line.row.name })} value={renaming.name} autoFocus
            onChange={(e) => setRenaming({ id: line.row.id, name: e.target.value })} onKeyDown={keys(rename, stopRenaming)} />
        }
        return <b><bdi>{line.row.name}</bdi></b>
      },
    },
    ...(extra ? [{
      key: 'extra', header: extra.header, kind: 'auto' as const,
      cell: (line: Line<R>) => line.kind === 'add' ? <span className="muted">—</span> : extra.cell(line.row),
    }] : []),
    {
      key: 'status', header: t('settings.status'), kind: 'badge',
      cell: (line) => {
        if (line.kind === 'add') return null
        const { row } = line
        return (
          <>
            <span className={`badge ${row.is_active ? 't-success' : 't-warning'}`}>{t(row.is_active ? 'settings.active' : 'common.disabled')}</span>
            {!row.is_active && copy.notOffered && <div className="small muted">{t(copy.notOffered)}</div>}
          </>
        )
      },
    },
    ...(canChange ? [{
      key: 'actions', header: '', kind: 'fit' as const,
      cell: (line: Line<R>) => line.kind === 'row' ? actions(line.row) : (
        <div className="row">
          {!opened && button(t('common.cancel'), '', stopAdding)}
          {button(t('settings.add'), 'primary', add)}
        </div>
      ),
    }] : []),
  ]

  const off = rows.filter((row) => !row.is_active).length
  return (
    <>
      <div className="hint-line settings-intro">{t(copy.intro)}</div>
      <RefusalNote box message={refusal?.message} />
      <ListFrame heading={t(copy.title)} holds={holds(rows.length, off)}
        act={canChange && rows.length > 0 && !adding
          ? <button type="button" className="btn sm" onClick={() => setAdding(true)}><Icon name="ti-plus" />{t(copy.add)}</button>
          : undefined}>
        {lines.length === 0 ? (
          <div className="empty">
            <Icon name={copy.emptyIcon} />
            <div>{t(copy.empty)}</div>
            {canChange && <button type="button" className="btn primary mt" onClick={() => setAdding(true)}><Icon name="ti-plus" />{t(copy.add)}</button>}
          </div>
        ) : (
          <DataTable noHead rows={lines} columns={columns} rowKey={(line) => (line.kind === 'row' ? line.row.id : 'add')}
            rowProps={(line) => (canChange && line.kind === 'row'
              ? { onDragOver: (e) => e.preventDefault(), onDrop: (e) => { e.preventDefault(); drop(line.row.id) } }
              : {})} />
        )}
      </ListFrame>
      {deleting && (
        <Dialog heading={t('settings.deleteTitle', { name: deleting.name })} onClose={() => setDeleting(null)}
          onSubmit={(e) => { e.preventDefault(); void remove(deleting) }}>
          <p className="lead">{t('settings.deleteBody')}</p>
          <Foot onClose={() => setDeleting(null)}><button type="submit" className="btn danger">{t('settings.delete')}</button></Foot>
        </Dialog>
      )}
    </>
  )
}
