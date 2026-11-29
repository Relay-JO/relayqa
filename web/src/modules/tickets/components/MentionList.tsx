/**
 * The "@" list under a field of a ticket's conversation: the project's human members whose
 * name holds what follows the "@", each with their first letter, their name and "Away" when away.
 */
import { useLanguage } from '../../../i18n/language'
import type { Mentionable } from '../lib/mentions'

/**
 * Draw the list.
 *
 * @param active - the index of the choice Enter picks.
 */
export function MentionList({ choices, active, onPick }: { choices: Mentionable[]; active: number; onPick: (p: Mentionable) => void }) {
  const { t } = useLanguage()
  return (
    <div className="mention-list" role="listbox" aria-label={t('ticket.mentionList')}>
      {choices.map((p, i) => (
        // the mouse down picks before the field loses its focus
        <div key={p.id} role="option" aria-selected={i === active} className={i === active ? 'on' : undefined}
          onMouseDown={(e) => { e.preventDefault(); onPick(p) }}>
          <span className="mention-letter" aria-hidden>{p.name.charAt(0)}</span>
          <bdi>{p.name}</bdi>
          {p.away && <span className="muted small">{t('state.away')}</span>}
        </div>
      ))}
    </div>
  )
}
