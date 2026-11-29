/**
 * The filters of "My tasks" (docs/design-system.md § 9.1), on one row: the projects' menu, the kind's menu, and the
 * priority's segmented buttons, each with its count.
 *
 * A project where the person is away is a dim chip at the row's end, not a filter: on hover or focus a card says since
 * when, that the queue there is open to colleagues, and offers "Be available". A click on a priority with all shown
 * shows it alone; another adds it; "All" brings every one back (`pickPriority`).
 */
import { useId, type CSSProperties } from 'react'

import { useLanguage } from '../../../i18n/language'
import { fmtDay } from '../../../lib/format'
import { pickPriority, projectTone, rowsIn } from '../../../lib/myTasks'
import { lookupName, lookupOf } from '../../../lib/lookups'
import type { Lookups, MyTasks, TaskProject, TaskTicket } from '../../../lib/types'
import { Icon } from '../../../components/Icon'
import { KIND_ICON } from '../../../components/KindMark'
import { ProjectMark } from '../../../components/ProjectMark'
import { Select } from '../../../components/Select'
import { useMyState } from '../../../components/StateLine'

/** The project filter's value for every project. */
export const ALL_PROJECTS = ''

/** The kinds a filter knows rows by, in the order they are drawn. */
export const KIND_FILTERS = ['bug', 'enhancement', 'feature', 'section', 'check'] as const

/** The priorities a filter knows rows by, in the order they are drawn: `none` is an task with none of its own. */
export const PRIORITY_FILTERS = ['urgent', 'soon', 'later', 'none'] as const

/** A priority's colour token, for its dot. */
const DOT_TONE = { urgent: 'danger', soon: 'warning', later: 'text-muted', none: 'text-muted' } as const

/** The dot of an away chip: the person's state in a project that is not their filter. */
function AwayChip({ tasks, project, queue }: { tasks: MyTasks; project: TaskProject; queue: number }) {
  const { t, lang } = useLanguage()
  const card = useId()
  const { send, sending } = useMyState(project.slug, project.name)
  return (
    <span className="tasks-away" tabIndex={0} aria-describedby={card}>
      <ProjectMark name={project.name} tone={projectTone(tasks, project.slug)} named />
      {project.name}
      <span className="state-dot" data-on={false} aria-hidden />
      <span className="tasks-away-pop">
        <span className="tasks-away-box" id={card} role="tooltip">
          <b>{t('tasks.awayCard', { project: project.name, date: project.away_since ? fmtDay(project.away_since, lang) : '—' })}</b>
          <span className="muted">{t('tasks.awayQueue', { n: queue })}</span>
          <button type="button" className="btn sm" disabled={sending} onClick={() => void send(false)}>{t('tasks.beAvailable')}</button>
        </span>
      </span>
    </span>
  )
}

/** Return the sum of the counts. */
const sum = (counts: Record<string, number>) => Object.values(counts).reduce((n, count) => n + count, 0)

/** The projects' menu: "All projects", then each project the person is available in, each with its count; then the away chips. */
export function ProjectFilter({ tasks, counts, chosen, onChoose }: {
  tasks: MyTasks
  /** How many rows and drafts each project holds, by slug. */
  counts: Record<string, number>
  chosen: string
  onChoose: (slug: string) => void
}) {
  const { t } = useLanguage()
  const available = tasks.projects.filter((p) => !p.away)
  const options = [
    { value: ALL_PROJECTS, label: `${t('tasks.allProjects')} · ${sum(counts)}` },
    ...available.map((p) => ({ value: p.slug, label: `${p.name} · ${counts[p.slug] ?? 0}` })),
  ]
  const shown = available.find((p) => p.slug === chosen)
  return (
    <>
      <Select label={t('tasks.col.project')} value={chosen} options={options} onChange={onChoose}
        renderValue={() => (shown
          ? <span className="select-value"><ProjectMark name={shown.name} tone={projectTone(tasks, shown.slug)} named />{shown.name}</span>
          : <span className="select-value"><Icon name="ti-list" />{t('tasks.allProjects')}</span>)} />
      {tasks.projects.filter((p) => p.away).map((p) => <AwayChip key={p.slug} tasks={tasks} project={p} queue={rowsIn(tasks, p.slug)} />)}
    </>
  )
}

/** Return a kind filter's icon class: a ticket's kind, a section in a round, or a check. */
const kindIcon = (key: string) => (key in KIND_ICON ? KIND_ICON[key as TaskTicket['kind']] : key === 'section' ? 'ti-layout-grid' : 'ti-checklist')

/** The kind's menu: "All kinds", then every kind, each with its count, 0 included. */
export function KindFilter({ lookups, chosen, counts, onChoose }: {
  lookups: Lookups | null
  /** The kind shown, `''` for all. */
  chosen: string
  counts: Record<string, number>
  onChoose: (kind: string) => void
}) {
  const { t, lang } = useLanguage()
  const word = (key: string) => (key === 'section' ? t('tasks.kind.section') : key === 'check' ? t('tasks.kind.check')
    : lookupName(lookupOf(lookups, 'ticket_kinds', key), lang) ?? key)
  const options = [
    { value: '', label: `${t('tasks.allKinds')} · ${sum(counts)}` },
    ...KIND_FILTERS.map((key) => ({ value: key, label: `${word(key)} · ${counts[key] ?? 0}` })),
  ]
  return (
    <Select label={t('ticket.kind')} value={chosen} options={options} onChange={onChoose}
      renderValue={() => (
        <span className="select-value">
          <Icon name={chosen ? kindIcon(chosen) : 'ti-category'} />{chosen ? word(chosen) : t('tasks.allKinds')}
        </span>
      )} />
  )
}

/**
 * The priority's segmented buttons: "All", then every priority with its dot and count; a count of 0 is drawn dim and
 * the button stays, so the row keeps its place from tab to tab and a priority chosen never vanishes.
 */
export function PriorityFilter({ lookups, on, counts, onChange }: {
  lookups: Lookups | null
  on: string[]
  counts: Record<string, number>
  onChange: (on: string[]) => void
}) {
  const { t, lang } = useLanguage()
  const all = on.length === PRIORITY_FILTERS.length
  const word = (key: string) => (key === 'none' ? t('tasks.priority.none') : lookupName(lookupOf(lookups, 'priorities', key), lang) ?? key)
  return (
    <div className="tasks-filters" role="group" aria-label={t('filters.priority')}>
      <button type="button" className={all ? 'on' : ''} aria-pressed={all} onClick={() => onChange([...PRIORITY_FILTERS])}>
        <span>{t('tasks.all')}</span><b>{sum(counts)}</b>
      </button>
      {PRIORITY_FILTERS.map((key) => {
        const pressed = !all && on.includes(key)
        const count = counts[key] ?? 0
        return (
          <button key={key} type="button" className={`${pressed ? 'on' : ''} ${count ? '' : 'zero'}`} aria-pressed={pressed}
            onClick={() => onChange(pickPriority(PRIORITY_FILTERS, on, key))}>
            <i className={`tasks-dot ${key === 'none' ? 'hollow' : ''}`} style={{ '--d': `var(--${DOT_TONE[key]})` } as CSSProperties} aria-hidden />
            <span>{word(key)}</span><b>{count}</b>
          </button>
        )
      })}
    </div>
  )
}
