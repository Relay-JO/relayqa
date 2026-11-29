/**
 * The result chips over a place's checks (docs/design-system.md § 9.2): all, passed, failed, note, unclear, blocked,
 * not checked, awaiting retest, text changed and partial, each with its count. A chip at zero is not drawn; "all" always is.
 */
import { useLanguage } from '../../../i18n/language'
import type { MessageKey } from '../../../i18n/en'
import { useProject } from '../../../lib/ProjectContext'

/** The chips, in the order they are drawn; `blocked` takes its name from the results' lookup. Their rules are the server's
 * (`rows.CHIP_RULES`), which counts them and reads the checks each keeps. */
const CHIPS: readonly { key: string; label: MessageKey | null }[] = [
  { key: 'all', label: 'common.all' },
  { key: 'pass', label: 'node.filter.pass' },
  { key: 'fail', label: 'node.filter.fail' },
  { key: 'note', label: 'common.note' },
  { key: 'unclear', label: 'node.filter.unclear' },
  { key: 'blocked', label: null },
  { key: 'untested', label: 'check.untested' },
  { key: 'retest', label: 'node.filter.retest' },
  { key: 'changed', label: 'node.filter.changed' },
  { key: 'partial', label: 'rounds.col.partial' },
]

/**
 * Draw the chips with their counts.
 *
 * @param counts - each chip's count over the place's checks, by its key, as the page's read gives them.
 * @param chosen - the key of the chip in force.
 */
export function ResultChips({ counts, chosen, onChoose }: { counts: Record<string, number>; chosen: string; onChoose: (key: string) => void }) {
  const { t } = useLanguage()
  const { label, nameOf } = useProject()
  return (
    <div className="chips">
      {CHIPS.map((chip) => ({ chip, n: counts[chip.key] ?? 0 })).filter(({ chip, n }) => n > 0 || chip.key === 'all').map(({ chip, n }) => (
        <button key={chip.key} type="button" className={`chip ${chosen === chip.key ? 'on' : ''}`} aria-pressed={chosen === chip.key} onClick={() => onChoose(chip.key)}>
          {chip.label ? t(chip.label) : nameOf(label('results', chip.key))}<b>{n}</b>
        </button>
      ))}
    </div>
  )
}
