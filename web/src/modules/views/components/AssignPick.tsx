/**
 * "Assign ▾" on a task of To assign (docs/design-system.md § 9.1): a menu of the people the task may go to, and a
 * pick assigns it at once, so an owner assigns a project's tasks without opening each one.
 *
 * The people are the project's members, read when a menu of the project first opens (an act's read, not the page's) and
 * kept by `AssignPeople` while the page is open, so every task of a project shares the one read.
 */
import { createContext, useContext, useState, type ReactNode } from 'react'

import { useLanguage } from '../../../i18n/language'
import { projectApi } from '../../../lib/apiClient'
import { assigneesOf, type Task } from '../../../lib/myTasks'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { Member } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { Icon } from '../../../components/Icon'
import { Select, type Option } from '../../../components/Select'

/** The members read so far, by project slug, and how to keep a project's. */
interface People { bySlug: Record<string, Member[]>; keep: (slug: string, members: Member[]) => void }

/** The members kept by the `AssignPeople` around the list; none outside one. */
const PeopleContext = createContext<People>({ bySlug: {}, keep: () => {} })

/** Keep the members each project's menus read, for the page drawing them. */
export function AssignPeople({ children }: { children: ReactNode }) {
  const [bySlug, setBySlug] = useState<Record<string, Member[]>>({})
  const keep = (slug: string, members: Member[]) => setBySlug((now) => ({ ...now, [slug]: members }))
  return <PeopleContext.Provider value={{ bySlug, keep }}>{children}</PeopleContext.Provider>
}

/** The button and its menu: a ticket and a retest are assigned as a ticket, a section as the round's part. */
export function AssignPick({ task }: { task: Task }) {
  const { t } = useLanguage()
  const { me } = useSession()
  const { execute, sending } = useCommand()
  const { bySlug, keep } = useContext(PeopleContext)
  const { project, row } = task
  const members = bySlug[project.slug] ?? null
  const api = projectApi(project.slug)
  const code = row.row === 'section' ? row.section.title : 'code' in row ? row.code : ''
  const people = members ? assigneesOf(row, members, me?.id) : []

  /** Read the project's members the first time one of its menus opens. */
  function load() {
    if (members !== null) return
    api.members().then((answer) => keep(project.slug, answer.members), (refused: Error) => notify.error(refused.message))
  }

  /** Assign the task to the person picked, and say so. */
  async function pick(value: string) {
    const person = people.find((p) => String(p.id) === value)
    if (!person) return
    const refused = await execute<unknown>(() => row.row === 'section'
      ? api.assignPart(row.round.id, { node_id: row.section.id, person_id: person.id })
      : api.ticketAction(code, { action: 'assign', assignee_id: person.id }))
    if (refused) notify.error(refused.message)
    else notify.success(t('tasks.assigned', { code, name: person.name }))
  }

  const options: Option[] = members === null
    ? [{ value: 'loading', label: t('common.loading'), disabled: true }]
    : people.map((p) => ({
      value: String(p.id),
      label: `${p.me ? t('ticket.you') : p.name} · ${t(p.away ? 'tasks.away' : 'parts.testerAvailable')}`,
    }))
  // the line stays until the tasks are read again: a second pick meanwhile would assign a section's part twice
  return (
    <Select compact className="task-assign" label={t('tasks.assignTo', { code })} value="" options={options} disabled={sending}
      onChange={(value) => void pick(value)} onOpen={load}
      renderValue={() => <><Icon name="ti-user-share" />{t('ticket.assign')}</>} />
  )
}
