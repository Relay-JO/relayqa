/** My performance (design-system.md § 9.4): a member's own card, their agents' cards, and their fixes each month. */

import { PairBars } from '../components/ReportCharts'
import { PeriodFilter, ReportsFrame, usePeriod } from '../components/ReportsFrame'
import { hasNumbers, MemberCard, NoNumbers } from '../components/TeamCards'
import { useLanguage } from '../../../i18n/language'
import { fmtMonth } from '../../../lib/format'
import type { MyPerformance } from '../../../lib/types'
import { useReport } from '../lib/useReport'

/** Read the reader's numbers over the period in the address, and draw them. */
export function ReportMyPerformancePage() {
  const days = usePeriod()
  const { data, error, file } = useReport('GET /api/p/{slug}/reports/my-performance', 'my-performance', { days })
  const shown = data && (hasNumbers(data.cards) || data.months.some((m) => m.mine + m.agents > 0))
  return (
    <ReportsFrame filters={<PeriodFilter />} file={shown ? file : undefined}>
      {error && <div className="error-box">{error}</div>}
      {data && (shown ? <Mine report={data} /> : <NoNumbers />)}
    </ReportsFrame>
  )
}

/** The cards, then one wide card of the last 4 months' fixes: the reader's beside their agents'. */
function Mine({ report }: { report: MyPerformance }) {
  const { t, lang } = useLanguage()
  const [me] = report.cards
  return (
    <div className="report-grid">
      <div className="wide report-people">{report.cards.map((card) => <MemberCard key={card.id} card={card} />)}</div>
      <section className="report-card wide">
        <div className="ch"><h3>{t('reports.team.monthly')}</h3></div>
        <PairBars a={report.months.map((m) => m.mine)} b={report.months.map((m) => m.agents)}
          labels={report.months.map((m) => fmtMonth(m.month, lang))} colourA="var(--text-faint)" colourB="var(--info)"
          nameA={me?.name ?? t('reports.team.you')} nameB={t('reports.team.yourAgents')} />
      </section>
    </div>
  )
}
