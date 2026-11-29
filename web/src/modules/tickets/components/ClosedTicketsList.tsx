/**
 * The closed tickets as a list (docs/design-system.md § 9.1): a row each with its priority, its ticket (kind, code, title,
 * place and check), its severity, why it closed, when it closed and who opened it. A row opens the ticket, carrying the page
 * it stands on so the way back returns here.
 */
import { useLocation } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { age } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { BoardCard } from '../../../lib/types'
import { openFrom, type OpenState, type Origin } from '../../../lib/wayBack'
import { Badge } from '../../../components/Badge'
import { DataTable } from '../../../components/DataTable'
import { KindIcon } from '../../../components/KindMark'

/**
 * Draw the list.
 *
 * @param here - the getter `useHere` returns for the page the list stands on.
 */
export function ClosedTicketsList({ cards, here }: { cards: BoardCard[]; here: () => Origin }) {
  const { slug } = useProject()
  const { t, lang } = useLanguage()
  const current = useLocation().state as Partial<OpenState> | null
  return (
    <div className="card">
      <DataTable rows={cards} rowKey={(c) => c.code} link={{ to: (c) => pathOf('ticket', { slug, code: c.code }), state: () => openFrom(here(), current, false), column: 'ticket' }}
        columns={[
          { key: 'priority', header: t('filters.priority'), kind: 'badge', cell: (c) => <Badge kind="priorities" code={c.priority} empty={t('common.unset')} /> },
          { key: 'ticket', header: t('ticket.title'), kind: 'long', hover: (c) => c.title, cell: (c) => (
            <>
              <KindIcon kind={c.kind} /> <span className="code">{c.code}</span> {c.title}
              <div className="small muted">{[c.crumbs.map((step) => step.title).join(' › '), c.check_code ?? t('tickets.manual')].filter(Boolean).join(' · ')}</div>
            </>
          ) },
          { key: 'severity', header: t('filters.severity'), kind: 'badge', cell: (c) => <Badge kind="severities" code={c.severity} empty={t('common.unset')} /> },
          { key: 'reason', header: t('close.reasonGroup'), kind: 'badge', cell: (c) => (c.close_reason
            ? <Badge kind="close_reasons" code={c.close_reason} /> : <Badge kind="ticket_statuses" code={c.status} />) },
          { key: 'closed', header: t('tickets.closedAt'), kind: 'date', cell: (c) => <span className="small">{c.closed_at ? age(c.closed_at, lang) : '—'}</span> },
          { key: 'by', header: t('tickets.openedBy'), kind: 'text', cell: (c) => <span className="small">{c.created_by}</span> },
        ]} />
    </div>
  )
}
