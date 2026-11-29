/** The person's "My tasks" as one read, which the side menus, the state dialogs and the pages share. */
import { useSession } from './SessionContext'
import { useLoad } from './useLoad'

/** Load everything whose ball is the person's, across their projects; nothing for nobody signed in. */
export function useMyTasks() {
  const { me } = useSession()
  return useLoad('GET /api/me/tasks', me ? {} : null)
}
