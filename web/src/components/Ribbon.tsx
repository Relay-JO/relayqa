/**
 * The ribbon of a round's counts (docs/design-system.md § 9.2): "10 of 25 checked", each result above zero with its
 * swatch, the checks not checked yet, and the bar. The round's page adds the pass rate worded by its base; a section's page
 * carries none.
 */
import type { CSSProperties } from 'react'

import { useLanguage } from '../i18n/language'
import { useProject } from '../lib/ProjectContext'
import type { Counts } from '../lib/types'
import { Hint } from './Hint'
import { ProgressBar } from './ProgressBar'

/** The results the ribbon counts, each with the tone of its swatch. */
const RESULTS = [
  { field: 'passed', result: 'pass', tone: 'success' },
  { field: 'failed', result: 'fail', tone: 'danger' },
  { field: 'noted', result: 'note', tone: 'warning' },
  { field: 'unclear', result: 'unclear', tone: 'info' },
  { field: 'blocked', result: 'blocked', tone: 'purple' },
] as const satisfies readonly { field: keyof Counts; result: string; tone: string }[]

/** Draw a message with its number in bold: the message's first occurrence of `n` is the number the placeholder filled. */
function BoldNumber({ text, n }: { text: string; n: number | string }) {
  const at = text.indexOf(String(n))
  if (at < 0) return <>{text}</>
  return <>{text.slice(0, at)}<b>{n}</b>{text.slice(at + String(n).length)}</>
}

/**
 * The pass rate: passed of passed and failed, worded by its base. A tooltip names the base and says what is not in it.
 *
 * @param rate - the rate in whole percent; null while no check is decided.
 */
function PassRate({ rate, counts }: { rate: number | null; counts: Counts }) {
  const { t } = useLanguage()
  if (rate === null) return <span className="ribbon-rate muted">{t('ribbon.noneDecided')}</span>
  return (
    <Hint text={t('ribbon.passRateBase', { n: counts.passed + counts.failed })}>
      <span className="ribbon-rate"><BoldNumber text={t('ribbon.passRate', { n: rate })} n={`${rate}%`} /></span>
    </Hint>
  )
}

/**
 * The ribbon.
 *
 * @param passRate - the pass rate to word beside the tested count; leave it out on a page that carries none.
 */
export function Ribbon({ counts, passRate }: { counts: Counts; passRate?: number | null }) {
  const { t } = useLanguage()
  const { boot, label, nameOf } = useProject()
  // a product with languages counts the checks left in the middle
  const partial = boot.product_languages.length > 0
  const notChecked = counts.total - counts.tested - counts.unclear - counts.blocked
  return (
    <div className="round-ribbon">
      <div className="nums">
        <span className="lead"><BoldNumber text={t('ribbon.tested', { tested: counts.tested, total: counts.total })} n={counts.tested} /></span>
        {passRate !== undefined && <PassRate rate={passRate} counts={counts} />}
        {RESULTS.filter((r) => counts[r.field] > 0).map((r) => (
          <span key={r.result} style={{ '--tone': `var(--${r.tone})` } as CSSProperties}>
            <span className="sw" />{nameOf(label('results', r.result))} <b>{counts[r.field]}</b>
          </span>
        ))}
        {partial && counts.partial > 0 && <span style={{ '--tone': 'var(--accent)' } as CSSProperties}><span className="sw" /><BoldNumber text={t('ribbon.partial', { n: counts.partial })} n={counts.partial} /></span>}
        <span style={{ '--tone': 'var(--border-light)' } as CSSProperties}><span className="sw" /><BoldNumber text={t('ribbon.notChecked', { n: notChecked })} n={notChecked} /></span>
      </div>
      <ProgressBar counts={counts} />
    </div>
  )
}
