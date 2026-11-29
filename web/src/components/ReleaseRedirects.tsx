/** The moves from the rounds' page and the release's page, which are gone, to the releases' page. */
import { Navigate, useParams, useSearchParams } from 'react-router-dom'

import { useSlug } from '../lib/pages'
import { releasesPath } from '../lib/releases'

/**
 * Move a link to the rounds' page to the releases' page, keeping its project; `?new=1`, which opened the dialog that starts
 * rounds, opens the form that starts them.
 *
 * A `redirect:` row cannot do it: `redirectOf` builds its target bare, so it cannot carry the project or the form.
 */
export function RoundsRedirect() {
  const [params] = useSearchParams()
  return <Navigate to={releasesPath(useSlug() ?? '', { form: params.get('new') === '1' ? 'start' : null })} replace />
}

/** Move a link to a release's page (`releases/:id`) to the releases' page with that release's card chosen. */
export function ReleaseRedirect() {
  const { id } = useParams()
  return <Navigate to={releasesPath(useSlug() ?? '', { card: { kind: 'rel', id: Number(id) } })} replace />
}
