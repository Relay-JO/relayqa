/** The moves from the check form's old addresses to the library, where a check is written and edited in place. */
import { Navigate, useParams, useSearchParams } from 'react-router-dom'

import { libraryPath } from '../lib/library'
import { useSlug } from '../lib/pages'

/**
 * Move a link to a new check's form (`checks/new?node=&type=`) to the library, the same card empty.
 *
 * A `redirect:` row cannot do it: `redirectOf` builds its target bare, so it cannot carry the place or the type.
 */
export function CheckNewRedirect() {
  const [params] = useSearchParams()
  const place = Number(params.get('node'))
  return <Navigate to={libraryPath(useSlug() ?? '', { place: place > 0 ? place : null, isNew: place > 0, type: params.get('type') })} replace />
}

/** Move a link to a check's edit form (`checks/:code/edit`) to the library, the check open and editing. */
export function CheckEditRedirect() {
  const { code } = useParams()
  return <Navigate to={libraryPath(useSlug() ?? '', { check: code ?? null, edit: true })} replace />
}
