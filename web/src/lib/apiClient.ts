/**
 * Every server call from one place, each typed from the server's own description of the wire.
 *
 * A call names its path and its method as `apiSchema.ts` spells them, so its path's values, its query, its body and
 * its answer take the description's types: a path, a method or a field the server renamed turns the type check red.
 * The path carries the project, and the session's cookie carries the person: the browser sends it with every call to
 * the tool's own origin, and the server knows who asks from it alone. A rejection arrives with its
 * text from the server's catalog, so no rejection text is written here. The two fallbacks below cover a response with
 * no catalog text at all. A call refused for want of a session tells the listener of `onSignInRequired`.
 */
import type { Answer, Method, Operation, PartsArg, PathOf, PathValues, Query, ReadKey, WriteKey } from './wire'
import type {
  AgentDrafts,
  AgentName,
  Attachment,
  CheckCreate,
  CheckUpdate,
  DraftIds,
  EmailChange,
  EnvironmentIn,
  EnvironmentMove,
  ErrorCode,
  FirstRunIn,
  FixerDoesNotJudge,
  InvitationAccountIn,
  TicketAction,
  TicketCreate,
  TicketsQuery,
  TilesQuery,
  PlaceChecksQuery,
  PlaceClosedQuery,
  CheckQuery,
  NameOwnerIn,
  MailServerIn,
  NodeCreate,
  NodeUpdate,
  PartAssign,
  PartGiveBack,
  PartIn,
  PasswordChange,
  PrerequisiteIn,
  ProductLanguageIn,
  ProductLanguageMove,
  ProfileUpdate,
  ProjectCreate,
  ProjectUpdate,
  ReleaseIn,
  ResultIn,
  RoundCreate,
  RoundLanguageIn,
  RoundReleaseIn,
  RoundUpdate,
  SignIn,
  SignUpIn,
  VerdictIn,
} from './types'
import { storedLang, translate } from '../i18n/language'
import { notify } from './notify'
import { markStale } from './stale'

/** Who hears that a call was refused for want of a session: the session's provider, which sends the person to sign in. */
let signInRequired: (() => void) | null = null

/** Call `listener` whenever the server refuses a call because nobody is signed in; return the function that stops it. */
export function onSignInRequired(listener: () => void): () => void {
  signInRequired = listener
  return () => {
    if (signInRequired === listener) signInRequired = null
  }
}

/** The signal of the page's read being started now (`withSignal`); none outside it. */
let ambient: AbortSignal | undefined

/**
 * Run `start`, giving every read it sends at once `signal`, and return what it returns: a page's read then stops when
 * its page is left. A read sent after an `await` inside `start` carries none.
 */
export function withSignal<T>(signal: AbortSignal, start: () => T): T {
  ambient = signal
  try {
    return start()
  } finally {
    ambient = undefined
  }
}

/**
 * A refusal's code: one of the server's catalog, or one of the client's own two, for a server that did not answer
 * (`NETWORK`) and an answer with no catalog text (`HTTP`).
 */
export type RefusalCode = ErrorCode | 'NETWORK' | 'HTTP'

/** A rejection from the server, with its code, its text and its params (the ids and names the refusal is about). */
export class ApiError extends Error {
  constructor(public status: number, public code: RefusalCode, message: string, public params: Record<string, unknown> = {}) {
    super(message)
  }
}

/** The call of a report's Excel file, from the wire. */
type ReportFileCall = Operation<'/api/p/{slug}/reports/{report}/file', 'get'>

/** Each method as an HTTP request spells it. */
const VERB: Record<Method, string> = { get: 'GET', post: 'POST', put: 'PUT', patch: 'PATCH', delete: 'DELETE' }

/** The parts as `callAs` reads them, once `call` has checked their types. */
interface LooseParts {
  path?: Record<string, string | number>
  body?: unknown
  query?: Record<string, string | number | null | undefined>
}

/** Return a described path with its braces filled, each value encoded. */
function fill(path: string, values: Record<string, string | number> = {}): string {
  return path.replace(/\{(\w+)\}/g, (_, name: string) => encodeURIComponent(String(values[name])))
}

/** Return the query string of the values given, in their order, leaving out the empty ones; '' for none. */
function queryOf(values: Record<string, string | number | null | undefined> = {}): string {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(values)) {
    if (value !== undefined && value !== null && value !== '') query.set(name, String(value))
  }
  return query.size ? `?${query}` : ''
}

/**
 * Make one JSON call to a described operation and return its answer.
 *
 * Throws an ApiError on a rejection.
 */
function call<M extends Method, P extends PathOf<M>>(method: M, path: P, ...[parts]: PartsArg<Operation<P, M>>): Promise<Answer<Operation<P, M>>> {
  return callAs(method, path, true, parts as LooseParts | undefined)
}

/**
 * Make the read an operation key names, with the parts its operation takes, and return its answer.
 *
 * `useLoad` is its one caller: it takes the key and the parts, so the key a write makes stale and the path read are one
 * value, and it types the answer from the key.
 */
export function callRead(read: ReadKey, parts: object): Promise<unknown> {
  return callAs('get', read.slice('GET '.length), true, parts as LooseParts)
}

/**
 * The repeat keys of the writes that got no answer, by the call: the method, the filled path and the body.
 *
 * The same call sent again after a network failure or a 5xx carries the same key, so the server answers it once; an
 * answer, a success or a refusal, ends the key, and the next call makes a new one. The server reads it on the writes
 * that make something.
 */
const unanswered = new Map<string, string>()

/** Return the repeat key of this call: the one it was sent with before, unanswered, or a new one. */
function repeatKey(call: string): string {
  const kept = unanswered.get(call)
  if (kept) return kept
  const key = Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('')
  unanswered.set(call, key)
  return key
}

/**
 * Make the call `call` makes, and say whether a refusal for want of a session sends the person to sign in.
 *
 * @param signInOnRefusal - false for the one call that asks whether anybody is signed in, where "nobody" is an answer
 *   and not a refusal to send the person away for.
 */
async function callAs<T>(method: Method, path: string, signInOnRefusal: boolean, parts: LooseParts = {}): Promise<T> {
  // Accept-Language: the server answers rejections in the UI's language
  const headers: Record<string, string> = { 'Accept-Language': storedLang() }
  if (parts.body !== undefined) headers['Content-Type'] = 'application/json'
  // a read takes the page's signal, read now, before the first await; a write is never cancelled
  const body = parts.body === undefined ? undefined : JSON.stringify(parts.body)
  const sent = method === 'get' ? null : `${VERB[method]} ${fill(path, parts.path)} ${body ?? ''}`
  if (sent) headers['Repeat-Key'] = repeatKey(sent)
  const init = { method: VERB[method], headers, body,
    signal: method === 'get' ? ambient : undefined }
  const write = method === 'get' ? null : (`${VERB[method]} ${path}` as WriteKey)
  let result: T
  try {
    const res = await send(fill(path, parts.path) + queryOf(parts.query), init, signInOnRefusal)
    result = (res.status === 204 ? undefined : await res.json()) as T
    if (sent) unanswered.delete(sent)
  } catch (failed) {
    if (sent && failed instanceof ApiError && failed.status >= 400 && failed.status < 500) unanswered.delete(sent)
    // a refusal can mean the screen was stale (an invitation that expired meanwhile): its reads are read again too
    if (write && failed instanceof ApiError && failed.status >= 400 && failed.status < 500) await markStale(write)
    throw failed
  }
  // what the write made stale is read again before the screen sees its answer (stale.ts)
  if (write) await markStale(write)
  return result
}

/**
 * Make one fetch.
 *
 * A failure no form field owns, the server unreachable or broken (5xx), is also shown as a danger toast, while a
 * rejection (4xx) stays with the form or page that asked, but for one: a call refused for want of a session also tells
 * the listener of `onSignInRequired`, unless `signInOnRefusal` is false. Throws an ApiError on a rejection.
 */
async function send(path: string, init: RequestInit, signInOnRefusal = true): Promise<Response> {
  let res: Response
  try {
    res = await fetch(path, { ...init, credentials: 'same-origin' })
  } catch (failed) {
    // a read its page left: nothing went wrong, so nothing is shown
    if (failed instanceof DOMException && failed.name === 'AbortError') throw failed
    const error = new ApiError(0, 'NETWORK', translate(storedLang(), 'api.unreachable'))
    notify.error(error.message)
    throw error
  }
  if (res.ok) return res
  const error = await toError(res)
  if (res.status >= 500) notify.error(error.message)
  if (signInOnRefusal && error.code === 'SIGN_IN_REQUIRED') signInRequired?.()
  throw error
}

/** Turn a rejection response into an ApiError. */
async function toError(res: Response): Promise<ApiError> {
  try {
    const data = await res.json()
    if (data && typeof data.message === 'string') return new ApiError(res.status, data.code, data.message, data.params ?? {})
  } catch {
    // the response is not JSON
  }
  return new ApiError(res.status, 'HTTP', translate(storedLang(), 'api.requestFailed', { status: res.status }))
}

/** Return the calls of one project, as an object of functions. */
export function projectApi(slug: string) {
  return {
    bootstrap: () => call('get', '/api/p/{slug}/bootstrap', { path: { slug } }),
    acceptDrafts: (body: DraftIds) => call('post', '/api/p/{slug}/drafts/accept', { path: { slug }, body }),
    acceptEditedDraft: (draftId: number, body: CheckCreate) => call('post', '/api/p/{slug}/drafts/{draft_id}/accept', { path: { slug, draft_id: draftId }, body }),
    rejectDrafts: (body: DraftIds) => call('post', '/api/p/{slug}/drafts/reject', { path: { slug }, body }),
    counts: () => call('get', '/api/p/{slug}/counts', { path: { slug } }),
    tileCard: (code: string) => call('get', '/api/p/{slug}/tiles/{code}', { path: { slug, code } }),
    tilePage: (nodeId: number, query: TilesQuery) => call('get', '/api/p/{slug}/nodes/{node_id}/tiles', { path: { slug, node_id: nodeId }, query }),
    search: (q: string) => call('get', '/api/p/{slug}/search', { path: { slug }, query: { q } }),
    placeChecks: (nodeId: number, query: PlaceChecksQuery) => call('get', '/api/p/{slug}/nodes/{node_id}/checks', { path: { slug, node_id: nodeId }, query }),
    placeClosedTickets: (nodeId: number, query: PlaceClosedQuery) => call('get', '/api/p/{slug}/nodes/{node_id}/tickets/closed', { path: { slug, node_id: nodeId }, query }),
    createNode: (body: NodeCreate) => call('post', '/api/p/{slug}/nodes', { path: { slug }, body }),
    updateNode: (nodeId: number, body: NodeUpdate) => call('patch', '/api/p/{slug}/nodes/{node_id}', { path: { slug, node_id: nodeId }, body }),
    setNodeActive: (nodeId: number, active: boolean) =>
      call('post', '/api/p/{slug}/nodes/{node_id}/{state}', { path: { slug, node_id: nodeId, state: active ? 'activate' : 'deactivate' } }),
    addPrerequisite: (nodeId: number, body: PrerequisiteIn) =>
      call('post', '/api/p/{slug}/nodes/{node_id}/prerequisites', { path: { slug, node_id: nodeId }, body }),
    addRootPrerequisite: (body: PrerequisiteIn) => call('post', '/api/p/{slug}/prerequisites', { path: { slug }, body }),
    updatePrerequisite: (prerequisiteId: number, body: PrerequisiteIn) =>
      call('patch', '/api/p/{slug}/prerequisites/{prerequisite_id}', { path: { slug, prerequisite_id: prerequisiteId }, body }),
    setPrerequisiteActive: (prerequisiteId: number, active: boolean) =>
      call('post', '/api/p/{slug}/prerequisites/{prerequisite_id}/{state}', {
        path: { slug, prerequisite_id: prerequisiteId, state: active ? 'activate' : 'deactivate' },
      }),
    tickPrerequisite: (roundId: number, prerequisiteId: number, ticked: boolean) =>
      call('put', '/api/p/{slug}/rounds/{round_id}/prerequisites/{prerequisite_id}', { path: { slug, round_id: roundId, prerequisite_id: prerequisiteId }, body: { ticked } }),
    checkDetail: (code: string, scope: NonNullable<CheckQuery['scope']> = 'all') => call('get', '/api/p/{slug}/checks/{code}', { path: { slug, code }, query: { scope } }),
    checkHistory: (code: string, offset: number) => call('get', '/api/p/{slug}/checks/{code}/history', { path: { slug, code }, query: { offset } }),
    createCheck: (body: CheckCreate) => call('post', '/api/p/{slug}/checks', { path: { slug }, body }),
    updateCheck: (code: string, body: CheckUpdate) => call('patch', '/api/p/{slug}/checks/{code}', { path: { slug, code }, body }),
    setCheckActive: (code: string, active: boolean) =>
      call('post', '/api/p/{slug}/checks/{code}/{state}', { path: { slug, code, state: active ? 'activate' : 'deactivate' } }),
    recordResult: (roundId: number, code: string, body: ResultIn) =>
      call('put', '/api/p/{slug}/rounds/{round_id}/results/{code}', { path: { slug, round_id: roundId, code }, body }),
    startRounds: (body: RoundCreate) => call('post', '/api/p/{slug}/rounds', { path: { slug }, body }),
    updateRound: (roundId: number, body: RoundUpdate) => call('patch', '/api/p/{slug}/rounds/{round_id}', { path: { slug, round_id: roundId }, body }),
    setRoundRelease: (roundId: number, body: RoundReleaseIn) =>
      call('patch', '/api/p/{slug}/rounds/{round_id}/release', { path: { slug, round_id: roundId }, body }),
    addRoundLanguage: (roundId: number, body: RoundLanguageIn) =>
      call('post', '/api/p/{slug}/rounds/{round_id}/product-languages', { path: { slug, round_id: roundId }, body }),
    enterRound: (roundId: number) => call('post', '/api/p/{slug}/rounds/{round_id}/enter', { path: { slug, round_id: roundId } }),
    closeRound: (roundId: number) => call('post', '/api/p/{slug}/rounds/{round_id}/close', { path: { slug, round_id: roundId } }),
    sectionChecks: (roundId: number, nodeId: number, held: 'pool' | 'mine') =>
      call('get', '/api/p/{slug}/rounds/{round_id}/sections/{node_id}/checks', { path: { slug, round_id: roundId, node_id: nodeId }, query: { held } }),
    assignPart: (roundId: number, body: PartAssign) =>
      call('post', '/api/p/{slug}/rounds/{round_id}/parts/assign', { path: { slug, round_id: roundId }, body }),
    takePart: (roundId: number, body: PartIn) =>
      call('post', '/api/p/{slug}/rounds/{round_id}/parts/take', { path: { slug, round_id: roundId }, body }),
    giveBackPart: (roundId: number, body: PartGiveBack) =>
      call('post', '/api/p/{slug}/rounds/{round_id}/parts/give-back', { path: { slug, round_id: roundId }, body }),
    /**
     * Make a report's Excel file with its filters, and return it with the name the server gives it.
     *
     * Fetched, not followed as a link: a refusal is the server's JSON, which a link would offer to save as a file.
     * Throws an ApiError on a rejection.
     */
    reportFile: async (report: PathValues<ReportFileCall>['report'], query: Query<ReportFileCall>) => {
      const res = await send(fill('/api/p/{slug}/reports/{report}/file' satisfies PathOf<'get'>, { slug, report }) + queryOf(query),
        { headers: { 'Accept-Language': storedLang() } })
      const name = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') ?? '')?.[1] ?? `${report}.xlsx`
      return { name, content: await res.blob() }
    },
    tickets: (query: TicketsQuery) => call('get', '/api/p/{slug}/tickets', { path: { slug }, query }),
    library: (query: { place?: number; check?: string; pre?: boolean }) => call('get', '/api/p/{slug}/library', { path: { slug }, query }),
    closedTickets: (beforeId?: number) => call('get', '/api/p/{slug}/tickets/closed', { path: { slug }, query: { before_id: beforeId } }),
    createTicket: (body: TicketCreate) => call('post', '/api/p/{slug}/tickets', { path: { slug }, body }),
    ticketAction: (code: string, body: TicketAction) => call('post', '/api/p/{slug}/tickets/{code}/actions', { path: { slug, code }, body }),
    followTicket: (code: string) => call('post', '/api/p/{slug}/tickets/{code}/follow', { path: { slug, code } }),
    unfollowTicket: (code: string) => call('post', '/api/p/{slug}/tickets/{code}/unfollow', { path: { slug, code } }),
    members: () => call('get', '/api/p/{slug}/members', { path: { slug } }),
    changeRoles: (personId: number, roles: string[]) =>
      call('put', '/api/p/{slug}/members/{person_id}/roles', { path: { slug, person_id: personId }, body: { roles } }),
    removeMember: (personId: number) => call('delete', '/api/p/{slug}/members/{person_id}', { path: { slug, person_id: personId } }),
    grantOwner: (personId: number, dropMine: boolean) =>
      call('post', '/api/p/{slug}/members/{person_id}/owner-grants', { path: { slug, person_id: personId }, body: { drop_mine: dropMine } }),
    cancelOwnerGrant: (grantId: number) => call('post', '/api/p/{slug}/owner-grants/{grant_id}/cancel', { path: { slug, grant_id: grantId } }),
    leave: () => call('post', '/api/p/{slug}/leave', { path: { slug } }),
    setMyState: (away: boolean) => call('put', '/api/p/{slug}/state', { path: { slug }, body: { away } }),
    setMemberAway: (personId: number) => call('post', '/api/p/{slug}/members/{person_id}/away', { path: { slug, person_id: personId } }),
    invite: (email: string, roles: string[]) => call('post', '/api/p/{slug}/invitations', { path: { slug }, body: { email, roles } }),
    inviteByLink: (roles: string[]) => call('post', '/api/p/{slug}/invitations/link', { path: { slug }, body: { roles } }),
    cancelInvitation: (invitationId: number) =>
      call('post', '/api/p/{slug}/invitations/{invitation_id}/cancel', { path: { slug, invitation_id: invitationId } }),
    addMyAgent: (agentId: number, roles: string[]) => call('post', '/api/p/{slug}/agents', { path: { slug }, body: { agent_id: agentId, roles } }),
    removeMyAgent: (agentId: number) => call('delete', '/api/p/{slug}/agents/{agent_id}', { path: { slug, agent_id: agentId } }),
    updateProject: (body: ProjectUpdate) => call('patch', '/api/p/{slug}', { path: { slug }, body }),
    setFixerDoesNotJudge: (body: FixerDoesNotJudge) => call('patch', '/api/p/{slug}/fixer-does-not-judge', { path: { slug }, body }),
    addEnvironment: (body: EnvironmentIn) => call('post', '/api/p/{slug}/environments', { path: { slug }, body }),
    renameEnvironment: (id: number, body: EnvironmentIn) =>
      call('patch', '/api/p/{slug}/environments/{environment_id}', { path: { slug, environment_id: id }, body }),
    moveEnvironment: (id: number, body: EnvironmentMove) =>
      call('post', '/api/p/{slug}/environments/{environment_id}/move', { path: { slug, environment_id: id }, body }),
    setEnvironmentActive: (id: number, active: boolean) =>
      call('post', '/api/p/{slug}/environments/{environment_id}/{state}', {
        path: { slug, environment_id: id, state: active ? 'activate' : 'deactivate' },
      }),
    deleteEnvironment: (id: number) => call('delete', '/api/p/{slug}/environments/{environment_id}', { path: { slug, environment_id: id } }),
    addProductLanguage: (body: ProductLanguageIn) => call('post', '/api/p/{slug}/product-languages', { path: { slug }, body }),
    renameProductLanguage: (id: number, body: ProductLanguageIn) =>
      call('patch', '/api/p/{slug}/product-languages/{product_language_id}', { path: { slug, product_language_id: id }, body }),
    moveProductLanguage: (id: number, body: ProductLanguageMove) =>
      call('post', '/api/p/{slug}/product-languages/{product_language_id}/move', { path: { slug, product_language_id: id }, body }),
    setProductLanguageActive: (id: number, active: boolean) =>
      call('post', '/api/p/{slug}/product-languages/{product_language_id}/{state}', {
        path: { slug, product_language_id: id, state: active ? 'activate' : 'deactivate' },
      }),
    deleteProductLanguage: (id: number) =>
      call('delete', '/api/p/{slug}/product-languages/{product_language_id}', { path: { slug, product_language_id: id } }),
    releaseRounds: (query: { release_id?: number; offset?: number }) => call('get', '/api/p/{slug}/releases/rounds', { path: { slug }, query }),
    createRelease: (body: ReleaseIn) => call('post', '/api/p/{slug}/releases', { path: { slug }, body }),
    updateRelease: (id: number, body: ReleaseIn) => call('patch', '/api/p/{slug}/releases/{release_id}', { path: { slug, release_id: id }, body }),
    giveVerdict: (id: number, body: VerdictIn) => call('post', '/api/p/{slug}/releases/{release_id}/verdict', { path: { slug, release_id: id }, body }),
    markReleased: (id: number) => call('post', '/api/p/{slug}/releases/{release_id}/release', { path: { slug, release_id: id } }),
    securityLog: (offset: number, limit: number) => call('get', '/api/p/{slug}/security-log', { path: { slug }, query: { offset, limit } }),
    attachmentUrl: (a: Attachment) => `/api/p/${slug}/${a.url}`,
    upload: async (file: File): Promise<Attachment> => {
      const form = new FormData()
      form.append('file', file, file.name || 'paste.png')
      const res = await send(fill('/api/p/{slug}/attachments' satisfies PathOf<'post'>, { slug }), { method: 'POST', body: form })
      await markStale('POST /api/p/{slug}/attachments')
      return res.json()
    },
  }
}

/** The API calls of one project. */
export type ProjectApi = ReturnType<typeof projectApi>

/** Return the projects of the person signed in, the admin's own too: the tool's projects are the admin's overview. */
export const listProjects = () => call('get', '/api/projects')

/** Return the projects of the person signed in, with their roles and what waits in each, and their last project. */
export const myProjects = () => call('get', '/api/me/projects')

/** Return the names and colours of the catalog's values, which every project shares; no project is needed. */
export const lookups = () => call('get', '/api/lookups')

/** Create a project; the person who asks becomes its first owner. */
export const createProject = (body: ProjectCreate) => call('post', '/api/projects', { body })

/** Create the admin, and sign them in. */
export const firstRun = (body: FirstRunIn) => call('post', '/api/first-run/admin', { body })

/** Sign a person in. */
export const signIn = (body: SignIn) => call('post', '/api/sign-in', { body })

/** End the session. */
export const signOut = () => call('post', '/api/sign-out')

/** Return the person signed in; a rejection with the status 401 means nobody is. */
export const loadMe = () => callAs<Answer<Operation<'/api/me', 'get'>>>('get', '/api/me' satisfies PathOf<'get'>, false)

/** Change the person's own name and UI language. */
export const updateProfile = (body: ProfileUpdate) => call('put', '/api/me/profile', { body })
/** Tell the server the zone the browser is in, which an automatic zone follows. */
export const setBrowserZone = (time_zone: string) => call('put', '/api/me/browser-zone', { body: { time_zone } })
/** Keep the project the person opened as the one their next sign-in lands on. */
export const rememberLastProject = (slug: string) => call('put', '/api/me/last-project', { body: { slug } })

/** Change the person's own email. */
export const changeEmail = (body: EmailChange) => call('put', '/api/me/email', { body })
/** Cancel the person's new email that waits for its link. */
export const cancelEmailChange = () => call('delete', '/api/me/email-confirmation')
/** Set how often the person's notifications are emailed, in minutes; null is off. */
export const setNotifyEvery = (every: number | null) => call('put', '/api/me/notify-every', { body: { every } })

/** Change the person's own password. */
export const changePassword = (body: PasswordChange) => call('put', '/api/me/password', { body })

/** Create an agent owned by the person signed in; it holds no agent token yet. */
export const createAgent = (body: AgentName) => call('post', '/api/me/agents', { body })

/** Change the name of one of the person's agents. */
export const renameAgent = (agentId: number, body: AgentName) => call('patch', '/api/me/agents/{agent_id}', { path: { agent_id: agentId }, body })

/** Turn the draft setting of one of the person's agents on or off. */
export const setAgentDrafts = (agentId: number, body: AgentDrafts) => call('patch', '/api/me/agents/{agent_id}/drafts', { path: { agent_id: agentId }, body })

/** Give one of the person's agents a new agent token: the answer carries it, and no later answer does. */
export const createAgentToken = (agentId: number) => call('post', '/api/me/agents/{agent_id}/token', { path: { agent_id: agentId } })

/** Revoke the agent token of one of the person's agents, at once. */
export const revokeAgentToken = (agentId: number) => call('post', '/api/me/agents/{agent_id}/token/revoke', { path: { agent_id: agentId } })

/** Retire one of the person's agents, for good: its token revoked, its memberships ended. */
export const retireAgent = (agentId: number) => call('post', '/api/me/agents/{agent_id}/retire', { path: { agent_id: agentId } })

/**
 * Return the calls of the whole security log, the admin's: every project's events and the tool's own, newest first, a
 * page at a time. `project` narrows it to one project's slug.
 */
export const adminSecurityLog = (project: string, offset: number, limit: number) =>
  call('get', '/api/admin/security-log', { query: { project, offset, limit } })

/** Return the person's own sign-in attempts, newest first, a page at a time. */
export const mySignIns = (offset: number, limit: number) => call('get', '/api/me/security-log', { query: { offset, limit } })

/** Create an account from an invitation link, join its project, and sign the new person in. */
export const joinWithAccount = (link: string, body: InvitationAccountIn) => call('post', '/api/invitations/{link}/account', { path: { link }, body })

/** Join a project with an invitation link, as the person signed in. */
export const joinWithLink = (link: string) => call('post', '/api/invitations/{link}/accept', { path: { link } })

/** Accept an invitation into the person's account: they join its project with its roles. */
export const acceptInvitation = (invitationId: number) =>
  call('post', '/api/me/invitations/{invitation_id}/accept', { path: { invitation_id: invitationId } })

/** Decline an invitation into the person's account. */
export const declineInvitation = (invitationId: number) =>
  call('post', '/api/me/invitations/{invitation_id}/decline', { path: { invitation_id: invitationId } })

/** Accept an owner grant: the person becomes an owner of its project. */
export const acceptOwnerGrant = (grantId: number) => call('post', '/api/me/owner-grants/{grant_id}/accept', { path: { grant_id: grantId } })

/** Decline an owner grant. */
export const declineOwnerGrant = (grantId: number) => call('post', '/api/me/owner-grants/{grant_id}/decline', { path: { grant_id: grantId } })

/** Return the bell: the person's newest notifications across all their projects, and how many are unread. */
export const loadNotifications = () => call('get', '/api/me/notifications')

/** Mark notifications read, the ones named or every unread one, and return the bell as it is then. */
export const readNotifications = (ids: number[] | null) => call('post', '/api/me/notifications/read', { body: { ids } })

/** Create an account while sign-up is open, and sign the new person in. */
export const signUp = (body: SignUpIn) => call('post', '/api/sign-up', { body })

/** Create an account with no project from a sign-up link, and sign the new person in. */
export const signUpByLink = (link: string, body: SignUpIn) => call('post', '/api/sign-up-links/{link}', { path: { link }, body })

/** Ask the admin for a reset link for the account of an email; the server answers the same for every email. */
export const askResetLink = (email: string) => call('post', '/api/reset-requests', { body: { email } })

/** Make a confirmed new email the account's, from the link sent to it. No sign-in needed. */
export const confirmEmail = (link: string) => call('post', '/api/email-confirmations/{link}', { path: { link } })

/** Turn the notifications email of the account a turn-off link names off, or back on. No sign-in needed. */
export const turnNotificationsEmail = (link: string, on: boolean) => on
  ? call('post', '/api/email-off/{link}/on', { path: { link } })
  : call('post', '/api/email-off/{link}', { path: { link } })

/** Set a new password from a reset link, and sign the person in. */
export const setPasswordFromLink = (link: string, password: string) =>
  call('post', '/api/reset-links/{link}', { path: { link }, body: { password } })

/** Suspend an account, alone or with its removal from all projects. */
export const suspendAccount = (personId: number, removeFromProjects: boolean) =>
  call('post', '/api/admin/accounts/{person_id}/suspend', { path: { person_id: personId }, body: { remove_from_projects: removeFromProjects } })

/** Lift an account's suspension. */
export const reactivateAccount = (personId: number) =>
  call('post', '/api/admin/accounts/{person_id}/reactivate', { path: { person_id: personId } })

/** End every membership of an account that is already suspended. */
export const removeFromAllProjects = (personId: number) =>
  call('post', '/api/admin/accounts/{person_id}/remove-from-projects', { path: { person_id: personId } })

/** Make a one-time reset link for an account: the answer carries its token, and no later answer does. */
export const giveResetLink = (personId: number) =>
  call('post', '/api/admin/accounts/{person_id}/reset-link', { path: { person_id: personId } })

/** Make a one-time sign-up link; its token is in this answer alone. */
export const makeSignUpLink = () => call('post', '/api/admin/sign-up-links')

/** Cancel a sign-up link before it is used. */
export const cancelSignUpLink = (linkId: number) => call('post', '/api/admin/sign-up-links/{link_id}/cancel', { path: { link_id: linkId } })

/** Name an owner for a project with no active owner: a member by their id, or a person from outside by their email. */
export const nameOwner = (slug: string, who: NameOwnerIn) => call('post', '/api/admin/projects/{slug}/owner', { path: { slug }, body: who })

/** Open or close sign-up. */
export const setOpenSignUp = (open: boolean) => call('put', '/api/admin/settings', { body: { open_sign_up: open } })

/** Save the mail server and the tool's address; a null password keeps the saved one. */
export const saveMailServer = (body: MailServerIn) => call('put', '/api/admin/settings/mail-server', { body })

/** Turn email on or off. */
export const setEmailOn = (on: boolean) => call('put', '/api/admin/settings/email', { body: { on } })

/** Send a test message to the admin's own address now. */
export const sendTestMessage = () => call('post', '/api/admin/settings/test-message')
