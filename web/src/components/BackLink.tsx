/**
 * The way back of a page of the full width (docs/design-system.md §§ 9.4, 5.3): a plain button at the page's top,
 * the arrow and the name of the place the page was opened from. Esc goes back too.
 *
 * The open check's and ticket's strip draws the same button in its own shape (`OpenShell`).
 */
import { useLanguage } from '../i18n/language'
import { useEscBack, useOriginName, type Origin } from '../lib/wayBack'
import { Hint } from './Hint'
import { Icon } from './Icon'

/** What `useWayBack` returns: where the way back leads, and the act of going there. */
export interface WayBack { back: Origin; goBack: (extra?: object) => void }

/** Draw the way-back button of a page, and listen for Esc. */
export function BackLink({ back, goBack }: WayBack) {
  const { t } = useLanguage()
  useEscBack(goBack)
  const place = useOriginName(back)
  const words = t('open.backTo', { place })
  return (
    <div className="report-top">
      <Hint text={`${words} (Esc)`}>
        <button type="button" className="btn report-back" aria-label={words} onClick={() => goBack()}>
          <Icon name="ti-arrow-right" />
          <span>{place}</span>
        </button>
      </Hint>
    </div>
  )
}
