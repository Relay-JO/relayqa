/**
 * The person's state in a project (PRD §6.3, docs/design-system.md § 8 "the person's state here"): its word and a switch,
 * which switches it, in the project's half of the bar's "where" menu and on a card of "My projects". Going away asks
 * first and counts what opens; coming back is one press. When the frame's state turns available by itself (an act of
 * work while away), a toast says so.
 */
import {
  createContext, useContext, useEffect, useRef, useState, type FormEvent, type MutableRefObject, type ReactNode,
} from 'react'
import { createPortal } from 'react-dom'

import { useLanguage } from '../i18n/language'
import { projectApi } from '../lib/apiClient'
import { projectsIn, queueOf } from '../lib/myTasks'
import { notify } from '../lib/notify'
import { useProjectIfOpen } from '../lib/ProjectContext'
import { useCommand } from '../lib/useCommand'
import { useMyTasks } from '../lib/useMyTasks'
import { Dialog } from './Dialog'
import { Hint } from './Hint'
import { Foot } from './MembersHead'
import { RefusalNote } from './RefusalNote'

/** Set while the person's own press of the switch runs, so the toast tells a press from an act of work. */
const PressedCtx = createContext<MutableRefObject<boolean> | null>(null)

/**
 * Say so when the frame's state turns available: after the person's own press the toast says they are back; after an
 * act of work, which the server answers by making the person available, it also says why. Outside a project it holds no
 * project, and the caller says it (`useMyState`).
 */
export function StateToasts({ children }: { children: ReactNode }) {
  const project = useProjectIfOpen()
  const { t } = useLanguage()
  const pressed = useRef(false)
  // the state last seen, with its project: a move to another project is not a return
  const was = useRef<{ slug: string; away: boolean } | null>(null)
  const slug = project?.slug ?? null
  const away = project?.boot.away ?? null
  const name = project?.boot.project.name ?? ''
  useEffect(() => {
    if (slug === null || away === null) {
      was.current = null
      return
    }
    if (was.current?.slug === slug && was.current.away && !away) {
      const mine = pressed.current
      pressed.current = false
      notify.success(t('state.backTitle', { project: name }), mine ? undefined : t('state.backByWork'))
    }
    was.current = { slug, away }
  }, [slug, away, name, t])
  // outside a project the toast is the caller's (`useMyState`, a card of My projects)
  return <PressedCtx.Provider value={project ? pressed : null}>{children}</PressedCtx.Provider>
}

/**
 * Return `send`, which sets the person's state in a project, with `sending` and the refusal's text.
 *
 * A frame that shows the project (`StateToasts`) says "you are back" itself; a page with no frame (a card of "My
 * projects") says it here.
 */
export function useMyState(slug: string, project: string) {
  const { t } = useLanguage()
  const { execute, sending, refusal } = useCommand()
  const pressed = useContext(PressedCtx)

  /** Send the state; return whether it was set. */
  async function send(away: boolean): Promise<boolean> {
    // only coming back is told apart: going away raises no toast
    if (pressed && !away) pressed.current = true
    const refused = await execute(() => projectApi(slug).setMyState(away), () => {
      if (!away && !pressed) notify.success(t('state.backTitle', { project }))
    })
    if (refused && pressed && !away) pressed.current = false
    return refused === null
  }
  return { send, sending, refusal: refusal?.message }
}

/** The switch of one project's state, with the dialog that asks before going away. */
export function StateSwitch({ away, slug, project }: { away: boolean; slug: string; project: string }) {
  const { t } = useLanguage()
  const { send, sending, refusal } = useMyState(slug, project)
  const [asking, setAsking] = useState(false)

  return (
    <>
      <Hint text={t(away ? 'state.backHint' : 'state.goAwayHint')}>
      <button type="button" className={`state-switch ${away ? 'away' : ''}`} role="switch" aria-checked={!away} disabled={sending}
        onClick={(e) => {
          // a card of "My projects" is a link: the switch is not a way into the project
          e.preventDefault()
          e.stopPropagation()
          if (away) void send(false)
          else setAsking(true)
        }}>
        {t(away ? 'state.away' : 'state.available')}
        <span className="state-track" aria-hidden><span className="state-knob" /></span>
      </button>
      </Hint>
      {/* a portal, and a click that goes no further: a card of "My projects" is a link, and a click in its dialog must not
          open the project; nor close the bar's menu that holds the switch (useDismiss hears the press) */}
      {asking && createPortal(
        <div onClick={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()}>
          <AwayDialog project={project} slug={slug} sending={sending} refusal={refusal}
            onClose={() => setAsking(false)} onConfirm={() => void send(true).then((set) => set && setAsking(false))} />
        </div>, document.body)}
    </>
  )
}

/**
 * The dialog that confirms going away: it opens the person's queue, so it counts what is in it.
 *
 * It reads "My tasks" when it opens (an act's read): no frame or page loads it for the dialog.
 */
function AwayDialog({ project, slug, sending, refusal, onClose, onConfirm }: {
  project: string
  slug: string
  sending: boolean
  refusal: string | undefined
  onClose: () => void
  onConfirm: () => void
}) {
  const { t, tn } = useLanguage()
  const tasks = useMyTasks()
  const queue = queueOf(projectsIn(tasks.data, slug))
  const parts = [
    queue.checks > 0 && tn('count.checks', queue.checks),
    queue.tickets > 0 && tn('count.tickets', queue.tickets),
    queue.retests > 0 && tn('count.retests', queue.retests),
  ].filter(Boolean)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onConfirm()
  }
  return (
    <Dialog heading={t('state.awayTitle', { project })} onClose={onClose} onSubmit={submit}>
      <p className="lead">{t('state.awayText')}</p>
      {parts.length > 0 && <div className="note-box small">{parts.join(' · ')}</div>}
      <RefusalNote message={refusal} />
      <Foot onClose={onClose}>
        <button type="submit" className="btn primary" disabled={sending}>{t('state.setMeAway')}</button>
      </Foot>
    </Dialog>
  )
}
