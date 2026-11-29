/**
 * How a ticket's scenario steps are said: "step 3", "steps 3 and 5", "steps 3, 5 and 7".
 *
 * The UI's twin of the server's `tickets.step_list`.
 */
import type { MessageKey } from '../i18n/en'

/** The `t` of `useLanguage()`, as these helpers need it. */
type Translate = (key: MessageKey, params?: Record<string, string | number>) => string

/**
 * Return step numbers as a reader says them: "3", "3 and 5", "3, 5 and 7", in the language of `t`.
 *
 * Arabic joins every number with its "and", so its two joiners are one word.
 */
export function stepList(nos: number[], t: Translate): string {
  if (nos.length < 2) return nos.join('')
  return `${nos.slice(0, -1).join(t('ticket.stepListJoin'))}${t('ticket.stepListLast')}${nos[nos.length - 1]}`
}

/**
 * Return where a ticket was found in its scenario: "step 3" for one step, "steps 3 and 5" with steps that joined it.
 *
 * @param joined - the steps that joined the ticket after `stepNo` (`joined_steps`); none for a ticket of one step.
 */
export function stepsLabel(stepNo: number, joined: number[] | undefined, t: Translate): string {
  return joined?.length ? t('ticket.atSteps', { steps: stepList([stepNo, ...joined], t) }) : t('ticket.atStep', { n: stepNo })
}
