/**
 * The mark of a thing an agent took (docs/design-system.md §§ 9.1, 9.3): the robot, then "Claude is working on it".
 *
 * The name is the agent's own, with no owner tail. The Arabic verb agrees with the thing: a ticket is feminine, a
 * section masculine. A reopened ticket says it in the past, "Claude worked on it": no one works on it now.
 * A present mark says when the agent last acted, so an owner sees a session that stopped.
 */
import { useLanguage } from '../i18n/language'
import { daysSince } from '../lib/myTasks'
import { Icon } from './Icon'

/**
 * Draw that the agent of this name works on a ticket or on a round's part in a section, and when it last acted.
 *
 * @param done - the agent worked on it before: the ticket was reopened, and no moment is drawn.
 * @param paused - the agent paused the ticket: the mark says so, and the moment is the pause's.
 * @param actedAt - the agent's newest act on it, drawn in days as the cards count them.
 */
export function TakenBy({ name, thing, done = false, paused = false, actedAt = null }: {
  name: string; thing: 'ticket' | 'section'; done?: boolean; paused?: boolean; actedAt?: string | null
}) {
  const { t, tn } = useLanguage()
  const days = done ? null : daysSince(actedAt)
  const age = days === null ? '' : days === 0 ? t('tasks.today') : tn('tasks.age', days)
  return (
    <span className="taken">
      <Icon name="ti-robot" className="agent-mark" />{t(paused ? 'agent.pausedTicket' : done ? 'agent.workedOnTicket' : thing === 'ticket' ? 'agent.worksOnTicket' : 'agent.worksOnSection', { name })}
      {days !== null && <span className="muted"> · {paused ? age : t('agent.lastAct', { age })}</span>}
    </span>
  )
}
