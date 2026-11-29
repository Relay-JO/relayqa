/**
 * The prerequisites band under a place's title (docs/design-system.md §§ 9.2, 9.1): everything its checks
 * need, the place's own and what it inherits from every place above it, each group named by where it was written.
 *
 * A tick belongs to the round, where the prerequisite was written, so ticking an inherited one here is the tick the section's
 * page shows. The band folds to one line once every active prerequisite is ticked. It writes nothing: prerequisites are
 * written in the library, and the band links to the place's panel there ("Written in the library"). On an open check the band
 * is compact (`PrerequisitesLine`): one line, each item on one line.
 *
 * A tick shows the moment it is pressed, on the whole row and not on its box alone, and is saved behind it (`useTicks`): the
 * person waited for the save and the page's reading again before seeing it.
 */
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { libraryPath } from '../../../lib/library'
import { pathOf } from '../../../lib/pages'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import type { NodeDetail, Prerequisite, PrerequisiteGroup, Round } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { Icon } from '../../../components/Icon'
import { RefusalNote } from '../../../components/RefusalNote'

/** Stands where a group's title puts the place's link: the message is cut here, and the link goes between the halves. */
const PLACE = ''

/** The line under the groups: where a tick goes, or what to do before one can be placed. */
function noteOf(t: ReturnType<typeof useLanguage>['t'], round: { number: number } | null, running: boolean, runningCount: number): string {
  if (running) return t('node.prereqPerRound')
  if (round) return t('round.view.closedNote', { number: round.number })
  return runningCount > 1 ? t('round.view.enterToTick') : t('node.prereqStartRound')
}

/**
 * Return the name of the place a group was written on: a link to its page when it is inherited, its title alone when it is the
 * node's own (unless `link`), and "the project" for the project's own, which has no page.
 */
function placeName(group: PrerequisiteGroup, slug: string, t: ReturnType<typeof useLanguage>['t'], link = false) {
  if (group.place === null) return t('pre.project')
  return group.own && !link ? group.place.title : <Link to={pathOf('node', { slug, id: group.place.id })}>{group.place.title}</Link>
}

/**
 * Return the groups with every tick still on its way drawn as pressed, the function that ticks one, and the refusal.
 *
 * Every pressed tick stays drawn until the last save on its way is done: only the reading again after that one is sure to
 * hold them all, since an earlier reading that lands after a later one is dropped (`useLoad`). Each row dropped on its own
 * save went out and back on in turn while the saves after it were read. A refused save shows its
 * refusal, and its row then shows what the server holds.
 */
function useTicks(groups: PrerequisiteGroup[], running: Round | null) {
  const { api } = useProject()
  const { execute, refusal } = useCommand()
  const [pressed, setPressed] = useState<Record<number, boolean>>({})
  const sending = useRef(0)
  const drawn = groups.map((g) => ({ ...g, prerequisites: g.prerequisites.map((p) => (p.id in pressed ? { ...p, ticked: pressed[p.id] } : p)) }))

  /** Tick or untick one prerequisite in the running round. */
  const tick = (p: Prerequisite) => {
    const ticked = !p.ticked
    setPressed((all) => ({ ...all, [p.id]: ticked }))
    sending.current++
    void execute(() => api.tickPrerequisite(running!.id, p.id, ticked)).then(() => {
      if (--sending.current === 0) setPressed({})
    })
  }
  return { groups: drawn, tick, refusal }
}

/** One prerequisite: its tick, what to prepare, and where and why; the whole row ticks. */
function PrerequisiteRow({ prerequisite: p, live, onTick }: { prerequisite: Prerequisite; live: boolean; onTick: (p: Prerequisite) => void }) {
  return (
    <div className={`place-pre-item ${p.ticked ? 'on' : ''} ${p.is_active ? '' : 'dim'} ${live ? 'live' : ''}`} onClick={live ? () => onTick(p) : undefined}>
      <button type="button" className={`place-tick ${p.ticked ? 'on' : ''}`} role="checkbox" aria-checked={p.ticked} aria-label={p.title}
        disabled={!live}>{p.ticked ? '✓' : ''}</button>
      <div><b>{p.title}</b><small>{[p.location, p.reason].filter(Boolean).join(' · ')}</small></div>
    </div>
  )
}

/** Draw the band of the node page's place. */
export function PrerequisitesBand({ node }: { node: NodeDetail }) {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const allowed = useAllowed()
  const [open, setOpen] = useState(false)
  const round = boot.round_in_view
  // a closed round may be in view: its ticks are shown, and none is placed in it
  const running = round?.status === 'running' ? round : null
  const live = running !== null && allowed('tick_prerequisite')
  const { groups, tick, refusal } = useTicks(node.prerequisites, running)
  const active = groups.flatMap((g) => g.prerequisites).filter((p) => p.is_active)
  const ticked = active.filter((p) => p.ticked).length
  const ready = active.length > 0 && ticked === active.length
  const named = groups.some((g) => !g.own)
  const title = round ? t('pre.title', { n: round.number }) : t('node.prerequisites')
  const inLibrary = (
    <Link className="btn sm ghost" to={libraryPath(slug, { place: node.id, pre: true })}><Icon name="ti-books" />{t('pre.writtenInLibrary')}</Link>
  )

  if (groups.length === 0) {
    return (
      <div className="place-pre none">
        <Icon name="ti-list-check" /><span>{title}</span><span className="muted">{t('node.noPrereq')}</span><span className="grow" />{inLibrary}
      </div>
    )
  }
  if (ready && !open) {
    return (
      <div className="place-pre done">
        <Icon name="ti-circle-check" /><span>{title}</span><span className="muted">{t('pre.ready', { ticked, total: active.length })}</span>
        <span className="grow" /><button type="button" className="btn sm ghost" onClick={() => setOpen(true)}>{t('pre.show')}</button>{inLibrary}
      </div>
    )
  }
  return (
    <section className="place-pre" aria-label={title}>
      <div className="place-pre-h">
        <Icon name="ti-list-check" /><b>{title}</b>
        {active.length > 0 && <span className="muted">{t('pre.ready', { ticked, total: active.length })}</span>}
        <span className="grow" />
        {ready && <button type="button" className="btn sm ghost" onClick={() => setOpen(false)}>{t('pre.hide')}</button>}
        {inLibrary}
      </div>
      {groups.map((g) => {
        const [before, after] = t(g.own ? 'pre.own' : 'pre.inherited', { place: PLACE }).split(PLACE)
        return (
          <div key={g.place?.id ?? 'project'} className="place-pre-g">
            {named && (
              <span className="place-pre-from">
                {!g.own && <Icon name="ti-arrow-down-right" />}
                {before}<bdi>{placeName(g, slug, t)}</bdi>{after}
              </span>
            )}
            {g.prerequisites.map((p) => <PrerequisiteRow key={p.id} prerequisite={p} live={live} onTick={tick} />)}
          </div>
        )
      })}
      <RefusalNote box message={refusal?.message} />
      <p className="place-pre-note">{noteOf(t, round, running !== null, boot.round_menu.running.length)}</p>
    </section>
  )
}

/**
 * Draw an open check's prerequisites as one line (docs/design-system.md §§ 9.3, 9.1): "Prerequisites ready · 4"
 * folded; open, every item on one line, grouped as on the band.
 *
 * It opens by itself while an active one is not ticked, and the person opens or folds it to review them.
 */
export function PrerequisitesLine({ groups: held }: { groups: PrerequisiteGroup[] }) {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const allowed = useAllowed()
  const round = boot.round_in_view
  const running = round?.status === 'running' ? round : null
  const live = running !== null && allowed('tick_prerequisite')
  const { groups, tick, refusal } = useTicks(held, running)
  const active = groups.flatMap((g) => g.prerequisites).filter((p) => p.is_active)
  const ticked = active.filter((p) => p.ticked).length
  const ready = ticked === active.length
  const [asked, setAsked] = useState<boolean | null>(null)
  const open = asked ?? !ready
  if (active.length === 0) return null

  const named = groups.some((g) => !g.own)
  return (
    <section className={`place-pre check-pre ${ready ? 'ready' : ''} ${open ? 'open' : ''}`} aria-label={t('node.prerequisites')}>
      <div className="check-pre-h">
        <Icon name={ready ? 'ti-circle-check' : 'ti-list-check'} />
        <b>{ready ? t('pre.readyLine', { n: active.length }) : t('pre.notReadyLine', { ticked, total: active.length })}</b>
        <span className="grow" />
        <button type="button" className="btn sm ghost" aria-expanded={open} onClick={() => setAsked(!open)}>
          {open ? t('pre.hide') : t('pre.review')}<Icon name={open ? 'ti-chevron-up' : 'ti-chevron-down'} />
        </button>
      </div>
      {open && groups.map((g) => {
        const [before, after] = t(g.own ? 'pre.own' : 'pre.inherited', { place: PLACE }).split(PLACE)
        return (
          <div key={g.place?.id ?? 'project'} className="place-pre-g">
            {named && (
              <span className="place-pre-from">
                {!g.own && <Icon name="ti-arrow-down-right" />}
                {before}<bdi>{placeName(g, slug, t, true)}</bdi>{after}
              </span>
            )}
            {g.prerequisites.map((p) => <PrerequisiteRow key={p.id} prerequisite={p} live={live} onTick={tick} />)}
          </div>
        )
      })}
      <RefusalNote box message={refusal?.message} />
    </section>
  )
}
