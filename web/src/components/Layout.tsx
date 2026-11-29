/**
 * The frame of every page a person reaches signed in (`AppShell`, docs/design-system.md § 4.1), and the project's part
 * of it (`Layout`).
 *
 * The bar over the whole width (`Bar.tsx`), and under it the content, which scrolls on its own in a column of one width
 * on every page. There is no side menu and no tree: the library draws its own. The frame also opens the node dialog
 * and the "add ticket" dialog. Its classes start with `shell-` and nothing else uses them.
 */
import {
  createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState, type ReactNode,
} from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import type { MessageKey } from '../i18n/en'
import { useLanguage } from '../i18n/language'
import { notify } from '../lib/notify'
import { isFull, useSlug } from '../lib/pages'
import { ProjectProvider, useProject, useProjectLoad } from '../lib/ProjectContext'
import { useSession } from '../lib/SessionContext'
import { readSaved, save } from '../lib/storage'
import type { Result, ResultSaved, TicketKind, TicketsQuery } from '../lib/types'
import { useReturned } from '../lib/wayBack'
import { Bar } from './Bar'
import { ProjectFailed } from './NotThere'
import { TicketModal } from './TicketModal'
import { NodeModal, type NodeModalMode } from './NodeModal'
import { StateToasts } from './StateLine'
import { AppToaster } from './AppToaster'

/**
 * Confirmation of what was saved.
 *
 * The next page carries it in the navigation state, and the frame shows it as a toast there.
 */
export interface Flash { code: string; result: Result['result']; changes: ResultSaved['ticket_changes'] }

/** What the "add ticket" dialog opens with: kind, section and initial parent, all optional. */
export interface TicketModalOpen { kind?: TicketKind | null; nodeId?: number | null; parentCode?: string }

/** Which checks of a running round the round's map and the branch page show: every one, the person's, or the pool's. */
export type TreeScope = NonNullable<TicketsQuery['scope']>

/** What the layout offers the pages: its two dialogs and the scope the person chose. */
interface LayoutState {
  openNodeModal: (mode: NodeModalMode, onSaved?: () => void) => void
  openTicketModal: (open: TicketModalOpen) => void
  scope: TreeScope
  setScope: (scope: TreeScope) => void
}

const LayoutCtx = createContext<LayoutState | null>(null)

/** Read the frame's functions. */
export function useLayout(): LayoutState {
  const value = useContext(LayoutCtx)
  if (!value) throw new Error('useLayout outside Layout')
  return value
}

/**
 * Return the scope the person chose for the round in view, and the function that chooses another.
 *
 * The scope is the frame's, so the round's map and the branch page show the same one. It applies while the round in view
 * runs; otherwise it reads "all" and keeps what the person chose for the next running round.
 */
export function useTreeScope(): { scope: TreeScope; setScope: (scope: TreeScope) => void } {
  const { scope, setScope } = useLayout()
  const { boot } = useProject()
  return { scope: boot.round_in_view?.status === 'running' ? scope : 'all', setScope }
}

/** Return the key where the scope chosen in a project is remembered. */
const scopeKey = (slug: string) => `scope.${slug}`

/** Return the scope the browser kept for a project: "all" when it kept none, or one it does not know. */
function readScope(slug: string): TreeScope {
  const kept = readSaved(scopeKey(slug))
  return kept === 'mine' || kept === 'pool' ? kept : 'all'
}

/** Hold the scope chosen in the open project, and keep it in the browser, per project. */
function useScopeState(slug: string): Pick<LayoutState, 'scope' | 'setScope'> {
  const [chosen, setChosen] = useState({ slug, scope: readScope(slug) })
  const setScope = useCallback((scope: TreeScope) => {
    save(scopeKey(slug), scope)
    setChosen({ slug, scope })
  }, [slug])
  return { scope: chosen.slug === slug ? chosen.scope : readScope(slug), setScope }
}

/**
 * The project's part of the frame, the element of the project's route: "Loading" in the page's column until the
 * project's frame answers, then the project's pages with its dialogs. Keyed by the slug, so another project starts
 * with its dialogs closed and its pages new; the bar above it stays.
 */
export function Layout() {
  const { project, error, missing, retry } = useProjectLoad()
  const { t } = useLanguage()
  if (error) return <ProjectFailed message={error} missing={missing} retry={retry} />
  if (!project) return <div className="loading">{t('common.loading')}</div>
  return <ProjectFrame key={project.slug} />
}

/** The open project's pages, with the node dialog, the "add ticket" dialog and the scope the person chose. */
function ProjectFrame() {
  const { boot } = useProject()
  const [modal, setModal] = useState<{ mode: NodeModalMode; onSaved?: () => void } | null>(null)
  const [ticketModal, setTicketModal] = useState<TicketModalOpen | null>(null)
  const scope = useScopeState(boot.project.slug)
  useFlashToast()
  const state: LayoutState = {
    openNodeModal: (mode, onSaved) => setModal({ mode, onSaved }),
    openTicketModal: setTicketModal,
    ...scope,
  }
  return (
    <LayoutCtx.Provider value={state}>
      <Outlet />
      {ticketModal && (
        <TicketModal key={`${ticketModal.parentCode ?? ''}-${ticketModal.kind ?? ''}`} kind={ticketModal.kind ?? null}
          nodeId={ticketModal.nodeId} parentCode={ticketModal.parentCode} onClose={() => setTicketModal(null)} />
      )}
      {modal && (
        <NodeModal
          key={boot.project.slug}
          mode={modal.mode}
          onClose={() => setModal(null)}
          onSaved={() => {
            setModal(null)
            modal.onSaved?.()
          }}
        />
      )}
    </LayoutCtx.Provider>
  )
}

/**
 * The frame of every page a person reaches signed in (design-system.md § 4.1): the bar and the content column, drawn once by the
 * routes and kept from page to page, so a move draws the page alone. It holds the project the address names, once the
 * session's first answer came: the project's frame is asked for as the person signed in.
 */
export function AppShell() {
  const { ready } = useSession()
  const slug = useSlug()
  const { pathname } = useLocation()
  const content = useRef<HTMLElement>(null)
  // a new page starts at the top of the content — after "save and next" too, which lands on the next check — except a
  // page the way back returns to, which starts where it was left (a list whose rows load later restores it again,
  // `useRestoredScroll`)
  const returned = useReturned()
  useLayoutEffect(() => {
    content.current?.scrollTo?.({ top: returned?.scroll ?? 0 })
    // only a new page moves the scroll: a return's state is read at the moment the page opens
  }, [pathname])
  return (
    <ProjectProvider slug={ready ? slug ?? null : null}>
      <StateToasts>
        <div className="shell">
          <Bar />
          <div className="shell-frame">
            <div className="shell-body">
              <main className="shell-content" ref={content}>
                <div className={`shell-page ${isFull(pathname) ? 'full' : ''}`}><Outlet /></div>
              </main>
            </div>
          </div>
        </div>
        <AppToaster />
      </StateToasts>
    </ProjectProvider>
  )
}

/** What the save did to a ticket, as the confirmation words it. */
const CHANGE_TEXT: Record<ResultSaved['ticket_changes'][number]['change'], MessageKey> = { opened: 'flash.opened', closed: 'flash.closed', reopened: 'flash.reopened' }

/**
 * Show "Saved USR-034 · Fail" with "opened BUG-012" as a toast on the page the owner lands on after saving.
 *
 * The save carries it in the navigation state; it is shown once per arrival.
 */
function useFlashToast() {
  const location = useLocation()
  const { label, nameOf } = useProject()
  const { t } = useLanguage()
  const shown = useRef<string | null>(null)
  const flash = (location.state as { flash?: Flash } | null)?.flash
  useEffect(() => {
    if (!flash || shown.current === location.key) return
    shown.current = location.key
    const result = nameOf(label('results', flash.result)) ?? flash.result
    const changes = flash.changes.map((ch) => `${t(CHANGE_TEXT[ch.change])} ${ch.code}`)
    notify.success(`${t('flash.saved')} ${flash.code} · ${result}`, changes.join(' · ') || undefined)
  }, [flash, location.key, label, nameOf, t])
}

/** An empty-state message inside a card. */
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>
}
