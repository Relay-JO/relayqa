/**
 * The bar's "where" menu (docs/design-system.md § 8): the project's half from the project button, the rounds' half
 * from the round tab.
 *
 * The project's half: the project's name with the person's state on its line, "Members and agents", "Project settings", then the
 * person's projects: all of them up to 5; past 5, the one in view and the 4 last opened, a search over all of them, and
 * "All my projects (n)". The rounds' half: the release in view, its running rounds (the list scrolls past 5), the last
 * closed round, then "Start rounds", the report and the sections of the round in view; a row enters its round. Both read
 * the frame alone (`boot.my_projects`, `boot.round_menu`). A menu closes on a choice, on a click outside it and on Esc.
 *
 * My projects' menu, from the chevron beside the person's row's "My projects", draws the same list, its search always shown.
 */
import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { fmtDay } from '../lib/format'
import { BAR_TABS, pathOf, tabOf } from '../lib/pages'
import { releasesPath } from '../lib/releases'
import { useAllowed, useProject, useProjectIfOpen } from '../lib/ProjectContext'
import type { MyProject, RoundMenuRow } from '../lib/types'
import { useCommand } from '../lib/useCommand'
import { useLoad } from '../lib/useLoad'
import { useHere } from '../lib/wayBack'
import { Icon } from './Icon'
import { OpenLink } from './OpenLink'
import { ProgressBar } from './ProgressBar'
import { RefusalNote } from './RefusalNote'
import { ROLE_NAME } from './Roles'
import { StateSwitch } from './StateLine'

/** How many projects the menu lists with no search, and how many running rounds it shows before the list scrolls. */
const SHOWN = 5

/** Return the person's projects in the menu's order: the one in view, then the last opened, newest first, then by name. */
function inMenuOrder(projects: MyProject[], here: string): MyProject[] {
  const opened = (p: MyProject) => (p.last_opened_at ? Date.parse(p.last_opened_at) : -Infinity)
  return [...projects].sort((a, b) => Number(b.slug === here) - Number(a.slug === here)
    || opened(b) - opened(a) || a.name.localeCompare(b.name))
}

/**
 * The person's projects as a menu lists them: a search (past 5, or always), the one in view and the last opened (5 at
 * most) or what the search keeps, and "All my projects". The project's menu and My projects' menu (design-system.md § 8) draw it.
 *
 * @param here - the slug of the project in view, null outside a project.
 * @param search - 'past5' as the project's menu, 'always' as My projects'.
 */
export function ProjectList({ projects, here, awaySince, search, onClose }: {
  projects: MyProject[]; here: string | null; awaySince: string | null; search: 'past5' | 'always'; onClose: () => void
}) {
  const { t } = useLanguage()
  const [q, setQ] = useState('')
  const many = projects.length > SHOWN
  const text = q.trim()
  // the name holds the text, whatever its letters' size: written as the checklist's search writes it
  const typed = new RegExp(text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i')
  const rows = text ? projects.filter((p) => typed.test(p.name)) : inMenuOrder(projects, here ?? '').slice(0, SHOWN)
  const to = (pathOf as unknown as (page: string, params: { slug?: string }) => string)('projects', { slug: here ?? undefined })
  return (
    <>
      {(search === 'always' || many) && (
        <label className="w-search">
          <Icon name="ti-search" />
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('bar.searchProjects', { n: projects.length })}
            aria-label={t('bar.searchProjects', { n: projects.length })} autoComplete="off" />
        </label>
      )}
      {/* a search that keeps more than 5 scrolls its rows, as the rounds' list does */}
      <div className={`w-projects ${rows.length > SHOWN ? 'scroll' : ''}`}>
        {rows.map((p) => <ProjectRow key={p.slug} project={p} here={p.slug === here} awaySince={p.slug === here ? awaySince : null} onClose={onClose} />)}
      </div>
      {text && rows.length === 0 && <p className="w-none">{t('bar.noProjectMatch', { q: text })}</p>}
      <Link to={to} role="menuitem" onClick={onClose}>
        <Icon name="ti-folders" />{many ? t('bar.allMyProjects', { n: projects.length }) : t('nav.allProjects')}
      </Link>
    </>
  )
}

/** The project's half: the project, the person's state here, its pages, and the person's projects. */
function ProjectHalf({ onClose }: { onClose: () => void }) {
  const { boot, slug } = useProject()
  const { t, lang } = useLanguage()
  return (
    <div className="shell-where-pop" role="menu" aria-label={t('nav.project')}>
      <div className="w-head">
        <span className="nm">{boot.project.name}</span>
        {boot.away && boot.away_since && <span className="w-since">{t('state.since', { date: fmtDay(boot.away_since, lang) })}</span>}
        <StateSwitch away={boot.away} slug={slug} project={boot.project.name} />
      </div>
      <Link to={pathOf('members', { slug })} role="menuitem" onClick={onClose}><Icon name="ti-users" />{t('nav.members')}</Link>
      <Link to={pathOf('projectSettings', { slug })} role="menuitem" onClick={onClose}><Icon name="ti-adjustments" />{t('nav.projectSettings')}</Link>
      <hr />
      <h3>{t('nav.myProjects')}{boot.my_projects.length > SHOWN && <span className="w-sub">{t('bar.lastOpened')}</span>}</h3>
      <ProjectList projects={boot.my_projects} here={slug} awaySince={boot.away_since} search="past5" onClose={onClose} />
    </div>
  )
}

/**
 * My projects' menu (design-system.md § 8): the project's menu's list alone, its search always shown. Inside a project it reads
 * the frame; outside one it reads the person's projects when it opens, an act's read.
 */
export function ProjectsMenu({ onClose }: { onClose: () => void }) {
  const project = useProjectIfOpen()
  const { t } = useLanguage()
  const read = useLoad('GET /api/me/projects', project ? null : {})
  const projects = project ? project.boot.my_projects : read.data?.projects
  return (
    <div className="shell-where-pop" role="menu" aria-label={t('nav.myProjects')}>
      <h3>{t('nav.myProjects')}</h3>
      {read.error && <p className="w-none">{read.error}</p>}
      {projects ? (
        <ProjectList projects={projects} here={project?.slug ?? null} awaySince={project?.boot.away_since ?? null}
          search="always" onClose={onClose} />
      ) : !read.error && <p className="w-none">{t('common.loading')}</p>}
    </div>
  )
}

/** A project's row on two lines: its mark and its name; under it the person's roles and state there; what waits there. */
function ProjectRow({ project: p, here, awaySince, onClose }: { project: MyProject; here: boolean; awaySince: string | null; onClose: () => void }) {
  const { t, lang } = useLanguage()
  const since = here && awaySince ? ` · ${t('state.since', { date: fmtDay(awaySince, lang) })}` : ''
  return (
    <Link to={pathOf('round', { slug: p.slug })} role="menuitem" className={here ? 'on' : ''} onClick={onClose}>
      <span className={`shell-mark ${here ? '' : 'dim'}`} aria-hidden>{[...p.name][0]}</span>
      <span className="grow">
        <span className="nm">{p.name}</span>
        <small>
          {p.roles.map((role) => t(ROLE_NAME[role])).join(t('common.listSep'))}
          {' · '}
          {p.away ? <span className="tone-text t-warning">{t('state.away')}{since}</span> : t('state.available')}
        </small>
      </span>
      {p.waiting > 0 && <span className={`badge plain ${here ? 't-warning' : 't-neutral'}`}>{p.waiting}</span>}
      {here && <Icon name="ti-check" />}
    </Link>
  )
}

/** The rounds' half: the release in view, its running rounds, the last closed round, and the round in view's pages. */
function RoundsHalf({ onClose }: { onClose: () => void }) {
  const { api, boot, slug } = useProject()
  const { t } = useLanguage()
  const { execute, refusal } = useCommand()
  const mayStart = useAllowed()('start_rounds')
  const inView = boot.round_in_view
  const tab = BAR_TABS.find((x) => x.tab === tabOf(useLocation().pathname))
  // the report opens from wherever the menu was opened, and its way back returns there
  const here = useHere({ key: tab?.label ?? 'nav.round' }, tab?.icon ?? 'ti-layout-grid')
  const release = inView?.release ?? null
  // the running rounds of the release in view (of the rounds with none when it has none); all of them with none in view
  const running = boot.round_menu.running.filter((r) => !inView || (r.release?.id ?? null) === (release?.id ?? null))
  const last = boot.round_menu.last_closed

  /** One round's row: a click enters the round, and closes the menu. */
  const row = (r: RoundMenuRow) => (
    <button key={r.id} type="button" role="menuitem" className={`w-round ${r.id === inView?.id ? 'on' : ''}`}
      onClick={() => void execute(() => api.enterRound(r.id), onClose)}>
      <span className="rn">{r.number}</span>
      <span className="grow">
        <span className="nm">{r.environment ?? r.title}</span>
        <small>
          {/* a build reads left to right in both languages: isolated inside the line by a <bdi> */}
          {t('bar.roundLine', { build: r.build ? `\u2066${r.build}\u2069` : '—', tested: r.counts.tested, total: r.counts.total })}
          {r.status === 'closed' && ` · ${t('rounds.closed')}`}
        </small>
      </span>
      <span className="rbar"><ProgressBar counts={r.counts} /></span>
      {r.id === inView?.id ? <Icon name="ti-check" /> : <span />}
    </button>
  )

  return (
    <div className="shell-where-pop" role="menu" aria-label={t('bar.roundsMenu')}>
      <h3>{release ? t('bar.releaseOpen', { name: release.name }) : t('bar.noRelease')}</h3>
      <div className="w-label">
        {t('bar.running')} <span className="muted">{running.length}</span>
        {running.length > SHOWN && <span className="muted w-more">{t('bar.scrollMore')}</span>}
      </div>
      <div className={`w-rounds ${running.length > SHOWN ? 'scroll' : ''}`}>{running.map(row)}</div>
      {last && <><div className="w-label">{t('bar.lastClosed')}</div>{row(last)}</>}
      <RefusalNote message={refusal?.message} />
      <hr />
      {mayStart && (
        <Link to={releasesPath(slug, { form: 'start' })} role="menuitem" onClick={onClose}><Icon name="ti-player-play" />{t('rounds.new')}</Link>
      )}
      {inView && (
        <>
          <OpenLink to={pathOf('roundReport', { slug, id: inView.id })} here={here} role="menuitem" onClick={onClose}>
            <Icon name="ti-report" />{t('report.title', { number: inView.number })}
          </OpenLink>
          <OpenLink to={pathOf('roundSections', { slug, id: inView.id })} here={here} role="menuitem" onClick={onClose}>
            <Icon name="ti-users" />{t('bar.roundSections', { n: inView.number })}
          </OpenLink>
        </>
      )}
    </div>
  )
}

/** The bar's "where" menu (design-system.md § 8): the project's half from the project button, the rounds' half from the round tab. */
export function WhereMenu({ half, onClose }: { half: 'project' | 'rounds'; onClose: () => void }) {
  return half === 'project' ? <ProjectHalf onClose={onClose} /> : <RoundsHalf onClose={onClose} />
}
