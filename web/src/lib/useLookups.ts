/**
 * The catalog's names and colours, for any page: inside a project the frame's (`boot.lookups`), outside one the
 * session's, which load once (SessionContext). No page sends `GET /api/lookups` itself (.claude/rules/architecture.md §
 * Performance).
 */
import { useEffect } from 'react'

import { useSlug } from './pages'
import { useProjectIfOpen } from './ProjectContext'
import { useSession } from './SessionContext'
import type { Lookups } from './types'

/** Return the lookups; null until they come, and for nobody signed in outside a project. */
export function useLookups(): { data: Lookups | null } {
  const slug = useSlug()
  const project = useProjectIfOpen()
  const { me, lookups, needLookups } = useSession()
  const outside = !slug || !project
  useEffect(() => {
    if (outside && me) needLookups()
  }, [outside, me, needLookups])
  if (slug && project) return { data: project.boot.lookups }
  return { data: me ? lookups : null }
}
