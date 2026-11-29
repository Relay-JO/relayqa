/**
 * The round tab of the bar (docs/design-system.md § 8): its name is the round in view, and its chevron opens the
 * rounds' half of the "where" menu under it (design-system.md § 8).
 *
 * Its states: a round in view, "Round 2 · Windows 11" with the environment muted (and a neutral "Closed" badge for a
 * closed one); several running and none chosen, "Choose a round · 3 running" in a dashed warning border; none running,
 * "No running round · start one" for whoever may start rounds, muted. The tab leads to the round's page.
 */
import { useCallback, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { pathOf } from '../lib/pages'
import { useAllowed, useProject } from '../lib/ProjectContext'
import { useDismiss } from '../lib/useDismiss'
import { Hint } from './Hint'
import { Icon } from './Icon'
import { WhereMenu } from './WhereMenu'

/**
 * The round tab and the rounds' menu it opens.
 *
 * @param slug - the address's project: the tab leads there at once, also while the project left fades.
 * @param lit - the page in view is under the round tab.
 * @param vertical - the tab stands in the drawer: the rounds open in its flow under it (bar.css).
 * @param faded - the rounds' chevron opens nothing while the project's values fade.
 */
export function RoundTab({ slug, lit, vertical = false, faded = false }: { slug: string; lit: boolean; vertical?: boolean; faded?: boolean }) {
  const { boot } = useProject()
  const { t } = useLanguage()
  const mayStart = useAllowed()('start_rounds')
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  const round = boot.round_in_view
  const running = boot.round_menu.running.length
  const state = round ? 'in' : running > 1 ? 'choose' : 'none'
  const environment = round?.environment?.name
  const named = round ? [`${t('nav.round')} ${round.number}`, ...(environment ? [environment] : [])].join(' · ') : ''
  const closed = round?.status === 'closed'
  const hint = round ? [named, ...(closed ? [t('rounds.closed')] : [])].join(' · ')
    : state === 'choose' ? t('bar.roundChoose', { n: running }) : t('bar.roundNoneRead')
  return (
    <span className={`shell-rtab ${lit ? 'on' : ''} ${state} ${vertical ? 'vertical' : ''}`} ref={box}>
      <Hint text={hint}>
        <Link to={pathOf('round', { slug })} className={lit ? 'on' : ''} aria-current={lit ? 'page' : undefined}>
          <Icon name="ti-layout-grid" />
          <span className="rt-l">
            {round && <>{t('nav.round')} {round.number}{environment && <span className="env"> · {environment}</span>}</>}
            {closed && <> <span className="badge t-neutral">{t('rounds.closed')}</span></>}
            {state === 'choose' && t('bar.roundChoose', { n: running })}
            {state === 'none' && <span className="muted">{t(mayStart ? 'bar.roundNone' : 'bar.roundNoneRead')}</span>}
          </span>
        </Link>
      </Hint>
      <button type="button" className="rt-more" inert={faded} aria-label={t('bar.roundsMenu')} aria-haspopup="menu" aria-expanded={open}
        onClick={() => setOpen(!open)}>
        <Icon name="ti-chevron-down" />
      </button>
      {open && <WhereMenu half="rounds" onClose={close} />}
    </span>
  )
}
