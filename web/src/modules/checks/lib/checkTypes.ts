/**
 * How each check type is drawn: its family's hue and its icon (docs/design-system.md § 2.5).
 *
 * The families are the UI's, a way of drawing and not a rule of the server; the type check holds every type of the
 * catalog here, so a type added to the server fails the build until it is given its look.
 */
import type { CheckTypeCode } from '../../../lib/types'

/** A check type's family: the hue that speeds the eye, never a meaning alone. */
export type TypeFamily = 'screen' | 'logic' | 'guard' | 'journey'

/** Each check type's family and icon. */
export const CHECK_TYPE_LOOK: Record<CheckTypeCode, { family: TypeFamily; icon: string }> = {
  display: { family: 'screen', icon: 'ti-eye' }, required: { family: 'screen', icon: 'ti-asterisk' },
  input: { family: 'screen', icon: 'ti-forms' }, boundary: { family: 'screen', icon: 'ti-ruler-measure' },
  language: { family: 'screen', icon: 'ti-language' },
  calculation: { family: 'logic', icon: 'ti-calculator' }, behavior: { family: 'logic', icon: 'ti-click' },
  effect: { family: 'logic', icon: 'ti-ripple' },
  protection: { family: 'guard', icon: 'ti-shield-lock' }, permission: { family: 'guard', icon: 'ti-key' },
  exploratory: { family: 'journey', icon: 'ti-compass' }, scenario: { family: 'journey', icon: 'ti-route' },
}
