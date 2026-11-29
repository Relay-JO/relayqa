/**
 * How a person's roles in a project are drawn (docs/design-system.md § 5.1).
 *
 * In the project switcher a role is a small circle with the role's letter and a quiet ring in the role's colour; the
 * word is the circle's hint. Everywhere else a role is a word badge with no dot. The roles are a set, drawn in one
 * order: owner, tester, developer.
 */
import type { MessageKey } from '../i18n/en'
import { useLanguage } from '../i18n/language'
import type { Role } from '../lib/types'
import { Hint } from './Hint'

/** Each role's name, by catalog key. */
export const ROLE_NAME: Record<Role, MessageKey> = { owner: 'role.owner', tester: 'role.tester', developer: 'role.developer' }

/** The roles an invitation or an agent can be given: every role but the owner's, which only a grant gives. */
export const GIVEN_ROLES = (Object.keys(ROLE_NAME) as Role[]).filter((role) => role !== 'owner')

/** Each role's letter in the switcher's circle, by catalog key: a language picks letters that differ. */
const ROLE_LETTER: Record<Role, MessageKey> = {
  owner: 'role.ownerLetter', tester: 'role.testerLetter', developer: 'role.developerLetter',
}

/** One letter circle per role, each with its word as a hint. */
export function RoleCircles({ roles }: { roles: Role[] }) {
  const { t } = useLanguage()
  return (
    <span className="role-circles">
      {roles.map((role) => (
        <Hint key={role} text={t(ROLE_NAME[role])}>
          <span className={`role-circle role-${role}`} aria-label={t(ROLE_NAME[role])}>{t(ROLE_LETTER[role])}</span>
        </Hint>
      ))}
    </span>
  )
}

/** One word badge per role, with no dot. */
export function RoleBadges({ roles }: { roles: Role[] }) {
  const { t } = useLanguage()
  return (
    <span className="role-badges">
      {roles.map((role) => <span key={role} className={`badge plain ${role === 'owner' ? 't-accent' : 't-neutral'}`}>{t(ROLE_NAME[role])}</span>)}
    </span>
  )
}
