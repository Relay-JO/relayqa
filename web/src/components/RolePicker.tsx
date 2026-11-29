/**
 * The roles a person is given, as option cards: each role with what it does, the roles being a set and not a ladder
 * (docs/design-system.md § 5.1).
 *
 * The owner role is never one of an invitation's choices: it is offered to a member, who accepts it. A card can be
 * fixed (ticked and not to be changed here), and a card can carry a choice that belongs to it, drawn under it.
 */
import type { ReactNode } from 'react'

import type { MessageKey } from '../i18n/en'
import { useLanguage } from '../i18n/language'
import type { Role } from '../lib/types'
import { ROLE_NAME } from './Roles'

/** What each role does, by catalog key. */
const ROLE_DOES: Record<Role, MessageKey> = { owner: 'role.ownerDoes', tester: 'role.testerDoes', developer: 'role.developerDoes' }

/** One option card: a box, a name and a line under it; `sub` marks a choice that belongs to the card above it. */
export function OptionCard({ label, note, checked, disabled, sub, onChange }: {
  label: string
  note: ReactNode
  checked: boolean
  disabled?: boolean
  sub?: boolean
  onChange?: (on: boolean) => void
}) {
  return (
    <label className={`opt ${sub ? 'sub' : ''} ${disabled ? 'off' : ''}`}>
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange?.(e.target.checked)} />
      <span><b>{label}</b><span className="d">{note}</span></span>
    </label>
  )
}

/** The role cards of the roles named, ticked as `value` says; a role in `fixed` is ticked and cannot be changed. */
export function RoleOptions({ roles, value, onChange, fixed = [] }: {
  roles: Role[]
  value: Role[]
  onChange: (roles: Role[]) => void
  fixed?: Role[]
}) {
  const { t } = useLanguage()
  /** Tick or untick one role, keeping the catalog's order. */
  const toggle = (role: Role, on: boolean) => onChange(roles.filter((r) => (r === role ? on : value.includes(r))))
  return (
    <div className="opts">
      {roles.map((role) => (
        <OptionCard key={role} label={t(ROLE_NAME[role])} note={t(ROLE_DOES[role])}
          checked={fixed.includes(role) || value.includes(role)} disabled={fixed.includes(role)} onChange={(on) => toggle(role, on)} />
      ))}
    </div>
  )
}
