/** The team's cards (design-system.md § 9.4): a person's card solid, an agent's dashed, each with its numbers in the period. */
import { useLanguage } from '../../../i18n/language'
import type { TeamCard } from '../../../lib/types'
import { Icon } from '../../../components/Icon'
import { ROLE_NAME } from '../../../components/Roles'

/** A percent of the wire, "—" while nothing was judged. */
const percent = (value: number | null) => (value === null ? '—' : `${value}%`)

/** A person's card: their roles, their results, tickets and retests, and their fixes when they have any. */
export function PersonCard({ card }: { card: TeamCard }) {
  const { t } = useLanguage()
  return (
    <div className="report-person">
      <h4><bdi>{card.name}</bdi></h4>
      <p>{card.roles.map((role) => t(ROLE_NAME[role])).join(' · ')}</p>
      <div className="report-kv">
        <span>{t('reports.team.results')}</span><b>{card.results}</b>
        <span>{t('reports.team.opened')}</span><b>{card.opened}</b>
        <span>{t('reports.team.retests')}</span><b>{card.retests}</b>
        {card.fixes > 0 && (
          <>
            <span>{t('reports.team.fixes')}</span><b>{card.fixes}</b>
            <span>{t('reports.team.back')}</span><b>{percent(card.back_percent)}</b>
          </>
        )}
      </div>
    </div>
  )
}

/** An agent's card, dashed: whose agent it is, its fixes, how far they held, and its checks that came back unclear. */
export function AgentCard({ card }: { card: TeamCard }) {
  const { t } = useLanguage()
  return (
    <div className="report-person agent">
      <h4><Icon name="ti-robot" /> <bdi>{card.name}</bdi></h4>
      <p>{t('reports.team.agentOf', { name: card.owner ?? '' })}</p>
      <div className="report-kv">
        <span>{t('reports.team.fixes')}</span><b>{card.fixes}</b>
        <span>{t('reports.team.firstTime')}</span><b>{percent(card.first_time_right_percent)}</b>
        <span>{t('reports.team.back')}</span><b>{percent(card.back_percent)}</b>
        <span>{t('reports.team.unclear')}</span><b>{card.unclear_checks}</b>
      </div>
    </div>
  )
}

/** A member's card of either kind. */
export function MemberCard({ card }: { card: TeamCard }) {
  return card.kind === 'agent' ? <AgentCard card={card} /> : <PersonCard card={card} />
}

/** The line drawn in place of the cards while no card has a result or a fix. */
export function NoNumbers() {
  const { t } = useLanguage()
  return (
    <div className="report-empty">
      <Icon name="ti-users" />
      <b>{t('reports.team.fewTitle')}</b>
      <span>{t('reports.team.fewLine')}</span>
    </div>
  )
}

/** Return whether any card has a number to show. */
export function hasNumbers(cards: TeamCard[]): boolean {
  return cards.some((c) => c.results > 0 || c.fixes > 0)
}
