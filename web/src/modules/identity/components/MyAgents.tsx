/**
 * "My agents", a tab of "My account": the agents a human created, each with the state of its agent token, its last
 * use and the projects it is a member of.
 *
 * A new agent gets its agent token at once, and the token shows whole once, in the lines of "Connect an agent"; only
 * its hash and its last 4 characters are stored, so no later page can show it again. Revoking asks first, because the
 * agent stops at once, and so does a new token over an active one.
 * Retiring is final and asks first: the agent stops, leaves its projects and the list, and its acts keep its name with a
 * mark.
 */
import { useState, type FormEvent } from 'react'

import { useLanguage } from '../../../i18n/language'
import { createAgent, createAgentToken, loadMe, renameAgent, retireAgent, revokeAgentToken, setAgentDrafts } from '../../../lib/apiClient'
import { age, fmtDate } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { Agent } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { Callout } from '../../../components/AuthShell'
import { ConnectAgent, type IssuedToken } from './ConnectAgent'
import { Dialog } from '../../../components/Dialog'
import { DataTable, type Column } from '../../../components/DataTable'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { ListFrame } from '../../../components/ListFrame'
import { RefusalNote } from '../../../components/RefusalNote'
import { Who } from '../../../components/Who'

/** The dialog open over the list: a new agent, a new token, a revocation or a retirement to confirm, or a rename. */
type AgentDialog =
  | { kind: 'create' }
  | { kind: 'renew'; agent: Agent }
  | { kind: 'revoke'; agent: Agent }
  | { kind: 'rename'; agent: Agent }
  | { kind: 'retire'; agent: Agent }

/** The list of the person's agents, and the dialogs that change it. */
export function MyAgents() {
  const { t, tn, lang } = useLanguage()
  // asked again when the language changes: the server names an agent with its owner in the UI's language
  const { data, error } = useLoad('GET /api/me/agents', {})
  const [dialog, setDialog] = useState<AgentDialog | null>(null)
  // the token issued on this page, held in its memory alone, and the agent whose lines the card shows
  const [issued, setIssued] = useState<IssuedToken | null>(null)
  const [picked, setPicked] = useState<number | null>(null)
  const { execute, sending, refusal, setRefusal } = useCommand()
  const { setMe } = useSession()

  /** Close the dialog, and clear the refusal. */
  const done = () => {
    setDialog(null)
    setRefusal(null)
  }

  /** Issue the agent a new agent token, and fill the card's lines with it, once. */
  const newToken = (agent: Agent) => execute(() => createAgentToken(agent.id), (answer) => {
    setIssued({ agentId: answer.agent.id, token: answer.token })
    setPicked(answer.agent.id)
    setDialog(null)
  })

  /** Close a revocation's or a retirement's dialog; the agent's token, if the card held it, is dead now. */
  const ended = (agent: Agent) => {
    if (issued?.agentId === agent.id) setIssued(null)
    done()
  }

  /** Flip the agent's draft setting and say what it is now. */
  const flipDrafts = (agent: Agent) => execute(() => setAgentDrafts(agent.id, { on: !agent.drafts_on }),
    () => notify.success(t(agent.drafts_on ? 'agents.draftsTurnedOff' : 'agents.draftsTurnedOn')))

  const columns: Column<Agent>[] = [
    {
      key: 'agent', header: t('agents.agent'), kind: 'wrap', hover: (a) => a.display_name,
      cell: (a) => <Who avatar name={a.display_name} kind="agent"
        under={a.projects.length === 0 ? t('agents.noProject') : `${t('agents.memberOf')} ${a.projects.join(`${t('common.listSep').trim()} `)}`} />,
    },
    { key: 'token', header: t('agents.token'), kind: 'fit', cell: (a) => <TokenState agent={a} /> },
    { key: 'used', header: t('agents.lastUsed'), kind: 'fit', cell: (a) => <span className="muted">{a.last_used_at ? age(a.last_used_at, lang) : t('agents.never')}</span> },
    {
      key: 'drafts', header: t('agents.drafts'), kind: 'fit', cell: (a) => (
        <span className="row">
          <button type="button" role="switch" className={`switch ${a.drafts_on ? 'on' : ''}`} aria-checked={a.drafts_on} aria-label={t('agents.drafts')}
            disabled={sending} onClick={() => void flipDrafts(a)} />
          {t(a.drafts_on ? 'agents.draftsOn' : 'agents.draftsOff')}
        </span>
      ),
    },
    {
      key: 'actions', header: '', kind: 'fit', cell: (a) => (
        <span className="row">
          <Hint text={t('agents.rename')}><button type="button" className="btn sm" aria-label={t('agents.rename')} onClick={() => setDialog({ kind: 'rename', agent: a })}><Icon name="ti-pencil" /></button></Hint>
          {a.token_issued_at
            ? <button type="button" className="btn sm danger" onClick={() => setDialog({ kind: 'revoke', agent: a })}>{t('agents.revoke')}</button>
            : <button type="button" className="btn sm" onClick={() => void newToken(a)}>{t('agents.newToken')}</button>}
          <button type="button" className="btn sm danger" onClick={() => setDialog({ kind: 'retire', agent: a })}>{t('agents.retire')}</button>
        </span>
      ),
    },
  ]

  return (
    <section className="agents">
      <RefusalNote box message={error ?? refusal?.message} />
      {data && data.length === 0 && (
        <div className="card project-none">
          <Icon name="ti-robot" /><b>{t('agents.empty')}</b>
          <span>{t('agents.emptyHint')}</span>
          <button type="button" className="btn primary" onClick={() => setDialog({ kind: 'create' })}><Icon name="ti-plus" />{t('agents.new')}</button>
        </div>
      )}
      {data && data.length > 0 && (
        <>
          <ListFrame heading={t('account.agents')}
            holds={[tn('account.agents', data.length), data.some((a) => !a.token_issued_at) && tn('agents.withoutToken', data.filter((a) => !a.token_issued_at).length)].filter(Boolean).join(' · ')}
            act={<button type="button" className="btn sm" onClick={() => setDialog({ kind: 'create' })}><Icon name="ti-plus" />{t('agents.new')}</button>}>
            <DataTable noHead rows={data} columns={columns} rowKey={(a) => a.id} />
          </ListFrame>
          <div className="hint-line">{t('agents.oneToken')} {t('agents.draftsHint')}</div>
          <ConnectAgent agents={data} picked={picked ?? data[0].id} onPick={setPicked} issued={issued}
            onNewToken={(a) => (a.token_issued_at ? setDialog({ kind: 'renew', agent: a }) : void newToken(a))} />
        </>
      )}
      <Callout tone="accent">{t('agents.rule')}</Callout>
      {dialog?.kind === 'create' && <NameDialog heading={t('agents.new')} action={t('agents.create')} hint
        onClose={() => setDialog(null)}
        save={async (name) => {
          const created = await createAgent({ name })
          // the card at the page's head counts the agents: the session is read again
          void loadMe().then(setMe)
          // the agent exists from here, so the name dialog closes: a token that fails to come leaves the agent in the
          // list with "New token" on its row, and a second "Create" can never make a second agent
          setDialog(null)
          await newToken(created)
        }} />}
      {dialog?.kind === 'rename' && <NameDialog heading={t('agents.rename')} action={t('common.save')} initial={dialog.agent.name}
        onClose={() => setDialog(null)}
        save={async (name) => {
          await renameAgent(dialog.agent.id, { name })
          done()
        }} />}
      {dialog?.kind === 'renew' && <RenewDialog agent={dialog.agent} sending={sending} refusal={refusal?.message} onClose={done} onRenew={() => void newToken(dialog.agent)} />}
      {dialog?.kind === 'revoke' && <RevokeDialog agent={dialog.agent} onClose={() => setDialog(null)} onRevoked={() => ended(dialog.agent)} />}
      {dialog?.kind === 'retire' && <RetireDialog agent={dialog.agent} onClose={() => setDialog(null)} onRetired={() => ended(dialog.agent)} />}
    </section>
  )
}

/** The state of an agent's token: active since a date, or none, with the date of the last revocation. */
function TokenState({ agent }: { agent: Agent }) {
  const { t, lang } = useLanguage()
  if (agent.token_issued_at) {
    return <><span className="badge t-success">{t('agents.active')}</span> <span className="muted small">{t('agents.tokenIssued', { date: fmtDate(agent.token_issued_at, lang) })}</span></>
  }
  return (
    <>
      <span className="badge t-neutral">{t('agents.noToken')}</span>
      {agent.token_revoked_at && <> <span className="muted small">{t('agents.tokenRevoked', { date: fmtDate(agent.token_revoked_at, lang) })}</span></>}
    </>
  )
}

/**
 * The dialog that asks for an agent's name, for a new agent and for a rename.
 *
 * @param hint - say how the name shows in the timeline (a new agent).
 * @param save - what the dialog's action does with the name; a rejection it throws shows under the field.
 */
function NameDialog({ heading, action, initial = '', hint = false, save, onClose }: {
  heading: string
  action: string
  initial?: string
  hint?: boolean
  save: (name: string) => Promise<void>
  onClose: () => void
}) {
  const { t } = useLanguage()
  const { me } = useSession()
  const [name, setName] = useState(initial)
  const { execute, sending, refusal } = useCommand()

  /** Run the action with the name typed. */
  function submit(e: FormEvent) {
    e.preventDefault()
    void execute(() => save(name))
  }

  return (
    <Dialog heading={heading} onClose={onClose} onSubmit={submit}>
      <label className="field-label req" htmlFor="agent-name">{t('agents.name')}</label>
      <input id="agent-name" className={`field ${refusal ? 'bad' : ''}`} autoFocus value={name} onChange={(e) => setName(e.target.value)} />
      {hint && <div className="hint-line">{t('agents.nameHint', { name: name.trim() || t('agents.nameExample'), owner: me?.name ?? '' })}</div>}
      <RefusalNote box message={refusal?.message} />
      <div className="foot">
        <button type="submit" className="btn primary" disabled={sending || !name.trim()}>{action}</button>
        <button type="button" className="btn ghost" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </Dialog>
  )
}

/**
 * The dialog that confirms a new token over an active one: the old token stops at once, so it says so before it happens.
 *
 * @param refusal - why the new token was refused, from My agents' command.
 */
function RenewDialog({ agent, sending, refusal, onClose, onRenew }: {
  agent: Agent
  sending: boolean
  refusal?: string
  onClose: () => void
  onRenew: () => void
}) {
  const { t } = useLanguage()

  return (
    <Dialog heading={t('agents.renewTitle', { name: agent.name })} onClose={onClose}>
      <p className="muted">{t('agents.renewLead', { name: agent.name })}</p>
      <RefusalNote box message={refusal} />
      <div className="foot">
        <button type="button" className="btn primary" disabled={sending} onClick={onRenew}><Icon name="ti-refresh" />{t('agents.newToken')}</button>
        <button type="button" className="btn ghost" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </Dialog>
  )
}

/** The dialog that confirms a revocation: the agent stops at once, so it says what follows before it happens. */
function RevokeDialog({ agent, onClose, onRevoked }: { agent: Agent; onClose: () => void; onRevoked: () => void }) {
  const { t } = useLanguage()
  const { execute, refusal } = useCommand()

  /** Revoke the token, say so, and close. */
  const revoke = () => execute(() => revokeAgentToken(agent.id), () => {
    notify.success(t('agents.revoked', { name: agent.name }), t('agents.revokedSub'))
    onRevoked()
  })

  return (
    <Dialog heading={t('agents.revokeTitle', { name: agent.name })} onClose={onClose}>
      <p className="muted">{t('agents.revokeLead', { name: agent.name })}</p>
      <RefusalNote box message={refusal?.message} />
      <div className="foot">
        <button type="button" className="btn danger" onClick={() => void revoke()}><Icon name="ti-ban" />{t('agents.revoke')}</button>
        <button type="button" className="btn ghost" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </Dialog>
  )
}

/** The dialog that confirms a retirement: final, so it says what follows before it happens. */
function RetireDialog({ agent, onClose, onRetired }: { agent: Agent; onClose: () => void; onRetired: () => void }) {
  const { t } = useLanguage()
  const { execute, refusal } = useCommand()
  const { setMe } = useSession()

  /** Retire the agent, say so, and close; the session is read again for the card's count. */
  const retire = () => execute(() => retireAgent(agent.id), () => {
    void loadMe().then(setMe)
    notify.success(t('agents.retired', { name: agent.name }), t('agents.retiredSub'))
    onRetired()
  })

  return (
    <Dialog heading={t('agents.retireTitle', { name: agent.name })} onClose={onClose}>
      <p className="muted">{t('agents.retireLead', { name: agent.name })}</p>
      <RefusalNote box message={refusal?.message} />
      <div className="foot">
        <button type="button" className="btn danger" onClick={() => void retire()}><Icon name="ti-archive" />{t('agents.retire')}</button>
        <button type="button" className="btn ghost" onClick={onClose}>{t('common.cancel')}</button>
      </div>
    </Dialog>
  )
}
