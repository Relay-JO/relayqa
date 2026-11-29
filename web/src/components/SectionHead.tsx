/** The read-then-edit section of a card, in My account (design-system.md § 9.5) and in "Tool settings" (design-system.md § 9.5). */
import { Fragment, type ReactNode } from 'react'

import { useLanguage } from '../i18n/language'
import { Icon } from './Icon'

/**
 * A section's line (design-system.md § 9.5): its icon and its name, then "Edit", or "Cancel" and the section's act where "Edit" stood.
 *
 * @param badge - what stands after the name: the part's state (design-system.md § 9.5).
 * @param cancel - false draws the act alone: a part with nothing saved has nothing to go back to.
 * @param busy - a write is on its way: "Cancel" could no longer stop it, and "Edit" would open what it may change.
 */
export function SectionHead({ icon, name, badge, open, onEdit, onClose, act, cancel = true, busy = false }: {
  icon: string; name: string; badge?: ReactNode; open: boolean; onEdit: () => void; onClose: () => void; act: ReactNode; cancel?: boolean; busy?: boolean
}) {
  const { t } = useLanguage()
  return (
    <div className="list-frame-head">
      <b><Icon name={icon} />{name}</b>
      {badge}
      <span className="grow" />
      {open
        ? <>{cancel && <button type="button" className="btn sm" disabled={busy} onClick={onClose}>{t('common.cancel')}</button>}{act}</>
        : <button type="button" className="btn sm" disabled={busy} onClick={onEdit}><Icon name="ti-edit" />{t('common.edit')}</button>}
    </div>
  )
}

/** What a closed section holds: a label and its value a line. */
export function SectionRead({ lines }: { lines: [string, ReactNode][] }) {
  return (
    <dl className="acc-read">
      {lines.map(([label, value]) => <Fragment key={label}><dt>{label}</dt><dd>{value}</dd></Fragment>)}
    </dl>
  )
}
