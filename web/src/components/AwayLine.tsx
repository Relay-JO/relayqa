/**
 * The line that says the person is away in this project, under a page's title (docs/design-system.md § 8): a dot,
 * since when, that their queue is open to colleagues, and one press to be available again.
 *
 * Every project page draws it while `boot.away`; it draws nothing otherwise.
 */
import { useLanguage } from '../i18n/language'
import { fmtDay } from '../lib/format'
import { useProject } from '../lib/ProjectContext'
import { useMyState } from './StateLine'

/** The away line of the open project. */
export function AwayLine() {
  const { boot, slug } = useProject()
  const { t, lang } = useLanguage()
  const { send, sending } = useMyState(slug, boot.project.name)
  if (!boot.away) return null
  return (
    <p className="away-line">
      <span className="state-dot" aria-hidden />
      <b>{t('state.awayLine', { project: boot.project.name, date: boot.away_since ? fmtDay(boot.away_since, lang) : '' })}</b>
      <span className="muted">{t('state.awayLineSub')}</span>
      <button type="button" className="btn sm" disabled={sending} onClick={() => void send(false)}>{t('tasks.beAvailable')}</button>
    </p>
  )
}
