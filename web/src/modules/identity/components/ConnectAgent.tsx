/**
 * "Connect an agent", the card under My agents' list: the lines that set up Claude Code, Codex or another agent, on
 * Windows or on macOS and Linux, with the tool's address.
 *
 * A token issued on this page fills the lines whole, once: the tool keeps its hash and its last 4 characters alone, so
 * afterwards the lines show those, and the token's box offers "New token". No line puts the token in a file: Codex's
 * config.toml names the environment variable. The plugin's names in the lines come from the plugin's own files
 * (`PLUGIN`).
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'

import { useLanguage } from '../../../i18n/language'
import product from '../../../lib/product.json'
import { notify } from '../../../lib/notify'
import { useSession } from '../../../lib/SessionContext'
import type { Agent } from '../../../lib/types'
import { Callout } from '../../../components/AuthShell'
import { Icon } from '../../../components/Icon'
import { SegmentedSwitch } from '../../../components/SegmentedSwitch'
import { Tabs } from '../../../components/Tabs'
import marketplace from '../../../../../.claude-plugin/marketplace.json'
import claudeFile from '../../../../../plugin/.mcp.json'
import codexFile from '../../../../../plugin/.codex-plugin/mcp.json'

/** The client a member sets up. */
export type Client = 'claude' | 'codex' | 'other'
/** The system the lines are written for. */
export type System = 'windows' | 'unix'
/** A token issued on this page, held in its memory alone: leaving the page drops it. */
export interface IssuedToken { agentId: number; token: string }

const [server, codexServer] = Object.entries(codexFile.mcpServers)[0]

/**
 * The names the plugin's own files give, read from them: the plugin's id in Codex
 * (`<plugin>@<marketplace>`), its server's name, the variables that carry the token and Claude Code's address, and the
 * MCP door's path. A rename in those files changes the lines with it.
 */
export const PLUGIN = {
  id: `${marketplace.plugins[0].name}@${marketplace.name}`,
  server,
  tokenVar: codexServer.bearer_token_env_var,
  urlVar: /^\$\{(\w+):-/.exec(Object.values(claudeFile.mcpServers)[0].url)?.[1] ?? '',
  path: new URL(codexServer.url).pathname,
}

/** The lines a client needs: its environment's, then, for Codex, its config.toml. */
export function linesOf(client: 'claude' | 'codex', system: System, token: string, address: string): string[] {
  const names: [string, string][] = client === 'claude'
    ? [[PLUGIN.tokenVar, token], [PLUGIN.urlVar, address]] : [[PLUGIN.tokenVar, token]]
  const env = names.map(([name, value]) => (system === 'windows' ? `setx ${name} "${value}"` : `export ${name}="${value}"`)).join('\n')
  if (client === 'claude') return [env]
  return [env, `[plugins."${PLUGIN.id}".mcp_servers.${PLUGIN.server}]\nenabled = false\n\n[mcp_servers.${PLUGIN.server}]\nurl = "${address}${PLUGIN.path}"\nbearer_token_env_var = "${PLUGIN.tokenVar}"`]
}

/**
 * The card.
 *
 * @param picked - the id of the agent whose lines show.
 * @param issued - the token issued on this page, if any; it fills the lines of its own agent alone.
 * @param onNewToken - issue the agent a new token (My agents asks first when one is active).
 */
export function ConnectAgent({ agents, picked, onPick, issued, onNewToken }: {
  agents: Agent[]
  picked: number
  onPick: (id: number) => void
  issued: IssuedToken | null
  onNewToken: (agent: Agent) => void
}) {
  const { t } = useLanguage()
  const { me } = useSession()
  const [client, setClient] = useState<Client>('claude')
  const [system, setSystem] = useState<System>(navigator.userAgent.includes('Windows') ? 'windows' : 'unix')
  const card = useRef<HTMLDivElement>(null)
  const agent = agents.find((a) => a.id === picked) ?? agents[0]
  const whole = issued?.agentId === agent.id ? issued.token : null
  const token = whole ?? `${product.tokenStart}…${agent.token_ending ?? ''}`
  const address = me?.tool_address ?? window.location.origin

  // the page moves to the card when a token is issued, so the lines that hold it are in sight
  useEffect(() => { if (issued) card.current?.scrollIntoView({ block: 'start' }) }, [issued])

  /** Copy the lines, and say so; a browser that refuses (a page not served over HTTPS) leaves them to be copied by hand. */
  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text)
      notify.success(t('agents.linesCopied'))
    } catch {
      notify.error(t('agents.copyFailed'))
    }
  }

  const copyButton = (text: string) => <button type="button" className="btn sm" onClick={() => void copy(text)}><Icon name="ti-copy" />{t('agents.copy')}</button>
  /** A box of lines with "Copy". */
  const box = (text: string) => <Lines text={text} act={copyButton(text)} />
  /** The box that holds the token: "Copy" while it is whole, "New token" once only its ending is known. */
  const tokenBox = (text: string) => <Lines text={text} act={whole ? copyButton(text)
    : <button type="button" className="btn sm" onClick={() => onNewToken(agent)}><Icon name="ti-refresh" />{t('agents.newToken')}</button>} />

  const clients: [Client, string][] = [['claude', t('agents.connectClaude')], ['codex', t('agents.connectCodex')], ['other', t('agents.connectOther')]]
  let body: ReactNode
  if (client === 'other') {
    body = (
      <>
        <div className="hint-line">{t('agents.connectOtherLead')}</div>
        <Step n={1} label={t('agents.connectAddress')} />
        {box(`${address}${PLUGIN.path}`)}
        <Step n={2} label={t('agents.connectHeader')} />
        {tokenBox(`Authorization: Bearer ${token}`)}
      </>
    )
  } else {
    const [env, toml] = linesOf(client, system, token, address)
    body = (
      <>
        <SegmentedSwitch label={t('agents.connectSystem')} value={system}
          options={[{ value: 'windows', label: 'Windows' }, { value: 'unix', label: t('agents.connectUnix') }]} onChange={setSystem} />
        <Step n={1} label={t('agents.connectTerminal')} />
        {tokenBox(env)}
        {system === 'unix' && <div className="hint-line">{t('agents.connectProfile')}</div>}
        {toml && <><Step n={2} label={t('agents.connectToml')} />{box(toml)}</>}
        <div className="hint-line">{t('agents.connectAfter', { client: client === 'claude' ? 'Claude Code' : 'Codex' })}</div>
      </>
    )
  }

  return (
    <div className="card connect-agent" ref={card}>
      <div className="connect-head"><h3>{t('agents.connect')}</h3><span className="muted small">{t('agents.connectHolds')}</span></div>
      <div className="connect-step">{t('agents.agent')}
        <SegmentedSwitch label={t('agents.agent')} value={agent.id} options={agents.map((a) => ({ value: a.id, label: a.name }))} onChange={onPick} />
      </div>
      {whole && <Callout tone="warning">{t('agents.tokenWarning')}</Callout>}
      <Tabs label={t('agents.connect')} className="kind-tabs in-dialog" tabClassName="kind-tab" chosen={client} onPick={setClient}
        items={clients.map(([value, label]) => ({ id: value, content: label }))}>
        {body}
      </Tabs>
      <div className="hint-line">
        <Icon name={me?.tool_address ? 'ti-world' : 'ti-alert-triangle'} /> {t(me?.tool_address ? 'agents.connectSaved' : 'agents.connectBrowser')}{' '}
        <span className="code inherit">{address}</span>
      </div>
      {!whole && <div className="hint-line">{t('agents.connectLater')}</div>}
    </div>
  )
}

/** A step above a box: its number in a circle, and one line. */
function Step({ n, label }: { n: number; label: string }) {
  return <div className="connect-step"><b>{n}</b>{label}</div>
}

/** A box of lines to copy, left to right in both languages, and its act at the box's end. */
function Lines({ text, act }: { text: string; act: ReactNode }) {
  return <div className="secret lines"><pre className="code">{text}</pre>{act}</div>
}
