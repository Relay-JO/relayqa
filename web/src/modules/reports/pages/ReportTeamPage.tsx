/** The team (design-system.md § 9.4): a project's owners see every member's card, each agent right after its owner. */
import { useState } from 'react'

import { Pager } from '../../../components/Pager'
import { PeriodFilter, ReportsFrame, usePeriod } from '../components/ReportsFrame'
import { hasNumbers, MemberCard, NoNumbers } from '../components/TeamCards'
import { CARD_SIZES, pageOf, type Paging } from '../../../lib/paging'
import { useReport } from '../lib/useReport'

/** Read the team over the period in the address, and draw its cards a page at a time. */
export function ReportTeamPage() {
  const days = usePeriod()
  const [paging, setPaging] = useState<Paging>({ page: 0, per: CARD_SIZES[0] })
  const { data, error, file } = useReport('GET /api/p/{slug}/reports/team', 'team', { days })
  const cards = data?.cards ?? []
  const { from, to } = pageOf(cards.length, paging)
  // the report says too little while nobody has a number in the period: no cards and no file
  const enough = data && hasNumbers(cards)
  return (
    <ReportsFrame filters={<PeriodFilter />} file={enough ? file : undefined}>
      {error && <div className="error-box">{error}</div>}
      {data && (enough
        ? (
          <>
            <div className="report-people">{cards.slice(from, to).map((card) => <MemberCard key={card.id} card={card} />)}</div>
            <Pager total={cards.length} paging={paging} sizes={CARD_SIZES} word="pager.cards" onChange={setPaging} />
          </>
        )
        : <NoNumbers />)}
    </ReportsFrame>
  )
}
