/** The things a person chose, each as a tag with an x that takes it back (a round's environments, the checks it picks). */
import { useLanguage } from '../../../i18n/language'
import { Icon } from '../../../components/Icon'

/** One tag: the key it is taken back by, what it shows, and whether that is code (written left to right). */
export interface Tag {
  key: string
  label: string
  code?: boolean
}

/**
 * The tags, one line that wraps; nothing when there are none.
 *
 * @param label - the list's accessible name.
 * @param onRemove - called with the key of the tag whose x was pressed.
 */
export function TagList({ label, tags, onRemove }: { label: string; tags: Tag[]; onRemove: (key: string) => void }) {
  const { t } = useLanguage()
  if (tags.length === 0) return null
  return (
    <ul className="tags" aria-label={label}>
      {tags.map((tag) => (
        <li key={tag.key} className="tag">
          <span className={tag.code ? 'code' : undefined}><bdi>{tag.label}</bdi></span>
          <button type="button" className="tag-x" aria-label={t('common.removeNamed', { name: tag.label })} onClick={() => onRemove(tag.key)}>
            <Icon name="ti-x" />
          </button>
        </li>
      ))}
    </ul>
  )
}
