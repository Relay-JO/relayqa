/**
 * The bell of the top bar (docs/design-system.md § 8): what another person did that concerns the person, across
 * all their projects.
 *
 * A red count of the unread lines opens a list; each line says who did what, names its project and carries the roles it is
 * about, then its project and its age. An unread line has its dot, who did it in bold and a 4% fill, a read one is muted
 * (design-system.md § 5.2), and one that needs an answer (an invitation, an owner grant) keeps its "Accept" and "Decline". A line about an account the admin suspended names the person, and says
 * what followed in the project; a reset link asked for leads the admin to the accounts page. The pools' lines
 * carry their facts typed (`NotificationFacts`) and are worded here, a count beside what it counts. A line that arrives after
 * the first look is also shown as a pop-up, and, while the tab is hidden and the browser's notifications are allowed, as
 * the system's notification. The feed is `lib/notifications.ts`, the one file that knows how the UI hears of it. The
 * lines' words, and the rows a ticket's lines of one day and one kind join into, live in `lib/bellLines.ts`; every
 * row opens its event, and reads its lines (design-system.md § 8); what is underlined says where it goes.
 */
import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { loadNotifications, readNotifications } from '../lib/apiClient'
import { setBell as shareBell, useBell } from '../lib/bell'
import { about, ENDS_ON_PROJECT, linkWordOf, poolLine, rowsOf, sentenceLine, useLineWords } from '../lib/bellLines'
import { age } from '../lib/format'
import { projectTone } from '../lib/myTasks'
import { notify } from '../lib/notify'
import { browserNotifies, showInBrowser, watchNotifications } from '../lib/notifications'
import { useSession } from '../lib/SessionContext'
import { useReload } from '../lib/stale'
import type { Notification, Notifications, Role } from '../lib/types'
import { useAnswerLine } from '../lib/useAnswerLine'
import { useCommand } from '../lib/useCommand'
import { useDismiss } from '../lib/useDismiss'
import { useOpenRow } from '../lib/useOpenRow'
import { Hint } from './Hint'
import { Icon } from './Icon'
import { ProjectMark } from './ProjectMark'
import { RoleBadges } from './Roles'
import { Who } from './Who'
import { WithLink } from './WithLink'
import { PRODUCT_NAME } from './Wordmark'
import { pathOf } from '../lib/pages'

/** The bell, for a person signed in; nothing for nobody. */
export function Bell() {
  const { me } = useSession()
  const { t, tn, lang } = useLanguage()
  const bell = useBell()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  // the highest line already seen: a line above it that arrives later is shown as a pop-up too
  const seen = useRef<number | null>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(box, open, close)
  const { execute } = useCommand()
  const answer = useAnswerLine(close)
  const openRow = useOpenRow(close)

  /** The roles a line carries, as badges, for the kinds whose sentence shows them. */
  const rolesOf = (line: Notification): Role[] => (sentenceLine(line)?.roles ? line.roles : [])
  const { words, sentence, sentenceWithoutProject } = useLineWords()

  /** Show the bell as it is now, and pop up the lines that arrived since the last look. */
  const take = useCallback((next: Notifications) => {
    const top = next.notifications[0]?.id ?? 0
    const before = seen.current
    if (before !== null) {
      next.notifications.filter((line) => line.id > before && !line.read_at).forEach((line) => {
        notify.success(sentence(line))
        showInBrowser(line.project_name ? `${PRODUCT_NAME} · ${line.project_name}` : PRODUCT_NAME, sentenceWithoutProject(line), String(line.id))
      })
    }
    seen.current = Math.max(before ?? 0, top)
    shareBell(next)
  }, [sentence, sentenceWithoutProject])
  /** Ask for the bell now: the read a write makes stale (stale.ts), as the timer asks it. */
  const ask = useCallback(async () => take(await loadNotifications()), [take])
  useReload('GET /api/me/notifications', ask)

  useEffect(() => {
    if (!me) {
      shareBell(null)
      return undefined
    }
    return watchNotifications(take, { whileHidden: browserNotifies })
  }, [me, take])

  if (!me) return null
  const rows = rowsOf(bell?.notifications ?? [])
  const unread = rows.filter((row) => row.unread).length
  // the frame carries no list of the person's projects: a mark takes its tone from the projects the lines name
  const named = { projects: [...new Set(rows.map((row) => row.lines[0].project_slug).filter((slug) => slug !== null))].map((slug) => ({ slug })) }

  /** Mark every unread line read. */
  const readAll = () => execute(() => readNotifications(null), shareBell)

  return (
    <div className="bell" ref={box}>
      <button type="button" className="icon-btn bell-btn" aria-haspopup="menu" aria-expanded={open}
        aria-label={unread ? `${t('bell.title')} (${unread})` : t('bell.title')} onClick={() => setOpen(!open)}>
        <Icon name="ti-bell" />
        {unread > 0 && <span className="bell-count">{unread}</span>}
      </button>
      {open && (
        <div className="bell-menu" role="menu" aria-label={t('bell.title')}>
          <div className="bell-head">
            <b>{t('bell.title')}</b>
            {unread > 0 && <span className="n">{unread}</span>}
            <span className="grow" />
            {unread > 0 && (
              <Hint text={t('home.markAllRead')}>
                <button type="button" className="wn-icon" aria-label={t('home.markAllRead')} onClick={() => void readAll()}>
                  <Icon name="ti-checks" />
                </button>
              </Hint>
            )}
          </div>
          {bell && bell.notifications.length === 0 && <div className="bell-empty">{t('bell.empty')}</div>}
          {rows.map((row) => {
            const line = row.lines[0]
            const opens = row.target !== null
            const link = linkWordOf(line)
            const code = line.facts?.code
            // the project's name is in the sentence of a line about the project, and at the end of set away's
            const projectInSay = sentenceLine(line) ? about(line) === line.project_name : line.kind === ENDS_ON_PROJECT
            return (
              <div key={line.id} className={`notif ${row.unread ? 'unread' : 'read'}`}
                {...(opens && { role: 'menuitem', tabIndex: 0, onClick: () => void openRow(row),
                  onKeyDown: (e: KeyboardEvent) => { if (e.key === 'Enter') void openRow(row) } })}>
                <span className="wn-dot" />
                <div className="notif-main">
                  {row.lines.length > 1 ? (
                    <>
                      <div>
                        <span className="line-count"><Icon name={line.kind === 'ticket_reply' ? 'ti-message-reply' : 'ti-messages'} />{row.lines.length}</span>{' '}
                        <span className="sec"><WithLink text={tn(line.kind === 'ticket_reply' ? 'bell.repliesIn' : 'bell.commentsOn', row.lines.length, { code: code ?? '' })} piece={code} code /></span>
                      </div>
                      <div className="bell-latest">{t('bell.latest')} · <b><bdi>{line.done_by_name}</bdi></b>: <bdi>{line.facts?.excerpt}</bdi></div>
                    </>
                  ) : poolLine(line) ? (
                    <>
                      <div>
                        <Who name={line.done_by_name} kind={poolLine(line)?.byAgent || line.done_by_kind === 'agent' ? 'agent' : 'human'} />{!poolLine(line)?.glued && ' '}
                        <span className="sec"><WithLink text={words(line)} piece={link === 'code' ? code : link === 'place' ? line.facts?.place : null} code={link === 'code'} /></span>
                        {line.kind === ENDS_ON_PROJECT && <> {link ? <span className="wn-link">{line.project_name}</span> : <b>{line.project_name}</b>}</>}
                      </div>
                      {line.ticket_title && <div className="bell-title"><bdi>{line.ticket_title}</bdi></div>}
                      {line.facts?.reason && <div className="muted small">{t('bell.reason', { text: line.facts.reason })}</div>}
                    </>
                  ) : (
                    <div><Who name={line.done_by_name} kind="human" /> <span className="sec">{words(line)}</span> {link === 'project' && projectInSay ? <span className="wn-link">{about(line)}</span> : <b>{about(line)}</b>}</div>
                  )}
                  {sentenceLine(line)?.note && <div className="muted small">{t(sentenceLine(line)!.note!, { project: line.project_name ?? '' })}</div>}
                  {rolesOf(line).length > 0 && <RoleBadges roles={rolesOf(line)} />}
                  {(line.waits_for_reply || line.urgent) && (
                    <div className="row">
                      {line.waits_for_reply && <span className="line-tag t-warning"><Icon name="ti-clock" />{t('bell.needsReply')}</span>}
                      {line.urgent && <span className="line-tag t-danger"><Icon name="ti-flame" />{t('bell.urgent')}</span>}
                    </div>
                  )}
                  {line.kind === 'reset_link_asked' && (
                    <div className="row"><Link to={pathOf('adminAccounts')} className="btn sm primary" onClick={close}>{t('adminAccounts.giveLink')}</Link></div>
                  )}
                  {line.transfer && <div className="muted small">{t('bell.transferNote')}</div>}
                  {line.needs_answer && (
                    <div className="row">
                      <button type="button" className="btn sm primary" onClick={() => void answer(line, true)}>{t('bell.accept')}</button>
                      <button type="button" className="btn sm ghost" onClick={() => void answer(line, false)}>{t('bell.decline')}</button>
                      <span className="grow" />
                      {line.kind === 'invitation' && <Link to={pathOf('accountInvitations')} className="lnk" onClick={close}>{t('invitations.title')}</Link>}
                    </div>
                  )}
                  <div className="bell-meta">
                    {line.project_slug && line.project_name && <>
                      <ProjectMark name={line.project_name} tone={projectTone(named, line.project_slug)} />
                      <span className={link === 'project' && !projectInSay ? 'wn-link' : undefined}>{line.project_name}</span><span>·</span>
                    </>}
                    <bdi>{age(line.created_at, lang)}</bdi>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
