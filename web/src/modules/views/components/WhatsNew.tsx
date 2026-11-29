/**
 * What's New, on Home (docs/design-system.md § 9.1): the bell's lines of the last 7 days on one
 * list, by the reader's day as its group lines, with the projects' menu and [All | Important] (design-system.md § 5.2).
 *
 * It draws the bell's answer (`lib/bell.ts`), a frame read, and sends no read of its own; a line read here lowers the
 * bell's count at once. The lines' words and their joining are the bell's (`lib/bellLines.ts`). An invitation that
 * still needs an answer is Home's card, not a line here.
 */
import { Fragment, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { readNotifications } from '../../../lib/apiClient'
import { setBell, useBell } from '../../../lib/bell'
import { about, ENDS_ON_PROJECT, isImportant, linkWordOf, poolLine, rowsOf, sentenceLine, useLineWords, type BellRow } from '../../../lib/bellLines'
import { age, dayKey } from '../../../lib/format'
import { projectTone } from '../../../lib/myTasks'
import { pathOf } from '../../../lib/pages'
import { useCommand } from '../../../lib/useCommand'
import { useOpenRow } from '../../../lib/useOpenRow'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { ProjectMark } from '../../../components/ProjectMark'
import { RoleBadges } from '../../../components/Roles'
import { Select } from '../../../components/Select'
import { WithLink } from '../../../components/WithLink'

/** How many of the reader's days back Home reaches: an older line stays in the bell alone (design-system.md § 5.2). */
const DAYS_SHOWN = 7

/** The days' names: Today, Yesterday, then Earlier this week for 2 to 7 days. */
const DAY_NAMES = ['home.today', 'home.yesterday', 'home.thisWeek'] as const

/** Return how many of the reader's days ago a moment was: 0 today, 1 yesterday; 0 for a moment a clock ahead put tomorrow. */
function daysAgo(iso: string, now = new Date()): number {
  return Math.max(0, Math.round((Date.parse(dayKey(now.toISOString())) - Date.parse(dayKey(iso))) / 86_400_000))
}

/** Return which of the three days a row stands under: 0, 1 or 2. */
const dayOf = (row: BellRow) => Math.min(daysAgo(row.lines[0].created_at), 2)

/** Return whether one of a row's lines waits for the person's act. */
const important = (row: BellRow) => row.lines.some(isImportant)

/** Home's What's New: its head, its filters and its days. `projects` give each project its mark's colour. */
export function WhatsNew({ projects }: { projects: readonly { slug: string }[] }) {
  const { t, tn } = useLanguage()
  const bell = useBell()
  const { execute } = useCommand()
  const [onlyImportant, setOnlyImportant] = useState(false)
  // the project shown, '' for all
  const [project, setProject] = useState('')
  // the days folded; null until the bell's first answer, which folds each day with nothing unread
  const [folded, setFolded] = useState<Set<number> | null>(null)
  if (!bell) return null

  const rows = rowsOf(bell.notifications.filter((line) => !line.needs_answer && daysAgo(line.created_at) <= DAYS_SHOWN))
  if (folded === null) setFolded(new Set([0, 1, 2].filter((d) => !rows.some((row) => dayOf(row) === d && row.unread))))
  const unread = rows.filter((row) => row.unread).length
  const projectsOf = [...new Map(rows.filter((row) => row.lines[0].project_slug)
    .map((row) => [row.lines[0].project_slug!, row.lines[0].project_name ?? ''])).entries()]
  const linesIn = (slug: string) => rows.filter((row) => row.lines[0].project_slug === slug).length
  const options = [
    { value: '', label: `${t('tasks.allProjects')} · ${rows.length}` },
    ...projectsOf.map(([slug, name]) => ({ value: slug, label: `${name} · ${linesIn(slug)}` })),
  ]
  const named = projectsOf.find(([slug]) => slug === project)
  const shown = rows.filter((row) => (!onlyImportant || important(row)) && (project === '' || row.lines[0].project_slug === project))
  const fold = (d: number) => setFolded((was) => {
    const next = new Set(was)
    if (next.has(d)) next.delete(d)
    else next.add(d)
    return next
  })

  return (
    <section className="wn">
      <div className="wn-head">
        <h2>{t('home.whatsNew')}{unread > 0 && <span className="n">{unread}</span>}</h2>
        <span className="grow" />
        {unread > 0 && (
          <Hint text={t('home.markAllRead')}>
            <button type="button" className="wn-icon" aria-label={t('home.markAllRead')} onClick={() => void execute(() => readNotifications(null), setBell)}>
              <Icon name="ti-checks" />
            </button>
          </Hint>
        )}
      </div>
      {rows.length > 0 && (
        <div className="wn-filters">
          <Select label={t('tasks.col.project')} value={project} options={options} onChange={setProject}
            renderValue={() => (named
              ? <span className="select-value"><ProjectMark name={named[1]} tone={projectTone({ projects }, named[0])} named />{named[1]}</span>
              : <span className="select-value"><Icon name="ti-list" />{t('tasks.allProjects')}</span>)} />
          <div className="tasks-filters" role="group">
            <button type="button" className={onlyImportant ? '' : 'on'} aria-pressed={!onlyImportant} onClick={() => setOnlyImportant(false)}>
              <span>{t('home.all')}</span>
            </button>
            <button type="button" className={onlyImportant ? 'on' : ''} aria-pressed={onlyImportant} onClick={() => setOnlyImportant(true)}>
              <Icon name="ti-flag" /><span>{t('home.important')}</span><Count n={rows.filter((row) => row.unread && important(row)).length} />
            </button>
          </div>
        </div>
      )}
      <div className="wn-list">
        {shown.length === 0 && <div className="wn-none">{t('home.nothingNew')}</div>}
        {[0, 1, 2].map((d) => {
          const inDay = shown.filter((row) => dayOf(row) === d)
          if (inDay.length === 0) return null
          const shut = folded?.has(d) ?? false
          const unreadIn = inDay.filter((row) => row.unread).length
          const importantIn = inDay.filter((row) => row.unread && important(row)).length
          return (
            <Fragment key={d}>
              <button type="button" className="wn-day" aria-expanded={!shut} onClick={() => fold(d)}>
                {/* the tool draws arrows for right-to-left; base.css turns them in left-to-right */}
                <Icon name={shut ? 'ti-chevron-left' : 'ti-chevron-down'} />
                {t(DAY_NAMES[d])}<span className="wn-day-n">{inDay.length}</span>
                {shut && (
                  <span className="wn-sum">
                    {unreadIn > 0 ? <span className="wn-sum-new">{tn('home.unread', unreadIn)}</span> : t('home.allRead')}
                    {importantIn > 0 && <span className="wn-sum-imp"><Icon name="ti-flag" />{tn('home.importantN', importantIn)}</span>}
                  </span>
                )}
              </button>
              {!shut && inDay.map((row) => <WhatsNewRow key={row.lines[0].id} row={row} projects={projects} />)}
            </Fragment>
          )
        })}
      </div>
    </section>
  )
}

/** A count in a button, nothing at 0. */
function Count({ n }: { n: number }) {
  return n > 0 ? <b>{n}</b> : null
}

/** A comment's first line, each "@Name" in the accent colour. */
function Quote({ text }: { text: string }) {
  return <>{text.split(/(@[^\s@]+)/u).map((part, i) => (i % 2 ? <bdi key={i} className="wn-at">{part}</bdi> : part))}</>
}

/** One row, wide (design-system.md § 5.2): one line, or a ticket's joined lines; it opens its event and is read. */
function WhatsNewRow({ row, projects }: { row: BellRow; projects: readonly { slug: string }[] }) {
  const { t, tn, lang } = useLanguage()
  const { words } = useLineWords()
  const openRow = useOpenRow()
  const navigate = useNavigate()
  const line = row.lines[0]
  const code = line.facts?.code
  const joined = row.lines.length > 1
  const people = [...new Set(row.lines.map((l) => l.done_by_name))]
  const attachments = row.lines.reduce((n, l) => n + (l.facts?.attachments ?? 0), 0)
  const link = linkWordOf(line)
  // the project's name is in the sentence of a line about the project, and at the end of set away's
  const projectInSay = sentenceLine(line) ? about(line) === line.project_name : line.kind === ENDS_ON_PROJECT
  const tags = (
    <>
      {joined && <span className="wn-people">{people.map((name) => <Hint key={name} text={name}><span className="wn-av">{name.charAt(0)}</span></Hint>)}</span>}
      {row.lines.some((l) => l.waits_for_reply) && <span className="line-tag t-warning"><Icon name="ti-clock" />{t('bell.needsReply')}</span>}
      {line.urgent && <span className="line-tag t-danger"><Icon name="ti-flame" />{t('bell.urgent')}</span>}
      {joined && attachments > 0 && <span className="line-tag t-neutral"><Icon name="ti-paperclip" />{tn('home.attachments', attachments)}</span>}
    </>
  )
  const hasTags = joined || row.lines.some((l) => l.waits_for_reply) || line.urgent
  const body = (
    <>
      <span className="wn-dot" />
      <span className="wn-main">
        <span className="wn-say">
          {joined ? (
            <>
              <span className="line-count"><Icon name={line.kind === 'ticket_reply' ? 'ti-message-reply' : 'ti-messages'} />{row.lines.length}</span>{' '}
              <WithLink text={tn(line.kind === 'ticket_reply' ? 'bell.repliesIn' : 'bell.commentsOn', row.lines.length, { code: code ?? '' })} piece={code} code />
            </>
          ) : sentenceLine(line) ? (
            <><b>{line.done_by_name}</b> {words(line)} {link === 'project' && projectInSay ? <span className="wn-link">{about(line)}</span> : <b>{about(line)}</b>}</>
          ) : (
            <>
              <b>{line.done_by_name}</b>{!poolLine(line)?.glued && ' '}
              <WithLink text={words(line)} piece={link === 'code' ? code : link === 'place' ? line.facts?.place : null} code={link === 'code'} />
              {line.kind === ENDS_ON_PROJECT && <> {link ? <span className="wn-link">{line.project_name}</span> : line.project_name}</>}
            </>
          )}
          {line.ticket_title && <> <span className="wn-ttl">{line.ticket_title}</span></>}
        </span>
        {line.facts?.excerpt && (
          <span className="wn-quote">{joined && <>{t('bell.latest')} · <b>{line.done_by_name}</b>: </>}<bdi><Quote text={line.facts.excerpt} /></bdi></span>
        )}
        {line.facts?.reason && <span className="wn-quote">{t('bell.reason', { text: line.facts.reason })}</span>}
        {sentenceLine(line)?.note && <span className="wn-note">{t(sentenceLine(line)!.note!, { project: line.project_name ?? '' })}</span>}
        {sentenceLine(line)?.roles && line.roles.length > 0 && <RoleBadges roles={line.roles} />}
        {hasTags && <span className="wn-tags">{tags}</span>}
      </span>
      <span className="wn-proj">
        {line.project_slug && line.project_name && <><ProjectMark name={line.project_name} tone={projectTone({ projects }, line.project_slug)} />{link === 'project' && !projectInSay
          ? <span className="wn-link">{line.project_name}</span>
          // the line is a button, so the name is no nested link: a click on it opens the project, not the event
          : <span className="project-link" role="link" onClick={(e) => { e.stopPropagation(); navigate(pathOf('round', { slug: line.project_slug! })) }}>{line.project_name}</span>}</>}
      </span>
      <span className="wn-age"><bdi>{age(line.created_at, lang)}</bdi></span>
    </>
  )
  const className = `wn-line ${row.unread ? 'unread' : ''}`
  return row.target
    ? <button type="button" className={className} onClick={() => void openRow(row)}>{body}</button>
    : <div className={className}>{body}</div>
}
