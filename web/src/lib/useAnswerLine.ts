/** Answering a line that asks one (an invitation, an owner grant), from the bell and from Home alike. */
import { useNavigate } from 'react-router-dom'

import { acceptInvitation, acceptOwnerGrant, declineInvitation, declineOwnerGrant } from './apiClient'
import { notify } from './notify'
import { pathOf } from './pages'
import type { Notification } from './types'
import { useCommand } from './useCommand'

/** Answer an invitation's or an owner grant's line; "Accept" opens the project. `after` runs first (the bell closes). */
export function useAnswerLine(after?: () => void): (line: Notification, accept: boolean) => Promise<void> {
  const navigate = useNavigate()
  const { execute } = useCommand()
  return async (line, accept) => {
    const asked = line.kind === 'invitation'
    const id = line.subject_id!
    const refused = accept
      ? await execute(() => (asked ? acceptInvitation(id) : acceptOwnerGrant(id)), (joined) => { after?.(); navigate(pathOf('round', { slug: joined.project_slug })) })
      : await execute(() => (asked ? declineInvitation(id) : declineOwnerGrant(id)))
    if (refused) notify.error(refused.message)
  }
}
