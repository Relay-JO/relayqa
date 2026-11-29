/**
 * The mark of a project on a card of "My tasks": the first letter of its name, in the tone of its place among the
 * person's projects (docs/design-system.md § 9.1).
 */
import type { CSSProperties } from 'react'

import { Hint } from './Hint'

/**
 * Draw a project's mark; hovering it names the project.
 *
 * With `named`, the project's name is written beside the mark, so the mark is left out of the page's reading.
 */
export function ProjectMark({ name, tone, named }: { name: string; tone: string; named?: boolean }) {
  const style = { '--pc': `var(--${tone})` } as CSSProperties
  if (named) return <span className="project-mark" aria-hidden style={style}>{[...name][0]}</span>
  return (
    <Hint text={name}>
      <span className="project-mark" role="img" aria-label={name} style={style}>{[...name][0]}</span>
    </Hint>
  )
}
