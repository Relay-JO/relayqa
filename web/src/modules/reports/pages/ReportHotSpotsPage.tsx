/** Hot spots (design-system.md § 9.4): every section as a box on one map, coloured and sorted by the measure picked. */
import { useLayoutEffect, useRef, useState, type CSSProperties, type RefObject } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { Hint } from '../../../components/Hint'
import { PeriodFilter, PlaceFilters, ReportsFrame, usePeriod } from '../components/ReportsFrame'
import { Icon } from '../../../components/Icon'
import { ScrollCue } from '../../../components/ScrollCue'
import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { CUE, fitBoxes, ROW_MIN } from '../lib/hotMap'
import { numberOf, pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { HotSpotsReport } from '../../../lib/types'
import { useReport } from '../lib/useReport'

/** A section on the map, from the wire. */
type HotSection = HotSpotsReport['sections'][number]
/** A measure the map is coloured and sorted by. */
type Measure = 'heat' | 'tickets' | 'failures' | 'swings' | 'outside'

/** The measures in the panel's order, each with its name. */
const MEASURES: readonly (readonly [Measure, MessageKey])[] = [
  ['heat', 'reports.hot.heat'], ['tickets', 'reports.hot.tickets'], ['failures', 'reports.hot.failures'],
  ['swings', 'reports.hot.swings'], ['outside', 'reports.hot.outside'],
]

/** Read the report with the filters in the address, and draw it in the reports' frame. */
export function ReportHotSpotsPage() {
  const [query] = useSearchParams()
  const picked = { release_id: numberOf(query.get('release')), environment_id: numberOf(query.get('environment')), days: usePeriod() }
  const { data, error, file } = useReport('GET /api/p/{slug}/reports/hot-spots', 'hot-spots', picked)
  const filters = (
    <>
      <PlaceFilters choices={data?.choices} />
      <PeriodFilter />
    </>
  )
  // the report says too little while no section has a ticket or a failure: no map and no file
  const enough = data?.sections.some((s) => s.heat > 0)
  return (
    <ReportsFrame filters={filters} file={enough ? file : undefined}>
      {error && <div className="error-box">{error}</div>}
      {data && (enough ? <HotMap sections={data.sections} /> : <NoHeat />)}
    </ReportsFrame>
  )
}

/** The line drawn in place of the map while no section has a ticket or a failure. */
function NoHeat() {
  const { t } = useLanguage()
  return (
    <div className="report-empty">
      <Icon name="ti-flame" />
      <b>{t('reports.hot.fewTitle')}</b>
      <span>{t('reports.hot.fewLine')}</span>
    </div>
  )
}

/** The map and the panel of the section picked: choosing a measure colours and sorts what was read, and sends no read. */
function HotMap({ sections }: { sections: HotSection[] }) {
  const { t, tn } = useLanguage()
  const [measure, setMeasure] = useState<Measure>('heat')
  const [pickedId, setPickedId] = useState<number | null>(null)
  const list = useRef<HTMLDivElement>(null)
  const sorted = [...sections].sort((a, b) => b[measure] - a[measure] || b.heat - a.heat)
  const picked = sorted.find((s) => s.id === pickedId) ?? sorted[0]
  const most = Math.max(1, ...sections.map((s) => s[measure]))
  useFit(list, sections.length, measure)
  const choose = (next: Measure) => {
    setMeasure(next)
    if (list.current) list.current.scrollTop = 0
  }
  return (
    <section className="report-card report-section">
      <div className="ch"><h3>{t('reports.hot.map')} <span className="big">{sections.length}</span></h3></div>
      <div className="report-hmap">
        <div>
          <div className="report-cells" ref={list}>
            {sorted.map((s) => (
              <Hint key={s.id} text={s.title}>
                <button type="button" className={`report-box ${s.id === picked.id ? 'on' : ''}`}
                  style={{ '--heat': `${warmth(s[measure], most)}%` } as CSSProperties} onClick={() => setPickedId(s.id)}>
                  <b>{s[measure]}</b><bdi>{s.title}</bdi>
                </button>
              </Hint>
            ))}
          </div>
          <ScrollCue list={list} grid={{ line: '.report-box' }}
            words={{ more: (n) => tn('reports.hot.below', n), back: t('reports.hot.toTop') }} />
        </div>
        <Panel section={picked} sections={sections} measure={measure} onMeasure={choose} />
      </div>
    </section>
  )
}

/** Return how much red a box takes, in percent, for its value against the largest one (design-system.md § 9.4); none for 0. */
function warmth(value: number, most: number): number {
  return value > 0 ? Math.round(8 + (value / most) * 52) : 0
}

/** The section picked: its name, its checks, the five measures that colour the map, its most failing branch and its link. */
function Panel({ section, sections, measure, onMeasure }: {
  section: HotSection; sections: HotSection[]; measure: Measure; onMeasure: (measure: Measure) => void
}) {
  const { t, tn } = useLanguage()
  const { slug } = useProject()
  return (
    <aside className="report-hp">
      <h4><bdi>{section.title}</bdi></h4>
      <p>{tn('count.checks', section.checks)}</p>
      <div className="report-measures">
        {MEASURES.map(([key, label]) => {
          const w = Math.round((section[key] / Math.max(1, ...sections.map((s) => s[key]))) * 100)
          return (
            <Hint key={key} text={t('reports.hot.colourBy', { name: t(label) })} block>
              <button type="button" className={`report-measure ${key === measure ? 'on' : ''}`} aria-pressed={key === measure}
                style={{ '--share': `${w}%` } as CSSProperties} onClick={() => onMeasure(key)}>
                <span>{t(label)}</span><b>{section[key]}</b>
              </button>
            </Hint>
          )
        })}
      </div>
      {section.branch && <p>{t('reports.hot.worstBranch', { name: section.branch })}</p>}
      <Link className="code" to={pathOf('node', { slug, id: section.id })}>{t('reports.hot.open')}</Link>
    </aside>
  )
}

/**
 * Size the map to the height the shell leaves it, again on each change of the shell's size, the count or the measure.
 *
 * The list is first set to one low row, so the room is what stands under the page down to the shell's bottom padding;
 * the page is fitted again by what it still passes that line by.
 */
function useFit(list: RefObject<HTMLDivElement | null>, count: number, measure: Measure) {
  useLayoutEffect(() => {
    const cells = list.current
    const shell = cells?.closest<HTMLElement>('.shell-content')
    const map = cells?.closest<HTMLElement>('.report-hmap')
    const page = cells?.closest<HTMLElement>('.reports-page')
    if (!cells || !shell || !map || !page) return undefined
    const apply = (room: number) => {
      const size = fitBoxes(count, cells.clientWidth, room)
      cells.style.gridTemplateColumns = `repeat(${size.columns}, minmax(0, 1fr))`
      cells.style.gridAutoRows = `${size.row}px`
      cells.style.height = cells.style.maxHeight = `${size.height}px`
    }
    const fit = () => {
      cells.style.height = cells.style.maxHeight = `${ROW_MIN}px`
      const bottom = shell.getBoundingClientRect().bottom - parseFloat(getComputedStyle(shell).paddingBottom)
      const room = map.getBoundingClientRect().height - CUE + bottom - page.getBoundingClientRect().bottom
      apply(room)
      const over = page.getBoundingClientRect().bottom - bottom
      if (over > 0) apply(room - over)
      // the cue under the list counts again: a new height moves no scroll, so it would keep the count it had
      cells.dispatchEvent(new Event('scroll'))
    }
    fit()
    if (typeof ResizeObserver === 'undefined') return undefined
    const watch = new ResizeObserver(fit)
    watch.observe(shell)
    return () => watch.disconnect()
  }, [list, count, measure])
}
