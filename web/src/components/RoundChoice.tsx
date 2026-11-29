/** The running rounds a person may enter, for a page that has none in view while several run (docs/design-system.md § 9.2). */
import { useLanguage } from '../i18n/language'
import { useProject } from '../lib/ProjectContext'
import { useCommand } from '../lib/useCommand'
import { RefusalNote } from './RefusalNote'

/** A note that asks which round the person works in, with one button to enter each running round. */
export function RoundChoice() {
  const { api, boot } = useProject()
  const { t } = useLanguage()
  const { execute, refusal } = useCommand()
  return (
    <div className="note-box small round-choice" role="group" aria-label={t('round.view.running')}>
      <p>{t('round.view.pick')}</p>
      {boot.round_menu.running.map((r) => (
        <div className="row" key={r.id}>
          <span><b>{r.number}</b> <bdi>{r.title}</bdi>{r.build && <span className="muted ltr"> · {r.build}</span>}</span>
          <button type="button" className="btn sm ms-auto" onClick={() => execute(() => api.enterRound(r.id))}>{t('round.view.enter')}</button>
        </div>
      ))}
      <RefusalNote message={refusal?.message} />
    </div>
  )
}
