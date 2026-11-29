/**
 * The chips of who holds how many checks of a round (docs/design-system.md §§ 9.1, 9.2): the round's card and the
 * round's sections draw the same ones.
 */
import { useLanguage } from '../../../i18n/language'
import { useSession } from '../../../lib/SessionContext'
import type { SectionHolder } from '../../../lib/types'
import { Icon } from '../../../components/Icon'

/**
 * Draw a chip for each holder: the pool with its box, the person themself as "You" in the info tone, each with its count.
 *
 * The chips are bare: the caller's `releases-held` row wraps them, so it can put something beside them.
 *
 * @param holders - the holders, people first and the pool last.
 */
export function HolderChips({ holders }: { holders: SectionHolder[] }) {
  const { t } = useLanguage()
  const { me } = useSession()
  return (
    <>
      {holders.map((h) => {
        const mine = h.person_id === me?.id
        const name = h.person_id === null ? t('sections.pool') : mine ? t('ticket.you') : h.name ?? ''
        return (
          <span key={h.person_id ?? 'pool'} className="releases-chip">
            <span className="releases-av" aria-hidden>{h.person_id === null ? <Icon name="ti-box" /> : [...name][0]}</span>
            {mine ? <b className="tone-text t-info">{name}</b> : <bdi>{name}</bdi>}<b>{h.count}</b>
          </span>
        )
      })}
    </>
  )
}
