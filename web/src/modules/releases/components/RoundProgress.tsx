/** A round's progress as the rounds table and a release's page draw it: the bar, and its counts in a line under it. */
import { useLanguage } from '../../../i18n/language'
import type { Counts } from '../../../lib/types'
import { ProgressBar } from '../../../components/ProgressBar'

/** The bar of a round's counts, with the line of its counts under it. */
export function RoundProgress({ counts }: { counts: Counts }) {
  const { t } = useLanguage()
  // the small line: how many are done, then each result that has any, in the bar's order; a zero is left out
  const parts = ([['passed', 'rounds.count.passed'], ['failed', 'rounds.count.failed'], ['noted', 'rounds.count.noted'], ['blocked', 'rounds.count.blocked'], ['partial', 'rounds.count.partial']] as const)
    .filter(([field]) => counts[field] > 0)
    .map(([field, key]) => t(key, { n: counts[field] }))
  const line = [`${counts.tested} / ${counts.total}`, ...parts].join(' · ')
  return <><ProgressBar counts={counts} /><span className="small muted">{line}</span></>
}
