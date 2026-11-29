/**
 * The mark that says the person who holds something is away, wherever a holder is named: a table's "Held by", a check's
 * cell, a ticket's page, a round's sections. It is a tag that details a row, so it is neutral.
 */
import { useLanguage } from '../i18n/language'

/** Draw "Away" beside a holder's name. */
export function AwayMark() {
  const { t } = useLanguage()
  return <span className="badge t-neutral">{t('check.awayMark')}</span>
}
