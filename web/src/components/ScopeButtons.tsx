/**
 * All / Mine / Pool over a list (docs/design-system.md § 5.3): three of the tool's buttons with soft corners, each in its
 * tone with its icon and its count, the chosen one tinted in its tone. On the tickets page, Pool is the triage queue
 * (`CONTEXT.md`).
 */
import { useLanguage } from '../i18n/language'
import type { MessageKey } from '../i18n/en'
import type { TicketsQuery } from '../lib/types'
import { Hint } from './Hint'
import { Icon } from './Icon'

/** The three scopes of a list. */
export type Scope = NonNullable<TicketsQuery['scope']>

/** Each scope with its icon, its tone and the words of its name and of its hint over tickets and over checks. */
const BUTTONS = [
  { key: 'all', icon: 'ti-list', tone: 't-neutral', name: 'scope.all', hint: { tickets: 'scope.allTickets', checks: 'scope.allHint' } },
  { key: 'mine', icon: 'ti-user', tone: 't-info', name: 'scope.mine', hint: { tickets: 'scope.mineTickets', checks: 'scope.mineHint' } },
  { key: 'pool', icon: 'ti-box', tone: 't-warning', name: 'scope.pool', hint: { tickets: 'scope.poolTickets', checks: 'scope.poolHint' } },
] as const satisfies readonly { key: Scope; icon: string; tone: string; name: MessageKey; hint: Record<'tickets' | 'checks', MessageKey> }[]

/**
 * The scope's three buttons.
 *
 * @param scope - the chosen scope.
 * @param counts - how many each scope holds; `undefined` while the list loads.
 * @param onPick - the choice of another scope.
 * @param hints - what the scope is over, which words its hints: tickets (the default) or the round's checks.
 * @param only - the scopes drawn, in their order; every one when absent (the open ticket's strip draws All and Mine).
 * @param compact - each button its icon and its count, its name on hover (the strips over an open item).
 */
export function ScopeButtons({ scope, counts, onPick, hints = 'tickets', only, compact }: {
  scope: Scope
  counts: Record<Scope, number> | undefined
  onPick: (scope: Scope) => void
  hints?: 'tickets' | 'checks'
  only?: Scope[]
  compact?: boolean
}) {
  const { t } = useLanguage()
  return (
    <div className={`scope-buttons ${compact ? 'compact' : ''}`} role="radiogroup" aria-label={t('scope.all')}>
      {BUTTONS.filter((b) => !only || only.includes(b.key)).map((b) => {
        const count = counts?.[b.key] ?? '…'
        return (
          <Hint key={b.key} text={compact ? `${t(b.name)} · ${t(b.hint[hints])}` : t(b.hint[hints])}>
            <button type="button" role="radio" aria-checked={scope === b.key} className={`scope-btn ${b.tone} ${scope === b.key ? 'on' : ''}`}
              aria-label={compact ? `${t(b.name)} ${count}` : undefined} onClick={() => onPick(b.key)}>
              <Icon name={b.icon} />{!compact && t(b.name)}<b>{count}</b>
            </button>
          </Hint>
        )
      })}
    </div>
  )
}
