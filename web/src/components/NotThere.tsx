/**
 * The page for what is not there (docs/design-system.md § 9.6): an address no page has, a project that does not exist, and
 * a project's frame the server did not give. It stands in the frame, so the bar stays as the way out.
 */
import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { useSession } from '../lib/SessionContext'
import { Icon } from './Icon'

/** Draw an icon, one sentence, the address when it says what is missing, and one way on. */
function NotThere({ icon, message, address, children }: { icon: string; message: string; address?: string; children: ReactNode }) {
  return (
    <div className="not-there">
      <div className="not-there-icon"><Icon name={icon} /></div>
      <h1>{message}</h1>
      {address && <div className="not-there-address" dir="ltr">{address}</div>}
      {children}
    </div>
  )
}

/** The link to "My projects", the way on from what is not there. */
function ToMyProjects() {
  const { t } = useLanguage()
  return <Link className="btn primary" to={pathOf('projects')}>{t('nav.myProjects')}</Link>
}

/** The page of an address no page has: a person with no session is led to sign in. */
export function NoSuchPage() {
  const { t } = useLanguage()
  const { me, ready } = useSession()
  const { pathname } = useLocation()
  if (!ready) return null
  return (
    <NotThere icon="ti-route-off" message={t('notThere.page')} address={pathname}>
      {me ? <ToMyProjects /> : <Link className="btn primary" to={pathOf('signIn')}>{t('person.signIn')}</Link>}
    </NotThere>
  )
}

/**
 * The page of a project's frame that did not come: a project that does not exist says so in the server's words; any
 * other failure offers the read again, since "My projects" needs the same server.
 */
export function ProjectFailed({ message, missing, retry }: { message: string; missing: boolean; retry: () => void }) {
  const { t } = useLanguage()
  const { pathname } = useLocation()
  if (missing) return <NotThere icon="ti-folder-off" message={message} address={pathname}><ToMyProjects /></NotThere>
  return <NotThere icon="ti-plug-off" message={message}><button type="button" className="btn primary" onClick={retry}>{t('notThere.retry')}</button></NotThere>
}
