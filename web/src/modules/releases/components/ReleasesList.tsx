/**
 * The releases' list (docs/design-system.md § 9.1): the open releases with their rounds under them, the rounds that count for
 * no release, then the released ones, folded.
 *
 * A line is a tree act, as the library's: the arrows walk the lines, "›" folds and opens, Enter chooses. A line chosen sets the
 * card the address shows; the right click and the context-menu key open the line's acts.
 */
import { useRef, useState, type CSSProperties, type KeyboardEvent } from 'react'
import { createPortal } from 'react-dom'

import { useLanguage } from '../../../i18n/language'
import { fmtDate } from '../../../lib/format'
import { useHoldDrag } from '../lib/holdDrag'
import { groupsOf, type GroupKey, type ReleaseGroup } from '../../../lib/releases'
import { useProject } from '../../../lib/ProjectContext'
import type { Release, Round } from '../../../lib/types'
import { VerdictBadge } from '../../../components/Badge'
import { Icon } from '../../../components/Icon'
import type { LineHandlers, LineMenu } from '../../../components/PopupMenu'
import { ProgressBar } from '../../../components/ProgressBar'

/** The card a line chooses: a release's, a round's, or none for the line of "No release". */
export type LineCard = { kind: 'rel' | 'rnd'; id: number } | null

/**
 * Draw the list.
 *
 * @param rounds - the rounds read: what the page's read carries and what "More" or a release opened read since.
 * @param noReleaseTotal - how many rounds "No release" holds; a released release says it in its `round_count`.
 * @param reading - the group whose next rounds are on their way.
 * @param onMore - read a group's next rounds: its "More", or a released release opened with none read yet.
 * @param card - the card shown now; its line is lit, and its round's release opens.
 * @param onChoose - the choice of a card.
 * @param menuOf - the right click's menu of a line (a release, a round, or null for "No release").
 * @param bind - the handlers that give a line its menu, from `useContextMenu().bind`.
 * @param canMove - whether a round may be lifted and dropped on another release.
 * @param onMove - a round dropped on a release (null: on "No release").
 */
export function ReleasesList({ releases, rounds, noReleaseTotal, reading, onMore, card, onChoose, menuOf, bind, canMove, onMove }: {
  releases: Release[]
  rounds: Round[]
  noReleaseTotal: number
  reading: GroupKey | null
  onMore: (key: GroupKey) => void
  card: LineCard
  onChoose: (card: NonNullable<LineCard>) => void
  menuOf: (line: { release: Release } | { round: Round } | null) => LineMenu
  bind: (build: () => LineMenu) => LineHandlers
  canMove: (round: Round) => boolean
  onMove: (round: Round, releaseId: number | null) => void
}) {
  const { t, tn, lang } = useLanguage()
  const { boot } = useProject()
  const list = useRef<HTMLDivElement>(null)
  const [folds, setFolds] = useState<Record<string, boolean>>({})
  // a round lifted by a press and a hold follows the pointer, and drops on an open release or on "No release", never on its own
  const takes = (round: Round, key: string) => (key === 'none' ? round.release !== null : releases.find((r) => String(r.id) === key)?.status === 'open' && round.release?.id !== Number(key))
  const drag = useHoldDrag<Round>({ accepts: takes, onDrop: (round, key) => onMove(round, key === 'none' ? null : Number(key)) })
  const groups = groupsOf(releases, rounds, drag.lift !== null)
  const open = releases.filter((r) => r.status === 'open').length
  const running = rounds.filter((r) => r.status === 'running').length
  const chosenRound = card?.kind === 'rnd' ? rounds.find((r) => r.id === card.id) : undefined
  const keyOf = (g: ReleaseGroup) => (g.release ? String(g.release.id) : 'none')
  const groupOf = (g: ReleaseGroup): GroupKey => g.release?.id ?? 'none'
  // a group's rounds are read a page at a time: "More" shows while it holds more than are read
  const totalOf = (g: ReleaseGroup) => (g.release ? g.release.round_count : noReleaseTotal)
  // a released release is folded until it is opened, or until the round chosen is one of its own
  const isOpen = (g: ReleaseGroup) => folds[keyOf(g)] ?? (g.release?.status !== 'released' || (chosenRound?.release?.id ?? 0) === g.release.id)
  const lit = (kind: 'rel' | 'rnd', id: number) => card?.kind === kind && card.id === id
  // the one line the Tab key reaches: the chosen one, else the first
  const anyLit = card !== null && (card.kind === 'rel' ? releases.some((r) => r.id === card.id) : rounds.some((r) => r.id === card.id))
  const stop = (g: ReleaseGroup) => (anyLit ? g.release !== null && lit('rel', g.release.id) : g === groups[0])

  /** Walk the lines with the arrows, and open, fold or climb with the sides. */
  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    const line = (e.target as HTMLElement).closest<HTMLElement>('[role=treeitem]')
    if (!line || e.target !== line) return
    const lines = [...(list.current?.querySelectorAll<HTMLElement>('[role=treeitem]') ?? [])]
    const at = lines.indexOf(line)
    const opens = getComputedStyle(line).direction === 'rtl' ? 'ArrowLeft' : 'ArrowRight'
    const fold = (on: boolean) => line.querySelector<HTMLButtonElement>('.lt-fold')?.dataset.open !== String(on) && line.querySelector<HTMLButtonElement>('.lt-fold')?.click()
    if (e.key === 'ArrowDown') lines[Math.min(at + 1, lines.length - 1)]?.focus()
    else if (e.key === 'ArrowUp') lines[Math.max(at - 1, 0)]?.focus()
    else if (e.key === 'Home') lines[0]?.focus()
    else if (e.key === 'End') lines.at(-1)?.focus()
    else if (e.key === 'Enter' || e.key === ' ') line.click()
    else if (e.key === opens && line.hasAttribute('aria-expanded')) {
      if (line.getAttribute('aria-expanded') === 'false') fold(true)
      else lines[at + 1]?.focus()
    } else if (e.key === (opens === 'ArrowRight' ? 'ArrowLeft' : 'ArrowRight')) {
      if (line.getAttribute('aria-expanded') === 'true') fold(false)
      else lines.slice(0, at).reverse().find((l) => Number(l.getAttribute('aria-level')) < Number(line.getAttribute('aria-level')))?.focus()
    } else return
    e.preventDefault()
  }

  /** The fold of a group's line: a button that opens and folds the rounds under it. */
  const fold = (group: ReleaseGroup) => (
    <button type="button" tabIndex={-1} className={`lt-fold ${isOpen(group) ? 'open' : ''}`} data-open={isOpen(group)}
      aria-label={t(isOpen(group) ? 'tree.fold' : 'tree.unfold')}
      onClick={(e) => {
        e.stopPropagation()
        // a released release carries no round: opening it reads its first ones
        if (!isOpen(group) && group.rounds.length === 0 && totalOf(group) > 0) onMore(groupOf(group))
        setFolds({ ...folds, [keyOf(group)]: !isOpen(group) })
      }}>
      <Icon name="ti-chevron-left" />
    </button>
  )

  /** A round's line: its number, its environment, how far it came, its bar. */
  const roundLine = (r: Round) => {
    const done = `${r.counts.tested} / ${r.counts.total}`
    const state = r.status === 'running' ? t('releases.running') : t('releases.closedOn', { date: fmtDate(r.closed_at ?? r.started_at, lang) })
    const sub = [r.build ? t('releases.build', { build: r.build }) : null, done, state].filter(Boolean).join(' · ')
    return (
      <div className="lt-node" key={r.id}>
        <div className={`lc-line releases-row rnd ${r.status} ${lit('rnd', r.id) ? 'on' : ''} ${drag.lift?.payload.id === r.id ? 'lifted' : ''}`} role="treeitem" aria-level={2} aria-selected={lit('rnd', r.id)}
          tabIndex={anyLit && lit('rnd', r.id) ? 0 : -1} onClick={() => !drag.wasDrop() && onChoose({ kind: 'rnd', id: r.id })}
          onPointerDown={(e) => canMove(r) && drag.start(e, r)} {...bind(() => menuOf({ round: r }))}>
          <span className="releases-num">{r.number}</span>
          <span className="grow">
            <bdi>{r.environment?.name ?? t('release.noEnvironment')}</bdi>
            {boot.round_in_view?.id === r.id && <Icon name="ti-eye" className="releases-here" label={t('releases.youAreIn')} />}
            <small>{sub}</small>
          </span>
          <span className="releases-rbar"><ProgressBar counts={r.counts} /></span>
        </div>
      </div>
    )
  }

  /** A group's line and, when it is open, its rounds on their guide line. */
  const draw = (g: ReleaseGroup) => {
    const { release } = g
    const released = release?.status === 'released'
    const count = tn('count.rounds', g.rounds.length)
    const sub = release === null ? t('releases.noneSub')
      : released ? t('releases.releasedOn', { date: fmtDate(release.released_at!, lang) })
        : release.target_date ? t('releases.target', { date: fmtDate(release.target_date, lang) }) : t('releases.noTarget')
    return (
      <div className={`lt-node releases-group ${drag.lift && drag.lift.over === keyOf(g) ? 'target' : ''} ${drag.lift && takes(drag.lift.payload, keyOf(g)) ? 'takes' : ''}`} data-drop={keyOf(g)} key={keyOf(g)}>
        <div className={`lc-line releases-row rel ${released ? 'done' : ''} ${release === null ? 'none' : ''} ${release && lit('rel', release.id) ? 'on' : ''}`}
          role="treeitem" aria-level={1} aria-selected={release !== null && lit('rel', release.id)} aria-expanded={isOpen(g)}
          tabIndex={stop(g) ? 0 : -1}
          onClick={() => (release ? onChoose({ kind: 'rel', id: release.id }) : setFolds({ ...folds, none: !isOpen(g) }))}
          {...bind(() => menuOf(release ? { release } : null))}>
          {fold(g)}
          <Icon name={release === null ? 'ti-package-off' : released ? 'ti-package-export' : 'ti-package'} />
          <span className="grow"><bdi>{release?.name ?? t('releases.none')}</bdi><small>{sub}</small></span>
          {release && <VerdictBadge verdict={release.verdict?.verdict ?? null} />}
          <small className="releases-count">{count}</small>
        </div>
        {isOpen(g) && g.rounds.length > 0 && <div className="lt-kids releases-kids" role="group">{g.rounds.map(roundLine)}</div>}
        {isOpen(g) && g.rounds.length < totalOf(g) && (
          <div className="lt-kids releases-kids">
            <button type="button" className="btn sm ghost releases-more" disabled={reading === groupOf(g)} onClick={() => onMore(groupOf(g))}>{t('releases.moreRounds')}</button>
          </div>
        )}
      </div>
    )
  }

  return (
    <section className="library-card releases-list" aria-label={t('releases.listTitle')}>
      <div className="library-ph">
        <span className="grow">
          <b>{t('releases.listTitle')}</b>
          <small>{t('releases.listLine', { open, released: releases.length - open, rounds: tn('count.rounds', noReleaseTotal + releases.reduce((n, r) => n + r.round_count, 0)), running })}</small>
        </span>
      </div>
      <div className={`library-list ${drag.lift ? 'lifting' : ''}`} role="tree" aria-label={t('releases.listTitle')} ref={list} onKeyDown={onKeyDown}>
        {groups.map(draw)}
      </div>
      {drag.lift && createPortal(
        <div className="releases-ghost" style={{ '--left': `${drag.lift.x}px`, '--top': `${drag.lift.y}px` } as CSSProperties} aria-hidden>
          <span className="releases-num">{drag.lift.payload.number}</span>
          <span>{drag.lift.payload.environment?.name ?? t('rounds.roundN', { number: drag.lift.payload.number })}</span>
        </div>,
        document.body,
      )}
    </section>
  )
}
