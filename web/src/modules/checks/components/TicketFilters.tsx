/**
 * The filters of the tickets table: status chips with their counts, then priority and severity, and any extra
 * filter the page passes.
 *
 * One component for the tickets page (counts from the server) and the section page (counts from what that page already
 * loaded).
 */
import type { ReactNode } from 'react'

import { useLanguage } from '../../../i18n/language'
import { useProject } from '../../../lib/ProjectContext'
import type { TicketKind } from '../../../lib/types'
import { Select } from '../../../components/Select'

/** The chip counts: open, all, and each status. */
export interface StatusCounts { open: number | undefined; total: number | undefined; byStatus: Record<string, number> }

/**
 * The filters of the tickets table.
 *
 * @param extra - extra filters placed before priority.
 */
export function TicketFilters({ kind, status, onStatus, priority, onPriority, severity, onSeverity, counts, extra }: {
  kind: TicketKind
  status: string
  onStatus: (s: string) => void
  priority: string
  onPriority: (p: string) => void
  severity: string
  onSeverity: (s: string) => void
  counts: StatusCounts
  extra?: ReactNode
}) {
  const { boot, nameOf } = useProject()
  const { t } = useLanguage()
  // a status that names its kinds (deferred: changes and features, a bug is fixed, never deferred) is a tab of those kinds
  const statuses = boot.lookups.ticket_statuses.filter((s) => !s.kinds || s.kinds.includes(kind))
  const chips = [
    { key: 'open', label: t('filters.open'), n: counts.open },
    ...statuses.map((s) => ({ key: s.code, label: nameOf(s), n: counts.byStatus[s.code] ?? 0 })),
    { key: 'all', label: t('common.all'), n: counts.total },
  ]
  return (
    <>
      <div className="chips">
        {chips.map((c) => (
          <button key={c.key} className={`chip ${status === c.key ? 'on' : ''}`} onClick={() => onStatus(c.key)}>{c.label}<b>{c.n ?? '…'}</b></button>
        ))}
      </div>
      <div className="filters">
        {extra}
        <Select label={t('filters.priority')} value={priority} onChange={onPriority} options={[
          { value: '', label: t('filters.allPriorities') },
          ...boot.lookups.priorities.map((p) => ({ value: p.code, label: nameOf(p) ?? p.code })),
        ]} />
        <Select label={t('filters.severity')} value={severity} onChange={onSeverity} options={[
          { value: '', label: t('filters.allSeverities') },
          ...boot.lookups.severities.map((s) => ({ value: s.code, label: nameOf(s) ?? s.code })),
        ]} />
      </div>
    </>
  )
}
