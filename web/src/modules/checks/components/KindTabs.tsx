/**
 * The kind tabs of a section's or branch's page (docs/design-system.md § 9.2): the checks, then the bugs, the
 * enhancements and the features, each with its open count and, for a kind, the urgent ones among them.
 */
import type { ReactNode } from 'react'

import { Icon } from '../../../components/Icon'
import { Tabs } from '../../../components/Tabs'
import { useLanguage } from '../../../i18n/language'
import type { KindCount, TicketKind } from '../../../lib/types'
import { KIND_ICON, TAB_LABEL } from '../../../components/KindMark'

/** A tab of the page: the checks, or a ticket kind. */
export type KindTab = 'checks' | TicketKind

/** The tabs in their order. */
const TABS: readonly KindTab[] = ['checks', 'bug', 'enhancement', 'feature']

/**
 * Draw the tabs and the chosen one's content.
 *
 * @param label - the row's accessible name: the place's.
 * @param checks - how many checks the place holds, the checks tab's count.
 * @param counts - each kind's open and urgent tickets.
 */
export function KindTabs({ tab, onPick, label, checks, counts, children }: {
  tab: KindTab
  onPick: (tab: KindTab) => void
  label: string
  checks: number
  counts: Record<string, KindCount>
  children: ReactNode
}) {
  const { t } = useLanguage()
  return (
    <Tabs label={label} className="kind-tabs" tabClassName="kind-tab" chosen={tab} onPick={onPick}
      items={TABS.map((key) => {
        const n = key === 'checks' ? checks : counts[key].open
        const urgent = key === 'checks' ? 0 : counts[key].urgent
        return {
          id: key,
          content: (
            <>
              <Icon name={key === 'checks' ? 'ti-checklist' : KIND_ICON[key]} />{t(key === 'checks' ? 'node.tab.checks' : TAB_LABEL[key])}<b>{n}</b>
              {urgent > 0 && <span className="urgent">{t('tickets.urgent', { n: urgent })}</span>}
            </>
          ),
        }
      })}>
      {children}
    </Tabs>
  )
}
