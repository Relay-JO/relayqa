/**
 * The pager under a long list (docs/design-system.md § 5.2): "11–20 of 63" on the start side; the lines' choice, the
 * previous page, the page numbers and the next page on the end side. A list of no more lines than its smallest choice
 * draws none.
 */
import type { MessageKey } from '../i18n/en'
import { useLanguage } from '../i18n/language'
import { pageNumbers, pageOf, type Paging } from '../lib/paging'
import { Icon } from './Icon'
import { Select } from './Select'

/**
 * Draw the pager of a list of `total` lines.
 *
 * @param word - the word before the size's choice: Lines, or Cards for a grid.
 */
export function Pager({ total, paging, sizes, word = 'pager.lines', onChange }: {
  total: number
  paging: Paging
  sizes: readonly number[]
  word?: MessageKey
  onChange: (paging: Paging) => void
}) {
  const { t } = useLanguage()
  if (total <= sizes[0]) return null
  const { at, pages, from, to } = pageOf(total, paging)
  const go = (page: number) => onChange({ ...paging, page })
  return (
    <nav className="pager" aria-label={t('pager.label')}>
      <span className="pager-range">{t('pager.range', { from: from + 1, to, total })}</span>
      <span className="grow" />
      <span className="pager-lines">
        {t(word)}
        <Select compact label={t(word)} value={String(paging.per)} options={sizes.map((n) => ({ value: String(n), label: String(n) }))}
          onChange={(per) => onChange({ page: 0, per: Number(per) })} />
      </span>
      <button type="button" className="icon-btn" disabled={at === 0} aria-label={t('pager.previous')} onClick={() => go(at - 1)}>
        <Icon name="ti-chevron-left" />
      </button>
      {pageNumbers(pages, at).map((n, i) => (n === 'gap'
        ? <span key={`gap-${i}`} className="pager-gap">…</span>
        : (
          <button key={n} type="button" className={`pager-num ${n === at ? 'on' : ''}`} aria-current={n === at ? 'page' : undefined}
            aria-label={t('pager.page', { n: n + 1 })} onClick={() => go(n)}>
            {n + 1}
          </button>
        )))}
      <button type="button" className="icon-btn" disabled={at === pages - 1} aria-label={t('pager.next')} onClick={() => go(at + 1)}>
        <Icon name="ti-chevron-right" />
      </button>
    </nav>
  )
}
