/**
 * The retest's verdict (docs/design-system.md § 9.3), a form under the details' line: where to check the ticket, the
 * build checked on (required, filled with the last round's), what was seen (required with the negative verdict), and the
 * two verdicts of the ticket's kind, beside the other actions.
 *
 * It stays a form of its own, not a button: the verdict says what the tester saw, on which build.
 */
import { useState, type ReactNode } from 'react'

import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { stepsLabel } from '../../../lib/steps'
import type { TicketAction, TicketDetail } from '../../../lib/types'
import { Icon } from '../../../components/Icon'

/** The verdicts' values, the positive first: a bug is fixed or not, an enhancement or a feature done or not. */
export const VERDICTS = ['fixed', 'not_fixed', 'done', 'not_done'] as const

/** The verdict buttons' names, by the verdict's value (the glossary's names). */
const VERDICT_LABEL = {
  fixed: 'ticket.verdict.fixed', not_fixed: 'ticket.verdict.notFixed',
  done: 'ticket.verdict.done', not_done: 'ticket.verdict.notDone',
} as const satisfies Record<(typeof VERDICTS)[number], MessageKey>

/**
 * Draw the verdict form.
 *
 * @param act - sends the verdict; it answers null when it was done, or the rejection text, which the card shows.
 * @param others - the other actions of the work, drawn beside the verdicts.
 */
export function RetestForm({ ticket, act, others }: {
  ticket: TicketDetail
  act: (payload: TicketAction) => void
  others: ReactNode
}) {
  const { t } = useLanguage()
  const verdicts = VERDICTS.filter((v) => ticket.allowed_actions.includes(v))
  const [build, setBuild] = useState(ticket.retest_build ?? '')
  const [seen, setSeen] = useState('')
  const environment = ticket.opened_round?.environment
  const place = [environment, ticket.product_language?.name].filter(Boolean).join(' · ')
  const where = [place, ticket.check_code].filter(Boolean).join(' · ')
  return (
    <div className="ticket-verdict">
      {where && (
        <div className="hint-line">
          {ticket.step_no
            ? t('ticket.retestWhere', { environment: place || t('ticket.verdictTheProject'), steps: stepsLabel(ticket.step_no, ticket.joined_steps, t), check: ticket.check_code ?? '' })
            : t('ticket.verdictWhere', { where })}
        </div>
      )}
      {ticket.joined_steps?.length ? <div className="hint-line">{t('ticket.oneVerdict')}</div> : null}
      <label className="field-label req" htmlFor="ticket-build">{t('ticket.verdictBuild')}</label>
      <input id="ticket-build" className="field ltr" value={build} onChange={(e) => setBuild(e.target.value)} maxLength={40}
        placeholder={t('ticket.verdictBuildPlaceholder')} />
      <div className="hint-line">
        {ticket.retest_build ? t('ticket.verdictBuildHint', { environment: environment ?? t('ticket.verdictTheProject') }) : t('ticket.verdictNoRound')}
      </div>
      <label className="field-label" htmlFor="ticket-seen">{t('ticket.verdictSeen')}</label>
      <textarea id="ticket-seen" value={seen} onChange={(e) => setSeen(e.target.value)}
        placeholder={t('ticket.verdictSeenPlaceholder', { negative: t(VERDICT_LABEL[verdicts[verdicts.length - 1]]) })} />
      <div className="actions">
        {verdicts.map((v) => {
          const negative = v === 'not_fixed' || v === 'not_done'
          return (
            <button key={v} type="button" className={`btn ${negative ? 'danger' : 'primary'}`} disabled={!build.trim() || (negative && !seen.trim())}
              onClick={() => act({ action: v, build: build.trim(), body: seen.trim() || null })}>
              <Icon name={negative ? 'ti-x' : 'ti-check'} />{t(VERDICT_LABEL[v])}
            </button>
          )
        })}
        {others}
      </div>
    </div>
  )
}
