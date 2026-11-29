/** What the members' pages share: the project's members and, for a person who may read them, the invitations that wait. */
import { useProject } from '../../../lib/ProjectContext'
import { useLoad } from '../../../lib/useLoad'

/**
 * Load the members and the pending invitations of the open project, in one read (.claude/rules/architecture.md §
 * Performance).
 *
 * The server sends the invitations to a person who may read `pending_invitations`; for anyone else the list is empty.
 */
export function useMembers() {
  const { slug } = useProject()
  const members = useLoad('GET /api/p/{slug}/members', { path: { slug } })
  // the same shape as a read of its own, so a page tells "not loaded yet" from "none"
  const invitations = { data: members.data?.invitations ?? null, error: members.error }
  return { members, invitations }
}
