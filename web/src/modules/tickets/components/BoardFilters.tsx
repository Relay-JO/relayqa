/**
 * The board's four filters (docs/design-system.md § 9.1): priority, severity, section and who opened the ticket, with "shown n
 * of N" and "Clear" while any is set, when the page gives the counts; the board draws them on its tabs' line instead (design-system.md § 9.1).
 *
 * They narrow the cards the page already holds, so no filter sends a request. The sections and the people to choose from are
 * those of the cards. What the board draws before the four (the scope and the kind) comes as children; the closed page passes
 * none.
 */
import type { ReactNode } from 'react'

import { useLanguage } from '../../../i18n/language'
import { KINDS, sectionOf, filtering, NO_FILTER, type BoardFilter } from '../lib/board'
import { useProject } from '../../../lib/ProjectContext'
import type { BoardCard, TicketKind } from '../../../lib/types'
import { Icon } from '../../../components/Icon'
import { KIND_ICON, TAB_LABEL } from '../../../components/KindMark'
import { Select } from '../../../components/Select'

/**
 * Draw the filters.
 *
 * @param cards - the cards the sections and the people are chosen from.
 * @param shown - how many cards pass the filters; with total, "shown n of N" and "Clear" end the row.
 * @param total - how many cards there are.
 */
export function BoardFilters({ filter, onChange, cards, shown, total, children }: {
  filter: BoardFilter
  onChange: (next: BoardFilter) => void
  cards: BoardCard[]
  shown?: number
  total?: number
  children?: ReactNode
}) {
  const { boot, nameOf } = useProject()
  const { t } = useLanguage()
  const sections = [...new Map(cards.flatMap((c) => sectionOf(c) ?? []).map((d) => [d.id, d.title])).entries()]
  const people = [...new Set(cards.map((c) => c.created_by))]
  const set = (patch: Partial<BoardFilter>) => onChange({ ...filter, ...patch })
  return (
    <div className={`board-filters ${children ? 'board-row' : ''}`}>
      {children}
      <Select label={t('filters.priority')} value={filter.priority} onChange={(priority) => set({ priority })} options={[
        { value: '', label: t('filters.allPriorities') },
        ...boot.lookups.priorities.map((p) => ({ value: p.code, label: nameOf(p) ?? p.code })),
      ]} />
      <Select label={t('filters.severity')} value={filter.severity} onChange={(severity) => set({ severity })} options={[
        { value: '', label: t('filters.allSeverities') },
        ...boot.lookups.severities.map((s) => ({ value: s.code, label: nameOf(s) ?? s.code })),
      ]} />
      <Select label={t('ticket.section')} value={filter.section} onChange={(section) => set({ section })} options={[
        { value: '', label: t('tickets.allSections') },
        ...sections.map(([id, title]) => ({ value: String(id), label: title })),
      ]} />
      <Select label={t('tickets.openedBy')} value={filter.by} onChange={(by) => set({ by })} options={[
        { value: '', label: t('tickets.openedByAll') },
        ...people.map((name) => ({ value: name, label: name })),
      ]} />
      {shown !== undefined && total !== undefined && <FilterCount filter={filter} onChange={onChange} shown={shown} total={total} />}
    </div>
  )
}

/** "shown n of N" and "Clear", while a filter or the kind is set. */
export function FilterCount({ filter, onChange, shown, total }: {
  filter: BoardFilter
  onChange: (next: BoardFilter) => void
  shown: number
  total: number
}) {
  const { t } = useLanguage()
  if (!filtering(filter) && filter.kind === 'all') return null
  return (
    <span className="board-shown">
      <span className="small muted">{t('tickets.shown', { n: shown, total })}</span>
      <button type="button" className="btn sm" onClick={() => onChange(NO_FILTER)}><Icon name="ti-x" />{t('tickets.clear')}</button>
    </span>
  )
}

/**
 * The kind as the tool's dropdown, as My tasks': All kinds, then each kind with its open count and its urgent ones.
 *
 * @param counts - the open cards and the urgent ones of each kind, under the scope and the four filters.
 */
export function KindSelect({ kind, counts, onChange }: {
  kind: BoardFilter['kind']
  counts: Record<TicketKind, { open: number; urgent: number }>
  onChange: (kind: BoardFilter['kind']) => void
}) {
  const { t } = useLanguage()
  const options = [
    { value: 'all', label: `${t('tickets.allKinds')} · ${KINDS.reduce((n, k) => n + counts[k].open, 0)}` },
    ...KINDS.map((k) => ({
      value: k,
      label: `${t(TAB_LABEL[k])} · ${counts[k].open}${counts[k].urgent ? ` · ${t('tickets.urgent', { n: counts[k].urgent })}` : ''}`,
    })),
  ]
  return (
    <Select className="board-kind" label={t('ticket.kind')} value={kind} options={options}
      onChange={(next) => onChange(next as BoardFilter['kind'])}
      renderValue={() => (
        <span className="select-value">
          <Icon name={kind === 'all' ? 'ti-category' : KIND_ICON[kind]} />{kind === 'all' ? t('tickets.allKinds') : t(TAB_LABEL[kind])}
        </span>
      )} />
  )
}
