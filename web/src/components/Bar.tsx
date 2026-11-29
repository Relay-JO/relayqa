/**
 * The bar across the top of every page (docs/design-system.md § 8): the one place to move from.
 *
 * The person's row across the top of every page: the logo, Home, My tasks and My projects, the theme's and the
 * language's buttons, the bell, the admin's shield
 * and the person. The frame draws the bar once (`AppShell`), so the person's row is the same element on every page. Under it, on a project's pages alone, the project's row: the project button, the round and the
 * tickets, a divider, the library and the releases, a divider, the reports, and the search. The tabs are `BAR_TABS` of the table of pages, and
 * each page's row says which tab it lights. The project's row gives room back in steps as it narrows (`useRoomSteps`,
 * bar.css); at 760px of the app's width and under it is not drawn, its parts go into ☰ and a side bar, the drawer
 * (design-system.md § 4.4), and the search stands in the person's row. Its classes start with `shell-`.
 */
import {
  useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type MouseEvent, type ReactNode, type RefObject,
} from 'react'
import { Link, useLocation } from 'react-router-dom'

import { LanguageSwitch, useLanguage } from '../i18n/language'
import { BAR_TABS, pageAt, pathOf, tabOf, type BarTab, type BarTabRow } from '../lib/pages'
import { ProjectDrawn, useBarSlug, useProjectIfOpen, useProjectLoad, type ProjectState } from '../lib/ProjectContext'
import { useSession } from '../lib/SessionContext'
import { useDismiss } from '../lib/useDismiss'
import { AdminShield } from './AdminShield'
import { Bell } from './Bell'
import { Hint } from './Hint'
import { Icon } from './Icon'
import { PersonMenu } from './PersonMenu'
import { ProjectButton } from './ProjectButton'
import { RoundTab } from './RoundTab'
import { SearchPanel, SearchTrigger, useSearch, type SearchState } from './SearchPanel'
import { ThemeSwitch } from './ThemeSwitch'
import { ProjectsMenu } from './WhereMenu'
import { Wordmark } from './Wordmark'

/** The room the project's row keeps free at every width, for a wider font (design-system.md § 8). */
const FREE_ROOM = 55

/**
 * How many steps the project's row gives room back in (design-system.md § 8), each a flag
 * `data-s1` to `data-s3` that bar.css reads.
 */
const STEPS = 3

/** How long the project's own values take to fade out and in, and the button to take its next width. */
export const FADE_MS = 120

/** Take the row's steps, in order, until it keeps its free room: measured on the row, whatever its words are. */
function fitBar(bar: HTMLElement) {
  for (let step = 1; step <= STEPS; step += 1) bar.removeAttribute(`data-s${step}`)
  const free = () => bar.querySelector(':scope > .grow')?.getBoundingClientRect().width ?? FREE_ROOM
  for (let step = 1; step <= STEPS && free() < FREE_ROOM; step += 1) bar.setAttribute(`data-s${step}`, '')
}

/**
 * Give the project's row's room back in steps as it narrows (docs/design-system.md § 8): a step is taken only when
 * the row would keep less than `FREE_ROOM` without it.
 *
 * The steps are not fixed widths: a project's name, a person's roles,
 * a round's environment and the language change those widths, so the row measures itself: after each drawing, when it
 * is resized, and when the fonts arrive. The flags are set on the element, out of React's hands, so a drawing keeps them.
 */
function useRoomSteps(bar: RefObject<HTMLElement | null>) {
  useLayoutEffect(() => { if (bar.current) fitBar(bar.current) })
  useEffect(() => {
    const el = bar.current
    if (!el || typeof ResizeObserver === 'undefined') return undefined
    const watch = new ResizeObserver(() => fitBar(el))
    watch.observe(el)
    void document.fonts?.ready.then(() => fitBar(el))
    return () => watch.disconnect()
  }, [bar])
}

/**
 * One tab of the bar: its icon, its name (which a narrow project's row moves to the tooltip) and its count.
 *
 * @param count - the number drawn after the name; none when absent.
 */
function BarTabLink({ row, slug, lit, count }: { row: BarTabRow; slug?: string; lit: boolean; count?: number }) {
  const { t } = useLanguage()
  const to = (pathOf as unknown as (page: string, params: { slug?: string }) => string)(row.page, { slug })
  return (
    <Hint text={t(row.label)}>
      <Link to={to} className={lit ? 'on' : ''} aria-current={lit ? 'page' : undefined}>
        <Icon name={row.icon} /><span className="tl">{t(row.label)}</span>
        {count !== undefined && <span className="n">{count}</span>}
      </Link>
    </Hint>
  )
}

/** "My projects" with its chevron (design-system.md § 8): the tab leads to the page, the chevron opens the projects' list under it. */
function ProjectsTab({ row, slug, lit }: { row: BarTabRow; slug?: string; lit: boolean }) {
  const { t } = useLanguage()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  return (
    <span className={`shell-ptab ${lit ? 'on' : ''}`} ref={box}>
      <BarTabLink row={row} slug={slug} lit={lit} />
      <button type="button" className="rt-more" aria-label={t('bar.projectsMenu')} aria-haspopup="menu" aria-expanded={open}
        onClick={() => setOpen(!open)}>
        <Icon name="ti-chevron-down" />
      </button>
      {open && <ProjectsMenu onClose={close} />}
    </span>
  )
}

/** The drawer's state: whether it is open, and its moves. */
interface DrawerState { open: boolean; toggle: () => void; close: () => void }

/** The id of the drawer, which the burger names as what it opens. */
const DRAWER_ID = 'shell-drawer'

/** Hold the drawer's state, and close it on Escape. */
function useDrawer(): DrawerState {
  const [open, setOpen] = useState(false)
  const close = useCallback(() => setOpen(false), [])
  const toggle = useCallback(() => setOpen((was) => !was), [])
  useEffect(() => {
    if (!open) return undefined
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, close])
  return { open, toggle, close }
}

/** The ☰ button after the logo; bar.css shows it at 760px and under alone. */
function Burger({ drawer }: { drawer: DrawerState }) {
  const { t } = useLanguage()
  return (
    <button type="button" className="icon-btn shell-burger" aria-label={t('nav.menu')} aria-expanded={drawer.open}
      aria-controls={DRAWER_ID} onClick={drawer.toggle}>
      <Icon name="ti-menu-2" />
    </button>
  )
}

/**
 * The side bar and the dimmed page behind it, drawn while the drawer is open: a click on the dimmed page closes it, and
 * so does a click that lands on a link inside it (a page was chosen).
 */
function Drawer({ drawer, children }: { drawer: DrawerState; children: ReactNode }) {
  const { t } = useLanguage()
  if (!drawer.open) return null
  const closeOnChoice = (e: MouseEvent) => { if ((e.target as HTMLElement).closest('a')) drawer.close() }
  return (
    <>
      <div className="shell-scrim" onClick={drawer.close} />
      <nav id={DRAWER_ID} className="shell-drawer" aria-label={t('nav.menu')} onClick={closeOnChoice}>{children}</nav>
    </>
  )
}

/** The tabs of one row of the bar, in their order. */
function rowTabs(row: BarTabRow['row']): BarTabRow[] {
  return BAR_TABS.filter((tab) => tab.row === row)
}

/**
 * Home, My tasks and My projects: the person's row's tabs, or the drawer's column.
 *
 * @param slug - the project open: the tabs open inside its frame, so its row stays; none outside a project.
 * @param count - My tasks' count, the project's frame's; none outside a project or while its frame is on its way.
 */
function PersonTabs({ slug, lit, count, vertical = false }: { slug?: string; lit: BarTab | null; count?: number; vertical?: boolean }) {
  const { t } = useLanguage()
  return (
    <nav className={`shell-tabs mine ${vertical ? 'vertical' : ''}`} aria-label={t('bar.mineGroup')}>
      {rowTabs('person').map((row) => (row.tab === 'projects' && !vertical
        ? <ProjectsTab key={row.tab} row={row} slug={slug} lit={lit === row.tab} />
        : <BarTabLink key={row.tab} row={row} slug={slug} lit={lit === row.tab} count={row.tab === 'tasks' ? count : undefined} />))}
    </nav>
  )
}

/**
 * The project's tabs: the round and the tickets, a divider, the library and the releases, a divider, and the reports; the project's row, or the
 * drawer's column.
 *
 * @param vertical - draw them in the drawer: the names always show, and the rounds open under the round tab.
 * @param faded - the project's values are fading: the rounds' chevron opens nothing.
 */
function ProjectTabs({ slug, lit, counts, vertical = false, faded = false }: {
  slug: string; lit: BarTab | null; counts: Partial<Record<BarTab, number>>; vertical?: boolean; faded?: boolean
}) {
  const { t } = useLanguage()
  const tabs = (wanted: BarTab[]) => rowTabs('project').filter((row) => wanted.includes(row.tab)).map((row) => (row.tab === 'round'
    ? <RoundTab key={row.tab} slug={slug} lit={lit === 'round'} vertical={vertical} faded={faded} />
    : <BarTabLink key={row.tab} row={row} slug={slug} lit={lit === row.tab} count={counts[row.tab]} />))
  return (
    <>
      <nav className={`shell-tabs ${vertical ? 'vertical' : ''}`} aria-label={t('nav.project')}>{tabs(['round', 'tickets'])}</nav>
      <span className="shell-sep" aria-hidden />
      <nav className={`shell-tabs lib ${vertical ? 'vertical' : ''}`} aria-label={t('bar.libraryGroup')}>{tabs(['library', 'releases'])}</nav>
      <span className="shell-sep" aria-hidden />
      <nav className={`shell-tabs ${vertical ? 'vertical' : ''}`} aria-label={t('nav.reports')}>{tabs(['reports'])}</nav>
    </>
  )
}

/**
 * Return the project the row draws and whether its values are faded.
 *
 * From one project to another the project left stays drawn, faded, until its fade-out has ended and the next one's
 * frame has answered; then the next one is drawn. Its values never show while the address names another.
 */
function useShownProject(slug: string): { shown: ProjectState | null; faded: boolean } {
  const project = useProjectIfOpen()
  const [held, setHeld] = useState<ProjectState | null>(project)
  const [fadingOut, setFadingOut] = useState(false)
  const shown = project !== null && !fadingOut ? project : held
  if (shown !== held) setHeld(shown)
  const leaving = held !== null && held.slug !== slug
  useEffect(() => {
    if (!leaving) return undefined
    setFadingOut(true)
    const timer = window.setTimeout(() => setFadingOut(false), FADE_MS)
    // a move back to the project drawn ends the wait too, so its own fresh frame is drawn
    return () => { window.clearTimeout(timer); setFadingOut(false) }
  }, [leaving, slug])
  return { shown, faded: shown !== null && shown.slug !== slug }
}

/**
 * Slide the project button from the width it had when the fade-out began to its next one, in `FADE_MS`, so the
 * tabs after it slide and never jump.
 */
function useWidthSlide(row: RefObject<HTMLElement | null>, drawn: string, faded: boolean) {
  const from = useRef<number | null>(null)
  useLayoutEffect(() => {
    const button = row.current?.querySelector<HTMLElement>('.shell-where') ?? null
    if (faded) from.current = button?.offsetWidth ?? null
  }, [row, faded])
  useLayoutEffect(() => {
    const el = row.current?.querySelector<HTMLElement>('.shell-where') ?? null
    const was = from.current
    from.current = null
    if (!el || was === null) return undefined
    const to = el.offsetWidth
    if (was === to) return undefined
    el.style.width = `${was}px`
    void el.offsetWidth // the browser takes the old width before the new one
    el.classList.add('sliding')
    el.style.width = `${to}px`
    const done = window.setTimeout(() => {
      el.classList.remove('sliding')
      el.style.width = ''
    }, FADE_MS)
    return () => window.clearTimeout(done)
  }, [row, drawn])
}

/**
 * The project's row (design-system.md § 8), drawn while the address names a project: it comes when the project's frame answers, so
 * it slides down with its parts. From one project to another it stays, with its tabs: the project's own values
 * fade out, and the next one's fade in when its frame answers.
 */
function ProjectRow({ slug, lit, search }: { slug: string; lit: BarTab | null; search: SearchState }) {
  const { error } = useProjectLoad()
  const { shown, faded } = useShownProject(slug)
  if (error || shown === null) return null
  return <ProjectBand slug={slug} shown={shown} faded={faded} lit={lit} search={search} />
}

/** The project's row's band, kept from one project to another: the drawn project's parts, the tabs to the address's. */
function ProjectBand({ slug, shown, faded, lit, search }: {
  slug: string; shown: ProjectState; faded: boolean; lit: BarTab | null; search: SearchState
}) {
  const row = useRef<HTMLDivElement>(null)
  useRoomSteps(row)
  useWidthSlide(row, shown.slug, faded)
  return (
    <div className={`shell-bar2 ${faded ? 'faded' : ''}`} ref={row} style={{ '--fade': `${FADE_MS}ms` } as CSSProperties}>
      <ProjectDrawn project={shown}>
        <ProjectButton faded={faded} />
        <ProjectTabs slug={slug} lit={lit} counts={{ tickets: shown.boot.open_ticket_count }} faded={faded} />
      </ProjectDrawn>
      <span className="grow" />
      <SearchTrigger search={search} />
    </div>
  )
}

/**
 * The bar of every page a person reaches signed in (design-system.md § 8), drawn once by the frame: the person's row, the same
 * element on every page, and under it the project's row while the address names a project; the drawer (design-system.md § 4.4).
 */
export function Bar() {
  const { me, ready } = useSession()
  const { pathname } = useLocation()
  // an address no page has is the one place a person with no session reaches this frame: nothing of a person's to draw
  if (ready && me === null && pageAt(pathname) === null) {
    return <header className="shell-bar"><Wordmark className="shell-logo" /><span className="grow" /><span className="shell-tools"><ThemeSwitch /><LanguageSwitch /></span></header>
  }
  return <PersonBar />
}

/** The person's row, the project's row and the drawer. */
function PersonBar() {
  const project = useProjectIfOpen()
  // the address's slug, at once: the person's tabs stay inside the project while its frame is on its way
  const slug = useBarSlug()
  const { pathname } = useLocation()
  const lit = tabOf(pathname)
  const drawer = useDrawer()
  const search = useSearch(project?.slug)
  // what waits for the person in every project: the frame's rows of "My projects", so the count needs no read
  const tasksCount = project?.boot.my_projects.reduce((n, p) => n + p.waiting, 0)
  return (
    <>
      <header className="shell-bar">
        <Wordmark className="shell-logo" />
        <Burger drawer={drawer} />
        <PersonTabs slug={slug} lit={lit} count={tasksCount} />
        <span className="grow" />
        {project && <SearchTrigger search={search} className="shell-find-narrow" />}
        <span className="shell-tools"><ThemeSwitch /><LanguageSwitch /></span>
        <Bell />
        <AdminShield />
        <PersonMenu />
      </header>
      {slug && <ProjectRow slug={slug} lit={lit} search={search} />}
      {search.open && <SearchPanel onClose={search.close} />}
      <Drawer drawer={drawer}>
        {project && (
          <>
            <ProjectButton />
            <ProjectTabs slug={project.slug} lit={lit} counts={{ tickets: project.boot.open_ticket_count }} vertical />
            <span className="shell-sep" aria-hidden />
          </>
        )}
        <PersonTabs slug={slug} lit={lit} count={tasksCount} vertical />
      </Drawer>
    </>
  )
}
