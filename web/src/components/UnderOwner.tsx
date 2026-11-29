/**
 * An agent's row under its owner's (docs/design-system.md §§ 9.4, 9.1): indented 20px with the child mark of a
 * branch in a section's page (design-system.md § 9.2).
 */
import type { CSSProperties, ReactNode } from 'react'

import { Icon } from './Icon'

/** Draw a cell's content one level under the row above it. */
export function UnderOwner({ children }: { children: ReactNode }) {
  return (
    <span className="sections-place" style={{ '--depth': 1 } as CSSProperties}>
      <Icon name="ti-corner-down-left" />{children}
    </span>
  )
}
