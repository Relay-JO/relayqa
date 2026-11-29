/**
 * The search over the whole library (docs/design-system.md § 9.1): by a check's code or text, each match with its path.
 *
 * The search is an act's read, sent as the person types after a pause, never by the page's load. A match opens its place
 * and the check in the library.
 */
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { libraryPath } from '../../../lib/library'
import { useProject } from '../../../lib/ProjectContext'
import type { SearchHit } from '../../../lib/types'
import { Icon } from '../../../components/Icon'

/** The pause after the last keystroke before a search runs, in milliseconds. */
const SEARCH_DELAY_MS = 200

/** Draw the field and, under it, the checks that match. */
export function LibrarySearch() {
  const { api, slug } = useProject()
  const { t } = useLanguage()
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<SearchHit[] | null>(null)

  useEffect(() => {
    if (!q.trim()) {
      setHits(null)
      return
    }
    // an answer that comes back after the text changed again is dropped, so a slow old search never covers a newer one
    let current = true
    const timer = setTimeout(() => {
      api.search(q).then((found) => { if (current) setHits(found.checks) }, () => { if (current) setHits([]) })
    }, SEARCH_DELAY_MS)
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [q, api])

  return (
    <div className="library-find">
      <label className="library-search">
        <Icon name="ti-search" />
        <input value={q} aria-label={t('library.search')} placeholder={t('library.search')} autoComplete="off"
          onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Escape' && setQ('')} />
      </label>
      {hits && (
        <div className="library-results">
          {hits.length === 0 && <p className="empty">{t('library.noMatch', { q })}</p>}
          {hits.map((hit) => (
            <Link key={hit.code} to={libraryPath(slug, { place: hit.crumbs.at(-1)?.id, check: hit.code })} onClick={() => setQ('')}>
              <span className="code">{hit.code}</span><span className="grow">{hit.element}</span>
              <small>{hit.crumbs.map((c) => c.title).join(' › ')}</small>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
