/**
 * The person in the bar (docs/design-system.md § 8): a circle alone, holding the first letter of their name.
 *
 * It opens the person's menu: the name, the admin's mark and the email; "My account", "My invitations", "Docs" and
 * "Source code" (links to the docs site and to the source, each in a new tab); "Sign out"; and a muted foot line,
 * "Built with RelayQA", linking the upstream. The admin's circle carries a gold ring, and the mark in the menu has the
 * same gold. With nobody signed in the bar offers the sign-in instead.
 */
import { useCallback, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { pathOf } from '../lib/pages'
import product from '../lib/product.json'
import { useBarSlug } from '../lib/ProjectContext'
import { useSession } from '../lib/SessionContext'
import { useDismiss } from '../lib/useDismiss'
import { Icon } from './Icon'

/** The person's circle and its menu, or the way to the sign-in. */
export function PersonMenu() {
  const { me, ready, signOut } = useSession()
  const { t } = useLanguage()
  const navigate = useNavigate()
  // from a project, "My account" opens inside its frame, so the bar keeps the project
  const slug = useBarSlug()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)

  if (!ready) return null
  if (!me) return <Link to={pathOf('signIn')} className="btn">{t('person.signIn')}</Link>
  const label = me.is_admin ? `${me.name} · ${t('person.admin')}` : me.name
  const [before, after = ''] = t('person.builtWith', { name: '{name}' }).split('{name}')

  /** End the session, then show the sign-in. */
  const leave = async () => {
    close()
    await signOut()
    navigate(pathOf('signIn'))
  }

  return (
    <div className="person" ref={box}>
      <button type="button" className={`person-btn ${me.is_admin ? 'is-admin' : ''}`} aria-haspopup="menu" aria-expanded={open}
        aria-label={label} onClick={() => setOpen(!open)}>
        <span className="avatar" aria-hidden>{[...me.name][0]}</span>
      </button>
      {open && (
        <div className="person-menu" role="menu" aria-label={label}>
          <div className="person-head">
            <div className="grow">
              <div className="person-name">
                <b>{me.name}</b>
                {me.is_admin && <span className="badge plain t-warning"><Icon name="ti-shield-check" />{t('bar.toolAdmin')}</span>}
              </div>
              {/* an email is left-to-right text, isolated inside its line */}
              <div className="small muted"><span className="ltr">{me.email}</span></div>
            </div>
          </div>
          <Link to={pathOf('account', { slug })} role="menuitem" onClick={close}><Icon name="ti-user-circle" />{t('account.title')}</Link>
          <Link to={pathOf('accountInvitations', { slug })} role="menuitem" onClick={close}><Icon name="ti-mail" />{t('invitations.title')}</Link>
          <a href={product.docs} target="_blank" rel="noreferrer" role="menuitem" onClick={close}>
            <Icon name="ti-book" />{t('person.docs')}
          </a>
          <a href={product.sourceCode} target="_blank" rel="noreferrer" role="menuitem" onClick={close}>
            <Icon name="ti-brand-github" />{t('person.sourceCode')}
          </a>
          <hr />
          <button type="button" role="menuitem" onClick={leave}><Icon name="ti-logout" />{t('person.signOut')}</button>
          {/* a notice, not an act: it reads the upstream's name, which a fork keeps while it renames its product */}
          <div className="person-built-with small muted">
            {before}<a href={product.upstream.url} target="_blank" rel="noreferrer" dir="ltr">{product.upstream.name}</a>{after}
          </div>
        </div>
      )}
    </div>
  )
}
