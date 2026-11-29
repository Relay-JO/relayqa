/**
 * A person's name wherever an answer names them: an agent carries the robot mark before its name
 * (docs/design-system.md § 5.1), a human none. The name is the server's: an agent's already holds its owner's.
 *
 * Where the page has the person's email (the members), it stands under the name, isolated as left-to-right text. With
 * `avatar` the person is drawn as the members' table draws them: a circle holding the first letter of a human's name, a
 * green square with the robot for an agent, and an agent's owner in the muted tail of its name. With `away`, a member's
 * avatar carries their state as a dot, and one away has since when under the email (design-system.md § 9.1).
 */
import type { PersonKind } from '../lib/types'
import { Icon } from './Icon'

/** Split an agent's name, "Claude (Omar's agent)", into the name and its owner's tail. */
function splitAgentName(name: string): [string, string] {
  const at = name.indexOf(' (')
  return at < 0 ? [name, ''] : [name.slice(0, at), name.slice(at + 1)]
}

/** The name, with the agent's mark when the person is an agent, and the email under it when one is given. */
export function Who({ name, kind, email, avatar = false, away, under }: {
  name: string; kind: PersonKind; email?: string | null; avatar?: boolean
  /** A line under the name that is not an email (an agent's projects). */
  under?: string
  /** The member's state (design-system.md § 9.1): null for one available, the words "Away since …" for one away; left out, no dot. */
  away?: string | null
}) {
  const [first, tail] = kind === 'agent' && avatar ? splitAgentName(name) : [name, '']
  const state = avatar && kind === 'human' && away !== undefined
  return (
    <span className={`who ${avatar ? 'with-avatar' : ''}`}>
      {avatar && (
        <span className={`who-avatar ${kind === 'agent' ? 'agent' : ''} ${state ? 'with-state' : ''} ${state && away ? 'away' : ''}`} aria-hidden>
          {kind === 'agent' ? <Icon name="ti-robot" /> : [...name][0]}
        </span>
      )}
      {!avatar && kind === 'agent' && <Icon name="ti-robot" className="agent-mark" />}
      <span>
        {first}{tail && <> <span className="who-tail">{tail}</span></>}
        {email && <span className="who-email"><span className="ltr">{email}</span></span>}
        {under && <span className="who-email">{under}</span>}
        {state && away && <span className="who-away">{away}</span>}
      </span>
    </span>
  )
}
