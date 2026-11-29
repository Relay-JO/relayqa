/** The card that says why a person sees no project, and how one comes (My projects, Home). */
import { useLanguage } from '../../../i18n/language'
import { Icon } from '../../../components/Icon'

/** Draw the card of a person who is a member of no project. */
export function NoProjectCard() {
  const { t } = useLanguage()
  return (
    <div className="card project-none">
      <Icon name="ti-folders" /><b>{t('projects.none')}</b>
      <span>{t('projects.noneHow')}</span>
    </div>
  )
}
