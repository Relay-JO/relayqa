/** The move from "Reports" (`/p/{slug}/reports`) to its first report, keeping its project (design-system.md § 9.4). */
import { Navigate } from 'react-router-dom'

import { pathOf, useSlug } from '../lib/pages'

/**
 * Move the reports' address to the project and its quality.
 *
 * A `redirect:` row cannot do it: `redirectOf` builds its target bare, so a project's page would land outside the project.
 */
export function ReportsRedirect() {
  return <Navigate to={pathOf('reportQuality', { slug: useSlug() ?? '' })} replace />
}
