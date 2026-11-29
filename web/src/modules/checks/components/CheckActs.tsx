/**
 * A check's acts on its page, beside who holds it (docs/design-system.md § 9.3): "Take it",
 * "Give back" and "Assign", each drawn from the check's `allowed_actions`.
 */
import { useLanguage } from '../../../i18n/language'
import { useProject } from '../../../lib/ProjectContext'
import type { CheckDetail, Round } from '../../../lib/types'
import type { useCommand } from '../../../lib/useCommand'
import { Icon } from '../../../components/Icon'
import { AssignForm, GiveBackForm } from '../../../components/PartForms'
import { RefusalNote } from '../../../components/RefusalNote'

/** The form a check's act opens under the facts line; none while closed. */
export type CheckAct = 'assign' | 'give-back' | null

/** The command the head holds, shared by the take's button and the note that shows its refusal. */
type Command = ReturnType<typeof useCommand>

/** Draw the check's buttons: "Take it" takes at once; "Give back" and "Assign" open their forms. */
export function CheckActs({ c, round, command, onOpen }: {
  c: CheckDetail
  round: Round
  command: Command
  onOpen: (act: CheckAct) => void
}) {
  const { t } = useLanguage()
  const { api } = useProject()
  const offers = (action: CheckDetail['allowed_actions'][number]) => c.allowed_actions.includes(action)
  if (!offers('take_part') && !offers('give_back_part') && !offers('assign_part')) return null
  return (
    <span className="check-acts">
      {offers('take_part') && (
        <button type="button" className="btn sm primary" disabled={command.sending}
          onClick={() => void command.execute(() => api.takePart(round.id, { check_code: c.code }))}>
          <Icon name="ti-hand-grab" />{t('check.takeIt')}</button>
      )}
      {offers('give_back_part') && (
        <button type="button" className="btn sm" onClick={() => onOpen('give-back')}>
          <Icon name="ti-arrow-back-up" />{t('parts.giveBack')}</button>
      )}
      {offers('assign_part') && (
        <button type="button" className="btn sm" onClick={() => onOpen('assign')}>
          <Icon name="ti-user-share" />{t('parts.assign')}</button>
      )}
    </span>
  )
}

/** Draw the open act's form, under the facts line; a refused take's message stands there too. */
export function CheckActForm({ c, round, act, command, onClose }: {
  c: CheckDetail
  round: Round
  act: CheckAct
  command: Command
  onClose: () => void
}) {
  if (act === 'assign') return <AssignForm place={c.code} round={round} target={{ check_codes: [c.code] }} onClose={onClose} />
  if (act === 'give-back') {
    return <GiveBackForm place={c.code} round={round} starter={round.started_by}
      checks={[{ code: c.code, branch: c.crumbs.at(-1)?.title ?? '' }]} onClose={onClose} />
  }
  return <RefusalNote message={command.refusal?.message} />
}
