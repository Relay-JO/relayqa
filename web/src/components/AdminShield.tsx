/**
 * The admin's shield in the person's row (docs/design-system.md § 8): for the tool's admin alone, it opens the
 * admin's four pages, under a head that names it "Admin panel".
 *
 * From a project, the pages open inside its frame, so the bar keeps the project (as the person's menu did).
 */
import { useCallback, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import type { MessageKey } from '../i18n/en'
import { useLanguage } from '../i18n/language'
import { pathOf, type PageId } from '../lib/pages'
import { useBarSlug } from '../lib/ProjectContext'
import { useSession } from '../lib/SessionContext'
import { useDismiss } from '../lib/useDismiss'
import { Hint } from './Hint'
import { Icon } from './Icon'

/** The admin's pages, in the menu's order, each with its icon and its name. */
const ADMIN_PAGES: readonly { page: Extract<PageId, `admin${string}`>; icon: string; label: MessageKey }[] = [
  { page: 'adminAccounts', icon: 'ti-user-shield', label: 'nav.accounts' },
  { page: 'adminProjects', icon: 'ti-folders', label: 'nav.projects' },
  { page: 'adminSettings', icon: 'ti-settings', label: 'nav.toolSettings' },
  { page: 'adminSecurityLog', icon: 'ti-shield-lock', label: 'nav.securityLog' },
]

/** The admin's shield and its menu; nothing for anyone else. */
export function AdminShield() {
  const { me } = useSession()
  const { t } = useLanguage()
  const slug = useBarSlug()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)

  if (!me?.is_admin) return null
  return (
    <div className="admin-shield" ref={box}>
      <Hint text={t('bar.adminPanel')}>
        <button type="button" className="admin-shield-btn" aria-haspopup="menu" aria-expanded={open} aria-label={t('bar.adminPanel')}
          onClick={() => setOpen(!open)}>
          <Icon name="ti-shield-check" />
        </button>
      </Hint>
      {open && (
        <div className="admin-shield-menu" role="menu" aria-label={t('bar.adminPanel')}>
          <div className="admin-shield-head"><Icon name="ti-shield-check" />{t('bar.adminPanel')}</div>
          {ADMIN_PAGES.map((row) => (
            <Link key={row.page} to={pathOf(row.page, { slug })} role="menuitem" onClick={close}>
              <Icon name={row.icon} />{t(row.label)}
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
