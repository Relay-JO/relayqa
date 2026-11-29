/** The move from "My tasks"' old address (`/work`, `/p/{slug}/work`) to its own, at the same place. */
import { Navigate } from 'react-router-dom'

import { pathOf, useSlug } from '../lib/pages'

/**
 * Move a bookmark of the old address to "My tasks", keeping its project.
 *
 * A `redirect:` row cannot do it: `redirectOf` builds its target bare, so `/p/{slug}/work` would land outside the project.
 */
export function WorkRedirect() {
  const slug = useSlug()
  return <Navigate to={pathOf('tasks', slug ? { slug } : {})} replace />
}
