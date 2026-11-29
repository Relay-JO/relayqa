/**
 * One choice among two to four, in one bar (docs/design-system.md § 5.1, "Segmented switch").
 *
 * A `radiogroup` named by `label`, whose buttons are `radio` buttons: the chosen one is raised, and at a phone's width a
 * long option wraps to a second line and is never cut. A round's scope, the languages of a check and the language a
 * result is recorded in are all this one switch.
 */
import type { ReactNode } from 'react'

/** One option of the switch: its value and what it shows. */
export interface SegmentedOption<V> {
  value: V
  label: ReactNode
}

/**
 * The switch.
 *
 * @param label - the group's accessible name.
 * @param onChange - called with the value of the option the person chose.
 */
export function SegmentedSwitch<V extends string | number>({ label, value, options, onChange }: {
  label: string
  value: V
  options: SegmentedOption<V>[]
  onChange: (value: V) => void
}) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={o.value === value}
          className={`segmented-option ${o.value === value ? 'on' : ''}`} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}
