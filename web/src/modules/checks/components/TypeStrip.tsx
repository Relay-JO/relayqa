/** The strip of a place's check types (docs/design-system.md § 9.1): a written type's count, and what was never written. */
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { CHECK_TYPE_LOOK } from '../lib/checkTypes'
import { useProject } from '../../../lib/ProjectContext'
import type { CheckTypeCode } from '../../../lib/types'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'

/** Stands in a message where the type's name goes, so the name can be drawn apart. */
const SLOT = '\u0001'

/** Return a message with the type's name in its family's colour, as the type's icon is, where the message puts the name. */
function named(message: string, name: string, family: string): ReactNode {
  const [before, after = ''] = message.split(SLOT)
  return <>{before}<span className={`ty-name ty-${family}`}>{name}</span>{after}</>
}

/**
 * Draw the strip: a written type is lit in its family's colour with its count; a missing one is dimmed and dashed.
 *
 * @param counts - the checks of each type at the place.
 * @param chosen - the type picked, or null.
 * @param onChoose - a written type's click: the type, or null when it was the one picked.
 * @param label - what the strip is, for a reader of the screen.
 * @param gapTo - where a missing type leads; without it a missing type is not drawn.
 */
export function TypeStrip({ counts, chosen, onChoose, label, gapTo }: {
  counts: Partial<Record<string, number>>
  chosen: string | null
  onChoose: (type: string | null) => void
  label: string
  gapTo?: (type: string) => string
}) {
  const { boot, label: lookup, nameOf } = useProject()
  const { t } = useLanguage()
  return (
    <div className="ty-strip" role="group" aria-label={label}>
      {boot.lookups.check_types.map(({ code }) => {
        const type = code as CheckTypeCode
        const { family, icon } = CHECK_TYPE_LOOK[type]
        const name = nameOf(lookup('check_types', type)) ?? type
        const n = counts[type] ?? 0
        if (n === 0) {
          if (!gapTo) return null
          const hint = t('library.typeMissing', { type: name })
          return (
            <Hint key={type} text={named(t('library.typeMissing', { type: SLOT }), name, family)}>
              <Link className={`ty-s gap ty-${family}`} aria-label={hint} to={gapTo(type)}>
                <Icon name={icon} />
              </Link>
            </Hint>
          )
        }
        const on = chosen === type
        const hint = t('library.typeWritten', { type: name, n })
        return (
          <Hint key={type} text={named(t('library.typeWritten', { type: SLOT, n }), name, family)}>
            <button type="button" className={`ty-s ty-${family} ${on ? 'on' : ''}`} aria-pressed={on} aria-label={hint}
              onClick={() => onChoose(on ? null : type)}>
              <Icon name={icon} /><b>{n}</b>
            </button>
          </Hint>
        )
      })}
    </div>
  )
}
