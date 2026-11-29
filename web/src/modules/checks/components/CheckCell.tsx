/**
 * A check as a cell of a section's or branch's page (docs/design-system.md § 9.2): its code and result, its
 * title, its marks, its type, severity and tickets, the viewer's note, who holds it and its last test.
 *
 * The cell is a link into the check. While picking it also carries a box that picks the check and does not open it. A
 * check the round does not hold is dimmed and says so where its result would be.
 */
import { useLanguage } from '../../../i18n/language'
import { fmtShort } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'
import { toneClass } from '../../../lib/tone'
import type { CheckRow } from '../../../lib/types'
import type { Origin } from '../../../lib/wayBack'
import { StatusBadge } from '../../../components/Badge'
import { HeldBy } from './HeldBy'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { OpenLink } from '../../../components/OpenLink'

/** What a cell needs besides its check: where the page stands, the pick box, and the rings and fades the page decides. */
export interface CheckCellProps {
  row: CheckRow
  /** The getter `useHere` returns for the page the cell stands on. */
  origin: () => Origin
  /** Draw the pick box. */
  picking?: boolean
  picked?: boolean
  onPick?: (code: string) => void
  /** Called with the code when the viewer takes the check from the pool. */
  onTake: (code: string) => void
  /** The viewer's next check, ringed. */
  next?: boolean
  /** The check the way back returned from, ringed for a moment. */
  was?: boolean
}

/** A check's marks: text changed, block lifted (dashed), partial with its steps, and how many languages are recorded. */
function Marks({ row: r }: { row: CheckRow }) {
  const { t, tn } = useLanguage()
  const partial = r.partial
  const languages = r.languages_taken > 1 && r.languages_recorded < r.languages_taken
  if (!r.block_lifted && !r.text_changed && !partial && !languages) return null
  return (
    <span className="marks">
      {r.block_lifted && <Hint text={t('node.blockLiftedTitle')}><span className="badge t-purple dashed"><Icon name="ti-lock-open" />{t('node.blockLifted')}</span></Hint>}
      {r.text_changed && <Hint text={t('node.changedTitle')}><span className="badge t-warning"><Icon name="ti-refresh" />{t('node.filter.changed')}</span></Hint>}
      {partial && (
        <Hint text={t('node.partialTitle')}>
          <span className="badge t-info"><Icon name="ti-progress" />{t('rounds.col.partial')}{r.check_kind === 'scenario' && r.steps_recorded < r.steps_total && ` · ${t('common.ofTotal', { a: r.steps_recorded, b: r.steps_total })}`}</span>
        </Hint>
      )}
      {languages && <span className="badge t-neutral">{tn('node.languagesRecorded', r.languages_taken, { a: r.languages_recorded })}</span>}
    </span>
  )
}

/** Draw a check's cell. */
export function CheckCell({ row: r, origin, picking = false, picked = false, onPick, onTake, next, was }: CheckCellProps) {
  const { t, lang } = useLanguage()
  const { slug, label, nameOf } = useProject()
  const { me } = useSession()
  const result = r.result ? label('results', r.result) : null
  const held = !r.is_active ? 'common.disabled' : !r.in_scope ? (r.languages_taken === 0 ? 'node.notInRoundLanguages' : 'node.notInRound') : null
  const word = held ? <span className="r muted">{t(held)}</span> : <span className="r">{nameOf(result) ?? t('check.untested')}</span>
  const classes = ['place-cell', result ? toneClass(result.tone) : 'none', held && 'out', next && 'next', was && 'was', picked && 'picked']
  return (
    <OpenLink to={pathOf('check', { slug, code: r.code })} here={origin} className={classes.filter(Boolean).join(' ')}>
      {picking && (
        <input type="checkbox" className="place-pick" aria-label={r.code} checked={picked} onClick={(e) => e.stopPropagation()} onChange={() => onPick?.(r.code)} />
      )}
      <span className="c">
        <span className="code">{r.code}</span>
        {r.holder_id !== null && r.holder_id === me?.id && <span className="mine-star" aria-hidden>★</span>}
        {!picking && word}
      </span>
      {picking && <span className="c">{word}</span>}
      <span className="t">{r.element}</span>
      {!held && <Marks row={r} />}
      <span className="f">
        {[nameOf(label('check_types', r.check_type)), r.severity ? nameOf(label('severities', r.severity)) : null].filter(Boolean).join(' · ')}
        {r.tickets.map((ticket) => <span key={ticket.code}> · <span className="code">{ticket.code}</span> <StatusBadge status={ticket.status} reason={ticket.close_reason} /></span>)}
      </span>
      {r.note && <Hint text={r.note} ifCut><span className="n"><Icon name="ti-note" /> {r.note}</span></Hint>}
      {!held && (
        <span className="w">
          <HeldBy row={r} onTake={onTake} />
          {r.tested_at && <span className="muted">· {fmtShort(r.tested_at, lang)}</span>}
        </span>
      )}
    </OpenLink>
  )
}
