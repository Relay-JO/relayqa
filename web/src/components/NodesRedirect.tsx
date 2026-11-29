/** The move from the checks' first page's old address (`/p/{slug}/nodes`) to the library, keeping its project. */
import { Navigate } from 'react-router-dom'

import { pathOf, useSlug } from '../lib/pages'

/**
 * Move a link a person kept to the library.
 *
 * A `redirect:` row cannot do it: `redirectOf` builds its target bare, so a project's page would land outside the project.
 */
export function NodesRedirect() {
  return <Navigate to={pathOf('library', { slug: useSlug() ?? '' })} replace />
}
