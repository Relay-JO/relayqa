/**
 * The bar's search (docs/design-system.md § 8): "Search or go to", and the panel it opens under the bar.
 *
 * The button and `Ctrl K` (or `⌘ K`) anywhere open the panel: a field, then the checks found (code, element, the
 * branch's title) and the tickets found (kind, code, title, status), 5 and 3 at most. The search is the act's read
 * (`GET /search`), sent after 200ms of quiet as the person types, never by a page's load. Esc, a click outside it and a
 * choice close it.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { useProject } from '../lib/ProjectContext'
import type { SearchHits } from '../lib/types'
import { useDismiss } from '../lib/useDismiss'
import { StatusBadge } from './Badge'
import { Hint } from './Hint'
import { Icon } from './Icon'
import { KindIcon } from './KindMark'

/** The quiet, in milliseconds, after the last key before the search is sent. */
const DEBOUNCE_MS = 200

/** The panel under the bar: the field and what it found. The bar draws it once, whichever trigger opened it. */
export function SearchPanel({ onClose }: { onClose: () => void }) {
  const { api, slug } = useProject()
  const { t } = useLanguage()
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<SearchHits | null>(null)
  const box = useRef<HTMLDivElement>(null)
  useDismiss(box, true, onClose)
  const text = q.trim()

  useEffect(() => {
    if (!text) { setHits(null); return undefined }
    // an older answer that lands after a newer search is dropped
    let current = true
    const timer = window.setTimeout(() => {
      api.search(text).then((found) => { if (current) setHits(found) }, () => { if (current) setHits({ checks: [], tickets: [] }) })
    }, DEBOUNCE_MS)
    return () => { current = false; window.clearTimeout(timer) }
  }, [api, text])

  return (
    <div className="shell-search" role="dialog" aria-label={t('bar.search')} ref={box}>
      <div className="s-in">
        <label className="s-field">
          <Icon name="ti-search" />
          {/* the panel opens to be typed in */}
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('bar.searchPlaceholder')}
            aria-label={t('bar.search')} autoComplete="off" />
          <kbd>Esc</kbd>
        </label>
        {hits && (
          <div className="s-res">
            {hits.checks.length > 0 && <h3>{t('bar.searchChecks')}</h3>}
            {hits.checks.map((c) => (
              <Link key={c.code} to={pathOf('check', { slug, code: c.code })} onClick={onClose}>
                <span className="code">{c.code}</span><span className="grow">{c.element}</span><small>{c.crumbs.at(-1)?.title}</small>
              </Link>
            ))}
            {hits.tickets.length > 0 && <h3>{t('bar.searchTickets')}</h3>}
            {hits.tickets.map((ticket) => (
              <Link key={ticket.code} to={pathOf('ticket', { slug, code: ticket.code })} onClick={onClose}>
                <KindIcon kind={ticket.kind} /><span className="code">{ticket.code}</span><span className="grow">{ticket.title}</span>
                <StatusBadge status={ticket.status} reason={ticket.close_reason} />
              </Link>
            ))}
            {hits.checks.length === 0 && hits.tickets.length === 0 && <p className="s-none">{t('bar.searchNone', { q: text })}</p>}
          </div>
        )}
      </div>
    </div>
  )
}

/** What the bar's search holds: whether its panel is open, and the moves; `Ctrl K` opens it from any page. */
export interface SearchState { open: boolean; show: () => void; close: () => void }

/** Hold whether the search is open, and open it on Ctrl K, inside a project alone: it searches the project open. */
export function useSearch(slug: string | undefined): SearchState {
  const [openIn, setOpenIn] = useState<string | null>(null)
  const show = useCallback(() => { if (slug) setOpenIn(slug) }, [slug])
  const close = useCallback(() => setOpenIn(null), [])
  useEffect(() => {
    if (!slug) return undefined
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault()
        setOpenIn(slug)
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [slug])
  return { open: openIn !== null && openIn === slug, show, close }
}

/** A button that opens the search; the bar draws two (design-system.md § 8), the drawer's width shows one of them. */
export function SearchTrigger({ search, className = '' }: { search: SearchState; className?: string }) {
  const { t } = useLanguage()
  return (
    <Hint text={`${t('bar.search')} (Ctrl K)`}>
      <button type="button" className={`shell-find ${className}`} aria-label={t('bar.search')} aria-haspopup="dialog"
        aria-expanded={search.open} onClick={search.show}>
        <Icon name="ti-search" /><span>{t('bar.search')}</span><kbd>Ctrl K</kbd>
      </button>
    </Hint>
  )
}
