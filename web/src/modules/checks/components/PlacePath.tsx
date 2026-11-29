/**
 * The path over a place's page (docs/design-system.md § 9.2): "Round 2 › Sales › Payment".
 *
 * The first link is the round's tab, with its icon, back to the round's page; each place above is a link to its page, and
 * the place the page is about is plain. The node page draws it, and the open check will.
 */
import { Fragment } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { Crumb } from '../../../lib/types'
import { Icon } from '../../../components/Icon'

/**
 * Draw the path.
 *
 * @param crumbs - the places from the section down to the page's own, which is the last.
 */
export function PlacePath({ crumbs }: { crumbs: Crumb[] }) {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const round = boot.round_in_view
  return (
    <nav className="place-trail" aria-label={t('nav.path')}>
      <Link to={pathOf('round', { slug })}><Icon name="ti-layout-grid" />{round ? t('rounds.roundN', { number: round.number }) : t('nav.round')}</Link>
      {crumbs.map((crumb, i) => (
        <Fragment key={crumb.id}>
          <Icon name="ti-chevron-left" />
          {i < crumbs.length - 1 ? <Link to={pathOf('node', { slug, id: crumb.id })}>{crumb.title}</Link> : <b aria-current="page">{crumb.title}</b>}
        </Fragment>
      ))}
    </nav>
  )
}
