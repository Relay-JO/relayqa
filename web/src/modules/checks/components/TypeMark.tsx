/**
 * A check type drawn in its family's colour (docs/design-system.md § 2.5): the icon alone on a check's line, or the
 * icon and the name in a pill on the check's card.
 *
 * The name always stands beside the colour (the hint, the label, the pill), so the colour carries no meaning alone.
 */
import { CHECK_TYPE_LOOK } from '../lib/checkTypes'
import { useProject } from '../../../lib/ProjectContext'
import type { CheckTypeCode } from '../../../lib/types'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'

/** Return a type's name in the language, and its look. */
function useType(type: CheckTypeCode) {
  const { label, nameOf } = useProject()
  return { name: nameOf(label('check_types', type)) ?? type, ...CHECK_TYPE_LOOK[type] }
}

/** Draw a type's icon in its family's colour, its name as the hint and the accessible label. */
export function TypeIcon({ type }: { type: CheckTypeCode }) {
  const { name, family, icon } = useType(type)
  return (
    <Hint text={<span className={`ty-name ty-${family}`}>{name}</span>}>
      <span className={`ty-i ty-${family}`} role="img" aria-label={name}><Icon name={icon} /></span>
    </Hint>
  )
}

/** Draw a type as a pill: its icon and its name in its family's colour. */
export function TypeChip({ type }: { type: CheckTypeCode }) {
  const { name, family, icon } = useType(type)
  return <span className={`ty ty-${family}`}><Icon name={icon} />{name}</span>
}
