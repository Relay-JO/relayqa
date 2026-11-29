/**
 * The frame of the admin's pages (docs/design-system.md § 4.1): accounts, projects, tool settings and
 * the whole security log.
 *
 * The admin stands outside every project, so their pages need no project to open. An admin who has a project of their
 * own reads them inside its project; an admin who has none reads them outside any project, in the same frame. Either
 * way the person's menu holds the four pages under the "Admin panel". A person who is not the admin has
 * no such page: the server refuses every call, and the page sends them away.
 */
import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { signInPath, useSession } from '../lib/SessionContext'
import { homeOf, pathOf, useSlug } from '../lib/pages'

/** The admin's pages, by their name in `PAGES`. */
export type AdminPageName = 'adminAccounts' | 'adminProjects' | 'adminSettings' | 'adminSecurityLog'

/**
 * One of the admin's pages, in the frame that fits the admin who opens it.
 *
 * @param page - which page this is, so an admin with a project is sent to it inside that project's frame.
 */
export function AdminFrame({ page, children }: { page: AdminPageName; children: ReactNode }) {
  const { t } = useLanguage()
  const { me, ready } = useSession()
  const slug = useSlug()
  const location = useLocation()
  const admin = !!me?.is_admin
  if (!ready) return <div className="loading">{t('common.loading')}</div>
  if (!me) return <Navigate to={signInPath(location.pathname + location.search)} replace />
  if (!admin) return <Navigate to={slug ? pathOf('tasks', { slug }) : homeOf(me)} replace />
  // the session names the project the admin opened last: the page sends no read to learn it (§ Performance)
  if (!slug && me.last_project) return <Navigate to={pathOf(page, { slug: me.last_project })} replace />
  return <>{children}</>
}
