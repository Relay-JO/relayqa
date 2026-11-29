/**
 * A badge for a value from a lookup table (result · severity · status), and the status badge of a ticket with its close
 * reason.
 *
 * The name and the colour come from the server, not from the UI.
 */
import { useLanguage } from '../i18n/language'
import { useProject } from '../lib/ProjectContext'
import { toneClass } from '../lib/tone'
import type { Bootstrap } from '../lib/types'

/**
 * A coloured badge for a value of a lookup table.
 *
 * @param empty - the text shown for an empty value.
 */
export function Badge({ kind, code, empty = '—', suffix }: {
  kind: keyof Bootstrap['lookups']
  code: string | null | undefined
  empty?: string
  suffix?: string
}) {
  const { label, nameOf } = useProject()
  const lookup = label(kind, code)
  if (!lookup) return <span className="badge t-neutral">{empty}</span>
  return <span className={`badge ${toneClass(lookup.tone)}`}>{nameOf(lookup)}{suffix ? ` · ${suffix}` : ''}</span>
}

/**
 * A ticket's status in its colour.
 *
 * A closed ticket says why it was closed ("Closed · By design") and takes its reason's colour; one closed before reasons
 * existed stays "Closed" alone.
 */
export function StatusBadge({ status, reason }: { status: string; reason?: string | null }) {
  const { label, nameOf } = useProject()
  const s = label('ticket_statuses', status)
  const r = status === 'closed' ? label('close_reasons', reason) : null
  return <span className={`badge ${toneClass(r?.tone ?? s?.tone)}`}>{nameOf(s) ?? status}{r ? ` · ${nameOf(r)}` : ''}</span>
}

/** A release's readiness verdict as a badge: green "Ready", red "Not ready", grey "No verdict" while none counts. */
export function VerdictBadge({ verdict }: { verdict: 'ready' | 'not_ready' | null }) {
  const { t } = useLanguage()
  if (verdict === null) return <span className="badge t-neutral">{t('releases.noVerdictBadge')}</span>
  return verdict === 'ready'
    ? <span className="badge t-success">{t('release.verdict.ready')}</span>
    : <span className="badge t-danger">{t('release.verdict.notReady')}</span>
}
