/**
 * A place's prerequisites as a mark (docs/design-system.md § 9.2): how many are ticked in the round, warning while not all
 * are. The round's map draws it beside a place's name, and a branches' table on a section's page beside each branch.
 */
import { useLanguage } from '../i18n/language'
import type { PrerequisiteMark } from '../lib/types'
import { Hint } from './Hint'
import { Icon } from './Icon'

/**
 * Draw the mark, or nothing for a place that needs no prerequisite.
 *
 * @param count - in place of a mark: how many prerequisites the place holds itself, in blue (the library's lines, which
 *   read no round).
 * @param onOpen - makes the count a button that opens the place's prerequisites; without it the count is a mark alone.
 */
export function PrerequisiteBadge({ mark, count, onOpen }: { mark?: PrerequisiteMark | null; count?: number; onOpen?: () => void }) {
  const { t } = useLanguage()
  if (count) {
    const body = <><Icon name="ti-list-check" />{count}</>
    return (
      <Hint text={`${t('node.prerequisites')}: ${count}`}>
        {onOpen
          ? <button type="button" tabIndex={-1} className="prebadge info" aria-label={`${t('node.prerequisites')}: ${count}`}
              onClick={(e) => { e.stopPropagation(); onOpen() }}>{body}</button>
          : <span className="prebadge info">{body}</span>}
      </Hint>
    )
  }
  if (!mark) return null
  const text = `${mark.ticked}/${mark.total}`
  return (
    <Hint text={`${t('node.prerequisites')}: ${text}`}>
      <span className={`prebadge ${mark.ticked === mark.total ? 'ok' : ''}`}><Icon name="ti-list-check" />{text}</span>
    </Hint>
  )
}
