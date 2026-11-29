/**
 * The bell's lines, as the bell draws them now and Home will: the words of each kind, and the rows a ticket's
 * lines of one day and one kind join into.
 *
 * The joining is the UI's: the day is the reader's own, in their zone (`format.dayKey`), and both views must join
 * alike, so they read this one file.
 */
import { useCallback } from 'react'

import bell from '../i18n/bell.json'
import type { MessageKey, PluralKey } from '../i18n/en'
import { useLanguage } from '../i18n/language'
import { dayKey } from './format'
import { pathOf } from './pages'
import type { Notification } from './types'

/** A pools line's facts, as the server types them (`NotificationFacts`). */
export type Facts = NonNullable<Notification['facts']>

/** The facts of a pools line that carries none (`set_away`). */
export const NO_FACTS: Facts = { checks: null, place: null, round: null, round_id: null, node_id: null, batch_id: null, code: null, what: null, why: null, reason: null, tickets: null, since: null, excerpt: null, attachments: null }

/** Return a count message's text for a count: "3 checks". */
export type Counted = (key: PluralKey, n: number) => string

/** A line worded by its kind's sentence, then what it is about: its roles show as badges, its note under it. */
export interface SentenceLine { roles?: true; note?: MessageKey }

/**
 * A line worded from its facts (a ticket's line, and an agent's stall), a count beside what it counts.
 * `byAgent` marks a kind always done by an agent: its name carries the robot. `glued` marks words that follow
 * the name of who did it with no space: "Hala Mansour: BUG-118 ready for retest" (design-system.md § 5.2).
 */
export interface PoolLine { byAgent?: true; glued?: true }

/** A kind whose key a fact picks (bell.json `kinds`): the fact's value, `*` for any value, or the default. */
interface Picked { by: keyof Facts; default: string; keys: Record<string, string> }

/**
 * Each kind's look, by the server's list: a kind the server adds fails the type check until it is here. Its words are
 * bell.json's, which the server's messages read too.
 */
const LINES: Record<Notification['kind'], { roles?: true; note?: MessageKey; byAgent?: true }> = {
  invitation: { roles: true },
  invitation_accepted: { roles: true },
  invitation_declined: {},
  owner_grant: {},
  owner_grant_accepted: {},
  owner_grant_declined: {},
  roles_changed: { roles: true },
  account_suspended: { roles: true, note: 'bell.accountKeptNote' },
  account_suspended_removed: { roles: true, note: 'bell.accountRemovedNote' },
  account_removed: { roles: true, note: 'bell.accountRemovedNote' },
  reset_link_asked: {},
  parts_assigned: {},
  drafts_written: { byAgent: true },
  retests_to_assign: {},
  checks_joined: {},
  ticket_assigned: {},
  parts_given_back: {},
  ticket_given_back: {},
  taken_while_away: {},
  set_away: {},
  ticket_in_your_pool: {},
  ticket_back: {},
  work_returned: {},
  agent_stalled: { byAgent: true },
  ticket_paused: {},
  ticket_resumed: {},
  ticket_comment: {},
  ticket_reply: {},
  ticket_ready: {},
  ticket_closed: {},
  mentioned: {},
  asked_you: {},
}

/** The kind whose sentence ends on the project it names ("set you away in"), so the project is part of its words. */
export const ENDS_ON_PROJECT = bell.ends_on_project as Notification['kind']

/** Return the key a line's kind is worded by: its one key, or the one a fact picks (bell.json). */
export function kindKey(kind: Notification['kind'], facts: Facts): MessageKey | PluralKey {
  const found = (bell.kinds as Record<string, string | Picked>)[kind]
  if (typeof found === 'string') return found as MessageKey | PluralKey
  const value = facts[found.by]
  const key = (typeof value === 'string' ? found.keys[value] : undefined) ?? (value ? found.keys['*'] : undefined)
    ?? found.keys[found.default]
  return key as MessageKey | PluralKey
}

/** Return whether a key is a count message's base, worded by `tn`. */
export const isPlural = (key: string): key is PluralKey => `${key}.one` in bell.words.en

/** Return a line's params, filled as the server fills them: its code, place and round, its checks and tickets counted. */
export function lineParams(facts: Facts, counted: Counted): Record<string, string | number> {
  return { code: facts.code ?? '', place: facts.place ?? '', round: facts.round ?? 0,
    checks: counted('count.checks', facts.checks ?? 0), tickets: counted('count.tickets', facts.tickets ?? 0) }
}

/** Return a line's row when it is a pools line, else null. */
export function poolLine(line: Notification): PoolLine | null {
  if (bell.sentences.includes(line.kind)) return null
  return { ...LINES[line.kind], ...(bell.glued.includes(line.kind) && { glued: true as const }) }
}

/** Return a line's row when it is worded by a sentence, else null. */
export function sentenceLine(line: Notification): SentenceLine | null {
  return bell.sentences.includes(line.kind) ? LINES[line.kind] : null
}

/** Return what a line is about, after its sentence: the person whose account it was, or else the project. */
export const about = (line: Notification) => line.subject_name ?? line.project_name ?? ''

/** The words of the bell's lines: one line's words, a sentence for a pop-up, and one without its project. */
export function useLineWords(): {
  words: (line: Notification) => string
  sentence: (line: Notification) => string
  sentenceWithoutProject: (line: Notification) => string
} {
  const { t, tn } = useLanguage()
  /** A line's words after the name of who did it, by its kind's key and its facts (bell.json). */
  const words = useCallback((line: Notification): string => {
    const facts = line.facts ?? NO_FACTS
    const key = kindKey(line.kind, facts)
    const params = lineParams(facts, (plural, n) => tn(plural, n))
    return isPlural(key) ? tn(key, facts.checks ?? 0, params) : t(key as MessageKey, params)
  }, [t, tn])
  /** A line as one sentence without its project, for the system's notification, whose title names the project. */
  const sentenceWithoutProject = useCallback((line: Notification) => {
    if (sentenceLine(line)) return `${line.done_by_name} ${words(line)} ${about(line)}`.trim()
    return `${line.done_by_name}${poolLine(line)?.glued ? '' : ' '}${words(line)}${line.kind === ENDS_ON_PROJECT ? ` ${line.project_name ?? ''}` : ''}`.trim()
  }, [words])
  /** A line as one sentence, for the pop-up. */
  const sentence = useCallback((line: Notification) => {
    const said = sentenceWithoutProject(line)
    return poolLine(line) && line.project_name && line.kind !== ENDS_ON_PROJECT ? `${said} · ${line.project_name}` : said
  }, [sentenceWithoutProject])
  return { words, sentence, sentenceWithoutProject }
}

/** The kinds that join: a ticket's comments with its comments, its replies with its replies. */
export const JOINED_KINDS: readonly Notification['kind'][] = ['ticket_comment', 'ticket_reply']

/** Return whether a line waits for the person's act: the server's word (`important`), which a message reads too. */
export function isImportant(line: Notification): boolean {
  return line.important
}

/** Where a line leads: the page, and the round to enter before it opens (a section's or a round's line). */
export interface Target { to: string; round?: number }

/** What a line underlines as its link: a ticket's code, a place's title, the project's name, or nothing. */
export type LinkWord = 'code' | 'place' | 'project' | null

/** The kinds about a part of a round, which open the section's page in its round, or the round's page. */
const PART_KINDS: readonly Notification['kind'][] = ['parts_assigned', 'checks_joined', 'taken_while_away']

/** Return where a line leads, by design-system § 8; null for a line that opens nothing. */
export function targetOf(line: Notification): Target | null {
  if (line.needs_answer) return null
  const slug = line.project_slug
  const facts = line.facts ?? NO_FACTS
  if (line.kind === 'drafts_written') return slug && facts.batch_id != null ? { to: pathOf('draftReview', { slug, batch: String(facts.batch_id) }) } : null
  if (facts.code && slug) return { to: pathOf('ticket', { slug, code: facts.code }) }
  if (!slug) {
    if (line.kind === 'reset_link_asked') return { to: pathOf('adminAccounts') }
    if (line.kind === 'invitation' || line.kind === 'owner_grant') return { to: pathOf('accountInvitations') }
    return null
  }
  // a round's id is absent on a line written before 2026-10-29: the project's round page
  const round = facts.round_id ?? undefined
  if (PART_KINDS.includes(line.kind) && facts.node_id !== null && round !== undefined) {
    return { to: pathOf('node', { slug, id: String(facts.node_id) }), round }
  }
  if (PART_KINDS.includes(line.kind) || line.kind === 'parts_given_back') return { to: pathOf('round', { slug }), round }
  if (line.kind === 'set_away' || line.kind === 'work_returned' || line.kind === 'retests_to_assign') return { to: pathOf('tasks', { slug }) }
  if (line.kind === 'invitation_declined') return { to: pathOf('invitations', { slug }) }
  if (line.kind === 'invitation' || line.kind === 'owner_grant') return { to: pathOf('accountInvitations') }
  return { to: pathOf('members', { slug }) }
}

/** Return what a line underlines: its code, its place (the whole round, `#N`, is not a place), its project, or nothing. */
export function linkWordOf(line: Notification): LinkWord {
  if (!targetOf(line)) return null
  if (line.facts?.code) return 'code'
  const place = line.facts?.place
  return place && !place.startsWith('#') ? 'place' : 'project'
}

/** One line as the bell and Home draw it: one line, or a ticket's lines of one day and one kind joined. */
export interface BellRow {
  /** Its lines, newest first; one for a line that is not joined. */
  lines: Notification[]
  /** Whether one of its lines is unread. */
  unread: boolean
  /** Where it leads, by its first line (a joined row's lines share one ticket); null for a line that opens nothing. */
  target: Target | null
}

/** Return the lines as rows, newest first: a ticket's lines of one of the reader's days and one joined kind become one row. */
export function rowsOf(lines: Notification[]): BellRow[] {
  const rows: BellRow[] = []
  const joined = new Map<string, BellRow>()
  for (const line of lines) {
    const code = line.facts?.code
    const key = JOINED_KINDS.includes(line.kind) && code
      ? `${line.kind}|${line.project_slug}|${code}|${dayKey(line.created_at)}` : null
    const row = key ? joined.get(key) : undefined
    if (row) {
      row.lines.push(line)
      row.unread ||= !line.read_at
      continue
    }
    const made: BellRow = { lines: [line], unread: !line.read_at, target: targetOf(line) }
    rows.push(made)
    if (key) joined.set(key, made)
  }
  return rows
}
