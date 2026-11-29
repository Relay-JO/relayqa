/** "7 of 17 left" with a bar beside it: what a section of a round has still to be checked. */
import { useLanguage } from '../../../i18n/language'

/**
 * The bar of what is done, with how many are left of the total beside it.
 *
 * @param left - how many still wait for a result.
 * @param total - how many there are.
 */
export function LeftLine({ left, total }: { left: number; total: number }) {
  const { t } = useLanguage()
  return (
    <div className="left-line">
      <div className="bar"><span className="ok" style={{ width: `${total ? ((total - left) * 100) / total : 0}%` }} /></div>
      <span className="small">{t('tasks.left', { left, total })}</span>
    </div>
  )
}
