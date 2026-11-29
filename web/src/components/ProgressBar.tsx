/** The five-colour progress bar: pass · fail · note · blocked · n/a, as a share of all checks. */
import { useLanguage } from '../i18n/language'
import { pct } from '../lib/format'
import type { Counts } from '../lib/types'
import { Hint } from './Hint'

/** The progress bar of a group of checks. */
export function ProgressBar({ counts }: { counts: Counts }) {
  const { t } = useLanguage()
  const w = (n: number) => `${(n / (counts.total || 1)) * 100}%`
  return (
    <Hint block text={`${t('common.ofTotal', { a: counts.tested, b: counts.total })} · ${t('common.pct', { n: pct(counts.tested, counts.total) })}`}>
    <div className="bar">
      <span className="ok" style={{ width: w(counts.passed) }} />
      <span className="bad" style={{ width: w(counts.failed) }} />
      <span className="note" style={{ width: w(counts.noted) }} />
      <span className="blocked" style={{ width: w(counts.blocked) }} />
      <span className="na" style={{ width: w(counts.na) }} />
    </div>
    </Hint>
  )
}
